// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import"./latter-studio-chunk-chunk-SXOGTIS3.js";import{b as N,c as A}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as n,d as b,i as o,j as F,k,v as O}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as _,Ga as G,wa as x}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var W="https://slampton.github.io/esphome-latter-core/",z="https://github.com/slampton/ha-latter/blob/main/docs/getting-started.md",P=30,Z=120,f=new WeakMap,H=new WeakMap;function J(e){let a=H.get(e);a&&(a.timer!==null&&(clearTimeout(a.timer),a.timer=null),a.committedQuery=e.discoveredBleSearch),e.cancelTransientTimer("discovered_ble_search")}function X(e,a){let d=H.get(e);d||(d={timer:null,committedQuery:e.discoveredBleSearch},H.set(e,d)),e.discoveredBleSearch=a,f.delete(e),e.cancelTransientTimer("discovered_ble_search"),d.timer!==null&&(clearTimeout(d.timer),d.timer=null),d.timer=setTimeout(()=>{d.timer=null,d.committedQuery=e.discoveredBleSearch,e.cancelTransientTimer("discovered_ble_search"),e.host.isConnected!==!1&&e.host.requestUpdate()},Z),e.registerTransientTimer("discovered_ble_search",()=>{J(e)})}function Y(e,a){return(a.target_address||M(e,a)).toLowerCase()}function K(e){return e.esphome_device_id||e.node_name||e.title}function M(e,a){return a.title||a.target_address||e.t("status.ble_tag")}function ee(e,a,d,g){let h=M(e,a),T=M(e,d),L=a.target_address||"",C=d.target_address||"";if(g==="rssi"){let r=a.rssi!==null&&a.rssi!==void 0,c=d.rssi!==null&&d.rssi!==void 0;if(r!==c)return r?-1:1;if(r&&c&&a.rssi!==d.rssi)return Number(d.rssi)-Number(a.rssi)}else if(g==="area"){let r=String(a.area_name||"").trim(),c=String(d.area_name||"").trim();if(!!r!=!!c)return r?-1:1;if(r&&c){let u=x(r,c,e.hass);if(u!==0)return u}}let y=x(h,T,e.hass);return y!==0?y:x(L,C,e.hass)}function de(e){let a=e.state,d=a?.discovered_latter_devices||[],g=a?.ignored_latter_devices||[],h=!!e.discoveredBlePaused,T=h&&Array.isArray(e.discoveredBleFrozenSnapshot)?e.discoveredBleFrozenSnapshot:a?.discovered_ble_devices||[],L=a?.device_groups||[],C=a?.catalog?.persons||[],y=new Map;for(let t of L)t&&t.id&&y.set(t.id,t.name||G(t.id.replace(/_/g," ")));let r=e.discoveredBleKindFilter||"all",c=e.discoveredBleSort||"name",u=H.get(e),V=u&&u.timer!==null?u.committedQuery:e.discoveredBleSearch;u&&u.timer===null&&(u.committedQuery=e.discoveredBleSearch);let j=(V||"").trim().toLowerCase(),S=T.filter(t=>r==="tracker"&&!t.is_tracker||r==="named"&&t.is_tracker?!1:j?[t.title,t.target_address,t.kind,t.area_name].filter(Boolean).join(" ").toLowerCase().includes(j):!0).toSorted((t,i)=>ee(e,t,i,c)),I=f.get(e)??P,E=S.slice(0,I),Q=Math.max(0,S.length-E.length),U=e.discoveredLatterGroupDrafts,q=e.discoveredLatterPersonDrafts,R=e.discoveredBlePersonDrafts,B=e.can("devices.write");return n`<section id="view-discovered_devices">
    ${N({id:"card-discovered-latter",handoffActive:e.isHandoffTarget("card-discovered-latter"),title:e.t("discovered.latter_devices"),headerActions:n`<button
        type="button"
        @click=${()=>e.openHaPage("/config/integrations/integration/latter")}
        class="btn btn-secondary"
      >
        ${e.t("action.open_integration")}
      </button>`,contentClass:"stack",body:n`<div id="latter-adopt-table-box" class="settings-list">
          ${d.length?k(d,t=>K(t),t=>{let i=t.title||t.node_name||e.t("discovered.default_latter_title"),p=!!(t.default_group&&t.default_group!=="custom")?e.t("discovered.auto_group_option",{group:y.get(t.default_group)||G(t.default_group.replace(/_/g," "))}):e.t("discovered.auto_group_pending"),v=[t.model_label||e.t("discovered.default_latter_model")];t.node_name&&v.push(e.t("discovered.meta_node",{node:t.node_name})),t.area_name&&v.push(e.t("discovered.meta_area",{area:t.area_name}));let m=U.get(t.esphome_device_id)||"auto",$=q.get(t.esphome_device_id)||"",w=e.isCommandPending(`adopt_latter:${t.esphome_device_id}`)||e.isCommandPending(`ignore_latter:${t.esphome_device_id}`);return A({descId:`disc-latter-desc-${t.esphome_device_id}`,label:i,description:v.join(" \u2022 "),control:n`<select
                        aria-label=${e.t("discovered.group_select_aria",{title:i})}
                        .value=${o(m)}
                        @change=${s=>{U.set(t.esphome_device_id,s.currentTarget.value||"auto"),e.host.requestUpdate()}}
                      >
                        <option value="auto" .selected=${o(m==="auto")}>
                          ${e.t("discovered.group_prefix",{name:p})}
                        </option>
                        <option value="custom" .selected=${o(m==="custom")}>
                          ${e.t("discovered.group_prefix",{name:e.t("common.custom")})}
                        </option>
                        ${L.map(s=>n`<option value=${s.id} .selected=${o(m===s.id)}>
                              ${e.t("discovered.group_prefix",{name:s.name})}
                            </option>`)}
                      </select>
                      <select
                        aria-label=${e.t("discovered.person_select_aria",{title:i})}
                        .value=${o($)}
                        @change=${s=>{q.set(t.esphome_device_id,s.currentTarget.value||""),e.host.requestUpdate()}}
                      >
                        <option value="" .selected=${o(!$)}>
                          ${e.t("common.no_person")}
                        </option>
                        ${C.map(s=>n`<option value=${s.id} .selected=${o($===s.id)}>
                              ${e.t("discovered.person_prefix",{name:s.name})}
                            </option>`)}
                      </select>
                      <button
                        type="button"
                        ?disabled=${w||!B}
                        aria-label=${e.t("discovered.adopt_aria",{title:i})}
                        @click=${()=>{e.tools.adoptLatterDevice(t.esphome_device_id,i,U.get(t.esphome_device_id)||"auto",q.get(t.esphome_device_id)||"")}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("action.adopt")}
                      </button>
                      <button
                        type="button"
                        ?disabled=${w||!B}
                        aria-label=${e.t("discovered.ignore_aria",{title:i})}
                        @click=${()=>{e.tools.ignoreDiscoveredDevice(t.esphome_device_id,i)}}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("action.ignore")}
                      </button>`})}):n`<div class="stack">
                <p class="empty-state">${e.t("discovered.empty_latter")}</p>
                <div class="input-action-row">
                  <a
                    href=${W}
                    target="_blank"
                    rel="noopener noreferrer"
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("discovered.web_installer")}${O(e.t("shell.opens_new_tab"))}
                  </a>
                  <a
                    href=${z}
                    target="_blank"
                    rel="noopener noreferrer"
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("discovered.getting_started")}${O(e.t("shell.opens_new_tab"))}
                  </a>
                </div>
              </div>`}
        </div>
        ${g.length>0?n`<details
              id="discovered-ignored-drawer"
              class="sub-collapsible summary-row"
              ?open=${e.discoveredIgnoredOpen}
              @toggle=${t=>{let i=t.currentTarget.open;e.discoveredIgnoredOpen!==i&&(e.discoveredIgnoredOpen=i,e.host.requestUpdate())}}
            >
              <summary>
                <span class="row-label">
                  ${e.t("discovered.ignored_count",{count:_(g.length,e.hass,0)})}
                </span>
                <span class="summary-row-end">
                  <span class="summary-chevron" aria-hidden="true">▾</span>
                </span>
              </summary>
              ${e.discoveredIgnoredOpen?n`<div class="card-content settings-list">
                    ${k(g,t=>`ignored::${K(t)}`,t=>{let i=t.title||t.node_name||e.t("discovered.default_latter_title"),l=[t.model_label||e.t("discovered.default_latter_model")];return t.node_name&&l.push(e.t("discovered.meta_node",{node:t.node_name})),t.area_name&&l.push(e.t("discovered.meta_area",{area:t.area_name})),A({descId:`disc-ignored-desc-${t.esphome_device_id}`,label:i,description:l.join(" \u2022 "),control:n`<button
                            type="button"
                            ?disabled=${!B||e.isCommandPending(`unignore_latter:${t.esphome_device_id}`)}
                            aria-label=${e.t("discovered.restore_aria",{title:i})}
                            @click=${()=>{e.tools.unignoreDiscoveredDevice(t.esphome_device_id,i)}}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("action.unignore")}
                          </button>`})})}
                  </div>`:b}
            </details>`:b}`})}

    ${N({id:"card-discovered-ble",handoffActive:e.isHandoffTarget("card-discovered-ble"),title:e.t("discovered.bluetooth_devices"),subtitle:e.t("discovered.bt_subtitle"),headerActions:n`<search>
          <input
            type="search"
            id="discovered-ble-search"
            aria-label=${e.t("discovered.search_ble_aria")}
            placeholder=${e.t("discovered.search_ble_placeholder")}
            .value=${F(e.discoveredBleSearch)}
            @input=${t=>{X(e,t.currentTarget.value)}}
          />
        </search>
        <select
          id="discovered-ble-filter"
          aria-label=${e.t("discovered.filter_ble_aria")}
          .value=${o(r)}
          @change=${t=>{let i=t.currentTarget.value;e.discoveredBleKindFilter=i==="tracker"||i==="named"?i:"all",f.delete(e),e.host.requestUpdate()}}
        >
          <option value="all" .selected=${o(r==="all")}>
            ${e.t("discovered.all_ble")}
          </option>
          <option value="tracker" .selected=${o(r==="tracker")}>
            ${e.t("discovered.phones_trackers")}
          </option>
          <option value="named" .selected=${o(r==="named")}>
            ${e.t("discovered.named_ble")}
          </option>
        </select>
        <select
          id="discovered-ble-sort"
          aria-label=${e.t("discovered.sort_ble_aria")}
          .value=${o(c)}
          @change=${t=>{let i=t.currentTarget.value;e.discoveredBleSort=i==="rssi"||i==="area"?i:"name",f.delete(e),e.host.requestUpdate()}}
        >
          <option value="name" .selected=${o(c==="name")}>
            ${e.t("discovered.sort_name")}
          </option>
          <option value="rssi" .selected=${o(c==="rssi")}>
            ${e.t("discovered.sort_rssi")}
          </option>
          <option value="area" .selected=${o(c==="area")}>
            ${e.t("discovered.sort_area")}
          </option>
        </select>
        <button
          type="button"
          id="btn-pause-discovered-ble"
          aria-pressed=${String(h)}
          @click=${()=>e.toggleDiscoveredBlePause()}
          class="btn btn-secondary"
        >
          ${h?e.t("discovered.resume_list"):e.t("discovered.pause_list")}
        </button>
        <button
          type="button"
          ?disabled=${!B}
          @click=${()=>e.tools.openAddBleModal()}
          class="btn btn-primary"
        >
          ${e.t("action.add_ble_tag")}
        </button>`,contentClass:"settings-list",body:n`<div id="ble-adopt-table-box" class="settings-list">
        ${h?n`<p class="help-text">
              ${e.t("discovered.paused_hint",{count:_(S.length,e.hass,0)})}
            </p>`:b}
        ${E.length?n`${k(E,t=>Y(e,t),(t,i)=>{let l=M(e,t),p=t.target_address||"",v=(p||l).toLowerCase(),m=R.get(v)||"",$=t.kind||e.t("discovered.default_ble_kind"),w=!!p&&!$.toLowerCase().includes(p.toLowerCase()),s=[$,...w?[p]:[]];return t.rssi!==null&&t.rssi!==void 0&&s.push(`${_(t.rssi,e.hass,0)} dBm`),t.area_name&&s.push(e.t("discovered.meta_nearest_area",{area:t.area_name})),A({descId:`disc-ble-desc-${i}-${v.replace(/[^a-z0-9]+/g,"-").slice(0,24)}`,label:l,description:s.join(" \u2022 "),control:n`<select
                        aria-label=${e.t("discovered.person_select_aria",{title:l})}
                        .value=${o(m)}
                        @change=${D=>{R.set(v,D.currentTarget.value||""),e.host.requestUpdate()}}
                      >
                        <option value="" .selected=${o(!m)}>
                          ${e.t("common.no_person")}
                        </option>
                        ${C.map(D=>n`<option value=${D.id} .selected=${o(m===D.id)}>
                              ${e.t("discovered.person_prefix",{name:D.name})}
                            </option>`)}
                      </select>
                      <button
                        type="button"
                        ?disabled=${!B||e.isCommandPending(`adopt_ble:${p.trim().toLowerCase()}`)}
                        aria-label=${e.t("discovered.adopt_aria",{title:l})}
                        @click=${()=>{e.tools.quickAdoptBleCandidate(l,p,R.get(v)||"")}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("action.adopt")}
                      </button>`})})}
              ${S.length>P?n`<div class="input-action-row">
                    <span class="row-description">
                      ${e.t("photos.page_status",{start:_(1,e.hass,0),end:_(E.length,e.hass,0),total:_(S.length,e.hass,0)})}
                    </span>
                    ${Q>0?n`<button
                          type="button"
                          id="btn-discovered-ble-show-more"
                          @click=${()=>{f.set(e,I+P),e.host.requestUpdate()}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${e.t("discovered.show_more",{more:_(Q,e.hass,0)})}
                        </button>`:b}
                    ${I>P?n`<button
                          type="button"
                          id="btn-discovered-ble-show-fewer"
                          @click=${()=>{f.delete(e),e.host.requestUpdate()}}
                          class="btn btn-text btn-compact"
                        >
                          ${e.t("discovered.show_fewer")}
                        </button>`:b}
                  </div>`:b}`:n`<p class="empty-state">
              ${T.length?e.t("discovered.empty_ble_filtered"):e.t("discovered.empty_ble_none")}
            </p>`}
      </div>`})}
  </section>`}export{P as DISCOVERED_BLE_PAGE_SIZE,Y as discoveredBleCandidateKey,K as discoveredLatterDeviceKey,de as renderDevicesDiscoveredView};
