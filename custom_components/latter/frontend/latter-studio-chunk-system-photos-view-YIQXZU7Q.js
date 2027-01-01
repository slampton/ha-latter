// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import"./latter-studio-chunk-chunk-SXOGTIS3.js";import{b as F}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import{y as O,z as q}from"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as e,d as a,i as S,j as f,k as B,r as E}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as d,aa as P,ba as $,c as M,ca as k,da as T,ea as L}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var J="M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z",X="M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",tt=120,I=new WeakMap;function ot(t){let i=I.get(t);i&&(i.timer!==null&&(clearTimeout(i.timer),i.timer=null),i.committedQuery=t.photosSearch),t.cancelTransientTimer("photos_search")}function et(t,i){let n=I.get(t);n||(n={timer:null,committedQuery:t.photosSearch},I.set(t,n)),t.photosSearch=i,t.photosPage=1,t.cancelTransientTimer("photos_search"),n.timer!==null&&(clearTimeout(n.timer),n.timer=null),n.timer=setTimeout(()=>{n.timer=null,n.committedQuery=t.photosSearch,t.cancelTransientTimer("photos_search"),t.host.isConnected!==!1&&t.entity.loadPhotosPage(!0)},tt),t.registerTransientTimer("photos_search",()=>{ot(t)})}function pt(t){let i=t.state,n=i?.photo_collections||[],H=new Map(n.map(o=>[o.id,o.name])),N=t.photosFilterCollection===$||t.photosFilterCollection===k||t.photosFilterCollection===T||t.photosFilterCollection===L||n.some(o=>o.id===t.photosFilterCollection)?t.photosFilterCollection:$,c=I.get(t),Q=c&&c.timer!==null?c.committedQuery:t.photosSearch;c&&c.timer===null&&(c.committedQuery=t.photosSearch);let V=`${N}|${Q.trim()}|${Math.max(1,t.photosPage||1)}|${i?.wallpaper_token??0}`;t.ws.hass&&!t.photosPageLoading&&!t.photosPageError&&t.photosPageQueryKey!==V&&(!c||c.timer===null)&&queueMicrotask(()=>{t.currentScope==="system"&&t.currentViewId==="photos"&&t.entity.loadPhotosPage()});let b=t.photosPageData,g=b?.counts||i?.photo_library_counts||{},K=Number(g[$]??0),z=Number(g[k]??0),Z=Number(g[T]??0),W=Number(g[L]??0),h=b?.items||[],_=b?.total??h.length,w=Math.max(1,b?.total_pages??Math.ceil(_/P)),m=Math.min(Math.max(1,b?.page??(t.photosPage||1)),w),R=(m-1)*P,s=t.photosSelectedIds.size,y=0;for(let o of t.photosSelectedIds){let l=t.photoKnownMetaCache.get(o);(l?O(l):o.startsWith("photo:"))&&(y+=1)}let U=o=>{t.photosFilterCollection=o,t.photosPage=1,t.entity.loadPhotosPage(!0)},G=o=>{t.photosSelectedIds.has(o)?t.photosSelectedIds.delete(o):t.photosSelectedIds.add(o),t.host.requestUpdate()},j=[{id:$,label:t.t("photos.filter_all"),count:K},{id:k,label:t.t("photos.filter_defaults"),count:z},{id:T,label:t.t("photos.filter_my_photos"),count:Z},{id:L,label:t.t("photos.filter_uncategorized"),count:W}],u=t.can("photos.write");return e`<section id="view-photos" class="stack">
    ${F({id:"card-photo-library",handoffActive:t.isHandoffTarget("card-photo-library"),title:t.t("card.photo_library"),subtitle:t.t("photos.subtitle"),headerActions:e`<button
          type="button"
          id="btn-photos-upload"
          ?disabled=${!u}
          @click=${()=>t.entity.openPhotoUploadModal()}
          class="btn ${t.photosNewCollectionOpen?"btn-secondary":"btn-primary"} btn-compact"
        >
          ${t.t("photos.upload_btn")}
        </button>
        <button
          type="button"
          id="btn-photos-import-media"
          ?disabled=${!u}
          @click=${()=>t.entity.openMediaImportModal()}
          class="btn btn-secondary btn-compact"
        >
          ${t.t("photos.import_media_btn")}
        </button>
        <button
          type="button"
          id="btn-photos-new-collection"
          ?disabled=${!u}
          aria-expanded=${String(t.photosNewCollectionOpen)}
          aria-controls="photos-new-collection-bar"
          @click=${()=>{t.photosNewCollectionOpen=!t.photosNewCollectionOpen,t.photosNewCollectionOpen||(t.photosNewCollectionName=""),t.host.requestUpdate()}}
          class="btn btn-secondary btn-compact"
        >
          ${t.t("photos.new_collection_btn")}
        </button>`,contentClass:"stack",body:e`${t.photosNewCollectionOpen?e`<div id="photos-new-collection-bar" class="input-action-row">
              <input
                type="text"
                id="input-new-collection-name"
                maxlength=${String(M.photo_collection_name_max_len)}
                aria-label=${t.t("photos.new_collection_btn")}
                placeholder=${t.t("photos.new_collection_placeholder")}
                .value=${f(t.photosNewCollectionName)}
                @input=${o=>{t.photosNewCollectionName=o.currentTarget.value}}
                @keydown=${o=>{E(o)?(o.preventDefault(),t.entity.createPhotoCollection(t.photosNewCollectionName)):o.key==="Escape"&&(t.photosNewCollectionOpen=!1,t.photosNewCollectionName="",t.host.requestUpdate())}}
              />
              <button
                type="button"
                id="btn-create-collection-submit"
                ?disabled=${t.isCommandPending("create_photo_collection")}
                @click=${()=>{t.entity.createPhotoCollection(t.photosNewCollectionName)}}
                class="btn btn-primary btn-compact"
              >
                ${t.t("photos.create_collection")}
              </button>
              <button
                type="button"
                @click=${()=>{t.photosNewCollectionOpen=!1,t.photosNewCollectionName="",t.host.requestUpdate()}}
                class="btn btn-text btn-compact"
              >
                ${t.t("action.cancel")}
              </button>
            </div>`:a}

        <div id="photos-collection-strip" class="collection-strip" role="group" aria-label=${t.t("photo_edit.collections_label")}>
          ${j.map(o=>{let l=N===o.id;return e`<div class="collection-chip-wrap ${l?"active":""}">
              <button
                type="button"
                data-collection-filter=${o.id}
                aria-pressed=${l?"true":"false"}
                @click=${()=>U(o.id)}
                class="collection-chip-btn"
              >
                <span>${o.label}</span>
                <span>(${d(o.count,t.hass,0)})</span>
              </button>
            </div>`})}

          ${n.map(o=>{let l=N===o.id;return t.photosRenamingCollectionId===o.id?e`<div class="input-action-row">
                <input
                  type="text"
                  id="input-rename-collection"
                  maxlength=${String(M.photo_collection_name_max_len)}
                  aria-label=${t.t("photos.rename_collection_aria",{name:o.name})}
                  placeholder=${t.t("photos.rename_collection_placeholder")}
                  .value=${f(t.photosRenamingCollectionName)}
                  @input=${p=>{t.photosRenamingCollectionName=p.currentTarget.value}}
                  @keydown=${p=>{E(p)?(p.preventDefault(),t.entity.renamePhotoCollection(o.id,t.photosRenamingCollectionName)):p.key==="Escape"&&(t.photosRenamingCollectionId="",t.photosRenamingCollectionName="",t.host.requestUpdate())}}
                />
                <button
                  type="button"
                  ?disabled=${t.isCommandPending(`rename_photo_collection:${o.id}`)}
                  @click=${()=>{t.entity.renamePhotoCollection(o.id,t.photosRenamingCollectionName)}}
                  class="btn btn-secondary btn-compact"
                >
                  ${t.t("action.save")}
                </button>
                <button
                  type="button"
                  @click=${()=>{t.photosRenamingCollectionId="",t.photosRenamingCollectionName="",t.host.requestUpdate()}}
                  class="btn btn-text btn-compact"
                >
                  ${t.t("action.cancel")}
                </button>
              </div>`:e`<div class="collection-chip-wrap ${l?"active":""}">
              <button
                type="button"
                data-collection-filter=${o.id}
                aria-pressed=${l?"true":"false"}
                @click=${()=>U(o.id)}
                class="collection-chip-btn"
              >
                <span>${o.name}</span>
                <span>(${d(o.count,t.hass,0)})</span>
              </button>
              <button
                type="button"
                ?disabled=${!u}
                aria-label=${t.t("photos.rename_collection_aria",{name:o.name})}
                @click=${()=>{t.photosRenamingCollectionId=o.id,t.photosRenamingCollectionName=o.name,t.host.requestUpdate()}}
                class="collection-chip-action"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d=${J} /></svg>
              </button>
              <button
                type="button"
                aria-label=${t.t("photos.delete_collection_aria",{name:o.name})}
                ?disabled=${!u||t.isCommandPending(`delete_photo_collection:${o.id}`)}
                @click=${()=>t.entity.requestDeletePhotoCollection(o.id,o.name)}
                class="collection-chip-action"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d=${X} /></svg>
              </button>
            </div>`})}
        </div>

        <div class="photo-toolbar">
          <search class="photo-toolbar-start">
            <input
              type="search"
              id="input-photos-search"
              aria-label=${t.t("photos.search_aria")}
              placeholder=${t.t("photos.search_placeholder")}
              .value=${f(t.photosSearch)}
              @input=${o=>{et(t,o.currentTarget.value)}}
              class="photo-search-input"
            />
          </search>
          <div class="photo-toolbar-end">
            <button
              type="button"
              id="btn-photos-toggle-select"
              ?disabled=${!u}
              aria-pressed=${String(t.photosSelectMode)}
              @click=${()=>{t.photosSelectMode=!t.photosSelectMode,t.photosSelectMode||t.photosSelectedIds.clear(),t.host.requestUpdate()}}
              class="btn btn-secondary btn-compact"
            >
              ${t.photosSelectMode?t.t("photos.done_selecting_btn"):t.t("photos.select_mode_btn")}
            </button>
          </div>
        </div>

        ${t.photosSelectMode?e`<div id="photos-bulk-bar" class="photo-bulk-bar">
              <div class="photo-toolbar-start">
                <span class="chip chip-primary">
                  ${s===1?t.t("photos.selected_count_one"):t.t("photos.selected_count_many",{count:d(s,t.hass,0)})}
                </span>
                <button
                  type="button"
                  id="btn-photos-select-page"
                  @click=${()=>{for(let o of h)t.photosSelectedIds.add(o.id);t.host.requestUpdate()}}
                  class="btn btn-text btn-compact"
                >
                  ${t.t("photos.select_all_page")}
                </button>
                ${s>0?e`<button
                      type="button"
                      id="btn-photos-clear-selection"
                      @click=${()=>{t.photosSelectedIds.clear(),t.host.requestUpdate()}}
                      class="btn btn-text btn-compact"
                    >
                      ${t.t("photos.clear_selection")}
                    </button>`:a}
              </div>

              <div class="photo-toolbar-end">
                ${n.length>0?e`<select
                        id="select-bulk-collection"
                        aria-label=${t.t("photos.bulk_collection_aria")}
                        .value=${S(t.photosBulkTargetCollectionId)}
                        @change=${o=>{t.photosBulkTargetCollectionId=o.currentTarget.value,t.host.requestUpdate()}}
                      >
                        <option value="" .selected=${S(!t.photosBulkTargetCollectionId)}>
                          ${t.t("photos.bulk_choose_collection")}
                        </option>
                        ${n.map(o=>e`<option
                            value=${o.id}
                            .selected=${S(t.photosBulkTargetCollectionId===o.id)}
                          >
                            ${o.name}
                          </option>`)}
                      </select>
                      <button
                        type="button"
                        id="btn-bulk-add-collection"
                        ?disabled=${s===0||!t.photosBulkTargetCollectionId||t.isCommandPending("bulk_update_photos")}
                        @click=${()=>{t.entity.bulkUpdatePhotos({addCollection:t.photosBulkTargetCollectionId})}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${t.t("photos.bulk_add_to_collection")}
                      </button>
                      <button
                        type="button"
                        id="btn-bulk-remove-collection"
                        ?disabled=${s===0||!t.photosBulkTargetCollectionId||t.isCommandPending("bulk_update_photos")}
                        @click=${()=>{t.entity.bulkUpdatePhotos({removeCollection:t.photosBulkTargetCollectionId})}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${t.t("photos.bulk_remove_from_collection")}
                      </button>`:a}
                <button
                  type="button"
                  id="btn-bulk-delete-photos"
                  ?disabled=${y===0}
                  aria-describedby=${s>0&&y===0?"photos-delete-defaults-hint":a}
                  @click=${()=>t.entity.requestBulkDeletePhotos()}
                  class="btn btn-danger btn-compact"
                >
                  ${t.t("photos.bulk_delete_btn")}
                </button>
              </div>
              ${s>0&&y===0?e`<span id="photos-delete-defaults-hint" class="row-description">
                    ${t.t("photos.delete_defaults_hint")}
                  </span>`:a}
            </div>`:a}

        ${t.photosPageError?e`<div role="alert" class="alert alert-error">
              <div class="alert-body"><span>${t.photosPageError}</span></div>
              <button
                type="button"
                @click=${()=>{t.entity.loadPhotosPage(!0)}}
                class="btn btn-secondary btn-compact"
              >
                ${t.t("shell.retry")}
              </button>
            </div>`:a}

        <div id="photos-grid" class="photo-grid">
          ${t.photosPageLoading&&h.length===0?e`<p class="loading-state">${t.t("shell.loading")}</p>`:h.length===0?e`<p class="empty-state">${t.t("photos.empty_library")}</p>`:B(h,o=>o.id,o=>{let l=t.photosSelectedIds.has(o.id),x=q(o),p=O(o),D=o.thumb_url||"",v=(o.collections||[]).map(r=>H.get(r)).filter(r=>!!r),Y=()=>{t.photosSelectMode?G(o.id):t.entity.openPhotoEditModal(o)},C=x?t.t("photos.badge_dynamic"):p?o.source_kind==="media_import"?t.t("photos.badge_media"):"":t.t("photos.badge_default"),A=t.photosSelectMode?t.t("photos.select_photo_aria",{name:o.name||o.id}):t.t("photos.edit_photo_aria",{name:o.name||o.id});return e`<div
                    data-photo-id=${o.id}
                    class="photo-tile ${l?"selected":""}"
                  >
                    <button
                      type="button"
                      aria-label=${C?`${A}, ${C}`:A}
                      aria-pressed=${t.photosSelectMode?l?"true":"false":a}
                      @click=${Y}
                      class="photo-tile-thumb-btn"
                    >
                      ${t.photosSelectMode?e`<span class="photo-tile-check-badge" aria-hidden="true">
                            ${l?"\u2713":""}
                          </span>`:a}
                      ${D?e`<img
                            src=${D}
                            alt=""
                            loading="lazy"
                            decoding="async"
                            width="180"
                            height="180"
                            class="photo-tile-img"
                          />`:a}
                      ${C?e`<span class="photo-tile-badge">${C}</span>`:a}
                    </button>
                    <div class="photo-tile-meta">
                      <span class="photo-tile-name">${o.name||o.id}</span>
                      ${v.length>0?e`<div class="photo-tile-sub">
                            ${v.slice(0,2).map(r=>e`<span class="chip">${r}</span>`)}
                            ${v.length>2?e`<span class="chip">+${v.length-2}</span>`:a}
                          </div>`:a}
                    </div>
                  </div>`})}
        </div>

        ${_>P?e`<nav
              aria-label=${t.t("common.pagination_nav_aria")}
              class="photo-pagination"
            >
              <span class="row-description">
                ${t.t("photos.page_status",{start:d(R+1,t.hass,0),end:d(Math.min(R+h.length,_),t.hass,0),total:d(_,t.hass,0)})}
              </span>
              <div class="photo-toolbar-end">
                <button
                  type="button"
                  id="btn-photos-prev-page"
                  ?disabled=${m<=1||t.photosPageLoading}
                  @click=${()=>{t.photosPage=Math.max(1,m-1),t.entity.loadPhotosPage(!0)}}
                  class="btn btn-secondary btn-compact"
                >
                  ${t.t("photos.prev_page")}
                </button>
                <button
                  type="button"
                  id="btn-photos-next-page"
                  ?disabled=${m>=w||t.photosPageLoading}
                  @click=${()=>{t.photosPage=Math.min(w,m+1),t.entity.loadPhotosPage(!0)}}
                  class="btn btn-secondary btn-compact"
                >
                  ${t.t("photos.next_page")}
                </button>
              </div>
            </nav>`:a}`})}
  </section>`}export{pt as renderSystemPhotosView};
