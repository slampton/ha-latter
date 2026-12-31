// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{b as E}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import"./latter-studio-chunk-chunk-QZFC6OT2.js";import"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as a,d as c,p as C}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ca as n,Da as ce,Ja as le,xa as M}from"./latter-studio-chunk-chunk-PO635SOY.js";var ge="M4,6H20V16H4M20,18A2,2 0 0,0 22,16V6C22,4.89 21.1,4 20,4H4C2.89,4 2,4.89 2,6V16A2,2 0 0,0 4,18H0V20H24V18H20Z",he="M12,6.5A2.5,2.5 0 0,1 14.5,9A2.5,2.5 0 0,1 12,11.5A2.5,2.5 0 0,1 9.5,9A2.5,2.5 0 0,1 12,6.5M12,2A7,7 0 0,1 19,9C19,14.25 12,22 12,22C12,22 5,14.25 5,9A7,7 0 0,1 12,2M12,4A5,5 0 0,0 7,9C7,10 7,12 12,18.71C17,12 17,10 17,9A5,5 0 0,0 12,4Z",we="M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12C22,10.84 21.79,9.69 21.39,8.61L19.79,10.21C19.93,10.8 20,11.4 20,12A8,8 0 0,1 12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4C12.6,4 13.2,4.07 13.79,4.21L15.4,2.6C14.31,2.21 13.16,2 12,2M19,2A2,2 0 0,0 17,4A2,2 0 0,0 19,6A2,2 0 0,0 21,4A2,2 0 0,0 19,2M12,6A6,6 0 0,0 6,12A6,6 0 0,0 12,18A6,6 0 0,0 18,12H16A4,4 0 0,1 12,16A4,4 0 0,1 8,12A4,4 0 0,1 12,8V6M12,10A2,2 0 0,0 10,12A2,2 0 0,0 12,14A2,2 0 0,0 14,12A2,2 0 0,0 12,10Z",$e="M17,17H7V7H17M21,11V9H19V7C19,5.89 18.1,5 17,5H15V3H13V5H11V3H9V5H7C5.89,5 5,5.89 5,7V9H3V11H5V13H3V15H5V17A2,2 0 0,0 7,19H9V21H11V19H13V21H15V19H17A2,2 0 0,0 19,17V15H21V13H19V11M15,15H9V9H15V15Z";function R(e){return!e.is_online&&e.kind!=="ble_tag"&&String(e.status_label||"").trim().toLowerCase()==="sleeping"}function ve(e){return!e.is_online&&e.kind==="ble_tag"&&(e.status_code==="away"||String(e.status_label||"").trim().toLowerCase()==="away")}function ue(e){return!e.is_online&&e.kind==="ble_tag"&&(e.status_code==="scanning"||String(e.status_label||"").trim().toLowerCase()==="scanning")}function W(e){return e.kind!=="ble_tag"&&!!e.has_battery&&!e.is_charging&&e.battery_level!==null&&e.battery_level!==void 0&&Number.isFinite(Number(e.battery_level))&&Number(e.battery_level)<=20}function O(e){return e.is_online||R(e)}function re(e){return e.is_online?0:R(e)?1:ue(e)?2:ve(e)?3:4}function fe(e){return W(e)?"status-dot update":e.is_online?"status-dot online":"status-dot"}function De(e){let l=e.state,o=l?.system_devices||[],w=l?.issues||[],f=l?.discovered_latter_devices||[],F=l?.live?.area_presence_grid||[],z=l?.ble_area_signatures||[],i=o.length,k=o.filter(s=>s.is_online).length,D=o.filter(s=>R(s)).length,x=o.filter(s=>ve(s)).length,H=o.filter(s=>ue(s)).length,b=Math.max(0,i-k-D-x-H),V=o.filter(s=>W(s)).length,G=o.filter(s=>s.kind!=="ble_tag").length,B=o.filter(s=>s.kind==="ble_tag"&&s.ble_category==="phone").length,L=o.filter(s=>s.kind==="ble_tag"&&s.ble_category!=="phone").length,q=o.filter(s=>s.ble_tracked||s.kind==="ble_tag").length,P=o.filter(s=>!!s.assigned_person).length,m=Math.max(o.filter(s=>s.status_code==="update"||s.status_label==="Update available").length,Number(l?.update_check?.available||0)),pe=!!(l?.update_check&&l.update_check.checked>0),de=l?.version?`v${String(l.version).replace(/^v/i,"")}`:e.t("common.unknown"),J=Number(l?.ble_proxy_count??0),K=w.some(s=>s.severity==="error"||s.severity==="critical"),g="chip",h="status-dot",_=e.t("sys_overview.no_devices");w.length>0?(g=K?"chip chip-error":"chip chip-warning",h="status-dot update",_=w.length===1?e.t("sys_overview.issues_one"):e.t("sys_overview.issues_many",{count:n(w.length,e.hass,0)})):i>0&&m>0?(g="chip chip-warning",h="status-dot update",_=m===1?e.t("sys_overview.updates_one"):e.t("sys_overview.updates_many",{count:n(m,e.hass,0)})):i>0&&b===i?_=e.t("status.offline"):i>0&&b>0?(g="chip chip-warning",h="status-dot update",_=e.t("sys_overview.offline_count",{count:n(b,e.hass,0)})):i>0&&V>0?(g="chip chip-warning",h="status-dot update",_=e.t("sys_overview.low_battery_count",{count:n(V,e.hass,0)})):i>0&&k===i?(g="chip chip-success",h="status-dot online",_=e.t("sys_overview.all_online")):i>0&&(g="chip chip-success",h="status-dot online",_=e.t("sys_overview.healthy"));let _e=`--signal-pct:${i>0?Math.round(k/i*100):0}%`,v=[];if(i===0)v.push(e.t("sys_overview.ready_to_onboard"));else{let s=b>0||D>0||x>0||H>0;b>0&&v.push(e.t("sys_overview.offline_count",{count:n(b,e.hass,0)})),V>0&&v.push(e.t("sys_overview.low_battery_count",{count:n(V,e.hass,0)})),D>0&&v.push(e.t("sys_overview.sleeping_count",{count:n(D,e.hass,0)})),x>0&&v.push(e.t("sys_overview.away_count",{count:n(x,e.hass,0)})),H>0&&v.push(e.t("sys_overview.scanning_count",{count:n(H,e.hass,0)})),s||(v.push(G===1?e.t("sys_overview.displays_one"):e.t("sys_overview.displays_many",{count:n(G,e.hass,0)})),B>0&&v.push(B===1?e.t("sys_overview.phones_one"):e.t("sys_overview.phones_many",{count:n(B,e.hass,0)})),L>0&&v.push(L===1?e.t("sys_overview.ble_tags_one"):e.t("sys_overview.ble_tags_many",{count:n(L,e.hass,0)})))}let Q=new Map;for(let s of z)s.area_id&&Q.set(s.area_id,s);let X=new Map;for(let s of F)s.area_id&&X.set(s.area_id,s);let ee=new Map;for(let s of l?.catalog?.persons||[])s.id&&ee.set(s.id,s.name||s.id);let se=new Map,I=new Map,T=new Map;for(let s of o)if(s.area_id){if(s.has_assigned_area){let t=I.get(s.area_id);t||(t=[],I.set(s.area_id,t)),t.push(s)}else if(O(s)){let t=T.get(s.area_id);t||(t=[],T.set(s.area_id,t)),t.push(s)}}let N=[],$=new Set;for(let s of F)s.area_id&&!$.has(s.area_id)&&($.add(s.area_id),N.push(s.area_id));for(let s of z)s.area_id&&!$.has(s.area_id)&&($.add(s.area_id),N.push(s.area_id));for(let s of l?.catalog?.areas||[])s.id&&(se.set(s.id,s.name),$.has(s.id)||($.add(s.id),N.push(s.id)));let j=N.map(s=>{let t=X.get(s),r=Q.get(s),u=t?.area_name||r?.area_name||se.get(s)||s;return{areaId:s,areaName:u,isOccupied:!!t?.is_occupied,occupants:t?.occupant_names||[],stationedDevices:I.get(s)||[],roamingDevicesHere:T.get(s)||[],activeSensorCount:(t?.active_sensors||[]).length}}),S=j.length,Y=j.filter(s=>s.isOccupied).toSorted((s,t)=>M(s.areaName,t.areaName,e.hass)),Z=j.filter(s=>!s.isOccupied).toSorted((s,t)=>{let r=s.stationedDevices.length>0,u=t.stationedDevices.length>0;return r!==u?r?-1:1:M(s.areaName,t.areaName,e.hass)}),ye=Y.length,y=o.filter(s=>!s.has_assigned_area&&(s.is_roaming||s.kind==="ble_tag")).toSorted((s,t)=>{let r=re(s)-re(t);return r!==0?r:M(s.title||"",t.title||"",e.hass)}),te=y.filter(O).length,ae=y.length>6,be=ae?y.filter(O):y,U=ae?y.filter(s=>!O(s)):[],ne=f.slice(0,3).map(s=>s.title||s.node_name).join(", ")+(f.length>3?"\u2026":""),me=s=>{let t=[],r=new Set,u=p=>{let d=p.trim();if(!d)return;let oe=d.toLowerCase();r.has(oe)||(r.add(oe),t.push(d))};for(let p of s.occupants)u(p);for(let p of s.roamingDevicesHere)u(p.title);t.length===0&&s.activeSensorCount>0&&t.push(s.activeSensorCount===1?e.t("sys_overview.active_sensors_one"):e.t("sys_overview.active_sensors_many",{count:n(s.activeSensorCount,e.hass,0)})),t.length===0&&t.push(e.t("sys_overview.occupied"));let A=[...s.roamingDevicesHere,...s.stationedDevices];return a`<details id=${`overview-area-${s.areaId}`} class="overview-box">
      <summary>
        <span class="overview-box-head">
          <span class="overview-box-title">
            <span class="status-dot online" aria-hidden="true"></span>
            <span>${s.areaName}</span>
          </span>
          <span class="overview-box-end">
            <span class="overview-box-summary">${t.join(" \u2022 ")}</span>
            <span class="overview-box-chevron" aria-hidden="true">▾</span>
          </span>
        </span>
      </summary>
      <div class="overview-box-body">
        <div class="kv-list">
          ${s.occupants.length>0?a`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.people_label")}</span>
                <span class="kv-value">${s.occupants.join(", ")}</span>
              </div>`:c}
          ${A.length>0?a`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.devices_here_label")}</span>
                <span class="overview-box-links">
                  ${A.map(p=>a`<button
                      type="button"
                      @click=${()=>{e.switchSystemDevice(p.subentry_id)}}
                      class="btn btn-text btn-compact"
                    >
                      ${p.title}
                    </button>`)}
                </span>
              </div>`:c}
          ${s.activeSensorCount>0?a`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.sensors_label")}</span>
                <span class="kv-value">
                  ${s.activeSensorCount===1?e.t("sys_overview.active_sensors_one"):e.t("sys_overview.active_sensors_many",{count:n(s.activeSensorCount,e.hass,0)})}
                </span>
              </div>`:c}
        </div>
        <div class="overview-box-actions">
          <button
            type="button"
            @click=${()=>e.openSystemSection("area_tracking",`area-box-${s.areaId}`)}
            class="btn btn-text btn-compact"
          >
            ${e.t("sys_overview.open_in_areas")}
          </button>
        </div>
      </div>
    </details>`},ie=s=>{let t=s.active_area_name||(s.area_id?s.area_label:""),r=s.status_label||(s.is_online?e.t("status.online"):e.t("status.offline")),u=r;s.is_online&&t?u=t:R(s)&&t&&(u=`${t} \u2022 ${e.t("status.sleeping")}`);let A=s.assigned_person?ee.get(s.assigned_person)||s.assigned_person:"",p=s.has_battery&&s.battery_level!==null&&s.battery_level!==void 0&&Number.isFinite(Number(s.battery_level)),d=[];return p&&(d.push(ce(Number(s.battery_level),e.hass)),s.is_charging?d.push(e.t("status.charging")):W(s)&&d.push(e.t("sys_overview.low_battery_tag"))),a`<details id=${`overview-roaming-${s.subentry_id}`} class="overview-box">
      <summary>
        <span class="overview-box-head">
          <span class="overview-box-title">
            <span class=${fe(s)} aria-hidden="true"></span>
            <span>${s.title}</span>
          </span>
          <span class="overview-box-end">
            <span class="overview-box-summary">${u}</span>
            <span class="overview-box-chevron" aria-hidden="true">▾</span>
          </span>
        </span>
      </summary>
      <div class="overview-box-body">
        <div class="kv-list">
          <div class="kv-row">
            <span class="kv-label">${e.t("devices.col_status")}</span>
            <span class="kv-value">${r}</span>
          </div>
          <div class="kv-row">
            <span class="kv-label">${e.t("devices.col_area")}</span>
            <span class="kv-value">${t||e.t("common.unknown")}</span>
          </div>
          ${A?a`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.person_label")}</span>
                <span class="kv-value">${A}</span>
              </div>`:c}
          ${d.length>0?a`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.battery_label")}</span>
                <span class="kv-value">${d.join(" \u2022 ")}</span>
              </div>`:c}
          ${s.model_label?a`<div class="kv-row">
                <span class="kv-label">${e.t("devices.col_model")}</span>
                <span class="kv-value">${s.model_label}</span>
              </div>`:c}
        </div>
        <div class="overview-box-actions">
          <button
            type="button"
            @click=${()=>{e.switchSystemDevice(s.subentry_id)}}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("sys_overview.open_device")}
          </button>
        </div>
      </div>
    </details>`};return a`<section id="view-system_overview" class="stack">
    ${w.length?a`<div
          id="sys-issues-banner"
          role="region"
          aria-labelledby="sys-issues-heading"
          class="alert ${K?"alert-error":"alert-warning"}"
        >
          <div class="alert-body">
            <h2 id="sys-issues-heading" class="row-label">
              ${e.t("status.needs_attention")}
            </h2>
            <ul class="alert-list">
              ${w.map(s=>a`<li>
                  <strong>${s.device_title||e.t("shell.title")}:</strong>
                  ${le(s,e.hass)}
                  ${s.subentry_id?a`<button
                        type="button"
                        @click=${()=>{e.switchSystemDevice(String(s.subentry_id))}}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("sys_overview.open_device")}
                      </button>`:c}
                </li>`)}
            </ul>
          </div>
          <button
            type="button"
            @click=${()=>e.openHaPage("/config/repairs")}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("action.open_repairs")}
          </button>
        </div>`:c}

    ${f.length?a`<div id="sys-discovered-banner" class="alert">
          <div class="alert-body">
            <strong>${e.t("sys_overview.discovered_banner_title")}</strong>
            <p class="row-description">
              ${f.length===1?e.t("sys_overview.discovered_banner_one",{names:ne}):e.t("sys_overview.discovered_banner_many",{count:n(f.length,e.hass,0),names:ne})}
            </p>
          </div>
          <button
            type="button"
            @click=${()=>e.openDiscoveredDevices("card-discovered-latter")}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("sys_overview.open_discovered")}
          </button>
        </div>`:c}

    ${E({id:"card-system-status",title:e.t("card.status"),headerActions:a`<button
          type="button"
          @click=${()=>e.openHaPage("/config/repairs")}
          class="btn btn-text btn-compact"
        >
          ${e.t("action.open_repairs")}
        </button>
        <button
          type="button"
          ?disabled=${!e.can("devices.operate")||e.isCommandPending("check_system_updates")}
          @click=${()=>{e.tools.checkSystemUpdates()}}
          class="btn btn-text btn-compact"
        >
          ${e.t("sys_overview.check_fw_updates")}
        </button>
        <span id="sys-status-chip" class=${g}>
          <span class=${h} aria-hidden="true"></span>${_}
        </span>`,contentClass:"stack",body:a`<div class="status-tiles">
        <button
          type="button"
          id="sys-tile-devices"
          @click=${()=>e.openDevicesWithCategory("all")}
          class="status-tile"
        >
          <span class="status-tile-head">
            ${C(ge)}
            <span>${e.t("sys_overview.tile_devices")}</span>
          </span>
          <strong class="status-tile-value">
            ${i>0?e.t("sys_overview.online_ratio",{online:n(k,e.hass,0),total:n(i,e.hass,0)}):e.t("sys_overview.zero_devices")}
          </strong>
          <span class="status-tile-meta">${v.join(" \u2022 ")}</span>
          ${i>0?a`<span class="signal-track" aria-hidden="true">
                <span
                  class="signal-fill${b>0&&k===0?" low":""}"
                  style=${_e}
                ></span>
              </span>`:c}
        </button>

        <button
          type="button"
          id="sys-tile-areas"
          @click=${()=>e.openSystemSection("area_tracking")}
          class="status-tile"
        >
          <span class="status-tile-head">
            ${C(he)}
            <span>${e.t("sys_overview.tile_areas")}</span>
          </span>
          <strong class="status-tile-value">
            ${S>0?e.t("sys_overview.occupied_count",{count:n(ye,e.hass,0)}):e.t("common.unknown")}
          </strong>
          <span class="status-tile-meta">
            ${S>0?e.t("sys_overview.areas_proxies_meta",{areas:S===1?e.t("sys_overview.areas_one"):e.t("sys_overview.areas_many",{count:n(S,e.hass,0)}),proxies:J===1?e.t("sys_overview.proxies_one"):e.t("sys_overview.proxies_many",{count:n(J,e.hass,0)})}):e.t("sys_overview.no_areas")}
          </span>
        </button>

        <button
          type="button"
          id="sys-tile-roaming"
          @click=${()=>e.openDevicesWithCategory(P>0?"assigned_person":q>0?"ble_tracked":"roaming")}
          class="status-tile"
        >
          <span class="status-tile-head">
            ${C(we)}
            <span>${e.t("sys_overview.tile_people_roaming")}</span>
          </span>
          <strong class="status-tile-value">
            ${P===1?e.t("sys_overview.people_assigned_one"):e.t("sys_overview.people_assigned_many",{count:n(P,e.hass,0)})}
          </strong>
          <span class="status-tile-meta">
            ${e.t("sys_overview.ble_tracked_meta",{count:n(q,e.hass,0)})}
          </span>
        </button>

        <button
          type="button"
          id="sys-tile-release"
          @click=${()=>m>0?e.openDevicesWithCategory("updates"):e.openSystemSection("system_tools","card-support-diagnostics")}
          class="status-tile"
        >
          <span class="status-tile-head">
            ${C($e)}
            <span>${e.t("sys_overview.tile_release")}</span>
          </span>
          <strong class="status-tile-value">${de}</strong>
          <span class="status-tile-meta">
            ${m>0?m===1?e.t("sys_overview.fw_updates_one"):e.t("sys_overview.fw_updates_many",{count:n(m,e.hass,0)}):pe?e.t("status.up_to_date"):e.t("sys_overview.release_not_checked")}
          </span>
        </button>
      </div>`})}

    <div class="columns">
      <div class="column">
        ${E({id:"card-occupied-areas",title:e.t("card.occupied_areas"),contentClass:"stack",body:a`${Y.length>0?Y.map(me):S>0?a`<p class="empty-state">${e.t("sys_overview.all_areas_clear")}</p>`:a`<div class="stack">
                    <p class="empty-state">${e.t("sys_overview.empty_deployment")}</p>
                    <div class="input-action-row">
                      <button
                        type="button"
                        @click=${()=>e.openDiscoveredDevices()}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("devices.open_discovered")}
                      </button>
                      <button
                        type="button"
                        @click=${()=>e.openSystemSection("area_tracking")}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("view.area_tracking")}
                      </button>
                    </div>
                  </div>`}
            ${Z.length>0?a`<details id="overview-clear-areas-drawer" class="sub-collapsible">
                  <summary>
                    ${e.t("sys_overview.clear_areas_drawer",{count:n(Z.length,e.hass,0)})}
                  </summary>
                  <div class="card-content kv-list">
                    ${Z.map(s=>a`<div class="kv-row">
                        <span class="kv-label">${s.areaName}</span>
                        ${s.stationedDevices.length>0?a`<span class="overview-box-links">
                              ${s.stationedDevices.map(t=>a`<button
                                  type="button"
                                  @click=${()=>{e.switchSystemDevice(t.subentry_id)}}
                                  class="btn btn-text btn-compact"
                                >
                                  ${t.title}
                                </button>`)}
                            </span>`:a`<span class="kv-value">
                              ${e.t("sys_overview.area_clear")}
                            </span>`}
                      </div>`)}
                  </div>
                </details>`:c}`})}
      </div>

      <div class="column">
        ${E({id:"card-roaming-devices",title:e.t("card.roaming_devices"),headerActions:y.length>0?a`<span class="chip ${te>0?"chip-primary":""}">
                  ${e.t("sys_overview.roaming_home_ratio",{home:n(te,e.hass,0),total:n(y.length,e.hass,0)})}
                </span>`:c,contentClass:"stack",body:a`${y.length>0?a`${be.map(ie)}
                  ${U.length>0?a`<details id="overview-roaming-away-drawer" class="sub-collapsible">
                        <summary>
                          ${e.t("sys_overview.roaming_away_drawer",{count:n(U.length,e.hass,0)})}
                        </summary>
                        <div class="card-content stack">
                          ${U.map(ie)}
                        </div>
                      </details>`:c}`:a`<div class="stack">
                  <p class="empty-state">${e.t("sys_overview.no_roaming_devices")}</p>
                  <div class="input-action-row">
                    <button
                      type="button"
                      @click=${()=>e.tools.openAddBleModal()}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("action.add_ble_tag")}
                    </button>
                    <button
                      type="button"
                      @click=${()=>e.openDiscoveredDevices()}
                      class="btn btn-text btn-compact"
                    >
                      ${e.t("devices.open_discovered")}
                    </button>
                  </div>
                </div>`}`})}
      </div>
    </div>
  </section>`}export{De as renderSystemOverviewView};
