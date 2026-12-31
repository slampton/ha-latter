// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{A as q,z as H}from"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as i,d as n,i as d,j as D,s as Q,t as K,u as B}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ca as s,ba as x,c as g,ca as A,da as U,ea as R,fa as N}from"./latter-studio-chunk-chunk-PO635SOY.js";var G=x,ie=120,$=new WeakMap;function f(e){let t=$.get(e);t&&(t.timer!==null&&(clearTimeout(t.timer),t.timer=null),t.committedQuery=e.photoPickerModal.search),e.cancelTransientTimer("photo_picker_search")}function ae(e,t){let a=$.get(e);a||(a={timer:null,committedQuery:e.photoPickerModal.search},$.set(e,a)),e.photoPickerModal={...e.photoPickerModal,search:t,page:1},e.cancelTransientTimer("photo_picker_search"),a.timer!==null&&(clearTimeout(a.timer),a.timer=null),a.timer=setTimeout(()=>{a.timer=null,a.committedQuery=e.photoPickerModal.search,e.cancelTransientTimer("photo_picker_search"),e.photoPickerModal.open&&e.host.isConnected!==!1&&e.entity.loadPhotoPickerPage(!0)},ie),e.registerTransientTimer("photo_picker_search",()=>{f(e)})}function pe(e){let t=e.photoPickerModal,a=()=>{e.photoPickerModal.open&&!e.photoPickerModal.busy&&(f(e),e.entity.closePhotoPickerModal())},S=o=>{K(o)||a()},p=B(a,()=>e.photoPickerModal.busy);if(!t.open)return f(e),i`<dialog
      id="latter-photo-picker-modal"
      aria-labelledby="latter-photo-picker-title"
      closedby=${t.busy?"none":"any"}
      @cancel=${p.onCancel}
      @close=${S}
      @pointerdown=${p.onPointerDown}
      @click=${p.onClick}
      class="studio-dialog photo-dialog"
    >
      ${n}
    </dialog>`;let V=t.target==="screensaver"||t.target==="group_screensaver"||t.target==="batch_screensaver",y=(t.target==="wallpaper"||t.target==="screensaver")&&String(e.state?.config?.display_shape||"square")==="circle"?"circle":"",T=e.state?.photo_collections||[],h=$.get(e),z=h&&h.timer!==null?h.committedQuery:t.search;h&&h.timer===null&&(h.committedQuery=t.search);let v=t.items||[],P=t.total??v.length,b=Math.max(1,t.totalPages||1),u=Math.max(1,Math.min(t.page||1,b)),_=t.collectionPreviewItems||[],C=t.collectionPreviewTotal??_.length,c=t.selectedIds,k=new Set(c),F=o=>{if(t.singleOnly){let r=k.has(o)?[]:[o];e.photoPickerModal={...e.photoPickerModal,selectedIds:r},e.host.requestUpdate();return}if(!k.has(o)&&c.length>=g.photo_pool_ids_max){e.showToast(e.t("lists.max_entries_reached",{cap:g.photo_pool_ids_max}),!0);return}let l=k.has(o)?c.filter(r=>r!==o):[...c,o];e.photoPickerModal={...e.photoPickerModal,selectedIds:l},e.host.requestUpdate()},Z=!t.busy&&(t.mode==="collection"?!!t.collectionId:c.length>0),W=V?e.t("photo_picker.title_screensaver"):e.t("photo_picker.title_wallpaper"),I=[{id:A,label:e.t("photos.filter_all")},{id:U,label:e.t("photos.filter_defaults")},{id:R,label:e.t("photos.filter_my_photos")},{id:N,label:e.t("photos.filter_uncategorized")}],j=()=>{let o=e.activeSubentryId,l=e.currentScope,r=t.target,E=t.mode,w=[...c],M=t.collectionId,Y=t.search,J=t.filterCollection,X=t.page,ee=t.groupId,L=t.singleOnly,te=t.batchKey,O=m=>{if(e.currentScope!==l||l==="device"&&e.activeSubentryId!==o)return;let oe=m.length>0&&E==="photos"?L?[m[0]]:Array.from(new Set([...w,...m])).slice(0,g.photo_pool_ids_max):w;e.entity.openPhotoPickerModal(r,{groupId:ee,initialMode:E,initialCollectionId:M,initialSelectedIds:oe,singleOnly:L,batchKey:te}),e.photoPickerModal={...e.photoPickerModal,search:Y,filterCollection:J,page:X},e.entity.loadPhotoPickerPage(!0)};a(),e.entity.openPhotoUploadModal({defaultCollectionId:M.startsWith("col_")?M:"",onComplete:m=>{O(m)}}),e.photoUploadModal={...e.photoUploadModal,onCancel:()=>{O([])}}};return i`<dialog
    id="latter-photo-picker-modal"
    aria-labelledby="latter-photo-picker-title"
    closedby=${t.busy?"none":"any"}
    @cancel=${p.onCancel}
    @close=${S}
    @pointerdown=${p.onPointerDown}
    @click=${p.onClick}
    class="studio-dialog photo-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-photo-picker-title" class="dialog-title">${W}</h1>
        <button
          type="button"
          id="btn-picker-quick-upload"
          ?disabled=${t.busy}
          @click=${j}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("photos.upload_btn")}
        </button>
      </div>

      ${e.modalError?i`<div role="alert" class="alert alert-error">${e.modalError}</div>`:n}
      ${t.error?i`<div role="alert" class="alert alert-error">${t.error}</div>`:n}

      ${t.singleOnly?n:i`<div
            role="radiogroup"
            aria-label=${e.t("photo_picker.mode_aria")}
            @keydown=${o=>Q(o,["photos","collection"],t.mode,l=>{e.photoPickerModal={...e.photoPickerModal,mode:l},e.entity.loadPhotoPickerPage(!0)},l=>`#btn-picker-mode-${l}`)}
            class="segmented"
          >
            <button
              type="button"
              id="btn-picker-mode-photos"
              role="radio"
              aria-checked=${t.mode==="photos"?"true":"false"}
              tabindex=${t.mode==="photos"?"0":"-1"}
              @click=${()=>{e.photoPickerModal={...e.photoPickerModal,mode:"photos"},e.entity.loadPhotoPickerPage(!0)}}
              class=${t.mode==="photos"?"active":""}
            >
              ${e.t("photo_picker.mode_photos")}
            </button>
            <button
              type="button"
              id="btn-picker-mode-collection"
              role="radio"
              aria-checked=${t.mode==="collection"?"true":"false"}
              tabindex=${t.mode==="collection"?"0":"-1"}
              @click=${()=>{e.photoPickerModal={...e.photoPickerModal,mode:"collection"},e.entity.loadPhotoPickerPage(!0)}}
              class=${t.mode==="collection"?"active":""}
            >
              ${e.t("photo_picker.mode_collection")}
            </button>
          </div>`}

      ${t.mode==="collection"?i`<div class="stack">
            <div class="stacked-field">
              <label for="photo-picker-collection-select">
                ${e.t("photo_picker.collection_label")}
              </label>
              <select
                id="photo-picker-collection-select"
                .value=${d(t.collectionId)}
                @change=${o=>{e.photoPickerModal={...e.photoPickerModal,collectionId:o.currentTarget.value},e.entity.loadPhotoPickerPage(!0)}}
              >
                ${I.map(o=>i`<option value=${o.id} .selected=${d(t.collectionId===o.id)}>
                    ${o.label}
                  </option>`)}
                ${T.map(o=>i`<option value=${o.id} .selected=${d(t.collectionId===o.id)}>
                    ${o.name} (${s(o.count,e.hass,0)})
                  </option>`)}
              </select>
            </div>
            <div class="photo-pool-preview">
              ${_.length>0?i`<div class="photo-pool-thumbs">
                    ${_.slice(0,5).map(o=>i`<img
                        src=${o.thumb_url||""}
                        alt=${o.name||o.id}
                        loading="lazy"
                        decoding="async"
                        width="48"
                        height="48"
                        class="photo-pool-thumb ${y}"
                      />`)}
                  </div>`:n}
              <div class="photo-pool-info">
                <span class="photo-pool-title">
                  ${q(e,t.collectionId)}
                </span>
                <span class="photo-pool-meta">
                  ${C===1?e.t("sys_overview.photos_count_one"):e.t("sys_overview.photos_count_many",{count:s(C,e.hass,0)})}
                </span>
              </div>
            </div>
          </div>`:i`<div class="stack">
            <search class="photo-toolbar">
              <input
                type="search"
                id="photo-picker-search"
                aria-label=${e.t("photos.search_aria")}
                placeholder=${e.t("photos.search_placeholder")}
                .value=${D(t.search)}
                @input=${o=>{ae(e,o.currentTarget.value)}}
                class="photo-search-input"
              />
              <select
                id="photo-picker-filter-col"
                aria-label=${e.t("photo_picker.collection_label")}
                .value=${d(t.filterCollection)}
                @change=${o=>{e.photoPickerModal={...e.photoPickerModal,filterCollection:o.currentTarget.value,page:1},e.entity.loadPhotoPickerPage(!0)}}
              >
                ${I.map(o=>i`<option value=${o.id} .selected=${d(t.filterCollection===o.id)}>
                    ${o.label}
                  </option>`)}
                ${T.map(o=>i`<option
                    value=${o.id}
                    .selected=${d(t.filterCollection===o.id)}
                  >
                    ${o.name}
                  </option>`)}
              </select>
            </search>

            <div class="photo-toolbar">
              <span class="row-description">
                ${t.singleOnly?e.t("photo_picker.single_hint"):e.t("photo_picker.custom_hint")}
              </span>
              <span class="chip chip-primary">
                ${c.length===1?e.t("photo_picker.custom_selected_one"):e.t("photo_picker.custom_selected_many",{count:s(c.length,e.hass,0)})}
              </span>
              ${c.length>0?i`<button
                    type="button"
                    id="btn-picker-clear-custom"
                    ?disabled=${t.busy}
                    @click=${()=>{e.photoPickerModal={...e.photoPickerModal,selectedIds:[]},e.host.requestUpdate()}}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("photos.clear_selection")}
                  </button>`:n}
            </div>

            ${t.loading&&v.length===0?i`<p class="loading-state">${e.t("shell.loading")}</p>`:P===0?i`<p class="empty-state">
                    ${z.trim()?e.t("photo_picker.no_search_matches"):e.t("photo_picker.empty")}
                  </p>`:i`<div class="photo-picker-grid">
                    ${v.map(o=>{let l=k.has(o.id),r=o.thumb_url||"";return i`<button
                        type="button"
                        data-photo-id=${o.id}
                        aria-pressed=${l?"true":"false"}
                        @click=${()=>F(o.id)}
                        class="photo-picker-item ${l?"selected":""}"
                      >
                        ${r?i`<img
                              src=${r}
                              alt=""
                              loading="lazy"
                              decoding="async"
                              width="56"
                              height="56"
                              class="photo-picker-thumb ${y}"
                            />`:i`<span class="photo-picker-thumb ${y}" aria-hidden="true"></span>`}
                        <span class="photo-picker-name">${o.name||o.id}</span>
                        ${H(o)?i`<span class="chip chip-primary">
                              ${e.t("photos.badge_dynamic")}
                            </span>`:n}
                      </button>`})}
                  </div>
                  ${b>1?i`<nav
                        aria-label=${e.t("common.pagination_nav_aria")}
                        class="photo-pagination"
                      >
                        <span class="row-description">
                          ${e.t("photos.page_status",{start:s((u-1)*G+1,e.hass,0),end:s(Math.min(u*G,P),e.hass,0),total:s(P,e.hass,0)})}
                        </span>
                        <div class="photo-toolbar-end">
                          <button
                            type="button"
                            id="btn-picker-page-prev"
                            ?disabled=${u<=1||t.busy||t.loading}
                            @click=${()=>{e.photoPickerModal={...e.photoPickerModal,page:Math.max(1,u-1)},e.entity.loadPhotoPickerPage(!0)}}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("photos.prev_page")}
                          </button>
                          <button
                            type="button"
                            id="btn-picker-page-next"
                            ?disabled=${u>=b||t.busy||t.loading}
                            @click=${()=>{e.photoPickerModal={...e.photoPickerModal,page:Math.min(b,u+1)},e.entity.loadPhotoPickerPage(!0)}}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("photos.next_page")}
                          </button>
                        </div>
                      </nav>`:n}`}
          </div>`}

      <div class="dialog-actions">
        <button
          type="button"
          ?disabled=${t.busy}
          @click=${a}
          class="btn btn-secondary"
        >
          ${e.t("action.cancel")}
        </button>
        <button
          type="button"
          id="btn-picker-apply"
          ?disabled=${!Z||!(t.target==="group_wallpaper"||t.target==="group_screensaver"?e.can("groups.write"):e.can("devices.write"))}
          @click=${()=>{e.entity.applyPhotoPickerModal()}}
          class="btn btn-primary"
        >
          ${e.t("photo_picker.apply_btn")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}export{pe as renderPhotoPickerDialog};
