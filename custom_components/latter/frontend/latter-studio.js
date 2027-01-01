// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as te}from"./latter-studio-chunk-chunk-I2BAAG3W.js";import{Ab as Q,Bb as X,Ca as B,Cb as Z,Db as J,Eb as C,Ha as F,Mb as ee,N as K,O as n,Q as l,R as H,U as _,V as z,W as U,fb as E,hb as j,ma as N,na as O,ob as q,pb as Y,qb as G,rb as W,vb as I,ya as k}from"./latter-studio-chunk-chunk-2YOGMHZW.js";var T="idle",L=null;function ce(e){return!!(e.resetModal.open||e.addBleModal.open||e.colorWheelModal.open||e.saveGroupModal.open||e.appConfigModal.open||e.cameraConfigModal.open||e.shortcutModal.open||e.photoUploadModal.open||e.photoEditModal.open||e.mediaImportModal.open||e.photoPickerModal.open)}function ue(e){e.modalError="",e.resetModal={...e.resetModal,open:!1,busy:!1},e.addBleModal={...e.addBleModal,open:!1,busy:!1},e.saveGroupModal={...e.saveGroupModal,open:!1,busy:!1},e.colorWheelModal={...e.colorWheelModal,open:!1,busy:!1},e.appConfigModal={open:!1,app:null},e.cameraConfigModal={...e.cameraConfigModal,open:!1},e.shortcutModal={...e.shortcutModal,open:!1},e.photoUploadModal=q(),e.photoEditModal=Y(),e.mediaImportModal=G(),e.photoPickerModal=W()}function ie(e){return T==="ready"&&L?L.renderAllStudioDialogs(e):ce(e)?(T==="idle"&&(T="loading",import("./latter-studio-chunk-dialogs-bundle-K6HYBOAP.js").then(t=>{L=t,T="ready",e.host.requestUpdate()}).catch(()=>{L=null,T="idle",ue(e),e.showToast(e.t("shell.chunk_load_failed"),!0,void 0,{targetModal:!1}),e.host.requestUpdate()})),l):l}var pe=K`.table-wrap{position:relative;inline-size:100%;overflow-x:auto;border:1px solid var(--studio-divider);border-radius:var(--studio-radius-control)}.table-wrap:focus-visible{outline:var(--studio-focus-ring-width) solid var(--studio-primary-text);outline-offset:var(--studio-focus-ring-offset)}table.data-table{inline-size:100%;border-collapse:collapse;text-align:start}table.data-table th{padding:0;border-block-end:1px solid var(--studio-divider);white-space:nowrap}.sort-btn{inline-size:100%;padding:var(--studio-space-3);border:none;background:transparent;color:var(--studio-text-secondary);font:inherit;font-size:var(--studio-font-caption);font-weight:var(--studio-weight-medium);text-align:start;cursor:pointer}.sort-btn:hover{color:var(--studio-text)}th[aria-sort=ascending] .sort-btn,th[aria-sort=descending] .sort-btn{color:var(--studio-primary-text)}table.data-table td,table.data-table tbody th{padding:var(--studio-space-3);border-block-end:1px solid var(--studio-divider);white-space:nowrap;text-align:start}table.data-table tbody tr:last-child td,table.data-table tbody tr:last-child th{border-block-end:none}table.data-table tbody tr{cursor:pointer}table.data-table tbody tr:hover,table.data-table tbody tr:focus-within,table.data-table tbody tr:focus-visible{background:var(--studio-hover)}th.col-name,td.col-name{font-weight:var(--studio-weight-medium)}table.data-table a{color:inherit;text-decoration:none;border-radius:var(--studio-radius-field)}table.data-table a:hover{text-decoration:underline}table.data-table a:focus-visible{outline:var(--studio-focus-ring-width) solid var(--studio-primary-text);outline-offset:var(--studio-focus-ring-offset);text-decoration:underline}td.col-open{color:var(--studio-text-secondary);text-align:end}:host(:dir(rtl)) .col-open-chevron{display:inline-block;transform:scaleX(-1)}.chip{display:inline-flex;align-items:center;gap:var(--studio-space-1);min-block-size:var(--studio-chip-min-height);padding-block:0;padding-inline:var(--studio-space-2);border-radius:var(--studio-radius-pill);background:var(--studio-input-bg);color:var(--studio-text-secondary);font-size:var(--studio-font-caption);font-weight:var(--studio-weight-medium);white-space:nowrap;font-variant-numeric:tabular-nums}.chip-primary{background:var(--studio-chip-primary-bg);color:var(--studio-chip-primary-text)}.chip-success{background:var(--studio-chip-success-bg);color:var(--studio-chip-success-text)}.chip-warning{background:var(--studio-chip-warning-bg);color:var(--studio-chip-warning-text)}.chip-error{background:var(--studio-chip-danger-bg);color:var(--studio-chip-danger-text)}.status-dot{display:inline-block;inline-size:8px;block-size:8px;margin-inline-end:var(--studio-space-2);border-radius:50%;background:var(--studio-text-disabled)}.chip>.status-dot{margin-inline-end:var(--studio-space-1)}.status-dot.online{background:var(--studio-success)}.status-dot.update{background:var(--studio-warning)}.empty-state{padding-block:var(--studio-space-3);padding-inline:0;color:var(--studio-text-secondary)}.loading-state{display:flex;align-items:center;gap:var(--studio-space-3);padding-block:var(--studio-space-5);padding-inline:0;color:var(--studio-text-secondary)}.loading-state:before{content:"";inline-size:var(--studio-icon-size-xl);block-size:var(--studio-icon-size-xl);border:2px solid var(--studio-divider);border-block-start-color:var(--studio-primary);border-radius:50%}@media(prefers-reduced-motion:no-preference){.loading-state:before{animation:studio-spin .8s linear infinite}}.studio-root:not(.is-loading) #studio-loading{display:none}@keyframes studio-spin{to{transform:rotate(360deg)}}.alert{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:var(--studio-space-3);padding-block:var(--studio-space-2);padding-inline:var(--studio-space-4);border-radius:var(--studio-radius-field);background:var(--studio-info-tint)}.alert-info{background:var(--studio-info-tint);border:1px solid var(--studio-info)}.alert-error{background:var(--studio-error-tint)}.alert-warning{background:var(--studio-warning-tint)}.alert-body{display:flex;flex-direction:column;gap:var(--studio-space-1);min-inline-size:0}.alert-list{margin:0;padding-inline-start:var(--studio-space-5)}.toast{position:fixed;inset:auto;inset-inline:0;inset-block-end:var(--studio-space-5);margin-inline:auto;margin-block:0;border:none;inline-size:fit-content;z-index:50;display:flex;align-items:center;gap:var(--studio-space-3);max-inline-size:min(560px,calc(100vw - 32px));padding-block:var(--studio-space-3);padding-inline:var(--studio-space-4);border-radius:var(--studio-radius-field);background:var(--studio-toast-bg);color:var(--studio-toast-text);box-shadow:var(--studio-overlay-shadow)}.toast.error{background:var(--studio-danger-loud-bg);color:var(--studio-danger-loud-text)}.toast .btn-text{color:inherit}.toast .btn-text:hover:not(:disabled){background:var(--studio-toast-btn-hover)}.toast.error .btn-text:hover:not(:disabled){background:var(--studio-toast-error-btn-hover)}dialog.studio-dialog{inline-size:min(460px,calc(100vw - 32px));max-block-size:calc(100dvh - 32px);padding:var(--studio-space-5);border:none;border-radius:var(--studio-radius-dialog);background:var(--studio-surface);color:var(--studio-text);box-shadow:var(--studio-overlay-shadow);overflow-y:auto;overscroll-behavior:contain;scrollbar-gutter:stable}dialog.studio-dialog::backdrop{background:var(--studio-scrim)}dialog.studio-dialog.confirm-dialog{inline-size:min(480px,calc(100vw - 32px))}dialog.studio-dialog .sr-only{inset-block-start:0;inset-inline-start:0;pointer-events:none}.dialog-body{display:flex;flex-direction:column;gap:var(--studio-space-3);container-type:inline-size;overscroll-behavior:contain}.dialog-header-row{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:var(--studio-space-2)}.dialog-title{font-size:var(--studio-font-card-title);font-weight:var(--studio-weight-regular);line-height:var(--studio-line-height-condensed);text-wrap:balance}.dialog-text{color:var(--studio-text-secondary)}.dialog-actions{display:flex;align-items:center;justify-content:flex-end;flex-wrap:wrap;gap:var(--studio-space-2);margin-block-start:var(--studio-space-2)}.dialog-actions.with-secondary{justify-content:space-between}.dialog-actions-end{display:inline-flex;align-items:center;flex-wrap:wrap;gap:var(--studio-space-2);margin-inline-start:auto}.offscreen,.sr-only{position:absolute;inline-size:1px;block-size:1px;padding:0;margin:0;overflow:hidden;clip-path:inset(50%);white-space:nowrap;border:0}`,se=K`
  ${X}
  ${te}
  ${ee}
  ${J}
  ${pe}
  ${Z}
`;function x(e){return e.status_code||"offline"}function ae(e){return e==="update"?1:e==="offline"||e==="away"||e==="scanning"?2:3}function oe(e,t,s){switch(s){case"online":return e.t("status.online");case"update":return e.t("status.update");case"away":return e.t("status.away");case"scanning":return e.t("status.scanning");case"offline":return t.status_label&&t.status_label.toLowerCase()==="sleeping"?e.t("status.sleeping"):e.t("status.offline");default:return t.status_label||e.t("common.unknown")}}function ne(e){let t=e.state?.system_devices||[],s=e.state?.device_groups||[],a=e.deviceCategoryFilter||"all",c=t.some(i=>i.kind==="ble_tag"&&i.ble_category==="phone"),p=t.some(i=>i.kind==="ble_tag"&&i.ble_category!=="phone"),o=t.some(i=>!!i.assigned_person),v=t.some(i=>x(i)==="update"),h=t.some(i=>i.kind!=="ble_tag"&&(!i.device_group||i.device_group==="custom")),g={id:"all",label:e.t("devices.all")},d=[g,{id:"online",label:e.t("devices.online")},{id:"roaming",label:e.t("devices.roaming")},{id:"stationary",label:e.t("devices.stationary")}];a==="native"&&d.push({id:"native",label:e.t("devices.latter_displays")}),a==="ble_tracked"&&d.push({id:"ble_tracked",label:e.t("devices.ble_tracked")}),(c||a==="phone")&&d.push({id:"phone",label:e.t("devices.phones")}),(p||a==="ble_tag")&&d.push({id:"ble_tag",label:e.t("devices.ble_tags")}),(o||a==="assigned_person")&&d.push({id:"assigned_person",label:e.t("devices.assigned_person")}),(v||a==="updates")&&d.push({id:"updates",label:e.t("devices.updates_available")});for(let i of s){if(!i||!i.id||i.id==="custom")continue;let b=`group:${i.id}`;(t.some(m=>m.kind!=="ble_tag"&&m.device_group===i.id)||a===b)&&d.push({id:b,label:e.t("devices.group_prefix",{name:F(i.name)})})}(h||a==="group:custom")&&d.push({id:"group:custom",label:e.t("devices.group_prefix",{name:e.t("common.custom")})});let u=d.find(i=>i.id===a)??g,r=u.id,S=u.label,M=(e.deviceSearchQuery||"").trim().toLowerCase(),P=t.filter(i=>{let b=i.kind==="ble_tag",f=b||!!i.is_roaming,m=!0;if(r==="online"?m=!!i.is_online:r==="native"?m=!!i.is_latter_native:r==="ble_tracked"?m=!!i.ble_tracked:r==="assigned_person"?m=!!i.assigned_person:r==="roaming"?m=f:r==="stationary"?m=!f:r==="phone"?m=b&&i.ble_category==="phone":r==="ble_tag"?m=b&&i.ble_category!=="phone":r==="updates"?m=x(i)==="update":r==="group:custom"?m=!b&&(!i.device_group||i.device_group==="custom"):r.startsWith("group:")&&(m=!b&&i.device_group===r.slice(6)),!m)return!1;if(!M)return!0;let R=x(i);return[i.title,i.model_label,i.area_label,i.device_group_name,i.assigned_person,oe(e,i,R)].filter(Boolean).join(" ").toLowerCase().includes(M)}).toSorted((i,b)=>{let f=0;return e.deviceSortField==="status"?(f=ae(x(i))-ae(x(b)),f===0&&(f=k(i.title||"",b.title||"",e.hass))):e.deviceSortField==="model"?f=k(i.model_label||"",b.model_label||"",e.hass):e.deviceSortField==="area"?f=k(i.area_label||"",b.area_label||"",e.hass):e.deviceSortField==="group"?f=k(i.device_group_name||"",b.device_group_name||"",e.hass):f=k(i.title||"",b.title||"",e.hass),e.deviceSortAsc?f:-f});return n`<section id="view-select_device_prompt">
    ${C({title:S,headerActions:t.length?n`<search class="devices-search">
            <label for="device-search-input" class="sr-only">
              ${e.t("devices.search_label")}
            </label>
            <input
              type="search"
              id="device-search-input"
              autocapitalize="none"
              autocorrect="off"
              spellcheck="false"
              placeholder=${e.t("devices.search_placeholder")}
              .value=${z(e.deviceSearchQuery)}
              @input=${i=>{e.deviceSearchQuery=i.currentTarget.value,e.host.requestUpdate()}}
            />
            ${e.deviceSearchQuery?n`<button
                  type="button"
                  id="device-search-clear"
                  aria-label=${e.t("devices.search_clear")}
                  @click=${()=>{e.deviceSearchQuery="",e.host.requestUpdate()}}
                  class="btn btn-text btn-compact"
                >
                  ${e.t("devices.search_clear")}
                </button>`:l}
            <select
              id="device-category-filter"
              aria-label=${e.t("devices.filter_aria")}
              .value=${_(r)}
              @change=${i=>{e.deviceCategoryFilter=i.currentTarget.value||"all",e.host.requestUpdate()}}
            >
              ${d.map(i=>n`<option value=${i.id} .selected=${_(i.id===r)}>${i.label}</option>`)}
            </select>
          </search>`:l,footerActions:t.length?l:n`<button
              type="button"
              @click=${()=>e.openDiscoveredDevices()}
              class="btn btn-primary"
            >
              ${e.t("devices.open_discovered")}
            </button>
            <button
              type="button"
              ?disabled=${!e.can("devices.write")}
              @click=${()=>e.tools.openAddBleModal()}
              class="btn btn-secondary"
            >
              ${e.t("action.add_ble_tag")}
            </button>
            <button
              type="button"
              @click=${()=>e.openSystemSection("area_tracking")}
              class="btn btn-text"
            >
              ${e.t("devices.open_area_presence")}
            </button>`,body:P.length?n`<div
            class="table-wrap"
            tabindex="0"
            role="region"
            aria-labelledby="devices-table-caption"
          >
            <table class="data-table">
              <caption id="devices-table-caption" class="sr-only">
                ${S}
              </caption>
              <thead>
                <tr>
                  ${E(e,"title",e.t("devices.col_device"))}
                  ${E(e,"model",e.t("devices.col_model"))}
                  ${E(e,"area",e.t("devices.col_area"))}
                  ${E(e,"group",e.t("devices.col_group"))}
                  ${E(e,"status",e.t("devices.col_status"))}
                  <th scope="col">
                    <span class="sr-only">${e.t("devices.col_actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                ${U(P,i=>i.subentry_id,i=>{let b=x(i),f=oe(e,i,b),m=b==="update"?"update":b==="online"?"online":"",R=i.kind==="ble_tag"?i.ble_category==="phone"?e.t("devices.group_phone"):e.t("devices.group_ble_tag"):i.device_group==="custom"?e.t("common.custom"):i.device_group_name||e.t("common.unknown"),D=`/latter/devices/${encodeURIComponent(i.subentry_id)}`;return n`<tr @click=${y=>{if(!(y.defaultPrevented||y.button!==0||y.shiftKey||y.altKey||y.target?.closest?.("a, button, input, select"))&&!(typeof globalThis.getSelection=="function"&&String(globalThis.getSelection()?.toString()||"").trim()!=="")){if(y.metaKey||y.ctrlKey){globalThis.open?.(D,"_blank","noopener,noreferrer");return}e.switchSystemDevice(i.subentry_id)}}}>
                      <th scope="row" class="col-name">
                        <a href=${D} @click=${y=>{y.defaultPrevented||y.button!==0||y.metaKey||y.ctrlKey||y.shiftKey||y.altKey||(y.preventDefault(),y.stopPropagation(),e.switchSystemDevice(i.subentry_id))}}>${i.title}</a>
                      </th>
                      <td>${i.model_label||e.t("common.unknown")}</td>
                      <td>${i.area_label||e.t("common.unknown")}</td>
                      <td>${R}</td>
                      <td><span class="status-dot ${m}" aria-hidden="true"></span>${f}</td>
                      <td class="col-open"><span aria-hidden="true" class="col-open-chevron">›</span></td>
                    </tr>`})}
              </tbody>
            </table>
          </div>`:t.length?n`<p class="empty-state">
              ${M?e.t("devices.empty_search"):e.t("devices.empty_filtered")}
            </p>`:n`<div class="stack">
              <strong>${e.t("devices.empty_zero_title")}</strong>
              <p class="empty-state">${e.t("devices.empty_zero_body")}</p>
            </div>`})}
  </section>`}function re(e){let t=e.state?.session?.sites||[],s=e.scopeContext.site_id,a=t.length>0?t:[{id:s||"primary",name:"Primary",is_default:!0}],c=(e.state?.system_devices||[]).length,p=(o,v)=>{o.defaultPrevented||o.button!==0||o.metaKey||o.ctrlKey||o.shiftKey||o.altKey||(o.preventDefault(),e.setSiteScope(v,!0))};return n`<section id="view-sites_overview" class="view-section">
    ${C({id:"card-sites-console",title:e.t("view.sites_overview"),subtitle:e.t("sites.subtitle"),body:n`<div class="table-wrap" tabindex="0">
        <table class="data-table">
          <thead>
            <tr>
              <th scope="col" class="col-name">
                <span class="sort-btn">${e.t("sites.col_site")}</span>
              </th>
              <th scope="col">
                <span class="sort-btn">${e.t("sites.col_id")}</span>
              </th>
              <th scope="col">
                <span class="sort-btn">${e.t("sites.col_devices")}</span>
              </th>
              <th scope="col">
                <span class="sort-btn">${e.t("sites.col_status")}</span>
              </th>
              <th scope="col" class="col-open">
                <span class="sr-only">${e.t("sites.switch_action")}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            ${a.map(o=>{let v=o.id===s,h=I(o.id,"/devices"),g=typeof o.device_count=="number"?B(o.device_count,e.hass,0):v?B(c,e.hass,0):"\u2014";return n`<tr
                data-site-id=${o.id}
                @click=${d=>{d.target?.closest("a, button")||e.setSiteScope(o.id,!0)}}
              >
                <th scope="row" class="col-name">
                  <a href=${h} @click=${d=>p(d,o.id)}>
                    ${o.name||o.id}
                  </a>
                </th>
                <td><code>${o.id}</code></td>
                <td>${g}</td>
                <td>
                  ${v?n`<span class="chip chip-primary">${e.t("sites.active_badge")}</span>`:l}
                  ${o.is_default?n`<span class="chip">${e.t("sites.default_badge")}</span>`:l}
                </td>
                <td class="col-open">
                  <button
                    type="button"
                    @click=${()=>e.setSiteScope(o.id,!0)}
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("sites.switch_action")}
                  </button>
                </td>
              </tr>`})}
          </tbody>
        </table>
      </div>`})}
  </section>`}var ve={status:"idle",mod:null},he={status:"idle",mod:null};function V(e,t,s){return e.status!=="idle"||(e.status="loading",t().then(a=>{e.mod=a,e.status="ready",s.host.requestUpdate()}).catch(()=>{e.mod=null,e.status="error",s.host.requestUpdate()})),e}function le(e,t,s){return e.status==="error"?n`<div role="alert" class="alert alert-error">
      <div class="alert-body">
        <span>${s.t("shell.chunk_load_failed")}</span>
      </div>
      <div class="alert-actions">
        <button
          type="button"
          class="btn btn-secondary btn-compact"
          @click=${()=>{e.status="idle",V(e,t,s),s.host.requestUpdate()}}
        >
          ${s.t("shell.retry")}
        </button>
      </div>
    </div>`:n`<div class="loading-state" role="status" data-lazy-view-loading="1">
    ${s.t("shell.loading_view")}
  </div>`}function $(e,t){let s=()=>import("./latter-studio-chunk-system-views-FOGORI6P.js"),a=V(he,s,t);return a.status==="ready"&&a.mod?a.mod.renderSystemBundleView(e,t):le(a,s,t)}function w(e,t){let s=()=>import("./latter-studio-chunk-device-views-ICVTIH2C.js"),a=V(ve,s,t);return a.status==="ready"&&a.mod?a.mod.renderDeviceBundleView(e,t):le(a,s,t)}function de(e){if(e.currentScope==="sites"||e.currentViewId==="sites_overview")return re(e);if(e.currentScope==="system")switch(e.currentViewId){case"shared_entities":return $("system_shared",e);case"photos":return $("system_photos",e);case"remotes":return $("system_remotes",e);case"system_sync":return $("system_groups",e);case"area_tracking":return $("system_presence",e);case"system_tools":return $("system_tools",e);default:return $("system_overview",e)}let t=e.currentViewId;if(t==="discovered_devices")return w("devices_discovered",e);if(!e.deviceSelected||t==="select_device_prompt")return ne(e);switch(t){case"display":return w(e.deviceHasView("display")?"device_display":"device_overview",e);case"interface":return w(e.deviceHasView("interface")?"device_interface":"device_overview",e);case"audio_voice":return w(e.deviceHasView("audio_voice")?"device_audio":"device_overview",e);case"power":return w(e.deviceHasView("power")?"device_power":"device_overview",e);case"presence":return w(e.deviceHasView("presence")?"device_presence":"device_overview",e);case"system":return w(e.deviceHasView("system")?"device_system":"device_overview",e);default:return w("device_overview",e)}}var be=[{viewId:"system_overview",labelKey:"view.system_overview"},{viewId:"shared_entities",labelKey:"view.shared_entities"},{viewId:"photos",labelKey:"view.photos"},{viewId:"remotes",labelKey:"view.remotes"},{viewId:"system_sync",labelKey:"view.system_sync"},{viewId:"area_tracking",labelKey:"view.area_tracking"},{viewId:"system_tools",labelKey:"view.system_tools"}],me=[{viewId:"dashboard",labelKey:"view.dashboard"},{viewId:"display",labelKey:"view.display",id:"nav-btn-display"},{viewId:"interface",labelKey:"view.interface",id:"nav-btn-interface"},{viewId:"audio_voice",labelKey:"view.audio_voice",id:"nav-btn-audio_voice"},{viewId:"power",labelKey:"view.power",id:"nav-btn-power"},{viewId:"presence",labelKey:"view.presence"},{viewId:"system",labelKey:"view.device_system"}],A=class extends H{static styles=se;store;_narrow=!1;_dark=null;_showMenu=null;_route=null;_panel=null;_routeInitialized=!1;_lastRouteHeadingKey="";_lastLocaleSig="";_lastToastSeq=0;constructor(){super(),this.store=new Q(this),this.addController(this.store)}requestUpdate(t,s,a){super.requestUpdate(t,s,a),t===void 0&&this.store?.hasSubscribers&&this.store.notifySubscribers()}_upgradeProperty(t){if(Object.prototype.hasOwnProperty.call(this,t)){let s=this[t];delete this[t],this[t]=s}}connectedCallback(){this._upgradeProperty("hass"),this._upgradeProperty("narrow"),this._upgradeProperty("route"),this._upgradeProperty("panel"),this._routeInitialized?typeof globalThis.location?.pathname=="string"&&globalThis.location.pathname.startsWith("/latter")&&this._applyRoute({subscribe:!1}):(this._routeInitialized=!0,this._applyRoute({subscribe:!1})),super.connectedCallback()}disconnectedCallback(){this._lastToastSeq=0,super.disconnectedCallback()}_syncShowMenu(t){let s=this._narrow||t?.dockedSidebar==="always_hidden";this._showMenu!==s&&(this._showMenu=s,this.toggleAttribute("show-menu",s))}set hass(t){let s=!!t?.themes?.darkMode;this._dark!==s&&(this._dark=s,this.toggleAttribute("dark",s)),this._syncShowMenu(t);let a=t?.locale,c=`${a?.language??t?.language??""}|${a?.time_format??""}|${a?.number_format??""}|${a?.date_format??""}|${a?.first_weekday??""}|${a?.time_zone??""}|${t?.config?.time_zone??""}|${t?.config?.unit_system?.length??""}`,p=!!(this._lastLocaleSig&&this._lastLocaleSig!==c);this._lastLocaleSig=c,this.store.setHass(t),p&&this.requestUpdate()}get hass(){return this.store.hass}set narrow(t){let s=!!t;this._narrow!==s&&(this._narrow=s,this.toggleAttribute("narrow",s),this._syncShowMenu(this.store.hass))}get narrow(){return this._narrow}set panel(t){this._panel=t}get panel(){return this._panel}set route(t){let s=this._route?.path??null;this._route=t,this._routeInitialized&&t&&t.path!==s&&this._applyRoute()}get route(){return this._route}_applyRoute(t){this.store.applyRoute(this._route,t)}_href(t){return I(this.store.activeSiteId,t)}_onNavLinkClick(t,s){t.defaultPrevented||t.button!==0||t.metaKey||t.ctrlKey||t.shiftKey||t.altKey||(t.preventDefault(),s())}_onRootKeyDown(t){if(t.ctrlKey||t.metaKey||t.altKey||t.key==="Escape"||t.key==="Tab")return;let a=(typeof t.composedPath=="function"?t.composedPath():[])[0]??t.target;if(!a||typeof a.tagName!="string")return;let c=a.tagName.toUpperCase();(c==="INPUT"||c==="TEXTAREA"||c==="SELECT")&&t.stopPropagation()}_onMainFocusOut(t){let a=(typeof t.composedPath=="function"?t.composedPath():[])[0]??t.target;if(!a||typeof a.tagName!="string"||a.getAttribute("role")==="combobox")return;let c=a.tagName.toUpperCase();if(c==="TEXTAREA"){this.store.saves.flushAllPendingSettings();return}if(c==="INPUT"){let p=String(a.type||"text").toLowerCase();(p==="text"||p==="number"||p==="search"||p==="password"||p==="tel"||p==="url"||p==="email")&&this.store.saves.flushAllPendingSettings()}}updated(t){let s=this.renderRoot,a=s.getElementById("studio-toast"),c=this.store.toastSeq!==this._lastToastSeq;if(this._lastToastSeq=this.store.toastSeq,a&&typeof a.showPopover=="function")try{c&&a.matches(":popover-open")&&typeof a.hidePopover=="function"&&a.hidePopover(),a.matches(":popover-open")||a.showPopover()}catch{}let p=this.store.pageSubtitle?`${this.store.pageTitle} \u2014 ${this.store.pageSubtitle}`:this.store.pageTitle,o=p?`${p} \u2014 Latter Studio`:"Latter Studio";document.title!==o&&(document.title=o);let v=`${this.store.activeSiteId}|${this.store.currentScope}|${this.store.currentViewId}|${this.store.activeSubentryId}`;if(this._lastRouteHeadingKey&&this._lastRouteHeadingKey!==v){this.store.recordPoliteAnnouncementSilent(p);let h=s.activeElement,g=document.activeElement;(h&&(h.classList?.contains("nav-btn")||h.classList?.contains("nav-back-btn")||h.classList?.contains("scope-tab"))||!h&&(!g||g===document.body||g===this))&&!this.store.hasOpenModal&&s.getElementById("unified-page-title")?.focus?.({preventScroll:!0})}if(this._lastRouteHeadingKey=v,!this.store.hasOpenModal){let h=s.getElementById("studio-live-polite");h&&h.textContent!==this.store.politeAnnouncement&&(h.textContent=this.store.politeAnnouncement)}}_renderDeviceNav(){let t=this.store.activeSubentryId,s=encodeURIComponent(t),a=this.store.pageSubtitle||this.store.t("common.unknown"),c=this.store.state?.system_devices||[],p=me.filter(o=>this.store.deviceHasView(o.viewId));return n`<nav
      id="nav-scope-device"
      aria-label=${this.store.t("nav.device_pages_label")}
      class="nav-list"
    >
      <div class="nav-device-context">
        <a
          href=${this._href("/devices")}
          aria-label=${this.store.t("nav.back_managed")}
          title=${this.store.t("nav.back_managed")}
          @click=${o=>this._onNavLinkClick(o,()=>this.store.openDevicesLanding())}
          class="nav-back-btn"
        >
          <ha-icon icon="mdi:arrow-left" aria-hidden="true" class="nav-back-icon"></ha-icon>
        </a>
        ${c.length>1?n`<select
              id="nav-device-switcher"
              class="nav-device-switcher"
              aria-label=${this.store.t("nav.switch_device_aria")}
              .value=${_(t)}
              @change=${o=>{let v=o.currentTarget.value;v&&v!==this.store.activeSubentryId&&this.store.switchToSiblingDevice(v)}}
            >
              ${c.map(o=>n`<option value=${o.subentry_id} .selected=${_(o.subentry_id===t)}>
                  ${o.title||o.device_slug||o.subentry_id}
                </option>`)}
            </select>`:n`<div id="nav-selected-device-label" class="nav-device-title">${a}</div>`}
      </div>
      ${p.map(o=>{let v=this.store.currentViewId===o.viewId,h=N[o.viewId];return n`<a
          href=${this._href(`/devices/${s}/${h}`)}
          id=${o.id||l}
          data-view=${o.viewId}
          aria-current=${v?"page":l}
          @click=${g=>this._onNavLinkClick(g,()=>this.store.switchView(o.viewId))}
          class="nav-btn ${v?"active":""}"
        >
          <span>${this.store.t(o.labelKey)}</span>
        </a>`})}
    </nav>`}_renderSidebar(){let t=this.store.currentScope==="device",s=this.store.currentScope==="sites",a=this.store.currentScope==="system",c=this.store.state?.session?.sites||[],p=c.length>1||s,o=(this.store.state?.system_devices||[]).length,v=(this.store.state?.discovered_latter_devices||[]).length,h=!this.store.deviceSelected||this.store.currentViewId==="select_device_prompt"||this.store.currentViewId==="discovered_devices",g=t&&h&&this.store.currentViewId!=="discovered_devices",d=t&&this.store.currentViewId==="discovered_devices";return n`<aside class="sidebar">
      <nav aria-label=${this.store.t("nav.scope_label")} class="scope-tabs">
        <a
          id="tab-scope-device"
          href=${this._href("/devices")}
          aria-current=${t?"page":l}
          @click=${u=>this._onNavLinkClick(u,()=>this.store.openDevicesLanding())}
          class="scope-tab ${t?"active":""}"
        >
          ${this.store.t("nav.devices")}
        </a>
        ${p?n`<a
              id="tab-scope-sites"
              href="/latter/sites"
              aria-current=${s?"page":l}
              @click=${u=>this._onNavLinkClick(u,()=>this.store.setScope("sites"))}
              class="scope-tab ${s?"active":""}"
            >
              ${this.store.t("nav.sites")}
            </a>`:l}
        <a
          id="tab-scope-system"
          href=${this._href("/system/overview")}
          aria-current=${a?"page":l}
          @click=${u=>this._onNavLinkClick(u,()=>this.store.setScope("system"))}
          class="scope-tab ${a?"active":""}"
        >
          ${this.store.t("nav.system")}
        </a>
      </nav>

      ${s?n`<nav
            id="nav-scope-sites"
            aria-label=${this.store.t("nav.sites_pages_label")}
            class="nav-list"
          >
            <a
              href="/latter/sites"
              data-view="sites_overview"
              aria-current="page"
              @click=${u=>this._onNavLinkClick(u,()=>this.store.setScope("sites"))}
              class="nav-btn active"
            >
              <span>${this.store.t("view.sites_overview")}</span>
              <span class="nav-badge">${String(c.length||1)}</span>
            </a>
          </nav>`:a?n`<nav
              id="nav-scope-system"
              aria-label=${this.store.t("nav.system_pages_label")}
              class="nav-list"
            >
              ${be.map(u=>{let r=this.store.currentViewId===u.viewId,S=O[u.viewId];return n`<a
                  href=${this._href(`/system/${S}`)}
                  data-view=${u.viewId}
                  aria-current=${r?"page":l}
                  @click=${M=>this._onNavLinkClick(M,()=>this.store.switchView(u.viewId))}
                  class="nav-btn ${r?"active":""}"
                >
                  <span>${this.store.t(u.labelKey)}</span>
                </a>`})}
            </nav>`:h?n`<nav
                id="nav-scope-devices-list"
                aria-label=${this.store.t("nav.devices_list_label")}
                class="nav-list"
              >
                <a
                  href=${this._href("/devices")}
                  data-view="select_device_prompt"
                  aria-current=${g?"page":l}
                  @click=${u=>this._onNavLinkClick(u,()=>this.store.openDevicesLanding())}
                  class="nav-btn ${g?"active":""}"
                >
                  <span>${this.store.t("nav.managed")}</span>
                  <span id="nav-system-count" class="nav-badge">
                    ${this.store.state?String(o):this.store.t("common.unknown")}
                  </span>
                </a>
                <a
                  href=${this._href("/devices/discovered")}
                  data-view="discovered_devices"
                  aria-current=${d?"page":l}
                  @click=${u=>this._onNavLinkClick(u,()=>this.store.openDiscoveredDevices())}
                  class="nav-btn ${d?"active":""}"
                >
                  <span>${this.store.t("nav.discovered")}</span>
                  ${v>0?n`<span id="nav-discovered-count" class="nav-badge">
                        ${String(v)}
                      </span>`:l}
                </a>
              </nav>`:this._renderDeviceNav()}
    </aside>`}render(){let t=this.store.state,s=this.store.loading&&!t&&!this.store.loadError&&!this.store.studioRevMismatch,a=!s&&this.store.currentScope==="device"&&this.store.deviceSelected&&this.store.deviceLoading,c=this.store.currentScope==="device"&&this.store.deviceSelected&&this.store.currentViewId!=="select_device_prompt"&&this.store.currentViewId!=="discovered_devices"&&t?.subentry_id!==this.store.activeSubentryId,p=(t?.system_devices||[]).find(r=>r.subentry_id===this.store.activeSubentryId),o=this.store.can("devices.operate")&&this.store.currentScope==="device"&&this.store.deviceSelected&&!this.store.deviceLoading&&!c&&this.store.currentViewId!=="select_device_prompt"&&this.store.currentViewId!=="discovered_devices"&&p?.is_online!==!1&&!!(t?.live?.fw_update_available&&t?.live?.fw_update_entity),v=t?.session?.sites||[],h=!!t?.session&&!this.store.can("system.write")&&!this.store.can("devices.write"),g=this.store.pageSubtitle,d=this.store.confirmModal,u=this.store.hasOpenModal;return n`<div
      id="studio-root"
      @keydown=${r=>this._onRootKeyDown(r)}
      class="studio-root ${s?"is-loading":""}"
    >
      <a
        href="#main-content"
        ?inert=${u}
        class="skip-link"
        @click=${r=>{r.preventDefault();let S=this.renderRoot;(S.getElementById("unified-page-title")??S.getElementById("main-content"))?.focus()}}
      >
        ${this.store.t("shell.skip_to_main")}
      </a>
      <div
        id="studio-live-polite"
        role="status"
        aria-live="polite"
        aria-atomic="true"
        class="sr-only"
      ></div>
      <div
        id="studio-live-assertive"
        role="alert"
        aria-live="assertive"
        aria-atomic="true"
        class="sr-only"
      >
        ${this.store.assertiveAnnouncement}
      </div>

      ${this.store.studioRevMismatch?n`<div role="status" class="studio-rev-banner">
            <span>${this.store.t("shell.rev_updated_banner")}</span>
            <button
              type="button"
              @click=${()=>this.store.reloadPage()}
              class="btn btn-primary btn-compact"
            >
              ${this.store.t("shell.reload_page")}
            </button>
          </div>`:l}

      <header ?inert=${u} class="latter-top-titlebar">
        <div class="titlebar-brand">
          <button
            type="button"
            aria-label=${this.store.t("shell.toggle_ha_sidebar")}
            @click=${()=>this.store.toggleParentHaSidebar()}
            class="btn-icon ha-menu-btn"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M3 6h18v2H3V6m0 5h18v2H3v-2m0 5h18v2H3v-2Z" />
            </svg>
          </button>
          <span class="titlebar-title">${this.store.t("shell.title")}</span>
        </div>
        <div class="titlebar-actions">
          ${v.length>1?n`<select
                id="hdr-site-select"
                aria-label=${this.store.t("shell.site_selector")}
                .value=${_(this.store.scopeContext.site_id)}
                @change=${r=>this.store.setSiteScope(r.currentTarget.value)}
              >
                ${v.map(r=>n`<option
                    value=${r.id}
                    .selected=${_(r.id===this.store.scopeContext.site_id)}
                  >
                    ${r.name}
                  </option>`)}
              </select>`:l}
          ${o?n`<button
                type="button"
                id="hdr-update-pill"
                @click=${()=>{this.store.entity.triggerHeaderFirmwareUpdate()}}
                class="btn btn-secondary btn-compact"
              >
                ${this.store.t("shell.install_update")}
              </button>`:l}
        </div>
      </header>

      ${h?n`<div id="studio-readonly-banner" role="status" class="alert alert-info">
            ${this.store.t("session.read_only_hint")}
          </div>`:l}

      <div ?inert=${u} class="app-shell">
        ${this._renderSidebar()}

        <main
          id="main-content"
          tabindex="-1"
          aria-busy=${s||a||c&&!this.store.loadError?"true":l}
          class="main-area"
          @focusin=${r=>this.store.onMainFocusIn(r)}
          @focusout=${r=>this._onMainFocusOut(r)}
        >
          <div class="content-wrap">
            <h1 id="unified-page-title" tabindex="-1" class="page-title">
              <span>${this.store.pageTitle}</span>
              ${g?n`<span class="page-subtitle">${g}</span>`:l}
            </h1>

            ${s?n`<div id="studio-loading" class="loading-state">
                  ${this.store.t("shell.loading")}
                </div>`:l}

            ${(!t||c)&&this.store.loadError?n`<div id="studio-load-error" role="alert" class="alert alert-error">
                  <span id="studio-load-error-text">${this.store.loadError}</span>
                  <button
                    type="button"
                    @click=${()=>{this.store.refreshState()}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${this.store.t("shell.retry")}
                  </button>
                </div>`:l}

            ${a||c&&!this.store.loadError?n`<div id="studio-device-loading" class="loading-state">
                  ${this.store.t("shell.loading_device")}
                </div>`:t&&!c?de(this.store):l}
          </div>
        </main>
      </div>

      ${ie(this.store)}
      ${j({id:"latter-confirm-modal",open:d.open,title:d.title,consequence:d.consequence,blastRadiusCount:d.blastRadiusCount,blastRadiusLabel:d.blastRadiusLabel||void 0,confirmLabel:d.confirmLabel||this.store.t("action.confirm"),cancelLabel:d.cancelLabel||this.store.t("action.cancel"),danger:d.danger,busy:d.busy,errorMessage:this.store.modalError||void 0,politeText:this.store.politeAnnouncement,assertiveText:this.store.assertiveAnnouncement,confirmButtonId:"btn-confirm-modal-accept",onConfirm:()=>{this.store.runConfirmedAction()},onCancel:()=>this.store.closeConfirm(),onDownloadBackupFirst:d.onDownloadBackupFirst?()=>{d.onDownloadBackupFirst?.()}:null,overlay:this.store.localeOverlay})}

      ${this.store.toastMessage&&(!this.store.hasOpenModal||!this.store.toastIsError||this.store.toastBypassModal)?n`<div
            id="studio-toast"
            popover="manual"
            @focusin=${()=>this.store.pauseToastTimer()}
            @focusout=${()=>this.store.resumeToastTimer()}
            class="toast ${this.store.toastIsError?"error":""}"
          >
            <span>${this.store.toastMessage}</span>
            ${this.store.toastIsError?n`<button
                  type="button"
                  aria-label=${this.store.t("shell.dismiss_toast")}
                  @click=${()=>this.store.dismissToast()}
                  class="btn btn-text btn-compact"
                >
                  ${this.store.t("action.dismiss")}
                </button>`:l}
          </div>`:l}
    </div>`}};customElements.get("latter-studio")||customElements.define("latter-studio",A);export{A as LatterStudio};
