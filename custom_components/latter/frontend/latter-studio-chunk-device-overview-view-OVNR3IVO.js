// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{p as pe,q as be,r as ge,s as fe,t as z}from"./latter-studio-chunk-chunk-SXOGTIS3.js";import{b as R,c as H,d as _e}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as i,d as p,i as V,j as ie,k as re,l as ve,p as O}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as D,Ca as oe,Da as G,Ea as de,Ga as ue,Ia as me,Ja as Y,na as ce,oa as P,wa as U,ya as le}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";function te(e,n){let{curDevEntry:t,isBleOnly:s}=n,a=e.state,o=a?.config||{},c=String(o.effective_ble_category||t?.ble_category||"ble_tag"),r=String(o.ble_category||"auto").trim().toLowerCase(),u=r==="phone"||r==="ble_tag"?r:"auto",m=a?.device_groups||[],y=String(o.device_group||"custom").trim()||"custom",b=y==="custom"||m.some(d=>d.id===y)?y:"custom",$=a?.system_config?.remote_groups||[],w=String(o.device_remote_group||t?.device_remote_group||"area_auto").trim()||"area_auto",g=e.t("dev_overview.remote_follow_area");if(w==="all")g=e.t("dev_overview.remote_all_system");else if(w.startsWith("group:")){let d=w.slice(6);g=$.find(C=>C.id===d)?.name||d}let h=e.can("devices.write"),v=e.can("groups.write");return R({id:"card-device-assignments",title:e.t("card.assignments"),contentClass:"settings-list",body:i`${s?H({label:e.t("dev_overview.device_category_label"),forId:"cfg-ble_category",description:e.t("dev_overview.device_category_desc"),control:i`<select
              id="cfg-ble_category"
              ?disabled=${!h}
              .value=${V(u)}
              @change=${d=>e.entity.stageDeviceSetting("ble_category",d.currentTarget.value,"cfg-ble_category")}
            >
              <option value="auto" .selected=${V(u==="auto")}>
                ${e.t("dev_overview.auto_category_option",{category:c==="phone"?e.t("status.phone"):e.t("status.ble_tag")})}
              </option>
              <option value="phone" .selected=${V(u==="phone")}>
                ${e.t("status.phone")}
              </option>
              <option value="ble_tag" .selected=${V(u==="ble_tag")}>
                ${e.t("status.ble_tag")}
              </option>
            </select>`}):H({label:e.t("dev_overview.device_group_label"),forId:"cfg-device_group",description:b==="custom"?e.t("dev_overview.device_group_custom_desc"):e.t("dev_overview.device_group_preset_desc"),control:i`<select
                id="cfg-device_group"
                ?disabled=${!h}
                .value=${V(b)}
                @change=${d=>e.entity.stageDeviceSetting("device_group",d.currentTarget.value,"cfg-device_group")}
              >
                <option value="custom" .selected=${V(b==="custom")}>
                  ${e.t("common.custom")}
                </option>
                ${m.map(d=>i`<option value=${d.id} .selected=${V(d.id===b)}>
                      ${d.name}
                    </option>`)}
              </select>
              ${b==="custom"?i`<button
                    type="button"
                    id="btn-save-custom-group"
                    ?disabled=${!v}
                    @click=${()=>e.groups.openSaveGroupModal()}
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("action.save_custom_group")}
                  </button>`:p}
              <button
                type="button"
                id="btn-manage-groups"
                @click=${()=>e.openManageGroups(b)}
                class="btn btn-text btn-compact"
              >
                ${e.t("action.manage_groups")}
              </button>`})}
      ${_e({id:"cfg-assigned_person",label:e.t("dev_overview.assigned_person_label"),description:e.t("dev_overview.assigned_person_desc"),disabled:!h,value:o.assigned_person,choices:a?.catalog?.persons,emptyOptionLabel:e.t("dev_overview.unassigned_option"),onChange:d=>e.entity.stageDeviceSetting("assigned_person",d,"cfg-assigned_person")})}
      ${s?p:H({label:e.t("dev_overview.remote_group_label"),description:e.t("dev_overview.remote_group_desc"),control:i`<span class="chip">${g}</span>
              <button
                type="button"
                id="btn-configure-remote-group"
                @click=${()=>e.entity.openAppConfigModal("remote")}
                class="btn btn-text btn-compact"
              >
                ${e.t("action.configure")}
              </button>`})}`})}var ye=5;function Ee(e,n){return[...n].toSorted((t,s)=>{if(!!t.is_winner!=!!s.is_winner)return t.is_winner?-1:1;let a=t.is_fresh!==!1,o=s.is_fresh!==!1;if(a!==o)return a?-1:1;let c=t.effective_rssi!==null&&t.effective_rssi!==void 0&&Number.isFinite(Number(t.effective_rssi))?Number(t.effective_rssi):-999,r=s.effective_rssi!==null&&s.effective_rssi!==void 0&&Number.isFinite(Number(s.effective_rssi))?Number(s.effective_rssi):-999;if(c!==r)return r-c;let u=t.area_name||t.scanner_name||t.scanner_source||"",m=s.area_name||s.scanner_name||s.scanner_source||"";return U(u,m,e.hass)})}function we(e,n){let{curDevEntry:t}=n,s=Ee(e,t?.ble_survey_rows||[]),a=s.slice(0,ye),o=s.slice(ye),c=r=>{let u=r.area_name||r.scanner_name||r.scanner_source||e.t("common.unknown"),m=r.scanner_name||r.scanner_source||"",y=r.effective_rssi!==null&&r.effective_rssi!==void 0&&Number.isFinite(Number(r.effective_rssi)),b=y?Number(r.effective_rssi):null,$=y?`${D(b,e.hass,0)} dBm`:e.t("signal.no_reading"),w=r.distance_m!==null&&r.distance_m!==void 0&&Number.isFinite(Number(r.distance_m))?` \u2022 ~${G(Number(r.distance_m),e.hass)}`:"",g=[];m&&m.toLowerCase()!==u.toLowerCase()&&g.push(m),r.age_seconds!==null&&r.age_seconds!==void 0&&Number.isFinite(Number(r.age_seconds))?g.push(`${de(Number(r.age_seconds),e.hass)}${r.is_fresh===!1?e.t("presence_sys.stale_suffix"):""}`):r.is_fresh===!1&&g.push(e.t("presence_sys.stale_suffix").trim());let v=`--signal-pct:${y?Y(b):0}%`,d=r.is_winner?"status-dot online":"status-dot";return i`<div class="ble-proxy-row">
      <div class="ble-proxy-row-head">
        <span class="ble-proxy-row-title">
          <span class=${d} aria-hidden="true"></span>
          <span>${u}</span>
          ${r.is_winner?i`<span class="chip chip-primary">${e.t("dev_overview.closest_badge")}</span>`:p}
        </span>
        <span class="ble-proxy-row-metric">${$}${w}</span>
      </div>
      ${g.length>0?i`<span class="ble-proxy-row-meta">${g.join(" \u2022 ")}</span>`:p}
      ${y?i`<span class="signal-track" aria-hidden="true">
            <span
              class="signal-fill${b!==null&&b<-80?" low":""}"
              style=${v}
            ></span>
          </span>`:p}
    </div>`};return R({id:"card-ble-nearby-proxies",title:e.t("card.nearby_proxies"),headerActions:s.length>0?i`<span class="chip ${s.some(r=>r.is_winner)?"chip-primary":""}">
            ${s.length===1?e.t("sys_overview.proxies_one"):e.t("sys_overview.proxies_many",{count:D(s.length,e.hass,0)})}
          </span>`:p,contentClass:"stack",body:s.length>0?i`${a.map(c)}
            ${o.length>0?i`<details id="overview-more-proxies-drawer" class="sub-collapsible">
                  <summary>
                    ${e.t("dev_overview.more_proxies_drawer",{count:D(o.length,e.hass,0)})}
                  </summary>
                  <div class="card-content stack">${o.map(c)}</div>
                </details>`:p}`:i`<div class="stack">
            <p class="empty-state">${e.t("dev_overview.no_nearby_proxies")}</p>
            <div class="input-action-row">
              <button
                type="button"
                @click=${()=>e.switchView("presence")}
                class="btn btn-text btn-compact"
              >
                ${e.t("dev_overview.open_in_presence")}
              </button>
            </div>
          </div>`,footerActions:s.length>0?i`<button
            type="button"
            @click=${()=>e.switchView("presence")}
            class="btn btn-text"
          >
            ${e.t("dev_overview.open_in_presence")}
          </button>`:p})}function K(e){if(e.device_command)return e.device_command;if(e.device_class==="identify")return"find_my";if(e.device_class==="restart")return"restart";let n=(e.key||e.entity_id.split(".",2)[1]||"").toLowerCase();return n==="find_my"||n.endsWith("_find_my_device")||n.endsWith("_find_my")?"find_my":n==="trigger_va"||n.endsWith("_trigger_voice_assistant")||n.endsWith("_trigger_va")?"trigger_va":n==="activate_screensaver"||n.endsWith("_activate_screensaver")?"activate_screensaver":n==="deactivate_screensaver"||n.endsWith("_deactivate_screensaver")?"deactivate_screensaver":n==="hibernate"||n.endsWith("_hibernate_device")||n.endsWith("_hibernate")?"hibernate":n==="restart"||n.endsWith("_actions_restart_device")?"restart":""}function Be(e,n,t){switch(n){case"find_my":return e.t("dev_overview.qa_find_my");case"trigger_va":return e.t("dev_overview.qa_trigger_va");case"activate_screensaver":return e.t("dev_overview.qa_activate_screensaver");case"deactivate_screensaver":return e.t("dev_overview.qa_exit_screensaver");case"restart":return e.t("dev_overview.qa_restart");default:return ue(t)}}function Te(e,n){let t=e.hass?.states?.[n]?.attributes?.friendly_name,s=typeof t=="string"?t.trim():"";if(s)return s;let a=(e.state?.catalog?.ma_speakers||[]).find(c=>c.id===n)?.name||"",o=` (${n})`;if(a.endsWith(o)){let c=a.slice(0,-o.length).trim();if(c)return c}return a.trim()||n}function $e(e,n){let{isBleOnly:t,isOffline:s}=n;if(t)return p;let a=e.state,o=a?.config||{},c=a?.live||{},r=e.entity.getSectionItems("actions"),u=r.filter(l=>l.domain==="button"),m=(a?.quick_actions||[]).map(l=>{let S=l.device_command||l.key,_=l.device_class||(S==="find_my"?"identify":S==="restart"?"restart":void 0);return{entity_id:`cmd:${l.key}`,domain:"button",name:Be(e,S,l.label),state:l.state,key:l.key,device_command:l.device_command,..._!==void 0?{device_class:_}:{}}}),y=new Set(m.map(l=>K(l)).filter(Boolean)),b=u.filter(l=>{let S=K(l);return!S||!y.has(S)}),$=m.concat(b),w=$.filter(l=>K(l)!=="restart"),g=$.find(l=>K(l)==="restart")||null,h=a?.speaker_volume?.entity_id||"",v=r.filter(l=>l.domain!=="button");a?.speaker_volume&&!v.some(l=>l.entity_id===h)&&v.push(a.speaker_volume);let d=String(c.local_speaker||h).trim(),C=String(o.default_speaker||"").trim(),A=!!(C&&C!==d)?e.t("dev_overview.speaker_volume_desc_remote",{speaker:Te(e,C)}):e.t("dev_overview.speaker_volume_desc"),L=e.entity.getPref("do_not_disturb"),N=s?v.map(l=>({...l,state:"unavailable"})):v,Z=w.length>0||!!L||N.length>0||!!g,W=()=>{g&&e.entity.requestRestartDevice(g)};return R({id:"card-device-quick-actions",title:e.t("card.quick_actions"),contentClass:"settings-list",body:Z?i`${be(e,w,s)}
          ${L?pe(e,L):p}
          ${N.map(l=>z(e,l,h&&l.entity_id===h?A:void 0))}
          ${g?H({id:"row-restart-device",label:e.t("dev_overview.restart_device"),description:e.t("dev_overview.restart_device_desc"),control:i`<button
                  type="button"
                  id="btn-restart-device"
                  data-entity-id=${g.entity_id}
                  ?disabled=${s||!e.can("devices.operate")||String(g.state??"")==="unavailable"}
                  @click=${W}
                  class="btn btn-danger btn-compact"
                >
                  ${e.t("dev_overview.restart_btn")}
                </button>`}):p}`:i`<p class="empty-state">${e.t("dev_overview.empty_quick_actions")}</p>`})}var He="M12,6.5A2.5,2.5 0 0,1 14.5,9A2.5,2.5 0 0,1 12,11.5A2.5,2.5 0 0,1 9.5,9A2.5,2.5 0 0,1 12,6.5M12,2A7,7 0 0,1 19,9C19,14.25 12,22 12,22C12,22 5,14.25 5,9A7,7 0 0,1 12,2M12,4A5,5 0 0,0 7,9C7,10 7,12 12,18.71C17,12 17,10 17,9A5,5 0 0,0 12,4Z",De="M16,20H8V6H16M16.67,4H15V2H9V4H7.33A1.33,1.33 0 0,0 6,5.33V20.67C6,21.4 6.6,22 7.33,22H16.67A1.33,1.33 0 0,0 18,20.67V5.33C18,4.6 17.4,4 16.67,4Z",Oe="M16,7V3H14V7H10V3H8V7H8C7,7 6,8 6,9V14.5L9.5,18V21H14.5V18L18,14.5V9C18,8 17,7 16,7M16,13.67L12.5,17.17V19H11.5V17.17L8,13.67V9H16V13.67Z",Ie="M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12C22,10.84 21.79,9.69 21.39,8.61L19.79,10.21C19.93,10.8 20,11.4 20,12A8,8 0 0,1 12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4C12.6,4 13.2,4.07 13.79,4.21L15.4,2.6C14.31,2.21 13.16,2 12,2M19,2A2,2 0 0,0 17,4A2,2 0 0,0 19,6A2,2 0 0,0 21,4A2,2 0 0,0 19,2M12,6A6,6 0 0,0 6,12A6,6 0 0,0 12,18A6,6 0 0,0 18,12H16A4,4 0 0,1 12,16A4,4 0 0,1 8,12A4,4 0 0,1 12,8V6M12,10A2,2 0 0,0 10,12A2,2 0 0,0 12,14A2,2 0 0,0 14,12A2,2 0 0,0 12,10Z",Ne="M12,21L15.6,16.2C14.6,15.45 13.35,15 12,15C10.65,15 9.4,15.45 8.4,16.2L12,21M12,3C7.95,3 4.21,4.34 1.2,6.6L3,9C5.5,7.12 8.62,6 12,6C15.38,6 18.5,7.12 21,9L22.8,6.6C19.79,4.34 16.05,3 12,3M12,9C9.3,9 6.81,9.89 4.8,11.4L6.6,13.8C8.1,12.67 9.97,12 12,12C14.03,12 15.9,12.67 17.4,13.8L19.2,11.4C17.19,9.89 14.7,9 12,9Z",Pe="M14.88,16.29L13,18.17V14.41M13,5.83L14.88,7.71L13,9.58M17.71,7.71L12,2H11V9.58L6.41,5L5,6.41L10.59,12L5,17.58L6.41,19L11,14.41V22H12L17.71,16.29L13.41,12L17.71,7.71Z",We="M17,17H7V7H17M21,11V9H19V7C19,5.89 18.1,5 17,5H15V3H13V5H11V3H9V5H7C5.89,5 5,5.89 5,7V9H3V11H5V13H3V15H5V17A2,2 0 0,0 7,19H9V21H11V19H13V21H15V19H17A2,2 0 0,0 19,17V15H21V13H19V11M15,15H9V9H15V15Z",Fe="M21.41,11.58L12.41,2.58C12.05,2.22 11.55,2 11,2H4C2.9,2 2,2.9 2,4V11C2,11.55 2.22,12.05 2.59,12.42L11.59,21.42C11.95,21.78 12.45,22 13,22C13.55,22 14.05,21.78 14.41,21.41L21.41,14.41C21.78,14.05 22,13.55 22,13C22,12.45 21.77,11.94 21.41,11.58M13,20.01L4,11V4H11V3.99L20,12.99L13,20.01M6.5,5A1.5,1.5 0 0,1 8,6.5A1.5,1.5 0 0,1 6.5,8A1.5,1.5 0 0,1 5,6.5A1.5,1.5 0 0,1 6.5,5Z";function je(e,n){return n===null||!Number.isFinite(n)?e.t("signal.no_reading"):n>=-60?e.t("signal.excellent"):n>=-70?e.t("signal.good"):n>=-80?e.t("signal.fair"):e.t("signal.weak")}function he(e,n){let{curDevEntry:t,winRow:s,isBleOnly:a,hasOpenInHa:o}=n,c=e.state,r=c?.config||{},u=c?.live||{},m=c?.links||{},y=c?.capabilities||{},b=c?.esphome,$=!!(y.has_battery||t?.has_battery),w=!a&&$&&t?.battery_level!==null&&t?.battery_level!==void 0&&Number.isFinite(Number(t.battery_level)),g=w?Math.max(0,Math.min(100,Math.round(Number(t?.battery_level)))):0,h=`--signal-pct:${g}%`,v=t?.is_charging?e.t("status.charging"):t?.is_usb_connected?e.t("status.plugged_in"):w?e.t("status.on_battery"):e.t("dev_overview.waiting_for_reading"),d=s||(t?.ble_survey_rows||[]).find(q=>q.is_winner),C=t?.ble_winning_rssi!==null&&t?.ble_winning_rssi!==void 0?Number(t.ble_winning_rssi):d&&d.effective_rssi!==null&&d.effective_rssi!==void 0?Number(d.effective_rssi):null,x=t?.ble_winning_distance_m!==null&&t?.ble_winning_distance_m!==void 0?Number(t.ble_winning_distance_m):d&&d.distance_m!==null&&d.distance_m!==void 0?Number(d.distance_m):null,A=null;!a&&t?.wifi_rssi!==null&&t?.wifi_rssi!==void 0?A=Number(t.wifi_rssi):a&&C!==null&&Number.isFinite(C)&&(A=C);let L=A!==null&&Number.isFinite(A),N=L?`${D(A,e.hass,0)} dBm`:e.t("common.unknown"),W=`--signal-pct:${L?Y(A):0}%`,l=!!t?.has_assigned_area,S=l?t?.area_label||u.active_area_name||e.t("common.unknown"):u.active_area_name||e.t("common.unknown"),_=String(r.effective_ble_category||t?.ble_category||"ble_tag"),f=u.ble_closest_proxy&&x!==null&&Number.isFinite(x)?` (~${G(x,e.hass)})`:"",E=r.ble_beacon_enabled??e.entity.getPref("ble_beacon_enabled")?.value,M=!!((a||y.has_ble_beacon&&E)&&u.ble_closest_proxy),B=a?_==="phone"?e.t("status.phone"):e.t("status.ble_tag"):l?e.t("status.stationary"):e.t("status.roaming"),k=M?`${B} \u2022 ${u.ble_closest_proxy}${f}`:B,I=String(u.device_sw_version||b?.device?.sw_version||"").replace(/^v/i,""),Ve=I?`v${I}`:e.t("common.unknown"),J=(b?.sections||[]).flatMap(q=>(q.items||[]).filter(xe=>xe.domain==="update")),F=String(u.fw_update_entity||J[0]?.entity_id||"").trim(),Re=F?J.find(q=>q.entity_id===F):J[0],ee=String(Re?.state??(F?e.hass?.states?.[F]?.state:"")??"").trim(),Le=!!(F&&ee&&ee!=="unavailable"&&ee!=="unknown"),se=t?.is_online!==!1,Me=u.firmware_outdated?e.t("status.firmware_update_required"):se&&u.fw_update_available?e.t("status.update"):se&&Le?e.t("status.up_to_date"):e.t("common.unknown"),j="chip",Q="status-dot",T=e.t("common.unknown");a?t?.status_code==="online"||t?.is_online||d||C!==null?(j="chip chip-success",Q="status-dot online",T=e.t("status.online")):t?.status_code==="scanning"?T=e.t("status.scanning"):t?.status_code==="away"?T=e.t("status.away"):t?.status_label&&(T=t.status_label):t?.is_online&&u.firmware_outdated?(j="chip chip-warning",Q="status-dot update",T=e.t("status.firmware_update_required")):t?.is_online&&u.fw_update_available?(j="chip chip-warning",Q="status-dot update",T=e.t("status.update")):t?.is_online?(j="chip chip-success",Q="status-dot online",T=e.t("status.online")):t?.is_online===!1&&(T=u.is_ble_sleep_expected?e.t("status.sleeping"):e.t("status.offline"));let ae=$?i`<span class="status-tile-head">
          ${O(De)}
          <span>${e.t("dev_overview.tile_battery")}</span>
        </span>
        <strong class="status-tile-value">
          ${w?oe(t?.battery_level,e.hass):e.t("common.unknown")}
        </strong>
        <span class="status-tile-meta">${v}</span>
        ${w?i`<span class="signal-track" aria-hidden="true">
              <span
                class="signal-fill${g<=20&&!t?.is_charging?" low":""}"
                style=${h}
              ></span>
            </span>`:p}`:i`<span class="status-tile-head">
          ${O(Oe)}
          <span>${e.t("dev_overview.tile_power")}</span>
        </span>
        <strong class="status-tile-value">${e.t("status.plugged_in")}</strong>
        <span class="status-tile-meta">
          ${e.t("status.sleep_wake_active")}
        </span>`;return R({id:"card-device-status",heading:i`<h2 class="card-title">${e.t("card.status")}</h2>`,headerActions:i`${o?i`<button
            type="button"
            id="btn-open-in-ha"
            @click=${()=>e.openDeviceInHa(a)}
            class="btn btn-text btn-compact"
          >
            ${!a&&m.esphome_device_id?e.t("action.open_esphome_device"):e.t("action.open_device_page")}
          </button>`:p}
      ${e.activeSubentryId&&e.can("backup.manage")?i`<button
            type="button"
            id="btn-overview-download-backup"
            @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}}
            class="btn btn-text btn-compact"
          >
            ${e.t("action.download_backup")}
          </button>`:p}
      <span id="st-status-chip" class=${j}>
        <span class=${Q} aria-hidden="true"></span>${T}
      </span>`,contentClass:"stack",body:i`<div class="status-tiles">
      <button
        type="button"
        @click=${()=>e.switchView("presence")}
        class="status-tile"
      >
        <span class="status-tile-head">
          ${O(He)}
          <span id="st-area-label">
            ${l?e.t("dev_overview.tile_area"):e.t("dev_overview.tile_current_area")}
          </span>
        </span>
        <strong class="status-tile-value">${S}</strong>
        <span class="status-tile-meta">${k}</span>
      </button>

      ${a?i`<button
            type="button"
            @click=${()=>e.switchView("presence")}
            class="status-tile"
          >
            <span class="status-tile-head">
              ${O(Ie)}
              <span>${e.t("dev_overview.tile_closest_proxy")}</span>
            </span>
            <strong class="status-tile-value">
              ${u.ble_closest_proxy||e.t("common.unknown")}
            </strong>
            <span class="status-tile-meta">
              ${x!==null&&Number.isFinite(x)?`~${G(x,e.hass)}`:e.t("dev_overview.ble_presence_meta")}
            </span>
          </button>`:e.deviceHasView("power")?i`<button
              type="button"
              @click=${()=>e.switchView("power")}
              class="status-tile"
            >
              ${ae}
            </button>`:i`<div class="status-tile">${ae}</div>`}

      <button
        type="button"
        @click=${()=>a?e.switchView("presence"):e.openDeviceSection("system","card-device-diagnostics")}
        class="status-tile"
      >
        <span class="status-tile-head">
          ${O(a?Pe:Ne)}
          <span id="st-wifi-label">
            ${a?e.t("dev_overview.tile_ble_signal"):e.t("dev_overview.tile_wifi_signal")}
          </span>
        </span>
        <strong class="status-tile-value">${N}</strong>
        <span class="status-tile-meta">${je(e,A)}</span>
        ${L?i`<span class="signal-track" aria-hidden="true">
              <span
                class="signal-fill${A!==null&&A<-80?" low":""}"
                style=${W}
              ></span>
            </span>`:p}
      </button>

      ${a?i`<button
            type="button"
            @click=${()=>e.openDeviceSection("presence","card-ble-identity")}
            class="status-tile"
          >
            <span class="status-tile-head">
              ${O(Fe)}
              <span>${e.t("dev_overview.tile_ble_target")}</span>
            </span>
            <strong class="status-tile-value">
              <code>${r.ble_target_address||e.t("common.unknown")}</code>
            </strong>
            <span class="status-tile-meta">
              ${e.t("dev_overview.ble_address_meta")}
            </span>
          </button>`:i`<button
            type="button"
            @click=${()=>e.openDeviceSection("system","card-device-diagnostics")}
            class="status-tile"
          >
            <span class="status-tile-head">
              ${O(We)}
              <span>${e.t("dev_overview.tile_firmware")}</span>
            </span>
            <strong class="status-tile-value">${Ve}</strong>
            <span class="status-tile-meta">${Me}</span>
          </button>`}
    </div>`})}var Se=[{time:"07:00",enabled:!1,recurrence:1},{time:"08:30",enabled:!1,recurrence:2}];function Qe(e){let n=(e||"").trim(),t=/^(\d{1,2}):(\d{2})\|([01])\|([0-3])$/.exec(n);if(!t)return null;let s=Number(t[1]),a=Number(t[2]);return s<0||s>23||a<0||a>59?null:{time:`${String(s).padStart(2,"0")}:${String(a).padStart(2,"0")}`,enabled:t[3]==="1",recurrence:Number(t[4])}}function ke(e){if(e==null)return Se.map(a=>({...a}));let n=String(e).trim();if(!n)return[];let t=n.split(";").map(a=>a.trim()).filter(a=>a.length>0).slice(0,P);if(t.length===0)return[];let s=[];for(let a of t){let o=Qe(a);if(!o)return Se.map(c=>({...c}));s.push(o)}return s}function X(e){return e.slice(0,P).map(n=>`${n.time}|${n.enabled?1:0}|${n.recurrence}`).join(";")}function ne(e){let n=Math.max(0,Math.floor(Number(e)||0)),t=Math.floor(n/3600),s=Math.floor(n%3600/60),a=n%60;return t>0?`${String(t).padStart(2,"0")}:${String(s).padStart(2,"0")}:${String(a).padStart(2,"0")}`:`${String(s).padStart(2,"0")}:${String(a).padStart(2,"0")}`}var Ae=new WeakMap;function qe(e,n){let t=e.activeSubentryId||"",s=Ae.get(e);for((!s||s.subentryId!==t)&&(s={subentryId:t,keys:[],seq:0},Ae.set(e,s));s.keys.length<n;)s.keys.push(`alarm-slot-${++s.seq}`);return s.keys.length>n&&(s.keys.length=n),s}function Ce(e,n){let{isBleOnly:t,isOffline:s}=n,a=e.state,o=a?.config||{},c=a?.live||{};if(t)return p;let r=e.entity.getPref("alarms_summary"),u=r?.value!==void 0?r.value:o.alarms_summary!==void 0?o.alarms_summary:ce,m=ke(u),y=qe(e,m.length),b=(_,f,E)=>{if(_<0||_>=m.length)return;let M=m.map(I=>({...I})),B=M[_];if(!B)return;let k={...B,...f};/^\d{2}:\d{2}$/.test(k.time)&&(M[_]=k,e.entity.stageDeviceSetting("alarms_summary",X(M),E))},$=()=>{if(m.length>=P)return;y.keys.push(`alarm-slot-${++y.seq}`);let _=[...m.map(f=>({...f})),{time:"08:00",enabled:!1,recurrence:0}];e.entity.stageDeviceSetting("alarms_summary",X(_),`cfg-alarm_${_.length}_time`)},w=_=>{if(_<0||_>=m.length)return;y.keys.splice(_,1);let f=m.filter((E,M)=>M!==_).map(E=>({...E}));e.entity.stageDeviceSetting("alarms_summary",X(f))},g=e.activeTimerRemainingSec(),h=e.activeStopwatchElapsedSec(),v=!!(c.timer_running||c.timer_paused),d=!!(c.stopwatch_running||c.stopwatch_paused),C=!!c.alarm_ringing,x=m.filter(_=>_.enabled).toSorted((_,f)=>U(_.time,f.time,e.hass)),A=ve(e),L=x[0],N=L?e.t("dev_overview.alarms_enabled_summary",{count:D(x.length,e.hass,0),nextTime:le(L.time,A,e.hass)}):e.t("common.all_off"),Z=L?"chip chip-primary":"chip",W=[{value:0,label:e.t("dev_overview.alarm_rec_daily")},{value:1,label:e.t("dev_overview.alarm_rec_weekdays")},{value:2,label:e.t("dev_overview.alarm_rec_weekends")},{value:3,label:e.t("dev_overview.alarm_rec_once")}],l=e.can("devices.operate"),S=e.can("devices.write");return R({id:"card-device-timers-alarms",title:e.t("card.timers_alarms"),body:i`${C?i`<div id="overview-ringing-alert" role="alert" class="alert alert-warning">
            <span>${e.t("dev_overview.ringing_alert_text")}</span>
            <button
              type="button"
              id="btn-dismiss-ringing"
              ?disabled=${s||!l}
              @click=${()=>{e.entity.runDeviceAction("dismiss_ringing",e.t("dev_overview.dismissed_ringing_toast"))}}
              class="btn btn-secondary btn-compact"
            >
              ${e.t("action.dismiss")}
            </button>
          </div>`:p}
      <div class="settings-list">
        ${H({id:"overview-active-timer",label:e.t("dev_overview.active_timer_label"),description:v?void 0:e.t("dev_overview.no_active_timer"),control:v?i`<span class="chip ${c.timer_running?"chip-primary":""}">
                  ${c.timer_running?e.t("dev_overview.running"):e.t("dev_overview.paused")}
                </span>
                <strong class="kv-value">
                  ${ne(g)}
                </strong>
                <button
                  type="button"
                  id="btn-cancel-timer"
                  ?disabled=${s||!l}
                  @click=${()=>{e.entity.runDeviceAction("cancel_timer",e.t("dev_overview.cancelled_timer_toast"))}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("dev_overview.cancel_timer")}
                </button>`:i`<span class="kv-value">${e.t("common.unknown")}</span>`})}
        ${H({id:"overview-stopwatch",label:e.t("dev_overview.stopwatch_label"),description:d?void 0:e.t("dev_overview.not_running"),control:d?i`<span class="chip ${c.stopwatch_running?"chip-primary":""}">
                  ${c.stopwatch_running?e.t("dev_overview.running"):e.t("dev_overview.paused")}
                </span>
                <strong class="kv-value">
                  ${ne(h)}
                </strong>
                <button
                  type="button"
                  id="btn-reset-stopwatch"
                  ?disabled=${s||!l}
                  @click=${()=>{e.entity.runDeviceAction("reset_stopwatch",e.t("dev_overview.reset_stopwatch_toast"))}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("dev_overview.reset_stopwatch")}
                </button>`:i`<span class="kv-value">${e.t("common.unknown")}</span>`})}
        <details
          id="overview-alarms-drawer"
          class="sub-collapsible summary-row"
          ?open=${e.overviewAlarmsOpen}
          @toggle=${_=>{e.overviewAlarmsOpen=_.currentTarget.open}}
        >
          <summary>
            <span class="row-label">${e.t("dev_overview.alarms_label")}</span>
            <span class="summary-row-end">
              <span id="overview-alarms-chip" class=${Z}>
                ${N}
              </span>
              <span class="summary-chevron" aria-hidden="true">▾</span>
            </span>
          </summary>
          <div id="overview-alarms" class="card-content stack">
            <p class="row-description">${e.t("dev_overview.alarms_desc")}</p>
            <div
              class="stack"
              role="group"
              aria-label=${e.t("dev_overview.alarms_group_aria")}
            >
              ${m.length===0?i`<p class="row-description">${e.t("dev_overview.no_alarms_configured")}</p>`:re(m,(_,f)=>y.keys[f]??`alarm-slot-${f}`,(_,f)=>{let E=`cfg-alarm_${f+1}_time`,M=`cfg-alarm_${f+1}_recurrence`,B=`cfg-alarm_${f+1}_enabled`;return i`<div class="list-row">
                        <div class="list-row-main">
                          <div class="stacked-field">
                            <label for=${E}>
                              ${e.t("dev_overview.alarm_time_label",{index:f+1})}
                            </label>
                            <input
                              type="time"
                              id=${E}
                              step="60"
                              ?disabled=${!S}
                              .value=${ie(_.time)}
                              @change=${k=>{let I=k.currentTarget.value;I&&b(f,{time:I.slice(0,5)},E)}}
                            />
                          </div>
                          <div class="stacked-field">
                            <label for=${M}>
                              ${e.t("dev_overview.alarm_schedule_label",{index:f+1})}
                            </label>
                            <select
                              id=${M}
                              ?disabled=${!S}
                              .value=${V(String(_.recurrence))}
                              @change=${k=>b(f,{recurrence:Number(k.currentTarget.value)},M)}
                            >
                              ${W.map(k=>i`<option
                                    value=${String(k.value)}
                                    .selected=${V(k.value===_.recurrence)}
                                  >
                                    ${k.label}
                                  </option>`)}
                            </select>
                          </div>
                        </div>
                        <label for=${B} class="inline-switch">
                          <span>${e.t("common.enabled")}</span>
                          <input
                            type="checkbox"
                            id=${B}
                            ?disabled=${!S}
                            .checked=${V(_.enabled)}
                            @change=${k=>b(f,{enabled:k.currentTarget.checked},B)}
                            role="switch"
                            class="switch"
                          />
                        </label>
                        <button
                          type="button"
                          ?disabled=${!S}
                          class="btn btn-secondary btn-compact"
                          @click=${()=>w(f)}
                        >
                          ${e.t("dev_overview.delete_alarm")}
                        </button>
                      </div>`})}
              ${m.length<P?i`<div>
                    <button
                      type="button"
                      id="btn-add-alarm"
                      ?disabled=${!S}
                      class="btn btn-secondary btn-compact"
                      @click=${()=>$()}
                    >
                      ${e.t("dev_overview.add_alarm")}
                    </button>
                  </div>`:p}
            </div>
          </div>
        </details>
      </div>`})}function St(e){let n=e.state,t=n?.config||{},s=n?.live||{},a=n?.links||{},o=t.kind==="ble_tag",c=(n?.system_devices||[]).find(v=>v.subentry_id===e.activeSubentryId)||(n?.system_devices||[]).find(v=>v.is_current),r=!o&&c?.is_online===!1,u=(c?.ble_survey_rows||[]).find(v=>v.is_winner),m=(n?.issues||[]).filter(v=>v.subentry_id&&v.subentry_id===e.activeSubentryId),y=m.some(v=>v.severity==="error"||v.severity==="critical"),b=o?s.ble_transmitter_status:null,$=String(b?.state||"").trim(),w=!!b&&!!$&&$.toLowerCase()!=="transmitting",g=!!(a.esphome_device_id||a.latter_device_id),h=e.entity.getSectionItems("other");return i`<section id="view-dashboard" class="stack">
    ${ge(e)}
    ${fe(e)}

    ${m.length?i`<div
          role="region"
          aria-label=${e.t("status.needs_attention")}
          class="alert ${y?"alert-error":"alert-warning"}"
        >
          <div class="alert-body">
            <strong>${e.t("status.needs_attention")}</strong>
            <ul class="alert-list">
              ${m.map(v=>i`<li>${me(v,e.hass)}</li>`)}
            </ul>
          </div>
          <button
            type="button"
            @click=${()=>e.openHaPage("/config/repairs")}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("action.open_repairs")}
          </button>
        </div>`:p}

    ${w?i`<div
          id="ble-transmitter-off-banner"
          role="region"
          aria-label=${e.t("offline.ble_tx_off_title",{state:$})}
          class="alert alert-warning"
        >
          <div class="alert-body">
            <strong>${e.t("offline.ble_tx_off_title",{state:$})}</strong>
            <span>${e.t("offline.ble_tx_off_body")}</span>
          </div>
        </div>`:p}

    ${he(e,{curDevEntry:c,winRow:u,isBleOnly:o,hasOpenInHa:g})}

    <div class="columns">
      <div class="column">
        ${o?te(e,{curDevEntry:c,isBleOnly:o}):$e(e,{isBleOnly:o,isOffline:r})}
      </div>

      <div class="column">
        ${o?we(e,{curDevEntry:c}):i`${te(e,{curDevEntry:c,isBleOnly:o})}
              ${Ce(e,{isBleOnly:o,isOffline:r})}`}
        ${h.length?R({title:e.t("card.sensors_controls"),contentClass:"settings-list",body:h.map(v=>z(e,v))}):p}
      </div>
    </div>
  </section>`}export{St as renderDeviceOverviewView};
