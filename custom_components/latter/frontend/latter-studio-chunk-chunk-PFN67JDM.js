// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{c as _,e as p}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import{b as c,d as r,i as m,j as k,t as b,u as $}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ha as f,b as h}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";function w(a,e){let l=(a.state?.catalog?.cameras||[]).find(g=>g.id===e),t=(a.state?.system_config?.camera_configs||{})[e]||{},i=!!l?.is_doorbell,s=!!l?.has_audio,d=!!l?.has_talkback;return{label:String(t.label||"").trim(),showListen:typeof t.show_listen=="boolean"?t.show_listen:i&&s,showTalk:typeof t.show_talk=="boolean"?t.show_talk:i&&d,showReply:typeof t.show_reply=="boolean"?t.show_reply:i&&d,unlockEntity:String(t.unlock_entity||"").trim(),meta:l}}function I(a,e){let n=String(e||"").trim();if(!n)return;a.modalError="";let l=w(a,n);a.cameraConfigModal={open:!0,cameraId:n,label:l.label,showListen:l.showListen,showTalk:l.showTalk,showReply:l.showReply,unlockEntity:l.unlockEntity},a.host.requestUpdate()}function y(a){a.modalError="",a.cameraConfigModal.open&&(a.cameraConfigModal={...a.cameraConfigModal,open:!1},a.host.requestUpdate())}function v(a){let e=a.cameraConfigModal,n=String(e.cameraId||"").trim();if(!n){y(a);return}let l={...a.state?.system_config?.camera_configs||{}},t={show_listen:!!e.showListen,show_talk:!!e.showTalk,show_reply:!!e.showReply},i=String(e.label||"").replace(/[|\x1e\x1f\r\n]/g," ").trim().slice(0,h.camera_name_max_bytes);i&&(t.label=i);let s=String(e.unlockEntity||"").trim();(s.startsWith("lock.")||s.startsWith("cover."))&&(t.unlock_entity=s),l[n]=t,a.entity.stageSystemSetting("camera_configs",l),y(a)}function L(a){let e=a.cameraConfigModal,n=()=>{a.cameraConfigModal.open&&y(a)},l=o=>{b(o)||n()},t=$(n);if(!e.open||!e.cameraId)return c`<dialog
      id="latter-camera-config-modal"
      aria-labelledby="latter-cam-cfg-title"
      closedby="any"
      @cancel=${t.onCancel}
      @close=${l}
      @pointerdown=${t.onPointerDown}
      @click=${t.onClick}
      class="studio-dialog"
    >
      ${r}
    </dialog>`;let i=a.state?.catalog||{},s=(i.cameras||[]).find(o=>o.id===e.cameraId),d=f(s?.name,e.cameraId),g=i.locks||[],u=i.garages||[],C=!e.unlockEntity||g.some(o=>o.id===e.unlockEntity)||u.some(o=>o.id===e.unlockEntity);return c`<dialog
    id="latter-camera-config-modal"
    aria-labelledby="latter-cam-cfg-title"
    closedby="any"
    @cancel=${t.onCancel}
    @close=${l}
    @pointerdown=${t.onPointerDown}
    @click=${t.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-cam-cfg-title" class="dialog-title">
          ${a.t("shared.cam_cfg_title")}
        </h1>
      </div>
      <p class="dialog-text">
        ${d!==e.cameraId?`${d} (${e.cameraId})`:e.cameraId}
      </p>
      ${a.modalError?c`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${a.modalError}</span></div>
          </div>`:r}

      <div class="settings-list">
        ${_({label:a.t("shared.cam_cfg_label"),description:a.t("shared.cam_cfg_label_desc"),forId:"cam-cfg-label",control:c`<input
            id="cam-cfg-label"
            type="text"
            maxlength=${String(h.camera_name_max_bytes)}
            placeholder=${d}
            .value=${k(e.label)}
            @input=${o=>{a.cameraConfigModal={...a.cameraConfigModal,label:o.currentTarget.value}}}
          />`})}

        ${p({id:"cam-cfg-listen",label:a.t("shared.cam_cfg_listen"),description:a.t("shared.cam_cfg_listen_desc"),checked:e.showListen,onChange:o=>{a.cameraConfigModal={...a.cameraConfigModal,showListen:o},a.host.requestUpdate()}})}

        ${p({id:"cam-cfg-talk",label:a.t("shared.cam_cfg_talk"),description:s?.has_talkback?a.t("shared.cam_cfg_talk_desc"):a.t("shared.cam_cfg_talk_no_speaker_desc"),checked:e.showTalk,onChange:o=>{a.cameraConfigModal={...a.cameraConfigModal,showTalk:o},a.host.requestUpdate()}})}

        ${p({id:"cam-cfg-reply",label:a.t("shared.cam_cfg_reply"),description:a.t("shared.cam_cfg_reply_desc"),checked:e.showReply,onChange:o=>{a.cameraConfigModal={...a.cameraConfigModal,showReply:o},a.host.requestUpdate()}})}

        ${_({label:a.t("shared.cam_cfg_unlock"),description:a.t("shared.cam_cfg_unlock_desc"),forId:"cam-cfg-unlock",control:c`<select
            id="cam-cfg-unlock"
            .value=${m(e.unlockEntity)}
            @change=${o=>{a.cameraConfigModal={...a.cameraConfigModal,unlockEntity:o.currentTarget.value},a.host.requestUpdate()}}
          >
            <option value="" .selected=${m(!e.unlockEntity)}>
              ${a.t("shared.cam_cfg_unlock_none")}
            </option>
            ${!C&&e.unlockEntity?c`<option value=${e.unlockEntity} .selected=${m(!0)}>${e.unlockEntity}</option>`:r}
            ${g.length?c`<optgroup label=${a.t("shared.door_locks")}>
                  ${g.map(o=>c`<option value=${o.id} .selected=${m(e.unlockEntity===o.id)}>
                      ${f(o.name,o.id)}
                    </option>`)}
                </optgroup>`:r}
            ${u.length?c`<optgroup label=${a.t("shared.garage_doors")}>
                  ${u.map(o=>c`<option value=${o.id} .selected=${m(e.unlockEntity===o.id)}>
                      ${f(o.name,o.id)}
                    </option>`)}
                </optgroup>`:r}
          </select>`})}
      </div>

      <div class="dialog-actions">
        <button type="button" @click=${n} class="btn btn-secondary">
          ${a.t("action.cancel")}
        </button>
        <button
          id="cam-cfg-save"
          type="button"
          ?disabled=${!a.can("system.write")}
          @click=${()=>v(a)}
          class="btn btn-primary"
        >
          ${a.t("action.save")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}export{w as a,I as b,y as c,v as d,L as e};
