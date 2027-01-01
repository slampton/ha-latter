// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import"./latter-studio-chunk-chunk-SXOGTIS3.js";import"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as o,d as i,i as m,j as f,p as S,t as P,u as k}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as d,aa as w,c as v}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var A="M10,4H4C2.89,4 2,4.89 2,6V18A2,2 0 0,0 4,20H20A2,2 0 0,0 22,18V8C22,6.89 21.1,6 20,6H12L10,4Z",c=v.media_import_batch_max,p=w;function O(t){let e=t.mediaImportModal,u=()=>{t.mediaImportModal.open&&!t.mediaImportModal.importing&&t.entity.closeMediaImportModal()},y=a=>{P(a)||u()},s=k(u,()=>t.mediaImportModal.importing);if(!e.open)return o`<dialog
      id="latter-media-import-modal"
      aria-labelledby="latter-media-import-title"
      closedby=${e.importing?"none":"any"}
      @cancel=${s.onCancel}
      @close=${y}
      @pointerdown=${s.onPointerDown}
      @click=${s.onClick}
      class="studio-dialog photo-dialog"
    >
      ${i}
    </dialog>`;let x=t.state?.photo_collections||[],$=e.images.filter(a=>!a.too_large),h=$.slice(0,c),b=new Set(e.selectedPaths),I=h.length>0&&h.every(a=>b.has(a.relpath)),g=Math.max(1,Math.ceil(e.images.length/p)),n=Math.max(1,Math.min(e.page||1,g)),C=e.images.slice((n-1)*p,n*p),r=e.subpath?e.subpath.split("/").filter(Boolean):[],E=(r.length>0?r[r.length-1]:void 0)??(e.root||t.t("media_import.default_root")),T=a=>{if(!b.has(a)&&e.selectedPaths.length>=c){t.showToast(t.t("media_import.batch_limit_error",{max:c}),!0);return}let l=b.has(a)?e.selectedPaths.filter(_=>_!==a):[...e.selectedPaths,a];t.mediaImportModal={...t.mediaImportModal,selectedPaths:l},t.host.requestUpdate()},F=()=>{if(I){t.mediaImportModal={...t.mediaImportModal,selectedPaths:[]},t.host.requestUpdate();return}let a=h.map(l=>l.relpath);t.mediaImportModal={...t.mediaImportModal,selectedPaths:a},$.length>c&&t.showToast(t.t("media_import.batch_limit_selected",{max:c})),t.host.requestUpdate()},N=e.importing?t.t("media_import.importing_btn"):e.selectedPaths.length===1?t.t("media_import.import_btn_one"):t.t("media_import.import_btn_many",{count:d(e.selectedPaths.length,t.hass,0)});return o`<dialog
    id="latter-media-import-modal"
    aria-labelledby="latter-media-import-title"
    closedby=${e.importing?"none":"any"}
    @cancel=${s.onCancel}
    @close=${y}
    @pointerdown=${s.onPointerDown}
    @click=${s.onClick}
    class="studio-dialog photo-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-media-import-title" class="dialog-title">
          ${t.t("media_import.title")}
        </h1>
        ${e.roots.length>1?o`<select
              id="media-import-root-select"
              aria-label=${t.t("media_import.root_label")}
              ?disabled=${e.loading||e.importing}
              .value=${m(e.root)}
              @change=${a=>{t.entity.browseMediaFolder(a.currentTarget.value,"")}}
            >
              ${e.roots.map(a=>o`<option value=${a.id} .selected=${m(a.id===e.root)}>
                  ${a.name}
                </option>`)}
            </select>`:i}
      </div>

      <p class="dialog-text">${t.t("media_import.subtitle")}</p>

      ${t.modalError?o`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${t.modalError}</span></div>
          </div>`:i}

      ${e.error?o`<div role="alert" class="alert alert-error">
            <span>${e.error}</span>
          </div>`:i}

      ${e.roots.length>0?o`<nav class="media-breadcrumbs" aria-label=${t.t("media_import.root_label")}>
            ${e.parentSubpath!==null?o`<button
                  type="button"
                  id="btn-media-up"
                  ?disabled=${e.loading||e.importing}
                  @click=${()=>{t.entity.browseMediaFolder(e.root,e.parentSubpath||"")}}
                  class="btn btn-secondary btn-compact"
                >
                  ${t.t("media_import.up_folder")}
                </button>`:i}
            <button
              type="button"
              ?disabled=${e.loading||e.importing||!e.subpath}
              aria-current=${e.subpath?i:"page"}
              @click=${()=>{t.entity.browseMediaFolder(e.root,"")}}
              class="btn btn-text btn-compact"
            >
              ${e.roots.find(a=>a.id===e.root)?.name||e.root}
            </button>
            ${r.map((a,l)=>{let _=r.slice(0,l+1).join("/"),M=l===r.length-1;return o`<span aria-hidden="true">/</span>
                <button
                  type="button"
                  ?disabled=${e.loading||e.importing||M}
                  aria-current=${M?"page":i}
                  @click=${()=>{t.entity.browseMediaFolder(e.root,_)}}
                  class="btn btn-text btn-compact"
                >
                  ${a}
                </button>`})}
            ${$.length>0?o`<button
                  type="button"
                  id="btn-media-select-all"
                  ?disabled=${e.loading||e.importing}
                  @click=${F}
                  class="btn btn-secondary btn-compact"
                >
                  ${I?t.t("media_import.clear_folder_selection"):t.t("media_import.select_all_folder")}
                </button>`:i}
          </nav>`:i}

      <div class="media-scroll-area">
        ${e.loading?o`<div role="status" class="loading-state">${t.t("common.loading")}</div>`:e.roots.length===0&&!e.error?o`<p class="empty-state">${t.t("media_import.empty_roots")}</p>`:e.folders.length===0&&e.images.length===0?o`<p class="empty-state">${t.t("media_import.empty_folder")}</p>`:o`${e.folders.length>0?o`<div class="media-folder-list">
                        ${e.folders.map(a=>o`<button
                            type="button"
                            ?disabled=${e.importing}
                            @click=${()=>{t.entity.browseMediaFolder(e.root,a.subpath)}}
                            class="media-folder-btn"
                          >
                            ${S(A)}
                            <span>${a.name}</span>
                          </button>`)}
                      </div>`:i}
                  ${e.images.length>0?o`<div class="photo-grid">
                        ${C.map(a=>{let l=b.has(a.relpath);return o`<div class="photo-tile ${l?"selected":""}">
                            <button
                              type="button"
                              aria-label=${a.name}
                              aria-pressed=${l?"true":"false"}
                              ?disabled=${a.too_large||e.importing}
                              @click=${()=>T(a.relpath)}
                              class="photo-tile-thumb-btn"
                            >
                              <span class="photo-tile-check-badge" aria-hidden="true">
                                ${l?"\u2713":""}
                              </span>
                              ${a.thumb_url?o`<img
                                    src=${a.thumb_url}
                                    alt=""
                                    loading="lazy"
                                    decoding="async"
                                    width="180"
                                    height="180"
                                    class="photo-tile-img"
                                  />`:i}
                              ${a.too_large?o`<span class="photo-tile-badge">
                                    ${t.t("media_import.too_large")}
                                  </span>`:a.already_imported?o`<span class="photo-tile-badge">
                                      ${t.t("media_import.already_imported")}
                                    </span>`:i}
                            </button>
                            <div class="photo-tile-meta">
                              <span class="photo-tile-name">${a.name}</span>
                            </div>
                          </div>`})}
                      </div>
                      ${g>1?o`<nav
                            aria-label=${t.t("common.pagination_nav_aria")}
                            class="photo-pagination"
                          >
                            <span class="row-description">
                              ${t.t("photos.page_status",{start:d((n-1)*p+1,t.hass,0),end:d(Math.min(n*p,e.images.length),t.hass,0),total:d(e.images.length,t.hass,0)})}
                            </span>
                            <div class="photo-toolbar-end">
                              <button
                                type="button"
                                id="btn-media-page-prev"
                                ?disabled=${n<=1||e.importing}
                                @click=${()=>{t.mediaImportModal={...t.mediaImportModal,page:Math.max(1,n-1)},t.host.requestUpdate()}}
                                class="btn btn-secondary btn-compact"
                              >
                                ${t.t("photos.prev_page")}
                              </button>
                              <button
                                type="button"
                                id="btn-media-page-next"
                                ?disabled=${n>=g||e.importing}
                                @click=${()=>{t.mediaImportModal={...t.mediaImportModal,page:Math.min(g,n+1)},t.host.requestUpdate()}}
                                class="btn btn-secondary btn-compact"
                              >
                                ${t.t("photos.next_page")}
                              </button>
                            </div>
                          </nav>`:i}`:i}`}
      </div>

      ${e.images.length>0?o`<div class="stack">
            <div class="input-action-row">
              <select
                id="media-import-collection"
                aria-label=${t.t("media_import.collection_label")}
                ?disabled=${e.importing||e.useNewFolderCollection}
                .value=${m(e.collectionId)}
                @change=${a=>{t.mediaImportModal={...t.mediaImportModal,collectionId:a.currentTarget.value},t.host.requestUpdate()}}
              >
                <option value="" .selected=${m(!e.collectionId)}>
                  ${t.t("photo_upload.no_collection")}
                </option>
                ${x.map(a=>o`<option value=${a.id} .selected=${m(e.collectionId===a.id)}>
                    ${a.name}
                  </option>`)}
              </select>
              <button
                type="button"
                id="btn-media-new-col-from-folder"
                aria-pressed=${e.useNewFolderCollection?"true":"false"}
                ?disabled=${e.importing}
                @click=${()=>{let a=!e.useNewFolderCollection;t.mediaImportModal={...t.mediaImportModal,useNewFolderCollection:a,newCollectionName:a?E:""},t.host.requestUpdate()}}
                class="btn btn-secondary btn-compact"
              >
                ${t.t("media_import.new_from_folder")}
              </button>
            </div>
            ${e.useNewFolderCollection?o`<div class="stacked-field">
                  <label for="media-import-new-col-name">
                    ${t.t("media_import.new_collection_name")}
                  </label>
                  <input
                    type="text"
                    id="media-import-new-col-name"
                    maxlength=${String(v.photo_collection_name_max_len)}
                    ?disabled=${e.importing}
                    .value=${f(e.newCollectionName)}
                    @input=${a=>{t.mediaImportModal={...t.mediaImportModal,newCollectionName:a.currentTarget.value}}}
                  />
                </div>`:i}
          </div>`:i}

      ${e.importing&&t.mediaImportProgress?o`<div class="stack">
            <div role="status" class="photo-upload-status">
              <span>
                ${t.t("media_import.progress_batch",{done:d(t.mediaImportProgress.done,t.hass,0),total:d(t.mediaImportProgress.total,t.hass,0)})}
              </span>
            </div>
            <progress
              aria-label=${t.t("media_import.importing_btn")}
              max=${String(Math.max(1,t.mediaImportProgress.total))}
              value=${String(t.mediaImportProgress.done)}
              class="upload-progress"
            ></progress>
          </div>`:i}

      <div class="dialog-actions">
        <button
          type="button"
          ?disabled=${e.importing}
          @click=${u}
          class="btn btn-secondary"
        >
          ${t.t("action.cancel")}
        </button>
        <button
          type="button"
          id="btn-media-import-confirm"
          ?disabled=${e.importing||!t.can("photos.write")||e.selectedPaths.length===0}
          @click=${()=>{t.entity.importSelectedMedia()}}
          class="btn btn-primary"
        >
          ${N}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}export{O as renderMediaImportDialog};
