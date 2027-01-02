// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{Fb as b,Hb as p,Ia as f,O as s,Q as r,R as w,U as d,V as $,a as h,gb as _}from"./latter-studio-chunk-chunk-MH6ISX6C.js";function T(e,t){let a=(e.state?.catalog?.cameras||[]).find(u=>u.id===t),o=(e.state?.system_config?.camera_configs||{})[t]||{},i=!!a?.is_doorbell,c=!!a?.has_audio,l=!!a?.has_talkback;return{label:String(o.label||"").trim(),showListen:typeof o.show_listen=="boolean"?o.show_listen:i&&c,showTalk:typeof o.show_talk=="boolean"?o.show_talk:i&&l,showReply:typeof o.show_reply=="boolean"?o.show_reply:i&&l,unlockEntity:String(o.unlock_entity||"").trim(),meta:a}}function q(e,t){let a=String(t||"").trim();if(!a)return;e.modalError="";let o=T(e,a);e.cameraConfigModal={open:!0,cameraId:a,label:o.label,showListen:o.showListen,showTalk:o.showTalk,showReply:o.showReply,unlockEntity:o.unlockEntity},e.host.requestUpdate()}function y(e){e.modalError="",e.cameraConfigModal.open&&(e.cameraConfigModal={...e.cameraConfigModal,open:!1},e.host.requestUpdate())}function x(e){let t=e.cameraConfigModal,a=String(t.cameraId||"").trim();if(!a){y(e);return}let o={...e.state?.system_config?.camera_configs||{}},i={show_listen:!!t.showListen,show_talk:!!t.showTalk,show_reply:!!t.showReply},c=String(t.label||"").replace(/[|\x1e\x1f\r\n]/g," ").trim().slice(0,h.camera_name_max_bytes);c&&(i.label=c);let l=String(t.unlockEntity||"").trim();(l.startsWith("lock.")||l.startsWith("cover."))&&(i.unlock_entity=l),o[a]=i,e.entity.stageSystemSetting("camera_configs",o),y(e)}function O(e){let t=e.cameraConfigModal,a=!!(t.open&&t.cameraId),o=()=>y(e);if(!a)return _({id:"latter-camera-config-modal",open:!1,suspended:e.confirmModal.open,labelledBy:"latter-cam-cfg-title",errorMessage:e.modalError,onRequestClose:o,body:r});let i=e.can("system.write"),c=!e.can("privacy.shielded"),l=e.state?.catalog||{},u=(l.cameras||[]).find(n=>n.id===t.cameraId),g=f(u?.name,t.cameraId),k=l.locks||[],v=l.garages||[],M=!t.unlockEntity||k.some(n=>n.id===t.unlockEntity)||v.some(n=>n.id===t.unlockEntity),S=(n,C)=>C.length?s`<optgroup label=${n}>
          ${C.map(m=>s`<option value=${m.id} .selected=${d(t.unlockEntity===m.id)}>
              ${f(m.name,m.id)}
            </option>`)}
        </optgroup>`:r;return _({id:"latter-camera-config-modal",open:!0,suspended:e.confirmModal.open,labelledBy:"latter-cam-cfg-title",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:o,body:s`<div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-cam-cfg-title" class="dialog-title">${e.t("shared.cam_cfg_title")}</h1>
      </div>
      <p class="dialog-text">${g!==t.cameraId?`${g} (${t.cameraId})`:t.cameraId}</p>
      ${c?s`<div role="status" class="alert alert-info">
            <div class="alert-body">
              <strong>${e.t("privacy.shield_title")}</strong>
              <span>${e.t("privacy.shield_camera_desc")}</span>
            </div>
          </div>`:r}
      <div class="settings-list">
        ${b({label:e.t("shared.cam_cfg_label"),description:e.t("shared.cam_cfg_label_desc"),forId:"cam-cfg-label",control:s`<input
            id="cam-cfg-label"
            type="text"
            maxlength=${String(h.camera_name_max_bytes)}
            placeholder=${g}
            ?disabled=${!i}
            .value=${$(t.label)}
            @input=${n=>{e.cameraConfigModal={...e.cameraConfigModal,label:n.currentTarget.value}}}
          />`})}
        ${p({id:"cam-cfg-listen",label:e.t("shared.cam_cfg_listen"),description:e.t("shared.cam_cfg_listen_desc"),disabled:!i,checked:t.showListen,onChange:n=>{e.cameraConfigModal={...e.cameraConfigModal,showListen:n},e.host.requestUpdate()}})}
        ${p({id:"cam-cfg-talk",label:e.t("shared.cam_cfg_talk"),description:u?.has_talkback?e.t("shared.cam_cfg_talk_desc"):e.t("shared.cam_cfg_talk_no_speaker_desc"),disabled:!i,checked:t.showTalk,onChange:n=>{e.cameraConfigModal={...e.cameraConfigModal,showTalk:n},e.host.requestUpdate()}})}
        ${p({id:"cam-cfg-reply",label:e.t("shared.cam_cfg_reply"),description:e.t("shared.cam_cfg_reply_desc"),disabled:!i,checked:t.showReply,onChange:n=>{e.cameraConfigModal={...e.cameraConfigModal,showReply:n},e.host.requestUpdate()}})}
        ${b({label:e.t("shared.cam_cfg_unlock"),description:e.t("shared.cam_cfg_unlock_desc"),forId:"cam-cfg-unlock",control:s`<select
            id="cam-cfg-unlock"
            ?disabled=${!i}
            .value=${d(t.unlockEntity)}
            @change=${n=>{e.cameraConfigModal={...e.cameraConfigModal,unlockEntity:n.currentTarget.value},e.host.requestUpdate()}}
          >
            <option value="" .selected=${d(!t.unlockEntity)}>${e.t("shared.cam_cfg_unlock_none")}</option>
            ${!M&&t.unlockEntity?s`<option value=${t.unlockEntity} .selected=${d(!0)}>${t.unlockEntity}</option>`:r}
            ${S(e.t("shared.door_locks"),k)}
            ${S(e.t("shared.garage_doors"),v)}
          </select>`})}
      </div>
      <div class="dialog-actions">
        <button type="button" @click=${o} class="btn btn-secondary">${e.t("action.cancel")}</button>
        <button id="cam-cfg-save" type="button" ?disabled=${!i} @click=${()=>x(e)} class="btn btn-primary">
          ${e.t("action.save")}
        </button>
      </div>
    </div>`})}var E=class extends w{static properties={store:{attribute:!1,noAccessor:!0}};_store=null;_storeUnsub=null;_mounted=!1;subscribeToStoreUpdates=!0;set store(t){let a=this._store;a!==t&&(this._store=t,this._bindStoreSubscription(),this.requestUpdate("store",a))}get store(){return this._store}_upgradeStoreProperty(){if(Object.prototype.hasOwnProperty.call(this,"store")){let t=this.store;delete this.store,this.store=t}}_bindStoreSubscription(){this._storeUnsub?.(),this._storeUnsub=null;let t=this._store,a=this._mounted||this.isConnected;t&&a&&this.subscribeToStoreUpdates&&(this._storeUnsub=t.subscribe(()=>{this.requestUpdate()})),this.onStoreBound(a?t:null)}onStoreBound(t){}connectedCallback(){this._mounted=!0,this._upgradeStoreProperty(),super.connectedCallback(),this._bindStoreSubscription()}disconnectedCallback(){this._mounted=!1,this._storeUnsub?.(),this._storeUnsub=null,this.onStoreBound(null),super.disconnectedCallback()}};export{E as a,T as b,q as c,O as d};
