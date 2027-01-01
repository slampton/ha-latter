// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as j}from"./latter-studio-chunk-chunk-YWUOF7GA.js";import{a as ot}from"./latter-studio-chunk-chunk-ABFC24SB.js";import{a as tt,c as et,t as it,u as lt,v as dt}from"./latter-studio-chunk-chunk-ZR45K5YS.js";import{g as x,h as q,i as at,j as F,k as B,y as nt}from"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as u,d as m,i as C,j as H,k as Q,r as J,s as Z,t as O,u as W}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as $,c as L}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var ht=1024,Mt=16,f=new Map,ct=new WeakMap,S=new Map;function yt(t,o,c=ht){if(t<=0||o<=0)return{width:0,height:0,downscaled:!1};let e=Math.max(t,o);if(e<=c)return{width:t,height:o,downscaled:!1};let a=c/e;return{width:Math.max(1,Math.round(t*a)),height:Math.max(1,Math.round(o*a)),downscaled:!0}}function T(t){t.onload=null,t.onerror=null,t.src=""}function ut(t){t.disposed=!0,t.listeners.clear(),t.loadingImg&&(T(t.loadingImg),t.loadingImg=null);let o=t.source;if(t.source=null,!!o){if(typeof o.close=="function"){try{o.close()}catch{}return}if(typeof HTMLCanvasElement<"u"&&o instanceof HTMLCanvasElement){o.width=0,o.height=0;return}"src"in o&&T(o)}}function P(t){if(!t)return;let o=f.get(t);o&&(f.delete(t),ut(o))}function gt(){for(let t of f.values())ut(t);f.clear();for(let t of S.values())typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(t.rafId);S.clear()}function D(t){let o=Array.from(t.listeners);t.listeners.clear();for(let c of o)c()}function rt(t,o,c,e,a,d,l){if(o.disposed||f.get(t)!==o){T(c),o.loadingImg=null;return}if(typeof document<"u"){let n=document.createElement("canvas");n.width=d,n.height=l;let p=n.getContext("2d");if(p){p.drawImage(c,0,0,d,l),T(c),o.loadingImg=null,o.source=n,o.naturalWidth=e,o.naturalHeight=a,o.previewWidth=d,o.previewHeight=l,D(o);return}}o.loadingImg=null,o.source=c,o.naturalWidth=e,o.naturalHeight=a,o.previewWidth=e,o.previewHeight=a,D(o)}function pt(t,o){if(!t||typeof Image>"u")return null;let c=f.get(t);if(c)return f.delete(t),f.set(t,c),c.source&&c.previewWidth>0&&c.previewHeight>0?c:(c.disposed||c.listeners.add(o),null);if(f.size>=Mt){let n=f.keys().next().value;n&&P(n)}let e={source:null,naturalWidth:0,naturalHeight:0,previewWidth:0,previewHeight:0,loadingImg:null,listeners:new Set([o]),disposed:!1};f.set(t,e);let a=new Image;a.crossOrigin="anonymous",a.decoding="async",e.loadingImg=a;let d=!1,l=()=>{if(d)return;if(d=!0,a.onload=null,e.disposed||f.get(t)!==e){T(a),e.loadingImg=null;return}let n=a.naturalWidth,p=a.naturalHeight;if(n<=0||p<=0){P(t);return}let i=yt(n,p,ht);if(!i.downscaled){e.loadingImg=null,e.source=a,e.naturalWidth=n,e.naturalHeight=p,e.previewWidth=n,e.previewHeight=p,D(e);return}if(typeof createImageBitmap=="function"){createImageBitmap(a,{resizeWidth:i.width,resizeHeight:i.height,resizeQuality:"medium"}).then(v=>{if(T(a),e.loadingImg=null,e.disposed||f.get(t)!==e){try{v.close?.()}catch{}return}e.source=v,e.naturalWidth=n,e.naturalHeight=p,e.previewWidth=v.width||i.width,e.previewHeight=v.height||i.height,D(e)}).catch(()=>{rt(t,e,a,n,p,i.width,i.height)});return}rt(t,e,a,n,p,i.width,i.height)};return a.onload=l,a.onerror=()=>{f.get(t)===e?P(t):T(a)},a.src=t,a.complete&&a.naturalWidth>0&&l(),e.source&&e.previewWidth>0?e:null}function st(t,o,c,e,a,d){let l=t.width,n=t.height,p=`${o}|${c?.previewWidth??0}x${c?.previewHeight??0}|${e.x},${e.y},${e.zoom}|${a}|${d?1:0}|${l}x${n}`;if(ct.get(t)===p)return!1;let i=t.getContext("2d");if(!i)return!1;if(ct.set(t,p),i.clearRect(0,0,l,n),i.fillStyle="#111111",i.fillRect(0,0,l,n),c?.source&&c.previewWidth>0&&c.previewHeight>0){let v=at(c.previewWidth,c.previewHeight,l,n,e);i.save(),a==="round"&&(i.beginPath(),i.arc(l/2,n/2,Math.min(l,n)/2,0,Math.PI*2),i.clip()),i.drawImage(c.source,v.sx,v.sy,v.sw,v.sh,0,0,l,n),i.restore()}return d&&(i.save(),a==="square"?(i.strokeStyle="rgba(255, 255, 255, 0.28)",i.lineWidth=1,i.beginPath(),i.moveTo(l/3,0),i.lineTo(l/3,n),i.moveTo(2*l/3,0),i.lineTo(2*l/3,n),i.moveTo(0,n/3),i.lineTo(l,n/3),i.moveTo(0,2*n/3),i.lineTo(l,2*n/3),i.stroke(),i.strokeStyle="rgba(255, 255, 255, 0.65)",i.lineWidth=1.5,i.setLineDash([6,4]),i.beginPath(),i.arc(l/2,n/2,Math.min(l,n)/2-2,0,Math.PI*2),i.stroke()):a==="round"?(i.strokeStyle="rgba(255, 255, 255, 0.72)",i.lineWidth=2,i.beginPath(),i.arc(l/2,n/2,Math.min(l,n)/2-1,0,Math.PI*2),i.stroke()):(i.strokeStyle="rgba(255, 255, 255, 0.28)",i.lineWidth=1,i.beginPath(),i.moveTo(l/3,0),i.lineTo(l/3,n),i.moveTo(2*l/3,0),i.lineTo(2*l/3,n),i.moveTo(0,n/3),i.lineTo(l,n/3),i.moveTo(0,2*n/3),i.lineTo(l,2*n/3),i.stroke()),i.restore()),!0}var N=new WeakMap;function Y(t){let o=S.get(t);o&&(S.delete(t),typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(o.rafId))}function z(t,o,c){if(o.photoUploadModal.open&&!o.photoUploadModal.uploading&&o.photoUploadModal.files.length>0){let e=o.photoUploadModal,a=e.files[e.activeIndex]||e.files[0],d=t.getElementById("latter-upload-crop-canvas");if(d&&a){let l=a.objectUrl,p=pt(l,()=>{if(!o.photoUploadModal.open||o.photoUploadModal.uploading||!o.host.isConnected)return;(o.photoUploadModal.files[o.photoUploadModal.activeIndex]||o.photoUploadModal.files[0])?.objectUrl===l&&A(t,o,!0)});p&&(a.width!==p.naturalWidth||a.height!==p.naturalHeight)&&(a.width=p.naturalWidth,a.height=p.naturalHeight),st(d,l,p,a.crop,e.previewAspect,!0)}}if(o.photoEditModal.open&&o.photoEditModal.photoId){let e=o.photoEditModal,a=e.photo??o.photoKnownMetaCache.get(e.photoId)??null,d=t.getElementById("latter-edit-crop-canvas");if(d&&a){let l=a.orig_url||a.thumb_url||"",n=pt(l,()=>{if(!o.photoEditModal.open||!o.host.isConnected)return;let p=o.photoEditModal.photo??o.photoKnownMetaCache.get(o.photoEditModal.photoId)??null;(p?.orig_url||p?.thumb_url||"")===l&&A(t,o,!0)});st(d,l,n,e.crop,e.previewAspect,!0)}}}function A(t,o,c){let e=S.get(o);if(e){e.root=t,c||(e.activeOnly=!1);return}if(typeof requestAnimationFrame!="function"){z(t,o,c);return}let a={rafId:0,activeOnly:c,root:t};a.rafId=requestAnimationFrame(()=>{S.delete(o),z(a.root,o,a.activeOnly)}),S.set(o,a)}function K(t,o){let c=o.photoUploadModal.open&&!o.photoUploadModal.uploading&&o.photoUploadModal.files.length>0,e=o.photoEditModal.open&&!!o.photoEditModal.photoId;if(!c&&!e){Y(o);return}A(t,o,!0)}function R(t){let o=t?.getRootNode?.();return o&&typeof o.getElementById=="function"?o:null}function vt(t,o,c,e,a){return{onPointerDown:d=>{if(a)return;let l=d,n=l.currentTarget;n.setPointerCapture?.(l.pointerId),n.classList.add("dragging"),N.set(n,{pointerId:l.pointerId,lastX:l.clientX,lastY:l.clientY})},onPointerMove:d=>{if(a)return;let l=d,n=l.currentTarget,p=N.get(n);if(!p||p.pointerId!==l.pointerId)return;let i=l.clientX-p.lastX,v=l.clientY-p.lastY;if(i===0&&v===0)return;p.lastX=l.clientX,p.lastY=l.clientY;let b=n.getBoundingClientRect(),M=b.width>0?n.width/b.width:1,y=b.height>0?n.height/b.height:1,E=o(),s=F(t(),i*M,v*y,E.width||n.width,E.height||n.height,n.width,n.height);c(s,n)},onPointerUp:d=>{let l=d,n=l.currentTarget,p=N.delete(n);n.classList.remove("dragging"),n.hasPointerCapture?.(l.pointerId)&&n.releasePointerCapture(l.pointerId),p&&e(n)}}}function mt(t,o,c,e,a,d,l,n){if(n)return;let p=t.currentTarget;if(t.key==="Home"||t.key==="0"){t.preventDefault();let s=o();e({...x,zoom:s.zoom},p),a(p),d();return}let i=t.shiftKey?24:8,v=0,b=0;if(t.key==="ArrowLeft")v=i;else if(t.key==="ArrowRight")v=-i;else if(t.key==="ArrowUp")b=i;else if(t.key==="ArrowDown")b=-i;else return;t.preventDefault();let M=o(),y=c(),E=F(M,v,b,y.width,y.height,p.width,p.height);e(E,p),a(p),l(E)}function ft(t,o,c){let e=[{id:"square",label:t.t("photo_edit.aspect_square")},{id:"round",label:t.t("photo_edit.aspect_round")},{id:"widescreen",label:t.t("photo_edit.aspect_widescreen")}];return u`<div
    role="radiogroup"
    aria-label=${t.t("photo_edit.aspect_aria")}
    @keydown=${a=>Z(a,e.map(d=>d.id),o,c)}
    class="segmented"
  >
    ${e.map(a=>u`<button
        type="button"
        role="radio"
        aria-checked=${o===a.id?"true":"false"}
        tabindex=${o===a.id?"0":"-1"}
        @click=${()=>c(a.id)}
        class=${o===a.id?"active":""}
      >
        ${a.label}
      </button>`)}
  </div>`}function bt(t){let o=t.photoUploadModal,c=!!(o.uploading||o.creatingCollection),e=()=>{t.photoUploadModal.open&&!t.photoUploadModal.uploading&&!t.photoUploadModal.creatingCollection&&t.entity.closePhotoUploadModal()},a=r=>{O(r)||e()},d=W(e,()=>!!(t.photoUploadModal.uploading||t.photoUploadModal.creatingCollection));if(!o.open)return u`<dialog
      id="latter-photo-upload-modal"
      aria-labelledby="latter-photo-upload-title"
      closedby=${c?"none":"any"}
      @cancel=${d.onCancel}
      @close=${a}
      @pointerdown=${d.onPointerDown}
      @click=${d.onClick}
      class="studio-dialog photo-dialog"
    >
      ${m}
    </dialog>`;let l=t.state?.photo_collections||[],n=o.files[o.activeIndex]||o.files[0]||null,p=B(o.previewAspect),i=r=>{if(!n)return;let h=t.photoUploadModal.files.map((w,U)=>U===t.photoUploadModal.activeIndex?{...w,...r}:w);t.photoUploadModal={...t.photoUploadModal,files:h},t.host.requestUpdate()},v=(r,h)=>{let w=t.photoUploadModal.files,U=w[t.photoUploadModal.activeIndex]||w[0];if(!U)return;U.crop=r;let k=R(h);k?A(k,t,!0):i({crop:r})},b=r=>{let h=t.photoUploadModal.files,w=h[t.photoUploadModal.activeIndex]||h[0];if(!w)return;let U=R(r);U&&(Y(t),z(U,t,!0)),i({crop:{...w.crop}})},M=vt(()=>(t.photoUploadModal.files[t.photoUploadModal.activeIndex]||t.photoUploadModal.files[0])?.crop||{...x},()=>{let r=t.photoUploadModal.files[t.photoUploadModal.activeIndex]||t.photoUploadModal.files[0],h=r?.objectUrl?f.get(r.objectUrl):null;return{width:h?.naturalWidth||r?.width||p.width,height:h?.naturalHeight||r?.height||p.height}},(r,h)=>v(r,h),r=>b(r),o.uploading),y=r=>{let h=r.currentTarget;h.files&&h.files.length>0&&(t.entity.stageUploadFiles(h.files),h.value="")},E=r=>{r.currentTarget?.closest(".dialog-body")?.querySelector("#input-photo-upload-files")?.click()},s=r=>{r.preventDefault(),t.photoUploadModal.draggingFiles||(t.photoUploadModal={...t.photoUploadModal,draggingFiles:!0},t.host.requestUpdate())},g=()=>{t.photoUploadModal.draggingFiles&&(t.photoUploadModal={...t.photoUploadModal,draggingFiles:!1},t.host.requestUpdate())},_=r=>{r.preventDefault();let h=r;t.photoUploadModal={...t.photoUploadModal,draggingFiles:!1},h.dataTransfer?.files&&h.dataTransfer.files.length>0?t.entity.stageUploadFiles(h.dataTransfer.files):t.host.requestUpdate()},I=o.files.length===1?t.t("photo_upload.upload_all_one"):t.t("photo_upload.upload_all_many",{count:$(o.files.length,t.hass,0)});return u`<dialog
    id="latter-photo-upload-modal"
    aria-labelledby="latter-photo-upload-title"
    closedby=${c?"none":"any"}
    @cancel=${d.onCancel}
    @close=${a}
    @pointerdown=${d.onPointerDown}
    @click=${d.onClick}
    class="studio-dialog photo-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-photo-upload-title" class="dialog-title">
          ${t.t("photo_upload.title")}
        </h1>
        ${o.files.length>0&&!o.uploading?u`<button
              type="button"
              id="btn-upload-add-more"
              @click=${E}
              class="btn btn-secondary btn-compact"
            >
              ${t.t("photo_upload.add_more")}
            </button>`:m}
      </div>

      ${t.modalError?u`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${t.modalError}</span></div>
          </div>`:m}

      <input
        type="file"
        id="input-photo-upload-files"
        tabindex="-1"
        accept="image/*"
        multiple
        aria-label=${t.t("photo_upload.choose_files")}
        @change=${y}
        class="offscreen"
      />

      ${o.files.length===0?u`<button
            type="button"
            id="photo-upload-dropzone"
            @click=${E}
            @dragover=${s}
            @dragleave=${g}
            @drop=${_}
            class="crop-dropzone ${o.draggingFiles?"dragging":""}"
          >
            <strong>${t.t("photo_upload.dropzone_title")}</strong>
            <span class="row-description">${t.t("photo_upload.dropzone_hint")}</span>
            <span class="btn btn-secondary btn-compact">${t.t("photo_upload.choose_files")}</span>
          </button>`:u`<div
            class="crop-stage-wrap"
            @dragover=${s}
            @dragleave=${g}
            @drop=${_}
          >
            ${ft(t,o.previewAspect,r=>{t.photoUploadModal={...t.photoUploadModal,previewAspect:r},t.host.requestUpdate()})}

            <canvas
              id="latter-upload-crop-canvas"
              role="application"
              tabindex="0"
              aria-label=${t.t("photo_edit.crop_canvas_aria")}
              aria-describedby="upload-crop-hint"
              width=${String(p.width)}
              height=${String(p.height)}
              @pointerdown=${M.onPointerDown}
              @pointermove=${M.onPointerMove}
              @pointerup=${M.onPointerUp}
              @pointercancel=${M.onPointerUp}
              @lostpointercapture=${M.onPointerUp}
              @keydown=${r=>mt(r,()=>(t.photoUploadModal.files[t.photoUploadModal.activeIndex]||t.photoUploadModal.files[0])?.crop||{...x},()=>{let h=t.photoUploadModal.files[t.photoUploadModal.activeIndex]||t.photoUploadModal.files[0],w=h?.objectUrl?f.get(h.objectUrl):null;return{width:w?.naturalWidth||h?.width||p.width,height:w?.naturalHeight||h?.height||p.height}},v,b,()=>t.announcePolite(t.t("photo_edit.crop_centered")),h=>t.announcePolite(t.t("photo_edit.crop_panned",{x:Math.round(h.x*100),y:Math.round(h.y*100)})),o.uploading)}
              class="crop-canvas ${o.previewAspect==="round"?"round":""}"
            ></canvas>

            <p id="upload-crop-hint" class="row-description">${t.t("photo_edit.crop_hint")}</p>

            <div class="crop-controls-row">
              <div class="crop-zoom-control">
                <label for="upload-crop-zoom">${t.t("photo_edit.zoom_label")}</label>
                <input
                  type="range"
                  id="upload-crop-zoom"
                  min="1"
                  max="3"
                  step="0.05"
                  aria-valuetext=${C(`${$(n?.crop.zoom??1,t.hass,2,2)}\xD7`)}
                  ?disabled=${o.uploading}
                  .value=${C(String(n?.crop.zoom??1))}
                  @input=${r=>{let h=r.currentTarget,w=Number(h.value)||1,U=t.photoUploadModal.files[t.photoUploadModal.activeIndex]||t.photoUploadModal.files[0],k=q({...U?.crop||x,zoom:w});h.setAttribute("aria-valuetext",`${$(k.zoom,t.hass,2,2)}\xD7`);let V=h.parentElement?.querySelector(".kv-value");V&&(V.textContent=`${$(k.zoom,t.hass,2,2)}\xD7`),v(k,h)}}
                  @change=${r=>b(r.currentTarget)}
                />
                <span
                  class="kv-value"
                  .textContent=${C(`${$(n?.crop.zoom??1,t.hass,2,2)}\xD7`)}
                ></span>
              </div>
              <button
                type="button"
                id="btn-upload-reset-crop"
                ?disabled=${o.uploading}
                @click=${()=>i({crop:{...x}})}
                class="btn btn-text btn-compact"
              >
                ${t.t("photo_edit.reset_crop")}
              </button>
            </div>
          </div>

          <div class="stacked-field">
            <label for="upload-photo-name">${t.t("photo_edit.name_label")}</label>
            <input
              type="text"
              id="upload-photo-name"
              maxlength=${String(L.photo_name_max_len)}
              placeholder=${t.t("photo_edit.name_placeholder")}
              ?disabled=${o.uploading}
              .value=${H(n?.name||"")}
              @input=${r=>i({name:r.currentTarget.value})}
            />
          </div>

          ${o.files.length>1?u`<div class="crop-filmstrip" role="list">
                ${Q(o.files,r=>r.id,(r,h)=>u`<div
                    role="listitem"
                    class="crop-filmstrip-item ${h===o.activeIndex?"active":""}"
                  >
                    <button
                      type="button"
                      aria-label=${t.t("photo_upload.select_staged_aria",{name:r.name})}
                      aria-current=${h===o.activeIndex?"true":m}
                      ?disabled=${o.uploading}
                      @click=${()=>{t.photoUploadModal={...t.photoUploadModal,activeIndex:h},t.host.requestUpdate()}}
                      class="crop-filmstrip-btn"
                    >
                      <img
                        id=${`latter-upload-thumb-${r.id}`}
                        src=${r.objectUrl}
                        loading="lazy"
                        decoding="async"
                        width="56"
                        height="56"
                        alt=""
                        class="crop-filmstrip-thumb"
                      />
                    </button>
                    ${o.uploading?m:u`<button
                          type="button"
                          aria-label=${t.t("photo_upload.remove_staged_aria",{name:r.name})}
                          @click=${()=>t.entity.removeStagedUpload(h)}
                          class="crop-filmstrip-remove"
                        >
                          ×
                        </button>`}
                  </div>`)}
              </div>`:m}

          <div class="stacked-field">
            <label for="upload-photo-collection">${t.t("photo_upload.collection_label")}</label>
            <div class="input-action-row">
              <select
                id="upload-photo-collection"
                ?disabled=${o.uploading||o.creatingCollection}
                .value=${C(o.collectionId)}
                @change=${r=>{t.photoUploadModal={...t.photoUploadModal,collectionId:r.currentTarget.value},t.host.requestUpdate()}}
              >
                <option value="" .selected=${C(!o.collectionId)}>
                  ${t.t("photo_upload.no_collection")}
                </option>
                ${l.map(r=>u`<option value=${r.id} .selected=${C(o.collectionId===r.id)}>
                    ${r.name}
                  </option>`)}
              </select>
              ${o.newCollectionOpen?m:u`<button
                    type="button"
                    id="btn-upload-new-collection"
                    ?disabled=${o.uploading||o.creatingCollection}
                    @click=${()=>{t.photoUploadModal={...t.photoUploadModal,newCollectionOpen:!0,newCollectionName:""},t.host.requestUpdate()}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${t.t("photos.new_collection_btn")}
                  </button>`}
            </div>
            ${o.newCollectionOpen?u`<div class="input-action-row">
                  <input
                    type="text"
                    id="input-upload-new-collection-name"
                    maxlength=${String(L.photo_collection_name_max_len)}
                    aria-label=${t.t("photos.new_collection_btn")}
                    placeholder=${t.t("photos.new_collection_placeholder")}
                    ?disabled=${o.uploading||o.creatingCollection}
                    .value=${H(o.newCollectionName)}
                    @input=${r=>{t.photoUploadModal={...t.photoUploadModal,newCollectionName:r.currentTarget.value},t.host.requestUpdate()}}
                    @keydown=${r=>{J(r)?(r.preventDefault(),t.entity.createUploadCollection()):r.key==="Escape"&&(r.preventDefault(),r.stopPropagation(),t.photoUploadModal={...t.photoUploadModal,newCollectionOpen:!1,newCollectionName:""},t.host.requestUpdate())}}
                  />
                  <button
                    type="button"
                    id="btn-upload-create-collection"
                    ?disabled=${o.uploading||o.creatingCollection||!o.newCollectionName.trim()}
                    @click=${()=>{t.entity.createUploadCollection()}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${t.t("photos.create_collection")}
                  </button>
                  <button
                    type="button"
                    id="btn-upload-cancel-collection"
                    ?disabled=${o.uploading||o.creatingCollection}
                    @click=${()=>{t.photoUploadModal={...t.photoUploadModal,newCollectionOpen:!1,newCollectionName:""},t.host.requestUpdate()}}
                    class="btn btn-text btn-compact"
                  >
                    ${t.t("action.cancel")}
                  </button>
                </div>`:m}
          </div>

          ${o.uploading?u`<div class="stack">
                <div class="photo-upload-status">
                  <span>
                    ${t.t("photo_upload.uploading_progress",{current:$(o.currentIndex,t.hass,0),total:$(o.totalCount||o.files.length,t.hass,0),percent:$(o.currentPercent,t.hass,0)})}
                  </span>
                </div>
                <progress
                  aria-label=${t.t("wp_gallery.upload_progress_aria")}
                  max="100"
                  value=${String(o.currentPercent)}
                  class="upload-progress"
                ></progress>
              </div>`:m}`}

      <div class="dialog-actions">
        <button
          type="button"
          ?disabled=${c}
          @click=${e}
          class="btn btn-secondary"
        >
          ${t.t("action.cancel")}
        </button>
        <button
          type="button"
          id="btn-upload-submit-all"
          ?disabled=${c||o.files.length===0}
          @click=${()=>{t.entity.uploadAllStagedPhotos()}}
          class="btn btn-primary"
        >
          ${o.uploading?t.t("wp_gallery.uploading"):I}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}function $t(t){let o=t.photoEditModal,c=()=>{t.photoEditModal.open&&!t.photoEditModal.busy&&t.entity.closePhotoEditModal()},e=s=>{O(s)||c()},a=W(c,()=>t.photoEditModal.busy);if(!o.open||!o.photoId)return u`<dialog
      id="latter-photo-edit-modal"
      aria-labelledby="latter-photo-edit-title"
      closedby=${o.busy?"none":"any"}
      @cancel=${a.onCancel}
      @close=${e}
      @pointerdown=${a.onPointerDown}
      @click=${a.onClick}
      class="studio-dialog photo-dialog"
    >
      ${m}
    </dialog>`;let d=o.photo??t.photoKnownMetaCache.get(o.photoId)??null,l=!d,n=d?nt(d):!1,p=t.state?.photo_collections||[],i=!l&&!n&&p.length===0,v=B(o.previewAspect),b=(s,g)=>{t.photoEditModal={...t.photoEditModal,crop:s};let _=R(g);_?A(_,t,!0):t.host.requestUpdate()},M=s=>{let g=R(s);g&&(Y(t),z(g,t,!0)),t.host.requestUpdate()},y=vt(()=>t.photoEditModal.crop,()=>{let s=d?.orig_url||d?.thumb_url||"",g=s?f.get(s):null;return{width:g?.naturalWidth||d?.width||v.width,height:g?.naturalHeight||d?.height||v.height}},(s,g)=>b(s,g),s=>M(s),o.busy||!n),E=s=>{let _=o.collections.includes(s)?o.collections.filter(I=>I!==s):[...o.collections,s];t.photoEditModal={...t.photoEditModal,collections:_},t.host.requestUpdate()};return u`<dialog
    id="latter-photo-edit-modal"
    aria-labelledby="latter-photo-edit-title"
    closedby=${o.busy?"none":"any"}
    @cancel=${a.onCancel}
    @close=${e}
    @pointerdown=${a.onPointerDown}
    @click=${a.onClick}
    class="studio-dialog photo-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-photo-edit-title" class="dialog-title">
          ${t.t("photo_edit.title")}
        </h1>
        ${d?.width&&d?.height?u`<span class="chip">
              ${t.t("photo_edit.dimensions_meta",{width:$(d.width,t.hass,0),height:$(d.height,t.hass,0)})}
            </span>`:m}
      </div>

      ${t.modalError?u`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${t.modalError}</span></div>
          </div>`:m}

      ${l?u`<div role="alert" class="alert alert-warning">
            <div class="alert-body"><span>${t.t("photo_edit.vanished")}</span></div>
          </div>`:n?u`<div class="crop-stage-wrap">
              ${ft(t,o.previewAspect,s=>{t.photoEditModal={...t.photoEditModal,previewAspect:s},t.host.requestUpdate()})}

              <canvas
                id="latter-edit-crop-canvas"
                role="application"
                tabindex="0"
                aria-label=${t.t("photo_edit.crop_canvas_aria")}
                aria-describedby="edit-crop-hint"
                width=${String(v.width)}
                height=${String(v.height)}
                @pointerdown=${y.onPointerDown}
                @pointermove=${y.onPointerMove}
                @pointerup=${y.onPointerUp}
                @pointercancel=${y.onPointerUp}
                @lostpointercapture=${y.onPointerUp}
                @keydown=${s=>mt(s,()=>t.photoEditModal.crop,()=>{let g=d?.orig_url||d?.thumb_url||"",_=g?f.get(g):null;return{width:_?.naturalWidth||d?.width||v.width,height:_?.naturalHeight||d?.height||v.height}},b,M,()=>t.announcePolite(t.t("photo_edit.crop_centered")),g=>t.announcePolite(t.t("photo_edit.crop_panned",{x:Math.round(g.x*100),y:Math.round(g.y*100)})),o.busy||!n)}
                class="crop-canvas ${o.previewAspect==="round"?"round":""}"
              ></canvas>

              <p id="edit-crop-hint" class="row-description">${t.t("photo_edit.crop_hint")}</p>

              <div class="crop-controls-row">
                <div class="crop-zoom-control">
                  <label for="edit-crop-zoom">${t.t("photo_edit.zoom_label")}</label>
                  <input
                    type="range"
                    id="edit-crop-zoom"
                    min="1"
                    max="3"
                    step="0.05"
                    aria-valuetext=${C(`${$(o.crop.zoom,t.hass,2,2)}\xD7`)}
                    ?disabled=${o.busy}
                    .value=${C(String(o.crop.zoom))}
                    @input=${s=>{let g=s.currentTarget,_=Number(g.value)||1,I=q({...t.photoEditModal.crop,zoom:_});g.setAttribute("aria-valuetext",`${$(I.zoom,t.hass,2,2)}\xD7`);let r=g.parentElement?.querySelector(".kv-value");r&&(r.textContent=`${$(I.zoom,t.hass,2,2)}\xD7`),b(I,g)}}
                    @change=${s=>M(s.currentTarget)}
                  />
                  <span
                    class="kv-value"
                    .textContent=${C(`${$(o.crop.zoom,t.hass,2,2)}\xD7`)}
                  ></span>
                </div>
                <button
                  type="button"
                  id="btn-edit-reset-crop"
                  ?disabled=${o.busy}
                  @click=${()=>{t.photoEditModal={...t.photoEditModal,crop:{...x}},t.host.requestUpdate()}}
                  class="btn btn-text btn-compact"
                >
                  ${t.t("photo_edit.reset_crop")}
                </button>
              </div>
            </div>

            <div class="stacked-field">
              <label for="edit-photo-name">${t.t("photo_edit.name_label")}</label>
              <input
                type="text"
                id="edit-photo-name"
                maxlength=${String(L.photo_name_max_len)}
                placeholder=${t.t("photo_edit.name_placeholder")}
                ?disabled=${o.busy}
                .value=${H(o.name)}
                @input=${s=>{t.photoEditModal={...t.photoEditModal,name:s.currentTarget.value}}}
              />
            </div>`:u`<div class="photo-pool-preview">
            ${d?.thumb_url?u`<img
                  src=${d.thumb_url}
                  alt=${d.name||d.id}
                  class="photo-pool-thumb"
                />`:m}
            <div class="photo-pool-info">
              <span class="photo-pool-title">${d?.name||o.photoId}</span>
              <span class="photo-pool-meta">${t.t("wp_gallery.builtin")}</span>
            </div>
          </div>`}

      ${d?.media_source_path?u`<p class="help-text">
            ${t.t("photo_edit.source_media",{path:d.media_source_path})}
          </p>`:m}

      ${l?m:u`<div class="stacked-field">
            <span class="field-label">${t.t("photo_edit.collections_label")}</span>
            ${p.length>0?u`<div role="group" aria-label=${t.t("photo_edit.collections_label")} class="pill-list">
                  ${p.map(s=>{let g=o.collections.includes(s.id);return u`<span class="pill ${g?"enabled":""}">
                      <button
                        type="button"
                        aria-pressed=${g?"true":"false"}
                        ?disabled=${o.busy}
                        @click=${()=>E(s.id)}
                        class="pill-toggle"
                      >
                        ${s.name}
                      </button>
                    </span>`})}
                </div>`:u`<p class="row-description">${t.t("photo_edit.collections_empty")}</p>`}
          </div>`}

      <div class="dialog-actions ${n?"with-secondary":""}">
        ${n?u`<button
              type="button"
              id="btn-edit-delete-photo"
              ?disabled=${o.busy||!t.can("photos.write")}
              @click=${()=>{let s=o.photoId,g=o.name||d?.name||s;c(),t.entity.requestDeletePhoto(s,g)}}
              class="btn btn-danger"
            >
              ${t.t("action.delete")}
            </button>`:m}
        <div class="dialog-actions-end">
          <button
            type="button"
            ?disabled=${o.busy}
            @click=${c}
            class="btn btn-secondary"
          >
            ${l?t.t("action.close"):t.t("action.cancel")}
          </button>
          ${l?m:u`<button
                type="button"
                id="btn-edit-save-photo"
                ?disabled=${o.busy||i||!t.can("photos.write")}
                @click=${()=>{t.entity.savePhotoEditModal()}}
                class="btn btn-primary"
              >
                ${t.t("action.save")}
              </button>`}
        </div>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}var wt=[ot,it,tt,lt,dt,et],X=class extends j{static styles=wt;trackedObjectUrls=new Set;disconnectedCallback(){for(let o of this.trackedObjectUrls)P(o);this.trackedObjectUrls.clear(),gt(),super.disconnectedCallback()}updated(o){let c=this.store;if(!c)return;let e=c.photoUploadModal,a=new Set(e.files.map(d=>d.objectUrl).filter(Boolean));for(let d of this.trackedObjectUrls)a.has(d)||P(d);this.trackedObjectUrls=a,this.syncNativeDialog("latter-photo-upload-modal",e.open,!!c.confirmModal.open),e.open&&!c.confirmModal.open&&K(this.renderRoot,c)}render(){let o=this.store;return o?bt(o):m}},G=class extends j{static styles=wt;trackedPhotoUrls=new Set;disconnectedCallback(){for(let o of this.trackedPhotoUrls)P(o);this.trackedPhotoUrls.clear(),super.disconnectedCallback()}updated(o){let c=this.store;if(!c)return;let e=c.photoEditModal,a=new Set;e.photo?.orig_url&&a.add(e.photo.orig_url),e.photo?.thumb_url&&a.add(e.photo.thumb_url);for(let d of this.trackedPhotoUrls)a.has(d)||P(d);this.trackedPhotoUrls=a,this.syncNativeDialog("latter-photo-edit-modal",e.open,!!c.confirmModal.open),e.open&&!c.confirmModal.open&&K(this.renderRoot,c)}render(){let o=this.store;return o?$t(o):m}};typeof customElements<"u"&&!customElements.get("latter-photo-upload-dialog")&&customElements.define("latter-photo-upload-dialog",X);typeof customElements<"u"&&!customElements.get("latter-photo-edit-dialog")&&customElements.define("latter-photo-edit-dialog",G);export{G as LatterPhotoEditDialog,X as LatterPhotoUploadDialog};
