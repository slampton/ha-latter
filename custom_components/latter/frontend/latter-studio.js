// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as ie}from"./latter-studio-chunk-chunk-PQ3RFTSL.js";import{a as W,b as J}from"./latter-studio-chunk-chunk-FH3XYC43.js";import{a as j,b as Y,c as G,s as Z,t as ee,u as te,v as oe}from"./latter-studio-chunk-chunk-QZFC6OT2.js";import{e as Q,x as X}from"./latter-studio-chunk-chunk-73ZRGB34.js";import{a as B,b as n,d,e as x,i as $,j as z,k as U,w as E}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ha as N,ga as F,ha as q,xa as k}from"./latter-studio-chunk-chunk-PO635SOY.js";var R={status:"idle",mod:null},P={status:"idle",mod:null},I={status:"idle",mod:null},A={status:"idle",mod:null},K={status:"idle",mod:null},H={status:"idle",mod:null},ne={status:"idle",mod:null},re={status:"idle",mod:null};function le(){return[A.status==="ready",I.status==="ready",R.status==="ready",P.status==="ready",K.status==="ready",H.status==="ready",ne.status==="ready",re.status==="ready"].map(e=>e?"1":"0").join("")}function M(e,t,i,s){return e.status==="ready"?e.mod:(e.status==="loading"||(e.status="loading",t().then(r=>{e.mod=r,e.status="ready",i.host.requestUpdate()}).catch(()=>{e.mod=null,e.status="idle",s(),i.showToast(i.t("shell.chunk_load_failed"),!0,void 0,{targetModal:!1}),i.host.requestUpdate()})),null)}var se=new WeakMap;function fe(e){let t=se.get(e);return t||(t=[],se.set(e,t)),t}function _e(e){let t=e.activeElement??(typeof document<"u"?document.activeElement:null);for(;t&&t.shadowRoot?.activeElement;)t=t.shadowRoot.activeElement;return typeof HTMLElement>"u"||!(t instanceof HTMLElement)||typeof document<"u"&&(t===document.body||t===document.documentElement)||t===e.host?null:t}function ae(e){if(!(!e||!e.isConnected||typeof e.focus!="function")&&!("disabled"in e&&e.disabled))try{e.focus({preventScroll:!0})}catch{e.focus()}}function de(e,t,i){if(i?.syncOpenStates!==!1){let s=!!t.confirmModal.open,r=[["latter-confirm-modal",s],["latter-reset-modal",t.resetModal.open],["latter-add-dev-modal",t.addBleModal.open],["latter-cw-modal",t.colorWheelModal.open],["latter-save-group-modal",t.saveGroupModal.open],["latter-app-config-modal",t.appConfigModal.open],["latter-camera-config-modal",t.cameraConfigModal.open],["latter-media-import-modal",t.mediaImportModal.open],["latter-photo-picker-modal",t.photoPickerModal.open]],c=[...r,["latter-shortcut-modal",t.shortcutModal.open],["latter-photo-upload-modal",t.photoUploadModal.open],["latter-photo-edit-modal",t.photoEditModal.open]],l=null;for(let[p,a]of c)if(s?p==="latter-confirm-modal":a){l=p;break}let v=fe(e),m=_e(e),y=null,u=null;if(l!==null){let p=v.findIndex(a=>a.id===l);p>=0?p<v.length-1&&(y=v[p+1]?.opener?.deref()??null,u=l,v.length=p+1):v.push({id:l,opener:m&&typeof WeakRef=="function"?new WeakRef(m):null})}else v.length>0&&(y=v[0]?.opener?.deref()??null,v.length=0);for(let[p,a]of r){if(s?p==="latter-confirm-modal":a)continue;let h=e.getElementById(p);if(h&&h.open&&typeof h.close=="function"){a&&s&&(h.dataset.suspendedByConfirm="1");try{h.close()}catch{h.removeAttribute("open")}}}for(let[p,a]of r){if(!(s?p==="latter-confirm-modal":a))continue;let h=e.getElementById(p);if(h&&!h.open&&typeof h.showModal=="function"){h.dataset?.suspendedByConfirm&&delete h.dataset.suspendedByConfirm;try{h.showModal()}catch{h.setAttribute("open","")}}}if(y&&y.isConnected)if(u){let p=e.getElementById(u);p&&p.open&&p.contains(y)&&ae(y)}else y.closest?.("dialog")||ae(y)}t.colorWheelModal.open&&I.mod&&I.mod.syncColorWheelCanvas(e,t)}function ce(e){let i=e.resetModal.open||e.addBleModal.open||e.saveGroupModal.open?M(A,()=>import("./latter-studio-chunk-device-modals-2WXH73KQ.js"),e,()=>{e.resetModal.open&&e.tools.closeResetDeviceModal(),e.addBleModal.open&&e.tools.closeAddBleModal(),e.saveGroupModal.open&&e.groups.closeSaveGroupModal()}):A.mod,s=e.colorWheelModal.open?M(I,()=>import("./latter-studio-chunk-color-wheel-R5QREENU.js"),e,()=>e.tools.closeColorWheelModal()):I.mod,r=e.appConfigModal.open?M(R,()=>import("./latter-studio-chunk-app-config-HXWC2T46.js"),e,()=>e.entity.closeAppConfigModal()):R.mod,c=e.cameraConfigModal.open?M(P,()=>import("./latter-studio-chunk-camera-config-modal-IFZA52GE.js"),e,()=>{e.modalError="",e.cameraConfigModal={...e.cameraConfigModal,open:!1}}):P.mod,l=e.mediaImportModal.open?M(K,()=>import("./latter-studio-chunk-media-import-modal-FJVFSDYF.js"),e,()=>e.entity.closeMediaImportModal()):K.mod,v=e.photoPickerModal.open?M(H,()=>import("./latter-studio-chunk-photo-picker-modal-RLB3CV3C.js"),e,()=>e.entity.closePhotoPickerModal()):H.mod;return e.shortcutModal.open&&M(re,()=>import("./latter-studio-chunk-latter-shortcut-modal-FXWBZIFH.js").then(()=>!0),e,()=>e.entity.closeShortcutModal()),(e.photoUploadModal.open||e.photoEditModal.open)&&M(ne,()=>import("./latter-studio-chunk-latter-photo-dialogs-QD2D5E5A.js").then(()=>!0),e,()=>{e.photoUploadModal.open&&e.entity.closePhotoUploadModal(),e.photoEditModal.open&&e.entity.closePhotoEditModal()}),n`
    ${i?i.renderResetDeviceDialog(e):d}
    ${i?i.renderAddBleDialog(e):d}
    ${s?s.renderColorWheelDialog(e):d}
    ${i?i.renderSaveGroupDialog(e):d}
    ${r?r.renderAppConfigDialog(e):d}
    ${c?c.renderCameraConfigDialog(e):d}
    ${e.shortcutModal.open?n`<latter-shortcut-modal .store=${e}></latter-shortcut-modal>`:d}
    ${e.photoUploadModal.open?n`<latter-photo-upload-dialog .store=${e}></latter-photo-upload-dialog>`:d}
    ${e.photoEditModal.open?n`<latter-photo-edit-dialog .store=${e}></latter-photo-edit-dialog>`:d}
    ${l?l.renderMediaImportDialog(e):d}
    ${v?v.renderPhotoPickerDialog(e):d}
  `}var ue=B`
  ${Y}
  ${ie}
  ${ee}
  ${j}
  ${te}
  ${oe}
  ${G}
`;function C(e){return e.status_code||"offline"}function pe(e){return e==="update"?1:e==="offline"||e==="away"||e==="scanning"?2:3}function ve(e,t,i){switch(i){case"online":return e.t("status.online");case"update":return e.t("status.update");case"away":return e.t("status.away");case"scanning":return e.t("status.scanning");case"offline":return t.status_label&&t.status_label.toLowerCase()==="sleeping"?e.t("status.sleeping"):e.t("status.offline");default:return t.status_label||e.t("common.unknown")}}function he(e){let t=e.state?.system_devices||[],i=e.state?.device_groups||[],s=e.deviceCategoryFilter||"all",r=t.some(o=>o.kind==="ble_tag"&&o.ble_category==="phone"),c=t.some(o=>o.kind==="ble_tag"&&o.ble_category!=="phone"),l=t.some(o=>!!o.assigned_person),v=t.some(o=>C(o)==="update"),m=t.some(o=>o.kind!=="ble_tag"&&(!o.device_group||o.device_group==="custom")),y={id:"all",label:e.t("devices.all")},u=[y,{id:"online",label:e.t("devices.online")},{id:"roaming",label:e.t("devices.roaming")},{id:"stationary",label:e.t("devices.stationary")}];s==="native"&&u.push({id:"native",label:e.t("devices.latter_displays")}),s==="ble_tracked"&&u.push({id:"ble_tracked",label:e.t("devices.ble_tracked")}),(r||s==="phone")&&u.push({id:"phone",label:e.t("devices.phones")}),(c||s==="ble_tag")&&u.push({id:"ble_tag",label:e.t("devices.ble_tags")}),(l||s==="assigned_person")&&u.push({id:"assigned_person",label:e.t("devices.assigned_person")}),(v||s==="updates")&&u.push({id:"updates",label:e.t("devices.updates_available")});for(let o of i){if(!o||!o.id||o.id==="custom")continue;let g=`group:${o.id}`;(t.some(_=>_.kind!=="ble_tag"&&_.device_group===o.id)||s===g)&&u.push({id:g,label:e.t("devices.group_prefix",{name:N(o.name)})})}(m||s==="group:custom")&&u.push({id:"group:custom",label:e.t("devices.group_prefix",{name:e.t("common.custom")})});let p=u.find(o=>o.id===s)??y,a=p.id,f=p.label,h=(e.deviceSearchQuery||"").trim().toLowerCase(),T=t.filter(o=>{let g=o.kind==="ble_tag",w=g||!!o.is_roaming,_=!0;if(a==="online"?_=!!o.is_online:a==="native"?_=!!o.is_latter_native:a==="ble_tracked"?_=!!o.ble_tracked:a==="assigned_person"?_=!!o.assigned_person:a==="roaming"?_=w:a==="stationary"?_=!w:a==="phone"?_=g&&o.ble_category==="phone":a==="ble_tag"?_=g&&o.ble_category!=="phone":a==="updates"?_=C(o)==="update":a==="group:custom"?_=!g&&(!o.device_group||o.device_group==="custom"):a.startsWith("group:")&&(_=!g&&o.device_group===a.slice(6)),!_)return!1;if(!h)return!0;let D=C(o);return[o.title,o.model_label,o.area_label,o.device_group_name,o.assigned_person,ve(e,o,D)].filter(Boolean).join(" ").toLowerCase().includes(h)}).toSorted((o,g)=>{let w=0;return e.deviceSortField==="status"?(w=pe(C(o))-pe(C(g)),w===0&&(w=k(o.title||"",g.title||"",e.hass))):e.deviceSortField==="model"?w=k(o.model_label||"",g.model_label||"",e.hass):e.deviceSortField==="area"?w=k(o.area_label||"",g.area_label||"",e.hass):e.deviceSortField==="group"?w=k(o.device_group_name||"",g.device_group_name||"",e.hass):w=k(o.title||"",g.title||"",e.hass),e.deviceSortAsc?w:-w});return n`<section id="view-select_device_prompt">
    ${J({title:f,headerActions:t.length?n`<search class="devices-search">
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
              @input=${o=>{e.deviceSearchQuery=o.currentTarget.value,e.host.requestUpdate()}}
            />
            ${e.deviceSearchQuery?n`<button
                  type="button"
                  id="device-search-clear"
                  aria-label=${e.t("devices.search_clear")}
                  @click=${()=>{e.deviceSearchQuery="",e.host.requestUpdate()}}
                  class="btn btn-text btn-compact"
                >
                  ${e.t("devices.search_clear")}
                </button>`:d}
            <select
              id="device-category-filter"
              aria-label=${e.t("devices.filter_aria")}
              .value=${$(a)}
              @change=${o=>{e.deviceCategoryFilter=o.currentTarget.value||"all",e.host.requestUpdate()}}
            >
              ${u.map(o=>n`<option value=${o.id} .selected=${$(o.id===a)}>${o.label}</option>`)}
            </select>
          </search>`:d,footerActions:t.length?d:n`<button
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
            </button>`,body:T.length?n`<div
            class="table-wrap"
            tabindex="0"
            role="region"
            aria-labelledby="devices-table-caption"
          >
            <table class="data-table">
              <caption id="devices-table-caption" class="sr-only">
                ${f}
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
                ${U(T,o=>o.subentry_id,o=>{let g=C(o),w=ve(e,o,g),_=g==="update"?"update":g==="online"?"online":"",D=o.kind==="ble_tag"?o.ble_category==="phone"?e.t("devices.group_phone"):e.t("devices.group_ble_tag"):o.device_group==="custom"?e.t("common.custom"):o.device_group_name||e.t("common.unknown"),V=`/latter/devices/${encodeURIComponent(o.subentry_id)}`;return n`<tr @click=${b=>{if(!(b.defaultPrevented||b.button!==0||b.shiftKey||b.altKey||b.target?.closest?.("a, button, input, select"))&&!(typeof globalThis.getSelection=="function"&&String(globalThis.getSelection()?.toString()||"").trim()!=="")){if(b.metaKey||b.ctrlKey){globalThis.open?.(V,"_blank","noopener,noreferrer");return}e.switchSystemDevice(o.subentry_id)}}}>
                      <th scope="row" class="col-name">
                        <a href=${V} @click=${b=>{b.defaultPrevented||b.button!==0||b.metaKey||b.ctrlKey||b.shiftKey||b.altKey||(b.preventDefault(),b.stopPropagation(),e.switchSystemDevice(o.subentry_id))}}>${o.title}</a>
                      </th>
                      <td>${o.model_label||e.t("common.unknown")}</td>
                      <td>${o.area_label||e.t("common.unknown")}</td>
                      <td>${D}</td>
                      <td><span class="status-dot ${_}" aria-hidden="true"></span>${w}</td>
                      <td class="col-open"><span aria-hidden="true" class="col-open-chevron">›</span></td>
                    </tr>`})}
              </tbody>
            </table>
          </div>`:t.length?n`<p class="empty-state">
              ${h?e.t("devices.empty_search"):e.t("devices.empty_filtered")}
            </p>`:n`<div class="stack">
              <strong>${e.t("devices.empty_zero_title")}</strong>
              <p class="empty-state">${e.t("devices.empty_zero_body")}</p>
            </div>`})}
  </section>`}var L=new Map,be={devices_discovered:()=>import("./latter-studio-chunk-devices-discovered-view-72PCJDTZ.js").then(e=>e.renderDevicesDiscoveredView),device_overview:()=>import("./latter-studio-chunk-device-overview-view-WMZSQTLI.js").then(e=>e.renderDeviceOverviewView),device_display:()=>import("./latter-studio-chunk-device-display-view-C4JKYZWK.js").then(e=>e.renderDeviceDisplayView),device_interface:()=>import("./latter-studio-chunk-device-interface-view-QEKM6W75.js").then(e=>e.renderDeviceInterfaceView),device_audio:()=>import("./latter-studio-chunk-device-audio-view-EHNBVZKO.js").then(e=>e.renderDeviceAudioView),device_power:()=>import("./latter-studio-chunk-device-power-view-OJ6HOHUK.js").then(e=>e.renderDevicePowerView),device_presence:()=>import("./latter-studio-chunk-device-presence-view-2QXG5JY3.js").then(e=>e.renderDevicePresenceView),device_system:()=>import("./latter-studio-chunk-device-system-view-7H6IN6FF.js").then(e=>e.renderDeviceSystemView),system_overview:()=>import("./latter-studio-chunk-system-overview-view-KFQROEC2.js").then(e=>e.renderSystemOverviewView),system_shared:()=>import("./latter-studio-chunk-system-shared-view-UHR5B436.js").then(e=>e.renderSystemSharedView),system_photos:()=>import("./latter-studio-chunk-system-photos-view-XDLWXFA7.js").then(e=>e.renderSystemPhotosView),system_remotes:()=>import("./latter-studio-chunk-system-remotes-view-URY3GAAQ.js").then(e=>e.renderSystemRemotesView),system_groups:()=>import("./latter-studio-chunk-system-groups-view-P42A476F.js").then(e=>e.renderSystemGroupsView),system_tools:()=>import("./latter-studio-chunk-system-tools-view-3VU4EVTU.js").then(e=>e.renderSystemToolsView),system_presence:()=>import("./latter-studio-chunk-system-presence-view-3SHLBHYO.js").then(()=>e=>n`<latter-system-presence-view .store=${e}></latter-system-presence-view>`)};function me(e,t){let i=L.get(e);if(i)return i;let s={status:"loading"};return L.set(e,s),be[e]().then(r=>{L.set(e,{status:"ready",render:r}),t.host.requestUpdate()}).catch(()=>{L.set(e,{status:"error"}),t.host.requestUpdate()}),s}function S(e,t){let i=me(e,t);return i.status==="ready"&&i.render?i.render(t):i.status==="error"?n`<div role="alert" class="alert alert-error">
      <div class="alert-body">
        <span>${t.t("shell.chunk_load_failed")}</span>
      </div>
      <div class="alert-actions">
        <button
          type="button"
          class="btn btn-secondary btn-compact"
          @click=${()=>{L.delete(e),me(e,t),t.host.requestUpdate()}}
        >
          ${t.t("shell.retry")}
        </button>
      </div>
    </div>`:n`<div class="loading-state" role="status" data-lazy-view-loading="1">
    ${t.t("shell.loading_view")}
  </div>`}function ye(e){if(e.currentScope==="system")switch(e.currentViewId){case"shared_entities":return S("system_shared",e);case"photos":return S("system_photos",e);case"remotes":return S("system_remotes",e);case"system_sync":return S("system_groups",e);case"area_tracking":return S("system_presence",e);case"system_tools":return S("system_tools",e);default:return S("system_overview",e)}let t=e.currentViewId;if(t==="discovered_devices")return S("devices_discovered",e);if(!e.deviceSelected||t==="select_device_prompt")return he(e);switch(t){case"display":return S(e.deviceHasView("display")?"device_display":"device_overview",e);case"interface":return S(e.deviceHasView("interface")?"device_interface":"device_overview",e);case"audio_voice":return S(e.deviceHasView("audio_voice")?"device_audio":"device_overview",e);case"power":return S(e.deviceHasView("power")?"device_power":"device_overview",e);case"presence":return S(e.deviceHasView("presence")?"device_presence":"device_overview",e);case"system":return S(e.deviceHasView("system")?"device_system":"device_overview",e);default:return S("device_overview",e)}}var we=[{viewId:"system_overview",labelKey:"view.system_overview"},{viewId:"shared_entities",labelKey:"view.shared_entities"},{viewId:"photos",labelKey:"view.photos"},{viewId:"remotes",labelKey:"view.remotes"},{viewId:"system_sync",labelKey:"view.system_sync"},{viewId:"area_tracking",labelKey:"view.area_tracking"},{viewId:"system_tools",labelKey:"view.system_tools"}],Se=[{viewId:"dashboard",labelKey:"view.dashboard"},{viewId:"display",labelKey:"view.display",id:"nav-btn-display"},{viewId:"interface",labelKey:"view.interface",id:"nav-btn-interface"},{viewId:"audio_voice",labelKey:"view.audio_voice",id:"nav-btn-audio_voice"},{viewId:"power",labelKey:"view.power",id:"nav-btn-power"},{viewId:"presence",labelKey:"view.presence"},{viewId:"system",labelKey:"view.device_system"}],O=class extends x{static styles=ue;store;_narrow=!1;_dark=null;_showMenu=null;_route=null;_panel=null;_routeInitialized=!1;_lastRouteHeadingKey="";_lastLocaleSig="";_lastModalOpenSig="";_lastToastSeq=0;constructor(){super(),this.store=new Z(this),new Q(this,X,this.store),this.addController(this.store)}requestUpdate(t,i,s){super.requestUpdate(t,i,s),this.store?.notifySubscribers()}_upgradeProperty(t){if(Object.prototype.hasOwnProperty.call(this,t)){let i=this[t];delete this[t],this[t]=i}}connectedCallback(){this._upgradeProperty("hass"),this._upgradeProperty("narrow"),this._upgradeProperty("route"),this._upgradeProperty("panel"),this._routeInitialized?typeof globalThis.location?.pathname=="string"&&globalThis.location.pathname.startsWith("/latter")&&this._applyRoute({subscribe:!1}):(this._routeInitialized=!0,this._applyRoute({subscribe:!1})),super.connectedCallback()}disconnectedCallback(){this._lastModalOpenSig="",this._lastToastSeq=0,super.disconnectedCallback()}_syncShowMenu(t){let i=this._narrow||t?.dockedSidebar==="always_hidden";this._showMenu!==i&&(this._showMenu=i,this.toggleAttribute("show-menu",i))}set hass(t){let i=!!t?.themes?.darkMode;this._dark!==i&&(this._dark=i,this.toggleAttribute("dark",i)),this._syncShowMenu(t);let s=t?.locale,r=`${s?.language??t?.language??""}|${s?.time_format??""}|${s?.number_format??""}|${s?.date_format??""}|${s?.first_weekday??""}|${s?.time_zone??""}|${t?.config?.time_zone??""}|${t?.config?.unit_system?.length??""}`,c=!!(this._lastLocaleSig&&this._lastLocaleSig!==r);this._lastLocaleSig=r,this.store.setHass(t),c&&this.requestUpdate()}get hass(){return this.store.hass}set narrow(t){let i=!!t;this._narrow!==i&&(this._narrow=i,this.toggleAttribute("narrow",i),this._syncShowMenu(this.store.hass))}get narrow(){return this._narrow}set panel(t){this._panel=t}get panel(){return this._panel}set route(t){let i=this._route?.path??null;this._route=t,this._routeInitialized&&t&&t.path!==i&&this._applyRoute()}get route(){return this._route}_applyRoute(t){this.store.applyRoute(this._route,t)}_computeModalOpenSig(){let t=this.store;return[t.confirmModal.open,t.resetModal.open,t.addBleModal.open,t.colorWheelModal.open,t.saveGroupModal.open,t.appConfigModal.open,t.cameraConfigModal.open,t.shortcutModal.open,t.photoUploadModal.open,t.photoEditModal.open,t.mediaImportModal.open,t.photoPickerModal.open].map(i=>i?"1":"0").join("")+"|"+le()}_onNavLinkClick(t,i){t.defaultPrevented||t.button!==0||t.metaKey||t.ctrlKey||t.shiftKey||t.altKey||(t.preventDefault(),i())}_onRootKeyDown(t){if(t.ctrlKey||t.metaKey||t.altKey||t.key==="Escape"||t.key==="Tab")return;let s=(typeof t.composedPath=="function"?t.composedPath():[])[0]??t.target;if(!s||typeof s.tagName!="string")return;let r=s.tagName.toUpperCase();(r==="INPUT"||r==="TEXTAREA"||r==="SELECT")&&t.stopPropagation()}_onMainFocusOut(t){let s=(typeof t.composedPath=="function"?t.composedPath():[])[0]??t.target;if(!s||typeof s.tagName!="string"||s.getAttribute("role")==="combobox")return;let r=s.tagName.toUpperCase();if(r==="TEXTAREA"){this.store.entity.flushAllPendingSettings();return}if(r==="INPUT"){let c=String(s.type||"text").toLowerCase();(c==="text"||c==="number"||c==="search"||c==="password"||c==="tel"||c==="url"||c==="email")&&this.store.entity.flushAllPendingSettings()}}updated(t){let i=this.renderRoot,s=this._computeModalOpenSig(),r=s!==this._lastModalOpenSig;this._lastModalOpenSig=s,(r||this.store.colorWheelModal.open)&&de(i,this.store,{syncOpenStates:r});let c=i.getElementById("studio-toast"),l=this.store.toastSeq!==this._lastToastSeq;if(this._lastToastSeq=this.store.toastSeq,c&&typeof c.showPopover=="function")try{(l||r)&&c.matches(":popover-open")&&typeof c.hidePopover=="function"&&c.hidePopover(),c.matches(":popover-open")||c.showPopover()}catch{}let v=this.store.pageSubtitle?`${this.store.pageTitle} \u2014 ${this.store.pageSubtitle}`:this.store.pageTitle,m=v?`${v} \u2014 Latter Studio`:"Latter Studio";document.title!==m&&(document.title=m);let y=`${this.store.currentScope}|${this.store.currentViewId}|${this.store.activeSubentryId}`;if(this._lastRouteHeadingKey&&this._lastRouteHeadingKey!==y){this.store.recordPoliteAnnouncementSilent(v);let f=i.activeElement,h=document.activeElement;(f&&(f.classList?.contains("nav-btn")||f.classList?.contains("nav-back-btn")||f.classList?.contains("scope-tab"))||!f&&(!h||h===document.body||h===this))&&!this.store.hasOpenModal&&i.getElementById("unified-page-title")?.focus?.({preventScroll:!0})}this._lastRouteHeadingKey=y;let u=null,p=null;if(this.store.hasOpenModal){let f=i.querySelectorAll("dialog.studio-dialog[open]"),h=f.length>0?f[f.length-1]:null;h&&(u=h.querySelector("[data-dialog-live-polite]"),p=h.querySelector("[data-dialog-live-assertive]"))}let a=u??i.getElementById("studio-live-polite");a&&a.textContent!==this.store.politeAnnouncement&&(a.textContent=this.store.politeAnnouncement),p&&p.textContent!==this.store.assertiveAnnouncement&&(p.textContent=this.store.assertiveAnnouncement)}_renderDeviceNav(){let t=this.store.activeSubentryId,i=encodeURIComponent(t),s=this.store.pageSubtitle||this.store.t("common.unknown"),r=this.store.state?.system_devices||[],c=Se.filter(l=>this.store.deviceHasView(l.viewId));return n`<nav
      id="nav-scope-device"
      aria-label=${this.store.t("nav.device_pages_label")}
      class="nav-list"
    >
      <div class="nav-device-context">
        <a
          href="/latter/devices"
          aria-label=${this.store.t("nav.back_managed")}
          title=${this.store.t("nav.back_managed")}
          @click=${l=>this._onNavLinkClick(l,()=>this.store.openDevicesLanding())}
          class="nav-back-btn"
        >
          <ha-icon icon="mdi:arrow-left" aria-hidden="true" class="nav-back-icon"></ha-icon>
        </a>
        ${r.length>1?n`<select
              id="nav-device-switcher"
              class="nav-device-switcher"
              aria-label=${this.store.t("nav.switch_device_aria")}
              .value=${$(t)}
              @change=${l=>{let v=l.currentTarget.value;v&&v!==this.store.activeSubentryId&&this.store.switchToSiblingDevice(v)}}
            >
              ${r.map(l=>n`<option value=${l.subentry_id} .selected=${$(l.subentry_id===t)}>
                    ${l.title||l.device_slug||l.subentry_id}
                  </option>`)}
            </select>`:n`<div id="nav-selected-device-label" class="nav-device-title">
              ${s}
            </div>`}
      </div>
      ${c.map(l=>{let v=this.store.currentViewId===l.viewId,m=F[l.viewId];return n`<a
          href="/latter/devices/${i}/${m}"
          id=${l.id||d}
          data-view=${l.viewId}
          aria-current=${v?"page":d}
          @click=${y=>this._onNavLinkClick(y,()=>this.store.switchView(l.viewId))}
          class="nav-btn ${v?"active":""}"
        >
          <span>${this.store.t(l.labelKey)}</span>
        </a>`})}
    </nav>`}_renderSidebar(){let t=this.store.currentScope==="device",i=this.store.currentScope==="system",s=(this.store.state?.system_devices||[]).length,r=(this.store.state?.discovered_latter_devices||[]).length,c=!this.store.deviceSelected||this.store.currentViewId==="select_device_prompt"||this.store.currentViewId==="discovered_devices",l=t&&c&&this.store.currentViewId!=="discovered_devices",v=t&&this.store.currentViewId==="discovered_devices";return n`<aside class="sidebar">
      <nav aria-label=${this.store.t("nav.scope_label")} class="scope-tabs">
        <a
          id="tab-scope-device"
          href="/latter/devices"
          aria-current=${t?"page":d}
          @click=${m=>this._onNavLinkClick(m,()=>this.store.openDevicesLanding())}
          class="scope-tab ${t?"active":""}"
        >
          ${this.store.t("nav.devices")}
        </a>
        <a
          id="tab-scope-system"
          href="/latter/system/overview"
          aria-current=${i?"page":d}
          @click=${m=>this._onNavLinkClick(m,()=>this.store.setScope("system"))}
          class="scope-tab ${i?"active":""}"
        >
          ${this.store.t("nav.system")}
        </a>
      </nav>

      ${i?n`<nav
            id="nav-scope-system"
            aria-label=${this.store.t("nav.system_pages_label")}
            class="nav-list"
          >
            ${we.map(m=>{let y=this.store.currentViewId===m.viewId,u=q[m.viewId];return n`<a
                href="/latter/system/${u}"
                data-view=${m.viewId}
                aria-current=${y?"page":d}
                @click=${p=>this._onNavLinkClick(p,()=>this.store.switchView(m.viewId))}
                class="nav-btn ${y?"active":""}"
              >
                <span>${this.store.t(m.labelKey)}</span>
              </a>`})}
          </nav>`:c?n`<nav
              id="nav-scope-devices-list"
              aria-label=${this.store.t("nav.devices_list_label")}
              class="nav-list"
            >
              <a
                href="/latter/devices"
                data-view="select_device_prompt"
                aria-current=${l?"page":d}
                @click=${m=>this._onNavLinkClick(m,()=>this.store.openDevicesLanding())}
                class="nav-btn ${l?"active":""}"
              >
                <span>${this.store.t("nav.managed")}</span>
                <span id="nav-system-count" class="nav-badge">
                  ${this.store.state?String(s):this.store.t("common.unknown")}
                </span>
              </a>
              <a
                href="/latter/devices/discovered"
                data-view="discovered_devices"
                aria-current=${v?"page":d}
                @click=${m=>this._onNavLinkClick(m,()=>this.store.openDiscoveredDevices())}
                class="nav-btn ${v?"active":""}"
              >
                <span>${this.store.t("nav.discovered")}</span>
                ${r>0?n`<span id="nav-discovered-count" class="nav-badge">
                      ${String(r)}
                    </span>`:d}
              </a>
            </nav>`:this._renderDeviceNav()}
    </aside>`}render(){let t=this.store.state,i=this.store.loading&&!t&&!this.store.loadError&&!this.store.studioRevMismatch,s=!i&&this.store.currentScope==="device"&&this.store.deviceSelected&&this.store.deviceLoading,r=this.store.currentScope==="device"&&this.store.deviceSelected&&this.store.currentViewId!=="select_device_prompt"&&this.store.currentViewId!=="discovered_devices"&&t?.subentry_id!==this.store.activeSubentryId,c=(t?.system_devices||[]).find(a=>a.subentry_id===this.store.activeSubentryId),l=this.store.can("devices.operate")&&this.store.currentScope==="device"&&this.store.deviceSelected&&!this.store.deviceLoading&&!r&&this.store.currentViewId!=="select_device_prompt"&&this.store.currentViewId!=="discovered_devices"&&c?.is_online!==!1&&!!(t?.live?.fw_update_available&&t?.live?.fw_update_entity),v=t?.session?.sites||[],m=!!t?.session&&!this.store.can("system.write")&&!this.store.can("devices.write"),y=this.store.pageSubtitle,u=this.store.confirmModal,p=this.store.hasOpenModal;return n`<div
      id="studio-root"
      @keydown=${a=>this._onRootKeyDown(a)}
      class="studio-root ${i?"is-loading":""}"
    >
      <a
        href="#main-content"
        ?inert=${p}
        class="skip-link"
        @click=${a=>{a.preventDefault();let f=this.renderRoot;(f.getElementById("unified-page-title")??f.getElementById("main-content"))?.focus()}}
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
          </div>`:d}

      <header ?inert=${p} class="latter-top-titlebar">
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
                .value=${$(this.store.scopeContext.site_id)}
                @change=${a=>this.store.setSiteScope(a.currentTarget.value)}
              >
                ${v.map(a=>n`<option
                    value=${a.id}
                    .selected=${$(a.id===this.store.scopeContext.site_id)}
                  >
                    ${a.name}
                  </option>`)}
              </select>`:d}
          ${l?n`<button
                type="button"
                id="hdr-update-pill"
                @click=${()=>{this.store.entity.triggerHeaderFirmwareUpdate()}}
                class="btn btn-secondary btn-compact"
              >
                ${this.store.t("shell.install_update")}
              </button>`:d}
        </div>
      </header>

      ${m?n`<div id="studio-readonly-banner" role="status" class="alert alert-info">
            ${this.store.t("session.read_only_hint")}
          </div>`:d}

      <div ?inert=${p} class="app-shell">
        ${this._renderSidebar()}

        <main
          id="main-content"
          tabindex="-1"
          aria-busy=${i||s||r&&!this.store.loadError?"true":d}
          class="main-area"
          @focusin=${a=>this.store.onMainFocusIn(a)}
          @focusout=${a=>this._onMainFocusOut(a)}
        >
          <div class="content-wrap">
            <h1 id="unified-page-title" tabindex="-1" class="page-title">
              <span>${this.store.pageTitle}</span>
              ${y?n`<span class="page-subtitle">${y}</span>`:d}
            </h1>

            ${i?n`<div id="studio-loading" class="loading-state">
                  ${this.store.t("shell.loading")}
                </div>`:d}

            ${(!t||r)&&this.store.loadError?n`<div id="studio-load-error" role="alert" class="alert alert-error">
                  <span id="studio-load-error-text">${this.store.loadError}</span>
                  <button
                    type="button"
                    @click=${()=>{this.store.refreshState()}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${this.store.t("shell.retry")}
                  </button>
                </div>`:d}

            ${s||r&&!this.store.loadError?n`<div id="studio-device-loading" class="loading-state">
                  ${this.store.t("shell.loading_device")}
                </div>`:t&&!r?ye(this.store):d}
          </div>
        </main>
      </div>

      ${ce(this.store)}
      ${W({id:"latter-confirm-modal",open:u.open,title:u.title,consequence:u.consequence,blastRadiusCount:u.blastRadiusCount,blastRadiusLabel:u.blastRadiusLabel||void 0,confirmLabel:u.confirmLabel||this.store.t("action.confirm"),cancelLabel:u.cancelLabel||this.store.t("action.cancel"),danger:u.danger,busy:u.busy,errorMessage:this.store.modalError||void 0,confirmButtonId:"btn-confirm-modal-accept",onConfirm:()=>{this.store.runConfirmedAction()},onCancel:()=>this.store.closeConfirm(),onDownloadBackupFirst:u.onDownloadBackupFirst?()=>{u.onDownloadBackupFirst?.()}:null,overlay:this.store.localeOverlay})}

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
                </button>`:d}
          </div>`:d}
    </div>`}};customElements.get("latter-studio")||customElements.define("latter-studio",O);export{O as LatterStudio};
