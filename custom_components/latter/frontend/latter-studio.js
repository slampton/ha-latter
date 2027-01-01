// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{c as Y}from"./latter-studio-chunk-chunk-EN6HV6Q6.js";import{Ab as Q,Ca as K,Eb as L,Ha as q,O as n,Q as l,R as H,U as f,V as x,W as U,fb as E,hb as j,ma as N,na as F,ob as z,pb as O,qb as G,rb as W,vb as C,ya as k}from"./latter-studio-chunk-chunk-ZFMNRPD4.js";var T="idle",D=null;function ae(e){return!!(e.resetModal.open||e.addBleModal.open||e.colorWheelModal.open||e.saveGroupModal.open||e.appConfigModal.open||e.cameraConfigModal.open||e.shortcutModal.open||e.photoUploadModal.open||e.photoEditModal.open||e.mediaImportModal.open||e.photoPickerModal.open)}function oe(e){e.modalError="",e.resetModal={...e.resetModal,open:!1,busy:!1},e.addBleModal={...e.addBleModal,open:!1,busy:!1},e.saveGroupModal={...e.saveGroupModal,open:!1,busy:!1},e.colorWheelModal={...e.colorWheelModal,open:!1,busy:!1},e.appConfigModal={open:!1,app:null},e.cameraConfigModal={...e.cameraConfigModal,open:!1},e.shortcutModal={...e.shortcutModal,open:!1},e.photoUploadModal=z(),e.photoEditModal=O(),e.mediaImportModal=G(),e.photoPickerModal=W()}function X(e){return T==="ready"&&D?D.renderAllStudioDialogs(e):ae(e)?(T==="idle"&&(T="loading",import("./latter-studio-chunk-dialogs-bundle-3JRZGU6O.js").then(t=>{D=t,T="ready",e.host.requestUpdate()}).catch(()=>{D=null,T="idle",oe(e),e.showToast(e.t("shell.chunk_load_failed"),!0,void 0,{targetModal:!1}),e.host.requestUpdate()})),l):l}function M(e){return e.status_code||"offline"}function Z(e){return e==="update"?1:e==="offline"||e==="away"||e==="scanning"?2:3}function J(e,t,i){switch(i){case"online":return e.t("status.online");case"update":return e.t("status.update");case"away":return e.t("status.away");case"scanning":return e.t("status.scanning");case"offline":return t.status_label&&t.status_label.toLowerCase()==="sleeping"?e.t("status.sleeping"):e.t("status.offline");default:return t.status_label||e.t("common.unknown")}}function ee(e){let t=e.state?.system_devices||[],i=e.state?.device_groups||[],a=e.deviceCategoryFilter||"all",d=t.some(s=>s.kind==="ble_tag"&&s.ble_category==="phone"),p=t.some(s=>s.kind==="ble_tag"&&s.ble_category!=="phone"),o=t.some(s=>!!s.assigned_person),v=t.some(s=>M(s)==="update"),h=t.some(s=>s.kind!=="ble_tag"&&(!s.device_group||s.device_group==="custom")),y={id:"all",label:e.t("devices.all")},c=[y,{id:"online",label:e.t("devices.online")},{id:"roaming",label:e.t("devices.roaming")},{id:"stationary",label:e.t("devices.stationary")}];a==="native"&&c.push({id:"native",label:e.t("devices.latter_displays")}),a==="ble_tracked"&&c.push({id:"ble_tracked",label:e.t("devices.ble_tracked")}),(d||a==="phone")&&c.push({id:"phone",label:e.t("devices.phones")}),(p||a==="ble_tag")&&c.push({id:"ble_tag",label:e.t("devices.ble_tags")}),(o||a==="assigned_person")&&c.push({id:"assigned_person",label:e.t("devices.assigned_person")}),(v||a==="updates")&&c.push({id:"updates",label:e.t("devices.updates_available")});for(let s of i){if(!s||!s.id||s.id==="custom")continue;let m=`group:${s.id}`;(t.some(b=>b.kind!=="ble_tag"&&b.device_group===s.id)||a===m)&&c.push({id:m,label:e.t("devices.group_prefix",{name:q(s.name)})})}(h||a==="group:custom")&&c.push({id:"group:custom",label:e.t("devices.group_prefix",{name:e.t("common.custom")})});let u=c.find(s=>s.id===a)??y,r=u.id,$=u.label,I=(e.deviceSearchQuery||"").trim().toLowerCase(),A=t.filter(s=>{let m=s.kind==="ble_tag",g=m||!!s.is_roaming,b=!0;if(r==="online"?b=!!s.is_online:r==="native"?b=!!s.is_latter_native:r==="ble_tracked"?b=!!s.ble_tracked:r==="assigned_person"?b=!!s.assigned_person:r==="roaming"?b=g:r==="stationary"?b=!g:r==="phone"?b=m&&s.ble_category==="phone":r==="ble_tag"?b=m&&s.ble_category!=="phone":r==="updates"?b=M(s)==="update":r==="group:custom"?b=!m&&(!s.device_group||s.device_group==="custom"):r.startsWith("group:")&&(b=!m&&s.device_group===r.slice(6)),!b)return!1;if(!I)return!0;let R=M(s);return[s.title,s.model_label,s.area_label,s.device_group_name,s.assigned_person,J(e,s,R)].filter(Boolean).join(" ").toLowerCase().includes(I)}).toSorted((s,m)=>{let g=0;return e.deviceSortField==="status"?(g=Z(M(s))-Z(M(m)),g===0&&(g=k(s.title||"",m.title||"",e.hass))):e.deviceSortField==="model"?g=k(s.model_label||"",m.model_label||"",e.hass):e.deviceSortField==="area"?g=k(s.area_label||"",m.area_label||"",e.hass):e.deviceSortField==="group"?g=k(s.device_group_name||"",m.device_group_name||"",e.hass):g=k(s.title||"",m.title||"",e.hass),e.deviceSortAsc?g:-g});return n`<section id="view-select_device_prompt">
    ${L({title:$,headerActions:t.length?n`<search class="devices-search">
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
              .value=${f(r)}
              @change=${s=>{e.deviceCategoryFilter=s.currentTarget.value||"all",e.host.requestUpdate()}}
            >
              ${c.map(s=>n`<option value=${s.id} .selected=${f(s.id===r)}>${s.label}</option>`)}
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
                ${$}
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
                ${U(A,s=>s.subentry_id,s=>{let m=M(s),g=J(e,s,m),b=m==="update"?"update":m==="online"?"online":"",R=s.kind==="ble_tag"?s.ble_category==="phone"?e.t("devices.group_phone"):e.t("devices.group_ble_tag"):s.device_group==="custom"?e.t("common.custom"):s.device_group_name||e.t("common.unknown"),B=`/latter/devices/${encodeURIComponent(s.subentry_id)}`;return n`<tr @click=${_=>{if(!(_.defaultPrevented||_.button!==0||_.shiftKey||_.altKey||_.target?.closest?.("a, button, input, select"))&&!(typeof globalThis.getSelection=="function"&&String(globalThis.getSelection()?.toString()||"").trim()!=="")){if(_.metaKey||_.ctrlKey){globalThis.open?.(B,"_blank","noopener,noreferrer");return}e.switchSystemDevice(s.subentry_id)}}}>
                      <th scope="row" class="col-name">
                        <a href=${B} @click=${_=>{_.defaultPrevented||_.button!==0||_.metaKey||_.ctrlKey||_.shiftKey||_.altKey||(_.preventDefault(),_.stopPropagation(),e.switchSystemDevice(s.subentry_id))}}>${s.title}</a>
                      </th>
                      <td>${s.model_label||e.t("common.unknown")}</td>
                      <td>${s.area_label||e.t("common.unknown")}</td>
                      <td>${R}</td>
                      <td><span class="status-dot ${b}" aria-hidden="true"></span>${g}</td>
                      <td class="col-open"><span aria-hidden="true" class="col-open-chevron">›</span></td>
                    </tr>`})}
              </tbody>
            </table>
          </div>`:t.length?n`<p class="empty-state">
              ${I?e.t("devices.empty_search"):e.t("devices.empty_filtered")}
            </p>`:n`<div class="stack">
              <strong>${e.t("devices.empty_zero_title")}</strong>
              <p class="empty-state">${e.t("devices.empty_zero_body")}</p>
            </div>`})}
  </section>`}function te(e){let t=e.state?.session?.sites||[],i=e.scopeContext.site_id,a=t.length>0?t:[{id:i||"primary",name:"Primary",is_default:!0}],d=(e.state?.system_devices||[]).length,p=(o,v)=>{o.defaultPrevented||o.button!==0||o.metaKey||o.ctrlKey||o.shiftKey||o.altKey||(o.preventDefault(),e.setSiteScope(v,!0))};return n`<section id="view-sites_overview" class="view-section">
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
            ${a.map(o=>{let v=o.id===i,h=C(o.id,"/devices"),y=typeof o.device_count=="number"?K(o.device_count,e.hass,0):v?K(d,e.hass,0):"\u2014";return n`<tr
                data-site-id=${o.id}
                @click=${c=>{c.target?.closest("a, button")||e.setSiteScope(o.id,!0)}}
              >
                <th scope="row" class="col-name">
                  <a href=${h} @click=${c=>p(c,o.id)}>
                    ${o.name||o.id}
                  </a>
                </th>
                <td><code>${o.id}</code></td>
                <td>${y}</td>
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
  </section>`}var ne={status:"idle",mod:null},re={status:"idle",mod:null};function V(e,t,i){return e.status!=="idle"||(e.status="loading",t().then(a=>{e.mod=a,e.status="ready",i.host.requestUpdate()}).catch(()=>{e.mod=null,e.status="error",i.host.requestUpdate()})),e}function se(e,t,i){return e.status==="error"?n`<div role="alert" class="alert alert-error">
      <div class="alert-body">
        <span>${i.t("shell.chunk_load_failed")}</span>
      </div>
      <div class="alert-actions">
        <button
          type="button"
          class="btn btn-secondary btn-compact"
          @click=${()=>{e.status="idle",V(e,t,i),i.host.requestUpdate()}}
        >
          ${i.t("shell.retry")}
        </button>
      </div>
    </div>`:n`<div class="loading-state" role="status" data-lazy-view-loading="1">
    ${i.t("shell.loading_view")}
  </div>`}function S(e,t){let i=()=>import("./latter-studio-chunk-system-views-7NEJD7TK.js"),a=V(re,i,t);return a.status==="ready"&&a.mod?a.mod.renderSystemBundleView(e,t):se(a,i,t)}function w(e,t){let i=()=>import("./latter-studio-chunk-device-views-SC6DVWJ6.js"),a=V(ne,i,t);return a.status==="ready"&&a.mod?a.mod.renderDeviceBundleView(e,t):se(a,i,t)}function ie(e){if(e.currentScope==="sites"||e.currentViewId==="sites_overview")return te(e);if(e.currentScope==="system")switch(e.currentViewId){case"shared_entities":return S("system_shared",e);case"photos":return S("system_photos",e);case"remotes":return S("system_remotes",e);case"system_sync":return S("system_groups",e);case"area_tracking":return S("system_presence",e);case"system_tools":return S("system_tools",e);default:return S("system_overview",e)}let t=e.currentViewId;if(t==="discovered_devices")return w("devices_discovered",e);if(!e.deviceSelected||t==="select_device_prompt")return ee(e);switch(t){case"display":return w(e.deviceHasView("display")?"device_display":"device_overview",e);case"interface":return w(e.deviceHasView("interface")?"device_interface":"device_overview",e);case"audio_voice":return w(e.deviceHasView("audio_voice")?"device_audio":"device_overview",e);case"power":return w(e.deviceHasView("power")?"device_power":"device_overview",e);case"presence":return w(e.deviceHasView("presence")?"device_presence":"device_overview",e);case"system":return w(e.deviceHasView("system")?"device_system":"device_overview",e);default:return w("device_overview",e)}}var le=[{viewId:"system_overview",labelKey:"view.system_overview"},{viewId:"shared_entities",labelKey:"view.shared_entities"},{viewId:"photos",labelKey:"view.photos"},{viewId:"remotes",labelKey:"view.remotes"},{viewId:"system_sync",labelKey:"view.system_sync"},{viewId:"area_tracking",labelKey:"view.area_tracking"},{viewId:"system_tools",labelKey:"view.system_tools"}],ce=[{viewId:"dashboard",labelKey:"view.dashboard"},{viewId:"display",labelKey:"view.display",id:"nav-btn-display"},{viewId:"interface",labelKey:"view.interface",id:"nav-btn-interface"},{viewId:"audio_voice",labelKey:"view.audio_voice",id:"nav-btn-audio_voice"},{viewId:"power",labelKey:"view.power",id:"nav-btn-power"},{viewId:"presence",labelKey:"view.presence"},{viewId:"system",labelKey:"view.device_system"}],P=class extends H{static styles=Y;store;_narrow=!1;_dark=null;_showMenu=null;_route=null;_panel=null;_routeInitialized=!1;_lastRouteHeadingKey="";_lastLocaleSig="";_lastToastSeq=0;constructor(){super(),this.store=new Q(this),this.addController(this.store)}requestUpdate(t,i,a){super.requestUpdate(t,i,a),t===void 0&&this.store?.hasSubscribers&&this.store.notifySubscribers()}_upgradeProperty(t){if(Object.prototype.hasOwnProperty.call(this,t)){let i=this[t];delete this[t],this[t]=i}}connectedCallback(){this._upgradeProperty("hass"),this._upgradeProperty("narrow"),this._upgradeProperty("route"),this._upgradeProperty("panel"),this._routeInitialized?typeof globalThis.location?.pathname=="string"&&globalThis.location.pathname.startsWith("/latter")&&this._applyRoute({subscribe:!1}):(this._routeInitialized=!0,this._applyRoute({subscribe:!1})),super.connectedCallback()}disconnectedCallback(){this._lastToastSeq=0,super.disconnectedCallback()}_syncShowMenu(t){let i=this._narrow||t?.dockedSidebar==="always_hidden";this._showMenu!==i&&(this._showMenu=i,this.toggleAttribute("show-menu",i))}set hass(t){let i=!!t?.themes?.darkMode;this._dark!==i&&(this._dark=i,this.toggleAttribute("dark",i)),this._syncShowMenu(t);let a=t?.locale,d=`${a?.language??t?.language??""}|${a?.time_format??""}|${a?.number_format??""}|${a?.date_format??""}|${a?.first_weekday??""}|${a?.time_zone??""}|${t?.config?.time_zone??""}|${t?.config?.unit_system?.length??""}`,p=!!(this._lastLocaleSig&&this._lastLocaleSig!==d);this._lastLocaleSig=d,this.store.setHass(t),p&&this.requestUpdate()}get hass(){return this.store.hass}set narrow(t){let i=!!t;this._narrow!==i&&(this._narrow=i,this.toggleAttribute("narrow",i),this._syncShowMenu(this.store.hass))}get narrow(){return this._narrow}set panel(t){this._panel=t}get panel(){return this._panel}set route(t){let i=this._route?.path??null;this._route=t,this._routeInitialized&&t&&t.path!==i&&this._applyRoute()}get route(){return this._route}_applyRoute(t){this.store.applyRoute(this._route,t)}_href(t){return C(this.store.activeSiteId,t)}_onNavLinkClick(t,i){t.defaultPrevented||t.button!==0||t.metaKey||t.ctrlKey||t.shiftKey||t.altKey||(t.preventDefault(),i())}_onRootKeyDown(t){if(t.ctrlKey||t.metaKey||t.altKey||t.key==="Escape"||t.key==="Tab")return;let a=(typeof t.composedPath=="function"?t.composedPath():[])[0]??t.target;if(!a||typeof a.tagName!="string")return;let d=a.tagName.toUpperCase();(d==="INPUT"||d==="TEXTAREA"||d==="SELECT")&&t.stopPropagation()}_onMainFocusOut(t){let a=(typeof t.composedPath=="function"?t.composedPath():[])[0]??t.target;if(!a||typeof a.tagName!="string"||a.getAttribute("role")==="combobox")return;let d=a.tagName.toUpperCase();if(d==="TEXTAREA"){this.store.saves.flushAllPendingSettings();return}if(d==="INPUT"){let p=String(a.type||"text").toLowerCase();(p==="text"||p==="number"||p==="search"||p==="password"||p==="tel"||p==="url"||p==="email")&&this.store.saves.flushAllPendingSettings()}}updated(t){let i=this.renderRoot,a=i.getElementById("studio-toast"),d=this.store.toastSeq!==this._lastToastSeq;if(this._lastToastSeq=this.store.toastSeq,a&&typeof a.showPopover=="function")try{d&&a.matches(":popover-open")&&typeof a.hidePopover=="function"&&a.hidePopover(),a.matches(":popover-open")||a.showPopover()}catch{}let p=this.store.pageSubtitle?`${this.store.pageTitle} \u2014 ${this.store.pageSubtitle}`:this.store.pageTitle,o=p?`${p} \u2014 Latter Studio`:"Latter Studio";document.title!==o&&(document.title=o);let v=`${this.store.activeSiteId}|${this.store.currentScope}|${this.store.currentViewId}|${this.store.activeSubentryId}`;if(this._lastRouteHeadingKey&&this._lastRouteHeadingKey!==v){this.store.recordPoliteAnnouncementSilent(p);let h=i.activeElement,y=document.activeElement;(h&&(h.classList?.contains("nav-btn")||h.classList?.contains("nav-back-btn")||h.classList?.contains("scope-tab"))||!h&&(!y||y===document.body||y===this))&&!this.store.hasOpenModal&&i.getElementById("unified-page-title")?.focus?.({preventScroll:!0})}if(this._lastRouteHeadingKey=v,!this.store.hasOpenModal){let h=i.getElementById("studio-live-polite");h&&h.textContent!==this.store.politeAnnouncement&&(h.textContent=this.store.politeAnnouncement)}}_renderDeviceNav(){let t=this.store.activeSubentryId,i=encodeURIComponent(t),a=this.store.pageSubtitle||this.store.t("common.unknown"),d=this.store.state?.system_devices||[],p=ce.filter(o=>this.store.deviceHasView(o.viewId));return n`<nav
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
              .value=${f(t)}
              @change=${o=>{let v=o.currentTarget.value;v&&v!==this.store.activeSubentryId&&this.store.switchToSiblingDevice(v)}}
            >
              ${d.map(o=>n`<option value=${o.subentry_id} .selected=${f(o.subentry_id===t)}>
                  ${o.title||o.device_slug||o.subentry_id}
                </option>`)}
            </select>`:n`<div id="nav-selected-device-label" class="nav-device-title">${a}</div>`}
      </div>
      ${p.map(o=>{let v=this.store.currentViewId===o.viewId,h=N[o.viewId];return n`<a
          href=${this._href(`/devices/${i}/${h}`)}
          id=${o.id||l}
          data-view=${o.viewId}
          aria-current=${v?"page":l}
          @click=${y=>this._onNavLinkClick(y,()=>this.store.switchView(o.viewId))}
          class="nav-btn ${v?"active":""}"
        >
          <span>${this.store.t(o.labelKey)}</span>
        </a>`})}
    </nav>`}_renderSidebar(){let t=this.store.currentScope==="device",i=this.store.currentScope==="sites",a=this.store.currentScope==="system",d=this.store.state?.session?.sites||[],p=d.length>1||i,o=(this.store.state?.system_devices||[]).length,v=(this.store.state?.discovered_latter_devices||[]).length,h=!this.store.deviceSelected||this.store.currentViewId==="select_device_prompt"||this.store.currentViewId==="discovered_devices",y=t&&h&&this.store.currentViewId!=="discovered_devices",c=t&&this.store.currentViewId==="discovered_devices";return n`<aside class="sidebar">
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
              aria-current=${i?"page":l}
              @click=${u=>this._onNavLinkClick(u,()=>this.store.setScope("sites"))}
              class="scope-tab ${i?"active":""}"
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

      ${i?n`<nav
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
              <span class="nav-badge">${String(d.length||1)}</span>
            </a>
          </nav>`:a?n`<nav
              id="nav-scope-system"
              aria-label=${this.store.t("nav.system_pages_label")}
              class="nav-list"
            >
              ${le.map(u=>{let r=this.store.currentViewId===u.viewId,$=F[u.viewId];return n`<a
                  href=${this._href(`/system/${$}`)}
                  data-view=${u.viewId}
                  aria-current=${r?"page":l}
                  @click=${I=>this._onNavLinkClick(I,()=>this.store.switchView(u.viewId))}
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
                  aria-current=${y?"page":l}
                  @click=${u=>this._onNavLinkClick(u,()=>this.store.openDevicesLanding())}
                  class="nav-btn ${y?"active":""}"
                >
                  <span>${this.store.t("nav.managed")}</span>
                  <span id="nav-system-count" class="nav-badge">
                    ${this.store.state?String(o):this.store.t("common.unknown")}
                  </span>
                </a>
                <a
                  href=${this._href("/devices/discovered")}
                  data-view="discovered_devices"
                  aria-current=${c?"page":l}
                  @click=${u=>this._onNavLinkClick(u,()=>this.store.openDiscoveredDevices())}
                  class="nav-btn ${c?"active":""}"
                >
                  <span>${this.store.t("nav.discovered")}</span>
                  ${v>0?n`<span id="nav-discovered-count" class="nav-badge">
                        ${String(v)}
                      </span>`:l}
                </a>
              </nav>`:this._renderDeviceNav()}
    </aside>`}render(){let t=this.store.state,i=this.store.loading&&!t&&!this.store.loadError&&!this.store.studioRevMismatch,a=!i&&this.store.currentScope==="device"&&this.store.deviceSelected&&this.store.deviceLoading,d=this.store.currentScope==="device"&&this.store.deviceSelected&&this.store.currentViewId!=="select_device_prompt"&&this.store.currentViewId!=="discovered_devices"&&t?.subentry_id!==this.store.activeSubentryId,p=(t?.system_devices||[]).find(r=>r.subentry_id===this.store.activeSubentryId),o=this.store.can("devices.operate")&&this.store.currentScope==="device"&&this.store.deviceSelected&&!this.store.deviceLoading&&!d&&this.store.currentViewId!=="select_device_prompt"&&this.store.currentViewId!=="discovered_devices"&&p?.is_online!==!1&&!!(t?.live?.fw_update_available&&t?.live?.fw_update_entity),v=t?.session?.sites||[],h=!!t?.session&&!this.store.can("system.write")&&!this.store.can("devices.write"),y=this.store.pageSubtitle,c=this.store.confirmModal,u=this.store.hasOpenModal;return n`<div
      id="studio-root"
      @keydown=${r=>this._onRootKeyDown(r)}
      class="studio-root ${i?"is-loading":""}"
    >
      <a
        href="#main-content"
        ?inert=${u}
        class="skip-link"
        @click=${r=>{r.preventDefault();let $=this.renderRoot;($.getElementById("unified-page-title")??$.getElementById("main-content"))?.focus()}}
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
                .value=${f(this.store.scopeContext.site_id)}
                @change=${r=>this.store.setSiteScope(r.currentTarget.value)}
              >
                ${v.map(r=>n`<option
                    value=${r.id}
                    .selected=${f(r.id===this.store.scopeContext.site_id)}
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
          aria-busy=${i||a||d&&!this.store.loadError?"true":l}
          class="main-area"
          @focusin=${r=>this.store.onMainFocusIn(r)}
          @focusout=${r=>this._onMainFocusOut(r)}
        >
          <div class="content-wrap">
            <h1 id="unified-page-title" tabindex="-1" class="page-title">
              <span>${this.store.pageTitle}</span>
              ${y?n`<span class="page-subtitle">${y}</span>`:l}
            </h1>

            ${i?n`<div id="studio-loading" class="loading-state">
                  ${this.store.t("shell.loading")}
                </div>`:l}

            ${(!t||d)&&this.store.loadError?n`<div id="studio-load-error" role="alert" class="alert alert-error">
                  <span id="studio-load-error-text">${this.store.loadError}</span>
                  <button
                    type="button"
                    @click=${()=>{this.store.refreshState()}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${this.store.t("shell.retry")}
                  </button>
                </div>`:l}

            ${a||d&&!this.store.loadError?n`<div id="studio-device-loading" class="loading-state">
                  ${this.store.t("shell.loading_device")}
                </div>`:t&&!d?ie(this.store):l}
          </div>
        </main>
      </div>

      ${X(this.store)}
      ${j({id:"latter-confirm-modal",open:c.open,title:c.title,consequence:c.consequence,blastRadiusCount:c.blastRadiusCount,blastRadiusLabel:c.blastRadiusLabel||void 0,confirmLabel:c.confirmLabel||this.store.t("action.confirm"),cancelLabel:c.cancelLabel||this.store.t("action.cancel"),danger:c.danger,busy:c.busy,errorMessage:this.store.modalError||void 0,politeText:this.store.politeAnnouncement,assertiveText:this.store.assertiveAnnouncement,confirmButtonId:"btn-confirm-modal-accept",onConfirm:()=>{this.store.runConfirmedAction()},onCancel:()=>this.store.closeConfirm(),onDownloadBackupFirst:c.onDownloadBackupFirst?()=>{c.onDownloadBackupFirst?.()}:null,overlay:this.store.localeOverlay})}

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
