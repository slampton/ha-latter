// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as Me}from"./latter-studio-chunk-chunk-YWUOF7GA.js";import{e as Te,f as Pe}from"./latter-studio-chunk-chunk-B47EUMI5.js";import{a as ye}from"./latter-studio-chunk-chunk-ABFC24SB.js";import{a as fe,c as _e,e as Se,f as W,h as ve,i as he,j as $e,k as we,l as q,m as j,n as J,p as Ee,r as Re,t as Ce,u as xe,v as ke}from"./latter-studio-chunk-chunk-ZR45K5YS.js";import"./latter-studio-chunk-chunk-NJTVX62J.js";import{b,d as y,i as O,j as se,k as ge,r as be}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as E,P as pe,R as D,T as ue,U as V,Va as me,h as ce}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var Qe=6,P=new WeakMap,Q=new WeakMap,Ie=new WeakMap,De=new WeakMap,Ze=new Map,en=new Map(ce.map(n=>[n.token,n]));function nn(n){if(!n||n.length===0)return Ze;let a=De.get(n);return a||(a=new Map(n.map(d=>[d.id,d])),De.set(n,a)),a}function tn(){return typeof globalThis.matchMedia=="function"&&globalThis.matchMedia("(pointer: coarse), (max-width: 640px)").matches}function an(n,a,d){return d||a.targetCol!==n.targetCol||a.targetRow!==n.targetRow||a.valid!==n.valid}function R(n){let a=P.get(n)??null;if(!a)return n.cancelTransientTimer("pinned_grid_drag"),null;P.delete(n),n.cancelTransientTimer("pinned_grid_drag"),a.onEscapeKey&&typeof globalThis.removeEventListener=="function"&&globalThis.removeEventListener("keydown",a.onEscapeKey,!0),a.onEscapeKey=null,a.rafId!==null&&typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(a.rafId),a.rafId=null;let d=a.dragEl;if(d){try{typeof d.hasPointerCapture=="function"&&d.hasPointerCapture(a.pointerId)&&d.releasePointerCapture(a.pointerId)}catch{}d.style&&(d.style.setProperty("--drag-x","0px"),d.style.setProperty("--drag-y","0px"))}return a.dragEl=null,a}function Ae(n,a){if(R(n),typeof globalThis.addEventListener=="function"){let d=p=>{p.key==="Escape"&&P.has(n)&&(p.preventDefault(),p.stopPropagation(),R(n),n.host.requestUpdate())};a.onEscapeKey=d,globalThis.addEventListener("keydown",d,!0)}P.set(n,a),n.registerTransientTimer("pinned_grid_drag",()=>{R(n)})}function $(n,a,d){return Math.max(a,Math.min(d,n))}function on(n,a){let d=n.hass?.states?.[a];if(!d)return"";let p=String(d.state||"").trim().toLowerCase();if(!p||p==="unknown"||p==="unavailable")return"";let l=pe(n.hass,a);return l&&l!=="\u2014"?l:""}function Le(n,a,d,p,l){if(a.kind==="route"){let u=d.get(a.target);return{displayTitle:a.label||u?.label||a.target,shortMeta:u?.group||a.target,liveValue:"",iconSlug:a.icon||Pe[a.target]||"mdi:apps"}}if(a.kind==="page"){let u=Number(a.target),h=Number.isInteger(u)&&u>=0?u+1:1,T=Number.isInteger(u)&&u>=0&&l[String(u)]||"";return{displayTitle:a.label||T||n.t("dialogs.pinned_page_slot",{page:h}),shortMeta:T?n.t("dialogs.sc_page_jump_titled_meta",{page:h,title:T}):n.t("dialogs.sc_page_jump_meta",{page:h}),liveValue:"",iconSlug:a.icon||"mdi:folder-open"}}let g=p.get(a.target),C=a.target.split(".",1)[0]||"",A=Te(C,a.action,u=>n.t(u)),H=on(n,a.target);return{displayTitle:a.label||g?.name||a.target,shortMeta:H||A,liveValue:H,iconSlug:a.icon||g?.icon||"mdi:flash"}}function rn(n){let a=["pinned-grid-tile"];return n.colSpan>=2&&n.rowSpan>=2?a.push("tile-layout-hero"):n.colSpan>=2&&n.rowSpan===1&&a.push("tile-layout-wide"),n.item.badge_style==="inverted"&&a.push("tile-inverted"),n.item.accent&&a.push(Se(n.item.accent)?"tile-accent-custom":`tile-accent-${n.item.accent}`),a.join(" ")}function Z(n,a,d,p,l,g){if(!d||d.width<=0||d.height<=0)return{col:0,row:0};let C=p?(d.right-n)/d.width:(n-d.left)/d.width,A=(a-d.top)/d.height;return{col:$(Math.floor(C*l),0,l-1),row:$(Math.floor(A*g),0,g-1)}}function dn(n){if(!n)return[];let a=[],d=n.querySelectorAll(".pinned-page-tab[data-pinned-page-index]");for(let p of d){let l=Number(p.getAttribute("data-pinned-page-index"));Number.isInteger(l)&&l>=0&&a.push({page:l,rect:p.getBoundingClientRect()})}return a}function Oe(n,a){let d=typeof n.getRootNode=="function"?n.getRootNode():document;typeof requestAnimationFrame=="function"&&requestAnimationFrame(()=>{if(!d||typeof d.querySelector!="function")return;let p=`[data-pinned-tile-key="${CSS.escape(a)}"]`;d.querySelector(p)?.focus({preventScroll:!0})})}function ln(n,a){let d=new Set;for(let p of n)for(let l=p.row;l<p.row+p.rowSpan;l+=1)for(let g=p.col;g<p.col+p.colSpan;g+=1)d.add(l*a+g);return d}function He(n){let a=n.state,d=a?.capabilities,p=ve(d),{cols:l,rows:g,isRound:C}=p,A=n.entity.getPref("home_screen_enabled")?.value??a?.config?.home_screen_enabled,H=me(A,!0),u=n.entity.getPinnedItems(),h=n.entity.getPinnedPageTitles(),T=$e(u,l,g),S=Re(u,l,g,n.pinnedExtraPages,h),m=$(n.pinnedActivePage,0,S-1);m!==n.pinnedActivePage&&(n.pinnedActivePage=m);let G=T.tiles.filter(e=>e.page===m),Ge=ln(G,l),X=h[String(m)]||"",Y=X||n.t("dialogs.pinned_page_slot",{page:m+1}),ne=nn(a?.catalog?.shortcut_entities),te=en,w=P.get(n)??null,M=w&&w.active&&w.page===m&&w.dropTargetPage===null?w:null,x=(a?.system_devices||[]).filter(e=>e.kind==="device"&&e.subentry_id!==n.activeSubentryId),Ye=x.find(e=>e.pinned_count===void 0||e.pinned_count>0)?.subentry_id||x[0]?.subentry_id||"",N=x.some(e=>e.subentry_id===n.pinnedCopySourceSubentryId)?n.pinnedCopySourceSubentryId:Ye,ie=x.find(e=>e.subentry_id===N),Ne=typeof ie?.pinned_count=="number"&&ie.pinned_count===0,k=n.pinnedSelectedIndex!==null?G.find(e=>e.index===n.pinnedSelectedIndex)??null:null,ae=(()=>{let e=new Map;return u.map(t=>{let i=`${t.kind}|${t.target}|${t.action}`,r=(e.get(i)||0)+1;return e.set(i,r),r===1?i:`${i}#${r}`})})(),qe=e=>{let t=x.find(i=>i.subentry_id===e);if(t&&!(typeof t.pinned_count=="number"&&t.pinned_count===0)){if(u.length===0){n.entity.copyPinnedFromDevice(e);return}n.openConfirm({kind:"copy_pinned_from_device",title:n.t("confirm.copy_pinned.title",{device:t.title}),consequence:u.length===1?n.t("confirm.copy_pinned.body_one",{device:t.title}):n.t("confirm.copy_pinned.body_many",{device:t.title,count:E(u.length,n.hass,0)}),confirmLabel:n.t("confirm.copy_pinned.confirm"),danger:!0,onConfirm:async()=>{await n.entity.copyPinnedFromDevice(e)}})}},oe=(e,t)=>{R(n),n.pinnedSelectedIndex=null,n.pinnedActivePage=$(e,0,S-1),n.host.requestUpdate(),t&&requestAnimationFrame(()=>{t.focus()})},Xe=()=>{S>=V||(R(n),n.pinnedSelectedIndex=null,n.pinnedExtraPages=Math.max(0,n.pinnedExtraPages)+1,n.pinnedActivePage=S,n.host.requestUpdate())},re=e=>{let t=he(e.value);e.value=t;let i=h[String(m)]||"";if(t===i)return;let r={...h};t?r[String(m)]=t:delete r[String(m)],n.entity.savePinnedPageTitles(r)},Ue=()=>{if(S<=1)return;let e=G.length;if(e===0){n.entity.deletePinnedPage(m);return}n.openConfirm({kind:"delete_pinned_page",title:n.t("confirm.delete_pinned_page.title",{page:Y}),consequence:e===1?n.t("confirm.delete_pinned_page.body_one"):n.t("confirm.delete_pinned_page.body_many",{count:E(e,n.hass,0)}),confirmLabel:n.t("confirm.delete_pinned_page.confirm"),danger:!0,onConfirm:()=>{n.entity.deletePinnedPage(m)}})},U=(e,t)=>{R(n),n.pinnedSelectedIndex===e?n.pinnedSelectedIndex=null:n.pinnedSelectedIndex!==null&&n.pinnedSelectedIndex>e&&(n.pinnedSelectedIndex-=1);let r=J(u,l,g).filter((o,s)=>s!==e);n.entity.savePinnedGridState(r),n.announcePolite(n.t("dialogs.pinned_removed_status",{item:t}))},ze=(e,t)=>{if(e.key!=="ArrowLeft"&&e.key!=="ArrowRight"&&e.key!=="Home"&&e.key!=="End")return;e.preventDefault();let i=e.currentTarget.parentElement,r=!!i&&typeof getComputedStyle=="function"&&getComputedStyle(i).direction==="rtl",o=t;e.key==="Home"?o=0:e.key==="End"?o=S-1:o=!r&&e.key==="ArrowLeft"||r&&e.key==="ArrowRight"?(t-1+S)%S:(t+1)%S;let s=i?.querySelector(`#pinned-page-tab-${o}`);oe(o,s)},Fe=(e,t)=>{if(e.button!==0||e.target?.closest("button, .pinned-tile-resize-handle"))return;let r=e.currentTarget,o=r.closest(".pinned-grid-canvas");if(!o)return;Ie.set(n,e.pointerType||"mouse");let s=o.getBoundingClientRect(),f=typeof getComputedStyle=="function"&&getComputedStyle(o).direction==="rtl",_=r.closest(".pinned-grid-editor"),v=dn(_),c=Z(e.clientX,e.clientY,s,f,l,g),I=$(c.col-t.col,0,t.colSpan-1),L=$(c.row-t.row,0,t.rowSpan-1);try{r.setPointerCapture(e.pointerId)}catch{}Ae(n,{mode:"move",pointerId:e.pointerId,itemIndex:t.index,page:m,startX:e.clientX,startY:e.clientY,originCol:t.col,originRow:t.row,colSpan:t.colSpan,rowSpan:t.rowSpan,grabOffsetCols:I,grabOffsetRows:L,targetCol:t.col,targetRow:t.row,targetColSpan:t.colSpan,targetRowSpan:t.rowSpan,dropTargetPage:null,valid:!0,active:!1,dragEl:r,canvasRect:s,isRtl:f,pageTabRects:v,rafId:null,pendingDx:0,pendingDy:0,pendingClientX:e.clientX,pendingClientY:e.clientY})},de=(e,t)=>{if(!e.active)return;e.dragEl?.style&&(e.dragEl.style.setProperty("--drag-x",`${e.pendingDx}px`),e.dragEl.style.setProperty("--drag-y",`${e.pendingDy}px`));let i=null;for(let v of e.pageTabRects){let c=v.rect;if(e.pendingClientX>=c.left&&e.pendingClientX<=c.right&&e.pendingClientY>=c.top&&e.pendingClientY<=c.bottom){v.page!==e.page&&(i=v.page);break}}if(i!==e.dropTargetPage&&(e.dropTargetPage=i,n.host.requestUpdate()),i!==null)return;let r=Z(e.pendingClientX,e.pendingClientY,e.canvasRect,e.isRtl,l,g),o=$(r.col-e.grabOffsetCols,0,l-e.colSpan),s=$(r.row-e.grabOffsetRows,0,g-e.rowSpan);if(!t&&o===e.targetCol&&s===e.targetRow)return;let _=o===e.originCol&&s===e.originRow||q(u,T,e.itemIndex,e.page,o,s,l,g)!==null;an(e,{targetCol:o,targetRow:s,valid:_},t)&&(e.targetCol=o,e.targetRow=s,e.valid=_,n.host.requestUpdate())},Ke=e=>{let t=P.get(n);if(!t||t.mode!=="move"||t.pointerId!==e.pointerId)return;let i=e.currentTarget,r=!1;if(!t.active){if(Math.hypot(e.clientX-t.startX,e.clientY-t.startY)<Qe)return;t.active=!0,r=!0}if(t.dragEl=i,t.pendingDx=e.clientX-t.startX,t.pendingDy=e.clientY-t.startY,t.pendingClientX=e.clientX,t.pendingClientY=e.clientY,r){t.rafId!==null&&typeof cancelAnimationFrame=="function"&&(cancelAnimationFrame(t.rafId),t.rafId=null),de(t,!0);return}if(t.rafId===null){let o=()=>{t.rafId=null,de(t,!1)};typeof requestAnimationFrame=="function"?t.rafId=requestAnimationFrame(o):o()}},z=(e,t,i)=>{let r=P.get(n);if(!r||r.mode!=="move"||r.pointerId!==e.pointerId)return;let o=R(n);if(o&&o.active){if(Q.set(n,Date.now()+250),!t&&o.dropTargetPage!==null&&o.dropTargetPage!==o.page){let s=o.dropTargetPage,f=n.entity.movePinnedTileToPage(o.itemIndex,s);if(f!==null){let _=h[String(f)]||n.t("dialogs.pinned_page_slot",{page:f+1});n.announcePolite(n.t("dialogs.pinned_moved_page_status",{item:i,page:_}))}return}if(!t&&o.valid&&(o.targetCol!==o.originCol||o.targetRow!==o.originRow)){let s=q(u,T,o.itemIndex,o.page,o.targetCol,o.targetRow,l,g);if(s){n.entity.savePinnedGridState(s),n.announcePolite(n.t("dialogs.pinned_moved_status",{item:i,row:o.targetRow+1,col:o.targetCol+1}));return}}n.host.requestUpdate()}},Be=(e,t)=>{if(e.button!==0)return;e.stopPropagation(),e.preventDefault();let i=e.currentTarget,r=i.closest(".pinned-grid-canvas"),o=r?r.getBoundingClientRect():null,s=!!r&&typeof getComputedStyle=="function"&&getComputedStyle(r).direction==="rtl";try{i.setPointerCapture(e.pointerId)}catch{}Ae(n,{mode:"resize",pointerId:e.pointerId,itemIndex:t.index,page:m,startX:e.clientX,startY:e.clientY,originCol:t.col,originRow:t.row,colSpan:t.colSpan,rowSpan:t.rowSpan,grabOffsetCols:0,grabOffsetRows:0,targetCol:t.col,targetRow:t.row,targetColSpan:t.colSpan,targetRowSpan:t.rowSpan,dropTargetPage:null,valid:!0,active:!0,dragEl:i,canvasRect:o,isRtl:s,pageTabRects:[],rafId:null,pendingDx:0,pendingDy:0,pendingClientX:e.clientX,pendingClientY:e.clientY}),n.host.requestUpdate()},Ve=e=>{if(!e.active)return;let t=Z(e.pendingClientX,e.pendingClientY,e.canvasRect,e.isRtl,l,g),i=$(t.col-e.originCol+1,1,l-e.originCol),r=$(t.row-e.originRow+1,1,g-e.originRow);if(i===e.targetColSpan&&r===e.targetRowSpan)return;let s=i===e.colSpan&&r===e.rowSpan||we(T,e.itemIndex,e.page,e.originCol,e.originRow,i,r,l,g);(i!==e.targetColSpan||r!==e.targetRowSpan||s!==e.valid)&&(e.targetColSpan=i,e.targetRowSpan=r,e.valid=s,n.host.requestUpdate())},We=e=>{let t=P.get(n);if(!(!t||t.mode!=="resize"||t.pointerId!==e.pointerId)&&(t.pendingClientX=e.clientX,t.pendingClientY=e.clientY,t.rafId===null)){let i=()=>{t.rafId=null,Ve(t)};typeof requestAnimationFrame=="function"?t.rafId=requestAnimationFrame(i):i()}},F=(e,t,i)=>{let r=P.get(n);if(!r||r.mode!=="resize"||r.pointerId!==e.pointerId)return;let o=R(n);if(o){if(Q.set(n,Date.now()+250),!t&&o.valid&&(o.targetColSpan!==o.colSpan||o.targetRowSpan!==o.rowSpan)){let s=j(u,T,o.itemIndex,o.targetColSpan,o.targetRowSpan,l,g);if(s){n.entity.savePinnedGridState(s),n.announcePolite(n.t("dialogs.pinned_resized_status",{item:i,colSpan:o.targetColSpan,rowSpan:o.targetRowSpan}));return}}n.host.requestUpdate()}},le=(e,t,i,r,o,s)=>{let f=$(t.colSpan+o,1,l),_=$(t.rowSpan+s,1,g);if(f===t.colSpan&&_===t.rowSpan)return;let v=j(u,T,t.index,f,_,l,g);v&&(n.entity.savePinnedGridState(v),n.announcePolite(n.t("dialogs.pinned_resized_status",{item:r,colSpan:f,rowSpan:_})),Oe(e,i))},je=(e,t,i,r)=>{let o=e.currentTarget;if(e.target!==o)return;if(e.key==="Enter"||e.key===" "){e.preventDefault(),n.entity.openShortcutModal("pinned_items",t.index);return}if(e.key==="Delete"||e.key==="Backspace"){e.preventDefault(),U(t.index,r);return}if(e.key!=="ArrowUp"&&e.key!=="ArrowDown"&&e.key!=="ArrowLeft"&&e.key!=="ArrowRight")return;e.preventDefault();let f=typeof getComputedStyle=="function"&&getComputedStyle(o).direction==="rtl"?-1:1,_=e.key==="ArrowRight"?f:e.key==="ArrowLeft"?-f:0,v=e.key==="ArrowDown"?1:e.key==="ArrowUp"?-1:0;if(e.shiftKey){le(o,t,i,r,_,v);return}let c=$(t.col+_,0,l-t.colSpan),I=$(t.row+v,0,g-t.rowSpan);if(c===t.col&&I===t.row)return;let L=q(u,T,t.index,t.page,c,I,l,g);L&&(n.entity.savePinnedGridState(L),n.announcePolite(n.t("dialogs.pinned_moved_status",{item:r,row:I+1,col:c+1})),Oe(o,i))},Je=(e,t,i,r)=>{if(e.key!=="ArrowUp"&&e.key!=="ArrowDown"&&e.key!=="ArrowLeft"&&e.key!=="ArrowRight")return;e.preventDefault(),e.stopPropagation();let o=e.currentTarget,f=typeof getComputedStyle=="function"&&getComputedStyle(o).direction==="rtl"?-1:1,_=e.key==="ArrowRight"?f:e.key==="ArrowLeft"?-f:0,v=e.key==="ArrowDown"?1:e.key==="ArrowUp"?-1:0;le(o,t,i,r,_,v)},K=Array.from({length:S},(e,t)=>t),B=[];for(let e=0;e<g;e+=1)for(let t=0;t<l;t+=1)B.push({col:t,row:e});return b`<div class="pinned-grid-editor">
    <p class="row-description">${n.t("dialogs.pinned_desc")}</p>

    <div class="pinned-page-bar">
      <div
        role="tablist"
        aria-label=${n.t("dialogs.pinned_pages_aria")}
        class="pinned-page-tabs"
      >
        ${K.map(e=>{let t=e===m,i=!!(w&&w.active&&w.mode==="move"&&w.dropTargetPage===e),r=h[String(e)]||n.t("dialogs.pinned_page_slot",{page:e+1});return b`<button
            type="button"
            id=${`pinned-page-tab-${e}`}
            data-pinned-page-index=${String(e)}
            role="tab"
            aria-selected=${t?"true":"false"}
            aria-controls="pinned-grid-tabpanel"
            tabindex=${t?"0":"-1"}
            @click=${()=>oe(e)}
            @keydown=${o=>ze(o,e)}
            class="pinned-page-tab ${t?"active":""}${i?" drop-target":""}"
          >
            ${r}
          </button>`})}
      </div>
      <div class="pinned-page-bar-end">
        <button
          type="button"
          id="btn-pinned-add-page"
          ?disabled=${S>=V}
          @click=${Xe}
          class="btn btn-secondary btn-compact"
        >
          ${n.t("dialogs.pinned_add_page")}
        </button>
        <span class="chip pinned-grid-dims-chip">
          ${n.t("dialogs.pinned_grid_dims",{cols:l,rows:g})}
        </span>
      </div>
    </div>

    <div
      id="pinned-grid-tabpanel"
      role="tabpanel"
      aria-labelledby=${`pinned-page-tab-${m}`}
    >
      <div class="pinned-page-controls">
        <div class="stacked-field pinned-page-title-field">
          <label for="pinned-page-title-input">
            ${n.t("dialogs.pinned_page_title_label")}
          </label>
          <input
            type="text"
            id="pinned-page-title-input"
            maxlength=${String(ue)}
            placeholder=${n.t("dialogs.pinned_page_title_placeholder")}
            .value=${se(X)}
            @change=${e=>re(e.currentTarget)}
            @keydown=${e=>{be(e)&&(e.preventDefault(),re(e.currentTarget))}}
          />
        </div>
        ${S>1?b`<div
                class="pinned-page-order-btns"
                role="group"
                aria-label=${n.t("dialogs.pinned_reorder_page_aria")}
              >
                <button
                  type="button"
                  id="btn-pinned-move-page-prev"
                  ?disabled=${m<=0}
                  aria-label=${n.t("dialogs.pinned_move_page_prev")}
                  title=${n.t("dialogs.pinned_move_page_prev")}
                  @click=${()=>{m<=0||(n.entity.reorderPinnedPage(m,m-1),n.announcePolite(n.t("dialogs.pinned_page_moved_status",{page:Y,position:m})))}}
                  class="btn btn-secondary btn-compact"
                >
                  <ha-icon .icon=${"mdi:chevron-left"} aria-hidden="true"></ha-icon>
                </button>
                <button
                  type="button"
                  id="btn-pinned-move-page-next"
                  ?disabled=${m>=S-1}
                  aria-label=${n.t("dialogs.pinned_move_page_next")}
                  title=${n.t("dialogs.pinned_move_page_next")}
                  @click=${()=>{m>=S-1||(n.entity.reorderPinnedPage(m,m+1),n.announcePolite(n.t("dialogs.pinned_page_moved_status",{page:Y,position:m+2})))}}
                  class="btn btn-secondary btn-compact"
                >
                  <ha-icon .icon=${"mdi:chevron-right"} aria-hidden="true"></ha-icon>
                </button>
              </div>
              <button
                type="button"
                id="btn-pinned-delete-page"
                ?disabled=${!n.can("devices.write")}
                @click=${Ue}
                class="btn btn-danger btn-compact"
              >
                ${n.t("dialogs.pinned_delete_page")}
              </button>`:y}
      </div>

      ${T.hasReflow?b`<div id="pinned-reflow-banner" role="status" class="alert alert-info pinned-reflow-banner">
            <div class="alert-body">
              <span>${n.t("dialogs.pinned_reflow_notice",{cols:l,rows:g})}</span>
            </div>
            <button
              type="button"
              id="btn-pinned-pack-grid"
              @click=${()=>{let e=J(u,l,g);n.entity.savePinnedGridState(e),n.announcePolite(n.t("dialogs.pinned_packed_status"))}}
              class="btn btn-secondary btn-compact"
            >
              ${n.t("dialogs.pinned_pack_to_grid")}
            </button>
          </div>`:y}

      <div class="pinned-device-stage">
        <div
          id="pinned-device-screen"
          style="--screen-w: ${p.screenW}; --screen-h: ${p.screenH}; --screen-frame-w: ${p.frameMaxWidthPx}px; --screen-radius: ${p.borderRadiusCss}; --screen-hdr-top: ${p.headerTopPercent}%; --screen-home-bot: ${p.homeBarBottomPercent}%; --grid-inset-x: ${p.insetXPercent}%; --grid-inset-top: ${p.insetTopPercent}%; --grid-inset-bot: ${p.insetBottomPercent}%;"
          class="pinned-device-screen ${C?"is-round":""}"
        >
          <div class="pinned-screen-chrome-header" aria-hidden="true">
            <span class="pinned-screen-title">
              ${X||n.t("dialogs.pinned_page_title_placeholder")}
            </span>
            ${S>1?b`<div class="pinned-screen-pips">
                  ${K.map(e=>b`<span
                        class="pinned-screen-pip ${e===m?"active":""}"
                      ></span>`)}
                </div>`:y}
          </div>

          <div
            id="pinned-grid-canvas"
            role="region"
            aria-label=${n.t("dialogs.pinned_grid_aria",{page:Y})}
            style="--grid-cols: ${l}; --grid-rows: ${g};"
            class="pinned-grid-canvas ${C?"is-round":""}"
          >
      ${B.map(e=>b`<div
          aria-hidden="true"
          style="--grid-col: ${e.col+1}; --grid-row: ${e.row+1};"
          class="pinned-grid-slot-guide"
        ></div>`)}

      ${B.map(e=>{if(Ge.has(e.row*l+e.col))return y;let t=u.length<D;return b`<button
          type="button"
          ?disabled=${!t}
          data-grid-cell="${e.col},${e.row}"
          aria-label=${n.t("dialogs.pinned_add_cell_aria",{row:e.row+1,col:e.col+1})}
          style="--grid-col: ${e.col+1}; --grid-row: ${e.row+1};"
          @click=${()=>n.entity.openShortcutModal("pinned_items",null,{page:m,col:e.col,row:e.row})}
          class="pinned-grid-empty-cell"
        >
          <ha-icon .icon=${"mdi:plus"} aria-hidden="true"></ha-icon>
        </button>`})}

      ${ge(G,e=>ae[e.index]??`${e.item.kind}|${e.item.target}|${e.item.action}#${e.index}`,e=>{let t=ae[e.index]??`${e.item.kind}|${e.item.target}|${e.item.action}#${e.index}`,i=Le(n,e.item,te,ne,h),r=!!(w&&w.active&&w.page===m&&w.itemIndex===e.index),o=n.pinnedSelectedIndex===e.index,s=e.colSpan>1||e.rowSpan>1,f=e.colSpan>=2&&e.rowSpan===1,_=W(e.item.accent),v=n.t("dialogs.pinned_tile_aria",{title:i.displayTitle,row:e.row+1,col:e.col+1,colSpan:e.colSpan,rowSpan:e.rowSpan});return b`<div
            role="group"
            aria-roledescription="pinned tile"
            tabindex="0"
            aria-label=${v}
            data-pinned-tile-key=${t}
            data-pinned-tile-index=${String(e.index)}
            style="--grid-col: ${e.col+1}; --grid-row: ${e.row+1}; --grid-w: ${e.colSpan}; --grid-h: ${e.rowSpan}; ${_}"
            @pointerdown=${c=>Fe(c,e)}
            @pointermove=${Ke}
            @pointerup=${c=>z(c,!1,i.displayTitle)}
            @pointercancel=${c=>z(c,!0,i.displayTitle)}
            @lostpointercapture=${c=>z(c,!0,i.displayTitle)}
            @click=${c=>{if(c.target?.closest("button, .pinned-tile-resize-handle")||Date.now()<(Q.get(n)??0))return;if(tn()||Ie.get(n)==="touch"){n.pinnedSelectedIndex=e.index,n.host.requestUpdate();return}n.entity.openShortcutModal("pinned_items",e.index)}}
            @keydown=${c=>je(c,e,t,i.displayTitle)}
            class="${rn(e)}${r?" is-dragging":""}${o?" is-selected":""}"
          >
            <div class="pinned-tile-top-bar">
              <div class="pinned-tile-meta-badges">
                ${s?b`<span class="pinned-tile-span-badge">
                      ${e.colSpan}×${e.rowSpan}
                    </span>`:y}
                ${e.item.confirm?b`<span
                      title=${n.t("dialogs.pinned_confirm_badge_title")}
                      class="pinned-tile-confirm-badge"
                    >
                      <ha-icon .icon=${"mdi:shield-check"} aria-hidden="true"></ha-icon>
                      <span class="sr-only">${n.t("dialogs.pinned_confirm_required")}</span>
                    </span>`:y}
              </div>
              <div class="pinned-tile-actions">
                <button
                  type="button"
                  aria-label=${n.t("action.edit_item",{item:i.displayTitle})}
                  @click=${c=>{c.stopPropagation(),n.entity.openShortcutModal("pinned_items",e.index)}}
                  class="pinned-tile-action-btn"
                >
                  <ha-icon .icon=${"mdi:pencil"} aria-hidden="true"></ha-icon>
                </button>
                <button
                  type="button"
                  ?disabled=${u.length>=D}
                  aria-label=${n.t("action.duplicate_item",{item:i.displayTitle})}
                  title=${n.t("action.duplicate_item",{item:i.displayTitle})}
                  @click=${c=>{c.stopPropagation(),n.entity.duplicatePinnedTile(e.index),n.announcePolite(n.t("dialogs.pinned_duplicated_status",{item:i.displayTitle}))}}
                  class="pinned-tile-action-btn"
                >
                  <ha-icon .icon=${"mdi:content-copy"} aria-hidden="true"></ha-icon>
                </button>
                <button
                  type="button"
                  aria-label=${n.t("action.remove_item",{item:i.displayTitle})}
                  @click=${c=>{c.stopPropagation(),U(e.index,i.displayTitle)}}
                  class="pinned-tile-action-btn danger"
                >
                  <ha-icon .icon=${"mdi:delete-outline"} aria-hidden="true"></ha-icon>
                </button>
              </div>
            </div>

            <div class="pinned-tile-content">
              <span
                class=${Ee(e.item.badge_style,e.item.accent)}
                style=${W(e.item.accent)||y}
                aria-hidden="true"
              >
                <ha-icon .icon=${i.iconSlug} aria-hidden="true"></ha-icon>
              </span>
              ${f?b`<span class="pinned-tile-text-stack">
                    <span class="pinned-tile-label">${i.displayTitle}</span>
                    <span class="pinned-tile-sub">${i.shortMeta}</span>
                  </span>`:b`<span class="pinned-tile-label">${i.displayTitle}</span>
                    ${s||i.liveValue||e.item.kind==="page"?b`<span class="pinned-tile-sub">${i.shortMeta}</span>`:y}`}
            </div>

            <button
              type="button"
              aria-label=${n.t("dialogs.pinned_resize_tile")}
              title=${n.t("dialogs.pinned_resize_tile")}
              @pointerdown=${c=>Be(c,e)}
              @pointermove=${We}
              @pointerup=${c=>F(c,!1,i.displayTitle)}
              @pointercancel=${c=>F(c,!0,i.displayTitle)}
              @lostpointercapture=${c=>F(c,!0,i.displayTitle)}
              @click=${c=>c.stopPropagation()}
              @keydown=${c=>Je(c,e,t,i.displayTitle)}
              class="pinned-tile-resize-handle"
            ></button>
          </div>`})}

      ${M?b`<div
            aria-hidden="true"
            style="--grid-col: ${M.targetCol+1}; --grid-row: ${M.targetRow+1}; --grid-w: ${M.targetColSpan}; --grid-h: ${M.targetRowSpan};"
            class="pinned-grid-ghost ${M.valid?"valid":"invalid"}"
          ></div>`:y}
          </div>

          ${H?b`<div class="pinned-screen-home-bar" aria-hidden="true"></div>`:y}
        </div>
        ${p.hasKnownDimensions?b`<span class="pinned-screen-caption">
              ${n.t(C?"dialogs.pinned_screen_dims_round":"dialogs.pinned_screen_dims",{width:E(p.screenW,n.hass,0),height:E(p.screenH,n.hass,0)})}
            </span>`:y}
        ${k!==null?(()=>{let e=Le(n,k.item,te,ne,h);return b`<div
                id="pinned-selection-toolbar"
                role="toolbar"
                aria-label=${n.t("dialogs.pinned_toolbar_aria")}
                class="pinned-selection-toolbar"
              >
                <span class="pinned-selection-summary">
                  ${n.t("dialogs.pinned_toolbar_selected",{item:e.displayTitle})}
                </span>
                <div class="pinned-selection-actions">
                  <button
                    type="button"
                    id="btn-pinned-toolbar-edit"
                    @click=${()=>n.entity.openShortcutModal("pinned_items",k.index)}
                    class="btn btn-secondary btn-compact"
                  >
                    ${n.t("action.edit")}
                  </button>
                  <button
                    type="button"
                    id="btn-pinned-toolbar-duplicate"
                    ?disabled=${u.length>=D}
                    @click=${()=>{n.entity.duplicatePinnedTile(k.index),n.announcePolite(n.t("dialogs.pinned_duplicated_status",{item:e.displayTitle}))}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${n.t("action.duplicate")}
                  </button>
                  ${S>1?b`<select
                        id="select-pinned-toolbar-move-page"
                        aria-label=${n.t("dialogs.pinned_toolbar_move_page")}
                        .value=${O(String(m))}
                        @change=${t=>{let i=Number(t.currentTarget.value);if(!Number.isInteger(i)||i===m)return;let r=n.entity.movePinnedTileToPage(k.index,i);if(r!==null){let o=h[String(r)]||n.t("dialogs.pinned_page_slot",{page:r+1});n.pinnedSelectedIndex=k.index,n.announcePolite(n.t("dialogs.pinned_moved_page_status",{item:e.displayTitle,page:o}))}}}
                      >
                        ${K.map(t=>{let i=h[String(t)]||n.t("dialogs.pinned_page_slot",{page:t+1});return b`<option
                            value=${String(t)}
                            .selected=${O(t===m)}
                          >
                            ${i}
                          </option>`})}
                      </select>`:y}
                  <button
                    type="button"
                    id="btn-pinned-toolbar-remove"
                    ?disabled=${!n.can("devices.write")}
                    aria-label=${n.t("action.remove_item",{item:e.displayTitle})}
                    @click=${()=>U(k.index,e.displayTitle)}
                    class="btn btn-danger btn-compact"
                  >
                    ${n.t("action.delete")}
                  </button>
                </div>
              </div>`})():y}
      </div>
    </div>

    ${u.length===0?b`<p class="empty-state">${n.t("dialogs.pinned_empty")}</p>`:y}

    ${x.length>0?b`<div class="pinned-copy-bar">
          <label for="pinned-copy-source-select" class="pinned-copy-label">
            ${n.t("dialogs.pinned_copy_from_label")}
          </label>
          <select
            id="pinned-copy-source-select"
            aria-label=${n.t("dialogs.pinned_copy_from_aria")}
            .value=${O(N)}
            @change=${e=>{n.pinnedCopySourceSubentryId=e.currentTarget.value,n.host.requestUpdate()}}
          >
            ${x.map(e=>{let t=typeof e.pinned_count=="number"?e.pinned_count===1?n.t("dialogs.pinned_copy_device_option_one",{name:e.title}):n.t("dialogs.pinned_copy_device_option_many",{name:e.title,count:E(e.pinned_count,n.hass,0)}):e.title;return b`<option
                value=${e.subentry_id}
                .selected=${O(e.subentry_id===N)}
              >
                ${t}
              </option>`})}
          </select>
          <button
            type="button"
            id="btn-pinned-copy-from"
            ?disabled=${Ne}
            @click=${()=>qe(N)}
            class="btn btn-secondary btn-compact"
          >
            ${n.t("dialogs.pinned_copy_layout_btn")}
          </button>
        </div>`:y}

    <div class="pinned-grid-footer">
      <button
        type="button"
        id="btn-add-pinned-item"
        ?disabled=${!n.can("devices.write")||u.length>=D}
        @click=${()=>n.entity.openShortcutModal("pinned_items",null)}
        class="btn btn-primary"
      >
        ${n.t("dialogs.pinned_add_tile")}
      </button>
      <span class="row-description pinned-grid-count">
        ${n.t("dialogs.pinned_tile_count",{count:E(u.length,n.hass,0),max:E(D,n.hass,0)})}
      </span>
    </div>
  </div>`}var ee=class extends Me{static styles=[ye,Ce,fe,xe,ke,_e];disconnectedCallback(){this.store?.cancelTransientTimer("pinned_grid_drag"),super.disconnectedCallback()}render(){let a=this.store;return a?He(a):y}};typeof customElements<"u"&&!customElements.get("latter-pinned-grid-editor")&&customElements.define("latter-pinned-grid-editor",ee);export{ee as LatterPinnedGridEditor};
