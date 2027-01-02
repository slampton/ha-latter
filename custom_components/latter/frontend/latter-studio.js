// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{c as Y}from"./latter-studio-chunk-chunk-4KMEUV6G.js";import{Ab as Q,Ca as K,Eb as L,Ha as q,O as n,Q as l,R as H,U as w,V as x,W as U,fb as M,hb as j,ma as N,na as F,ob as z,pb as O,qb as G,rb as W,vb as C,ya as E}from"./latter-studio-chunk-chunk-MH6ISX6C.js";var T="idle",R=null;function ae(e){return!!(e.resetModal.open||e.addBleModal.open||e.colorWheelModal.open||e.saveGroupModal.open||e.appConfigModal.open||e.cameraConfigModal.open||e.shortcutModal.open||e.photoUploadModal.open||e.photoEditModal.open||e.mediaImportModal.open||e.photoPickerModal.open)}function oe(e){e.modalError="",e.resetModal={...e.resetModal,open:!1,busy:!1},e.addBleModal={...e.addBleModal,open:!1,busy:!1},e.saveGroupModal={...e.saveGroupModal,open:!1,busy:!1},e.colorWheelModal={...e.colorWheelModal,open:!1,busy:!1},e.appConfigModal={open:!1,app:null},e.cameraConfigModal={...e.cameraConfigModal,open:!1},e.shortcutModal={...e.shortcutModal,open:!1},e.photoUploadModal=z(),e.photoEditModal=O(),e.mediaImportModal=G(),e.photoPickerModal=W()}function X(e){return T==="ready"&&R?R.renderAllStudioDialogs(e):ae(e)?(T==="idle"&&(T="loading",import("./latter-studio-chunk-dialogs-bundle-GSTZUAQQ.js").then(t=>{R=t,T="ready",e.host.requestUpdate()}).catch(()=>{R=null,T="idle",oe(e),e.showToast(e.t("shell.chunk_load_failed"),!0,void 0,{targetModal:!1}),e.host.requestUpdate()})),l):l}function I(e){return e.status_code||"offline"}function Z(e){return e==="update"?1:e==="offline"||e==="away"||e==="scanning"?2:3}function J(e,t,a){switch(a){case"online":return e.t("status.online");case"update":return e.t("status.update");case"away":return e.t("status.away");case"scanning":return e.t("status.scanning");case"offline":return t.status_label&&t.status_label.toLowerCase()==="sleeping"?e.t("status.sleeping"):e.t("status.offline");default:return t.status_label||e.t("common.unknown")}}function ee(e){let t=e.state?.system_devices||[],a=e.state?.device_groups||[],i=e.deviceCategoryFilter||"all",d=t.some(s=>s.kind==="ble_tag"&&s.ble_category==="phone"),c=t.some(s=>s.kind==="ble_tag"&&s.ble_category!=="phone"),o=t.some(s=>!!s.assigned_person),u=t.some(s=>I(s)==="update"),p=t.some(s=>s.kind!=="ble_tag"&&(!s.device_group||s.device_group==="custom")),g={id:"all",label:e.t("devices.all")},v=[g,{id:"online",label:e.t("devices.online")},{id:"roaming",label:e.t("devices.roaming")},{id:"stationary",label:e.t("devices.stationary")}];i==="native"&&v.push({id:"native",label:e.t("devices.latter_displays")}),i==="ble_tracked"&&v.push({id:"ble_tracked",label:e.t("devices.ble_tracked")}),(d||i==="phone")&&v.push({id:"phone",label:e.t("devices.phones")}),(c||i==="ble_tag")&&v.push({id:"ble_tag",label:e.t("devices.ble_tags")}),(o||i==="assigned_person")&&v.push({id:"assigned_person",label:e.t("devices.assigned_person")}),(u||i==="updates")&&v.push({id:"updates",label:e.t("devices.updates_available")});for(let s of a){if(!s||!s.id||s.id==="custom")continue;let b=`group:${s.id}`;(t.some(_=>_.kind!=="ble_tag"&&_.device_group===s.id)||i===b)&&v.push({id:b,label:e.t("devices.group_prefix",{name:q(s.name)})})}(p||i==="group:custom")&&v.push({id:"group:custom",label:e.t("devices.group_prefix",{name:e.t("common.custom")})});let r=v.find(s=>s.id===i)??g,h=r.id,m=r.label,$=(e.deviceSearchQuery||"").trim().toLowerCase(),A=t.filter(s=>{let b=s.kind==="ble_tag",f=b||!!s.is_roaming,_=!0;if(h==="online"?_=!!s.is_online:h==="native"?_=!!s.is_latter_native:h==="ble_tracked"?_=!!s.ble_tracked:h==="assigned_person"?_=!!s.assigned_person:h==="roaming"?_=f:h==="stationary"?_=!f:h==="phone"?_=b&&s.ble_category==="phone":h==="ble_tag"?_=b&&s.ble_category!=="phone":h==="updates"?_=I(s)==="update":h==="group:custom"?_=!b&&(!s.device_group||s.device_group==="custom"):h.startsWith("group:")&&(_=!b&&s.device_group===h.slice(6)),!_)return!1;if(!$)return!0;let D=I(s);return[s.title,s.model_label,s.area_label,s.device_group_name,s.assigned_person,J(e,s,D)].filter(Boolean).join(" ").toLowerCase().includes($)}).toSorted((s,b)=>{let f=0;return e.deviceSortField==="status"?(f=Z(I(s))-Z(I(b)),f===0&&(f=E(s.title||"",b.title||"",e.hass))):e.deviceSortField==="model"?f=E(s.model_label||"",b.model_label||"",e.hass):e.deviceSortField==="area"?f=E(s.area_label||"",b.area_label||"",e.hass):e.deviceSortField==="group"?f=E(s.device_group_name||"",b.device_group_name||"",e.hass):f=E(s.title||"",b.title||"",e.hass),e.deviceSortAsc?f:-f});return n`<section id="view-select_device_prompt">
    ${L({title:m,headerActions:t.length?n`<search class="devices-search">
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
              .value=${x(e.deviceSearchQuery)}
              @input=${s=>{e.deviceSearchQuery=s.currentTarget.value,e.host.requestUpdate()}}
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
              .value=${w(h)}
              @change=${s=>{e.deviceCategoryFilter=s.currentTarget.value||"all",e.host.requestUpdate()}}
            >
              ${v.map(s=>n`<option value=${s.id} .selected=${w(s.id===h)}>${s.label}</option>`)}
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
            </button>`,body:A.length?n`<div
            class="table-wrap"
            tabindex="0"
            role="region"
            aria-labelledby="devices-table-caption"
          >
            <table class="data-table">
              <caption id="devices-table-caption" class="sr-only">
                ${m}
              </caption>
              <thead>
                <tr>
                  ${M(e,"title",e.t("devices.col_device"))}
                  ${M(e,"model",e.t("devices.col_model"))}
                  ${M(e,"area",e.t("devices.col_area"))}
                  ${M(e,"group",e.t("devices.col_group"))}
                  ${M(e,"status",e.t("devices.col_status"))}
                  <th scope="col">
                    <span class="sr-only">${e.t("devices.col_actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                ${U(A,s=>s.subentry_id,s=>{let b=I(s),f=J(e,s,b),_=b==="update"?"update":b==="online"?"online":"",D=s.kind==="ble_tag"?s.ble_category==="phone"?e.t("devices.group_phone"):e.t("devices.group_ble_tag"):s.device_group==="custom"?e.t("common.custom"):s.device_group_name||e.t("common.unknown"),B=`/latter/devices/${encodeURIComponent(s.subentry_id)}`;return n`<tr @click=${y=>{if(!(y.defaultPrevented||y.button!==0||y.shiftKey||y.altKey||y.target?.closest?.("a, button, input, select"))&&!(typeof globalThis.getSelection=="function"&&String(globalThis.getSelection()?.toString()||"").trim()!=="")){if(y.metaKey||y.ctrlKey){globalThis.open?.(B,"_blank","noopener,noreferrer");return}e.switchSystemDevice(s.subentry_id)}}}>
                      <th scope="row" class="col-name">
                        <a href=${B} @click=${y=>{y.defaultPrevented||y.button!==0||y.metaKey||y.ctrlKey||y.shiftKey||y.altKey||(y.preventDefault(),y.stopPropagation(),e.switchSystemDevice(s.subentry_id))}}>${s.title}</a>
                      </th>
                      <td>${s.model_label||e.t("common.unknown")}</td>
                      <td>${s.area_label||e.t("common.unknown")}</td>
                      <td>${D}</td>
                      <td><span class="status-dot ${_}" aria-hidden="true"></span>${f}</td>
                      <td class="col-open"><span aria-hidden="true" class="col-open-chevron">›</span></td>
                    </tr>`})}
              </tbody>
            </table>
          </div>`:t.length?n`<p class="empty-state">
              ${$?e.t("devices.empty_search"):e.t("devices.empty_filtered")}
            </p>`:n`<div class="stack">
              <strong>${e.t("devices.empty_zero_title")}</strong>
              <p class="empty-state">${e.t("devices.empty_zero_body")}</p>
            </div>`})}
  </section>`}function te(e){let t=e.state?.session?.sites||[],a=e.scopeContext.site_id,i=t.length>0?t:[{id:a||"primary",name:"Primary",is_default:!0}],d=(e.state?.system_devices||[]).length,c=(o,u)=>{o.defaultPrevented||o.button!==0||o.metaKey||o.ctrlKey||o.shiftKey||o.altKey||(o.preventDefault(),e.setSiteScope(u,!0))};return n`<section id="view-sites_overview" class="view-section">
    ${L({id:"card-sites-console",title:e.t("view.sites_overview"),subtitle:e.t("sites.subtitle"),body:n`<div class="table-wrap" tabindex="0">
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
            ${i.map(o=>{let u=o.id===a,p=C(o.id,"/devices"),g=typeof o.device_count=="number"?K(o.device_count,e.hass,0):u?K(d,e.hass,0):"\u2014";return n`<tr
                data-site-id=${o.id}
                @click=${v=>{v.target?.closest("a, button")||e.setSiteScope(o.id,!0)}}
              >
                <th scope="row" class="col-name">
                  <a href=${p} @click=${v=>c(v,o.id)}>
                    ${o.name||o.id}
                  </a>
                </th>
                <td><code>${o.id}</code></td>
                <td>${g}</td>
                <td>
                  ${u?n`<span class="chip chip-primary">${e.t("sites.active_badge")}</span>`:l}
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
  </section>`}var ne={status:"idle",mod:null},re={status:"idle",mod:null};function V(e,t,a){return e.status!=="idle"||(e.status="loading",t().then(i=>{e.mod=i,e.status="ready",a.host.requestUpdate()}).catch(()=>{e.mod=null,e.status="error",a.host.requestUpdate()})),e}function se(e,t,a){return e.status==="error"?n`<div role="alert" class="alert alert-error">
      <div class="alert-body">
        <span>${a.t("shell.chunk_load_failed")}</span>
      </div>
      <div class="alert-actions">
        <button
          type="button"
          class="btn btn-secondary btn-compact"
          @click=${()=>{e.status="idle",V(e,t,a),a.host.requestUpdate()}}
        >
          ${a.t("shell.retry")}
        </button>
      </div>
    </div>`:n`<div class="loading-state" role="status" data-lazy-view-loading="1">
    ${a.t("shell.loading_view")}
  </div>`}function k(e,t){let a=()=>import("./latter-studio-chunk-system-views-5R3VKDY5.js"),i=V(re,a,t);return i.status==="ready"&&i.mod?i.mod.renderSystemBundleView(e,t):se(i,a,t)}function S(e,t){let a=()=>import("./latter-studio-chunk-device-views-UBMUVBWG.js"),i=V(ne,a,t);return i.status==="ready"&&i.mod?i.mod.renderDeviceBundleView(e,t):se(i,a,t)}function ie(e){if(e.currentScope==="sites"||e.currentViewId==="sites_overview")return te(e);if(e.currentScope==="system")switch(e.currentViewId){case"shared_entities":return k("system_shared",e);case"photos":return k("system_photos",e);case"remotes":return k("system_remotes",e);case"system_sync":return k("system_groups",e);case"area_tracking":return k("system_presence",e);case"system_tools":return k("system_tools",e);default:return k("system_overview",e)}let t=e.currentViewId;if(t==="discovered_devices")return S("devices_discovered",e);if(!e.deviceSelected||t==="select_device_prompt")return ee(e);switch(t){case"display":return S(e.deviceHasView("display")?"device_display":"device_overview",e);case"interface":return S(e.deviceHasView("interface")?"device_interface":"device_overview",e);case"audio_voice":return S(e.deviceHasView("audio_voice")?"device_audio":"device_overview",e);case"power":return S(e.deviceHasView("power")?"device_power":"device_overview",e);case"presence":return S(e.deviceHasView("presence")?"device_presence":"device_overview",e);case"system":return S(e.deviceHasView("system")?"device_system":"device_overview",e);default:return S("device_overview",e)}}var le=[{viewId:"system_overview",labelKey:"view.system_overview"},{viewId:"shared_entities",labelKey:"view.shared_entities"},{viewId:"photos",labelKey:"view.photos"},{viewId:"remotes",labelKey:"view.remotes"},{viewId:"system_sync",labelKey:"view.system_sync"},{viewId:"area_tracking",labelKey:"view.area_tracking"},{viewId:"system_tools",labelKey:"view.system_tools"}],ce=[{viewId:"dashboard",labelKey:"view.dashboard"},{viewId:"display",labelKey:"view.display",id:"nav-btn-display"},{viewId:"interface",labelKey:"view.interface",id:"nav-btn-interface"},{viewId:"audio_voice",labelKey:"view.audio_voice",id:"nav-btn-audio_voice"},{viewId:"power",labelKey:"view.power",id:"nav-btn-power"},{viewId:"presence",labelKey:"view.presence"},{viewId:"system",labelKey:"view.device_system"}],P=class extends H{static styles=Y;store;_narrow=!1;_dark=null;_showMenu=null;_route=null;_panel=null;_routeInitialized=!1;_lastRouteHeadingKey="";_lastLocaleSig="";_lastToastSeq=0;constructor(){super(),this.store=new Q(this),this.addController(this.store)}requestUpdate(t,a,i){super.requestUpdate(t,a,i),t===void 0&&this.store?.hasSubscribers&&this.store.notifySubscribers()}_upgradeProperty(t){if(Object.prototype.hasOwnProperty.call(this,t)){let a=this[t];delete this[t],this[t]=a}}connectedCallback(){this._upgradeProperty("hass"),this._upgradeProperty("narrow"),this._upgradeProperty("route"),this._upgradeProperty("panel"),this._routeInitialized?typeof globalThis.location?.pathname=="string"&&globalThis.location.pathname.startsWith("/latter")&&this._applyRoute({subscribe:!1}):(this._routeInitialized=!0,this._applyRoute({subscribe:!1})),super.connectedCallback()}disconnectedCallback(){this._lastToastSeq=0,super.disconnectedCallback()}_syncShowMenu(t){let a=this._narrow||t?.dockedSidebar==="always_hidden";this._showMenu!==a&&(this._showMenu=a,this.toggleAttribute("show-menu",a))}set hass(t){let a=!!t?.themes?.darkMode;this._dark!==a&&(this._dark=a,this.toggleAttribute("dark",a)),this._syncShowMenu(t);let i=t?.locale,d=`${i?.language??t?.language??""}|${i?.time_format??""}|${i?.number_format??""}|${i?.date_format??""}|${i?.first_weekday??""}|${i?.time_zone??""}|${t?.config?.time_zone??""}|${t?.config?.unit_system?.length??""}`,c=!!(this._lastLocaleSig&&this._lastLocaleSig!==d);this._lastLocaleSig=d,this.store.setHass(t),c&&this.requestUpdate()}get hass(){return this.store.hass}set narrow(t){let a=!!t;this._narrow!==a&&(this._narrow=a,this.toggleAttribute("narrow",a),this._syncShowMenu(this.store.hass))}get narrow(){return this._narrow}set panel(t){this._panel=t}get panel(){return this._panel}set route(t){let a=this._route?.path??null;this._route=t,this._routeInitialized&&t&&t.path!==a&&this._applyRoute()}get route(){return this._route}_applyRoute(t){this.store.applyRoute(this._route,t)}_href(t){return C(this.store.activeSiteId,t)}_onNavLinkClick(t,a){t.defaultPrevented||t.button!==0||t.metaKey||t.ctrlKey||t.shiftKey||t.altKey||(t.preventDefault(),a())}_onRootKeyDown(t){if(t.ctrlKey||t.metaKey||t.altKey||t.key==="Escape"||t.key==="Tab")return;let i=(typeof t.composedPath=="function"?t.composedPath():[])[0]??t.target;if(!i||typeof i.tagName!="string")return;let d=i.tagName.toUpperCase();(d==="INPUT"||d==="TEXTAREA"||d==="SELECT")&&t.stopPropagation()}_onMainFocusOut(t){let i=(typeof t.composedPath=="function"?t.composedPath():[])[0]??t.target;if(!i||typeof i.tagName!="string"||i.getAttribute("role")==="combobox")return;let d=i.tagName.toUpperCase();if(d==="TEXTAREA"){this.store.saves.flushAllPendingSettings();return}if(d==="INPUT"){let c=String(i.type||"text").toLowerCase();(c==="text"||c==="number"||c==="search"||c==="password"||c==="tel"||c==="url"||c==="email")&&this.store.saves.flushAllPendingSettings()}}updated(t){let a=this.renderRoot,i=a.getElementById("studio-toast"),d=this.store.toastSeq!==this._lastToastSeq;if(this._lastToastSeq=this.store.toastSeq,i&&typeof i.showPopover=="function")try{d&&i.matches(":popover-open")&&typeof i.hidePopover=="function"&&i.hidePopover(),i.matches(":popover-open")||i.showPopover()}catch{}let c=this.store.pageSubtitle?`${this.store.pageTitle} \u2014 ${this.store.pageSubtitle}`:this.store.pageTitle,o=c?`${c} \u2014 Latter Studio`:"Latter Studio";document.title!==o&&(document.title=o);let u=`${this.store.activeSiteId}|${this.store.currentScope}|${this.store.currentViewId}|${this.store.activeSubentryId}`;if(this._lastRouteHeadingKey&&this._lastRouteHeadingKey!==u){this.store.recordPoliteAnnouncementSilent(c);let p=a.activeElement,g=document.activeElement;(p&&(p.classList?.contains("nav-btn")||p.classList?.contains("nav-back-btn")||p.classList?.contains("scope-tab"))||!p&&(!g||g===document.body||g===this))&&!this.store.hasOpenModal&&a.getElementById("unified-page-title")?.focus?.({preventScroll:!0})}if(this._lastRouteHeadingKey=u,!this.store.hasOpenModal){let p=a.getElementById("studio-live-polite");p&&p.textContent!==this.store.politeAnnouncement&&(p.textContent=this.store.politeAnnouncement)}}_renderDeviceNav(){let t=this.store.activeSubentryId,a=encodeURIComponent(t),i=this.store.pageSubtitle||this.store.t("common.unknown"),d=this.store.state?.system_devices||[],c=ce.filter(o=>this.store.deviceHasView(o.viewId));return n`<nav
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
        ${d.length>1?n`<select
              id="nav-device-switcher"
              class="nav-device-switcher"
              aria-label=${this.store.t("nav.switch_device_aria")}
              .value=${w(t)}
              @change=${o=>{let u=o.currentTarget.value;u&&u!==this.store.activeSubentryId&&this.store.switchToSiblingDevice(u)}}
            >
              ${d.map(o=>n`<option value=${o.subentry_id} .selected=${w(o.subentry_id===t)}>
                  ${o.title||o.device_slug||o.subentry_id}
                </option>`)}
            </select>`:n`<div id="nav-selected-device-label" class="nav-device-title">${i}</div>`}
      </div>
      ${c.map(o=>{let u=this.store.currentViewId===o.viewId,p=N[o.viewId];return n`<a
          href=${this._href(`/devices/${a}/${p}`)}
          id=${o.id||l}
          data-view=${o.viewId}
          aria-current=${u?"page":l}
          @click=${g=>this._onNavLinkClick(g,()=>this.store.switchView(o.viewId))}
          class="nav-btn ${u?"active":""}"
        >
          <span>${this.store.t(o.labelKey)}</span>
        </a>`})}
    </nav>`}_renderSidebar(){let t=this.store.currentScope==="device",a=this.store.currentScope==="sites",i=this.store.currentScope==="system",d=this.store.state?.session?.sites||[],c=d.length>1||a,o=(this.store.state?.system_devices||[]).length,u=(this.store.state?.discovered_latter_devices||[]).length,p=!this.store.deviceSelected||this.store.currentViewId==="select_device_prompt"||this.store.currentViewId==="discovered_devices",g=t&&p&&this.store.currentViewId!=="discovered_devices",v=t&&this.store.currentViewId==="discovered_devices";return n`<aside class="sidebar">
      <nav aria-label=${this.store.t("nav.scope_label")} class="scope-tabs">
        <a
          id="tab-scope-device"
          href=${this._href("/devices")}
          aria-current=${t?"page":l}
          @click=${r=>this._onNavLinkClick(r,()=>this.store.openDevicesLanding())}
          class="scope-tab ${t?"active":""}"
        >
          ${this.store.t("nav.devices")}
        </a>
        ${c?n`<a
              id="tab-scope-sites"
              href="/latter/sites"
              aria-current=${a?"page":l}
              @click=${r=>this._onNavLinkClick(r,()=>this.store.setScope("sites"))}
              class="scope-tab ${a?"active":""}"
            >
              ${this.store.t("nav.sites")}
            </a>`:l}
        <a
          id="tab-scope-system"
          href=${this._href("/system/overview")}
          aria-current=${i?"page":l}
          @click=${r=>this._onNavLinkClick(r,()=>this.store.setScope("system"))}
          class="scope-tab ${i?"active":""}"
        >
          ${this.store.t("nav.system")}
        </a>
      </nav>

      ${a?n`<nav
            id="nav-scope-sites"
            aria-label=${this.store.t("nav.sites_pages_label")}
            class="nav-list"
          >
            <a
              href="/latter/sites"
              data-view="sites_overview"
              aria-current="page"
              @click=${r=>this._onNavLinkClick(r,()=>this.store.setScope("sites"))}
              class="nav-btn active"
            >
              <span>${this.store.t("view.sites_overview")}</span>
              <span class="nav-badge">${String(d.length||1)}</span>
            </a>
          </nav>`:i?n`<nav
              id="nav-scope-system"
              aria-label=${this.store.t("nav.system_pages_label")}
              class="nav-list"
            >
              ${le.map(r=>{let h=this.store.currentViewId===r.viewId,m=F[r.viewId];return n`<a
                  href=${this._href(`/system/${m}`)}
                  data-view=${r.viewId}
                  aria-current=${h?"page":l}
                  @click=${$=>this._onNavLinkClick($,()=>this.store.switchView(r.viewId))}
                  class="nav-btn ${h?"active":""}"
                >
                  <span>${this.store.t(r.labelKey)}</span>
                </a>`})}
            </nav>`:p?n`<nav
                id="nav-scope-devices-list"
                aria-label=${this.store.t("nav.devices_list_label")}
                class="nav-list"
              >
                <a
                  href=${this._href("/devices")}
                  data-view="select_device_prompt"
                  aria-current=${g?"page":l}
                  @click=${r=>this._onNavLinkClick(r,()=>this.store.openDevicesLanding())}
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
                  aria-current=${v?"page":l}
                  @click=${r=>this._onNavLinkClick(r,()=>this.store.openDiscoveredDevices())}
                  class="nav-btn ${v?"active":""}"
                >
                  <span>${this.store.t("nav.discovered")}</span>
                  ${u>0?n`<span id="nav-discovered-count" class="nav-badge">
                        ${String(u)}
                      </span>`:l}
                </a>
              </nav>`:this._renderDeviceNav()}
    </aside>`}render(){let t=this.store.state,a=this.store.accessRestricted,i=!a&&this.store.loading&&!t&&!this.store.loadError&&!this.store.studioRevMismatch,d=!i&&this.store.currentScope==="device"&&this.store.deviceSelected&&this.store.deviceLoading,c=this.store.currentScope==="device"&&this.store.deviceSelected&&this.store.currentViewId!=="select_device_prompt"&&this.store.currentViewId!=="discovered_devices"&&t?.subentry_id!==this.store.activeSubentryId,o=(t?.system_devices||[]).find(m=>m.subentry_id===this.store.activeSubentryId),u=this.store.can("devices.operate")&&this.store.currentScope==="device"&&this.store.deviceSelected&&!this.store.deviceLoading&&!c&&this.store.currentViewId!=="select_device_prompt"&&this.store.currentViewId!=="discovered_devices"&&o?.is_online!==!1&&!!(t?.live?.fw_update_available&&t?.live?.fw_update_entity),p=t?.session?.sites||[],g=!!t?.session&&!this.store.can("system.write")&&!this.store.can("devices.write"),v=this.store.pageSubtitle,r=this.store.confirmModal,h=this.store.hasOpenModal;return n`<div
      id="studio-root"
      @keydown=${m=>this._onRootKeyDown(m)}
      class="studio-root ${i?"is-loading":""}"
    >
      <a
        href="#main-content"
        ?inert=${h}
        class="skip-link"
        @click=${m=>{m.preventDefault();let $=this.renderRoot;($.getElementById("unified-page-title")??$.getElementById("main-content"))?.focus()}}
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

      <header ?inert=${h} class="latter-top-titlebar">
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
          ${p.length>1?n`<select
                id="hdr-site-select"
                aria-label=${this.store.t("shell.site_selector")}
                .value=${w(this.store.scopeContext.site_id)}
                @change=${m=>this.store.setSiteScope(m.currentTarget.value)}
              >
                ${p.map(m=>n`<option
                    value=${m.id}
                    .selected=${w(m.id===this.store.scopeContext.site_id)}
                  >
                    ${m.name}
                  </option>`)}
              </select>`:l}
          ${u?n`<button
                type="button"
                id="hdr-update-pill"
                @click=${()=>{this.store.entity.triggerHeaderFirmwareUpdate()}}
                class="btn btn-secondary btn-compact"
              >
                ${this.store.t("shell.install_update")}
              </button>`:l}
        </div>
      </header>

      ${g&&!a?n`<div id="studio-readonly-banner" role="status" class="alert alert-info">
            ${this.store.t("session.read_only_hint")}
          </div>`:l}

      ${a?n`<main id="main-content" tabindex="-1" class="main-area">
            <div class="content-wrap">
              <section id="studio-access-restricted" class="card">
                <div class="card-header">
                  <div class="card-heading">
                    <h1 id="unified-page-title" tabindex="-1" class="card-title">
                      ${this.store.t("shell.access_restricted_title")}
                    </h1>
                    <p class="card-subtitle">${this.store.t("shell.access_restricted_subtitle")}</p>
                  </div>
                </div>
                <div class="card-content stack">
                  <p>${this.store.t("shell.access_restricted_body")}</p>
                  <div class="input-action-row">
                    <button
                      type="button"
                      id="btn-retry-studio-access"
                      @click=${()=>{this.store.refreshState()}}
                      class="btn btn-secondary"
                    >
                      ${this.store.t("shell.check_access_again")}
                    </button>
                  </div>
                </div>
              </section>
            </div>
          </main>`:n`<div ?inert=${h} class="app-shell">
        ${this._renderSidebar()}

        <main
          id="main-content"
          tabindex="-1"
          aria-busy=${i||d||c&&!this.store.loadError?"true":l}
          class="main-area"
          @focusin=${m=>this.store.onMainFocusIn(m)}
          @focusout=${m=>this._onMainFocusOut(m)}
        >
          <div class="content-wrap">
            <h1 id="unified-page-title" tabindex="-1" class="page-title">
              <span>${this.store.pageTitle}</span>
              ${v?n`<span class="page-subtitle">${v}</span>`:l}
            </h1>

            ${i?n`<div id="studio-loading" class="loading-state">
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

            ${d||c&&!this.store.loadError?n`<div id="studio-device-loading" class="loading-state">
                  ${this.store.t("shell.loading_device")}
                </div>`:t&&!c?ie(this.store):l}
          </div>
        </main>
      </div>`}

      ${X(this.store)}
      ${j({id:"latter-confirm-modal",open:r.open,title:r.title,consequence:r.consequence,blastRadiusCount:r.blastRadiusCount,blastRadiusLabel:r.blastRadiusLabel||void 0,confirmLabel:r.confirmLabel||this.store.t("action.confirm"),cancelLabel:r.cancelLabel||this.store.t("action.cancel"),danger:r.danger,busy:r.busy,errorMessage:this.store.modalError||void 0,politeText:this.store.politeAnnouncement,assertiveText:this.store.assertiveAnnouncement,confirmButtonId:"btn-confirm-modal-accept",onConfirm:()=>{this.store.runConfirmedAction()},onCancel:()=>this.store.closeConfirm(),onDownloadBackupFirst:r.onDownloadBackupFirst?()=>{r.onDownloadBackupFirst?.()}:null,overlay:this.store.localeOverlay})}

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
    </div>`}};customElements.get("latter-studio")||customElements.define("latter-studio",P);export{P as LatterStudio};
