// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as se}from"./latter-studio-chunk-chunk-YWUOF7GA.js";import{a as Jt,b as Z,d as Zt,f as te,h as ee,l as bt,m as ae}from"./latter-studio-chunk-chunk-B47EUMI5.js";import{a as Qt}from"./latter-studio-chunk-chunk-SXOGTIS3.js";import{e as ne}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import{a as Gt}from"./latter-studio-chunk-chunk-ABFC24SB.js";import{a as zt,c as Yt,d as E,e as mt,f as Wt,g as jt,j as Xt,k as _t,p as oe,r as yt,t as le,u as ce,v as ie}from"./latter-studio-chunk-chunk-ZR45K5YS.js";import{m as Vt}from"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as s,d as _,i as b,j as X,s as F,t as Ft,u as Bt}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as O,P as Ut,R as Kt,S as Nt,U as gt,X as qt,Za as J,h as ut,n as pt,o as ht}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var $t=new WeakMap;function ft(t){let a=$t.get(t);a&&(a.rafId!==null&&typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(a.rafId),a.rafId=null,a.pendingHex=null),t.cancelTransientTimer("shortcut_custom_color_raf")}function tt(t,a,d,h,g){if(!t)return;let l=t.querySelectorAll(".span-matrix-cell");for(let w of l){let I=Number(w.dataset.spanW||0),H=Number(w.dataset.spanH||0);w.classList.toggle("is-preview",h&&I<=a&&H<=d)}let x=t.closest(".shortcut-span-field")?.querySelector("#shortcut-tile-size-badge");x&&(x.textContent=g)}var Ce=120,ke=[],vt=null,et=[],St=null,Tt="",Mt=[];function Et(){vt=null,et=[],St=null,Tt="",Mt=[]}function xe(t){return vt===t||(vt=t,et=Array.from(new Set(t.map(a=>a.domain))).sort()),et}function we(t,a,d){if(St===t&&Tt===a)return Mt;let g=(a==="all"?t:t.filter(l=>l.domain===a)).map(l=>{let x=d(l.id);return{id:l.id,name:l.name,domain:l.domain,area_name:l.area_name,icon:l.icon,state_label:x||void 0}});return St=t,Tt=a,Mt=g,g}var at=new WeakMap;function k(t){let a=at.get(t);a&&(a.timer!==null&&(clearTimeout(a.timer),a.timer=null),a.committedQuery=t.shortcutModal.iconSearch),t.cancelTransientTimer("shortcut_icon_search")}function Ie(t,a,d=Ce){let h=at.get(t);h||(h={timer:null,committedQuery:t.shortcutModal.iconSearch},at.set(t,h)),t.shortcutModal={...t.shortcutModal,iconSearch:a},t.cancelTransientTimer("shortcut_icon_search"),h.timer!==null&&(clearTimeout(h.timer),h.timer=null),h.timer=setTimeout(()=>{h.timer=null,h.committedQuery=t.shortcutModal.iconSearch,t.cancelTransientTimer("shortcut_icon_search"),t.shortcutModal.open&&t.host.isConnected!==!1&&t.host.requestUpdate()},d),t.registerTransientTimer("shortcut_icon_search",()=>{k(t)})}var re=[{value:"all",labelKey:"dialogs.sc_icon_style_all"},{value:"solid",labelKey:"dialogs.sc_icon_style_solid"},{value:"outline",labelKey:"dialogs.sc_icon_style_outline"}],Ae={glass:"dialogs.sc_badge_style_glass",inverted:"dialogs.sc_badge_style_inverted"},Le={default:"dialogs.sc_accent_default",primary:"dialogs.sc_accent_primary",gold:"dialogs.sc_accent_gold",green:"dialogs.sc_accent_green",red:"dialogs.sc_accent_red",orange:"dialogs.sc_accent_orange"},C=null;function Re(t,a){let d=String(t||"").trim().toLowerCase(),h=ee();if(C&&C.queryKey===d&&C.styleFilter===a&&C.loaded===h)return{items:C.items,totalMatches:C.totalMatches};let g=ae(t,120,a);return C={queryKey:d,styleFilter:a,loaded:h,items:g.items,totalMatches:g.totalMatches},g}function De(t){let d=(t.startsWith("mdi:")?t.slice(4):t).replace(/[-_]+/g," ").trim();return d?`${d.charAt(0).toUpperCase()+d.slice(1)} (${t})`:t}function de(t){let a=t.shortcutModal,d=()=>{t.shortcutModal.open&&t.entity.closeShortcutModal()},h=e=>{Ft(e)||d()},g=Bt(d);if(!a.open)return k(t),ft(t),Et(),s`<dialog
      id="latter-shortcut-modal"
      aria-labelledby="latter-shortcut-title"
      closedby="any"
      @cancel=${g.onCancel}
      @close=${h}
      @pointerdown=${g.onPointerDown}
      @click=${g.onClick}
      class="studio-dialog shortcut-dialog"
    >
      ${_}
    </dialog>`;let l=a.listKey==="dock_items",x=a.editIndex!==null?l?t.t("dialogs.sc_edit_dock"):t.t("dialogs.sc_edit_pinned"):l?t.t("dialogs.sc_add_dock"):t.t("dialogs.sc_add_pinned"),w=t.state?.capabilities,I=ut.filter(e=>!l&&e.dockOnly||l&&qt.includes(e.token)?!1:Vt(e,w)),H=[];for(let e of I){let o=e.group||"Apps",n=H.find(c=>c.group===o);n?n.items.push(e):H.push({group:o,items:[e]})}let S=a.kind==="route",$=!l&&a.kind==="page",T=!S&&!$,y=l?null:jt(w),B=l?[]:t.entity.getPinnedItems(),P=l?{}:t.entity.getPinnedPageTitles(),kt=y!==null?Xt(B,y.cols,y.rows):null,ue=y!==null?yt(B,y.cols,y.rows,0,P):1,A=y!==null?Math.min(gt,Math.max(yt(B,y.cols,y.rows,t.pinnedExtraPages,P),a.tilePage+1,a.pageTarget+1)):1,xt=Array.from({length:A},(e,o)=>o),z=Math.max(0,Math.min(A-1,Math.trunc(a.pageTarget||0))),G=t.state?.catalog?.shortcut_entities??ke,pe=T?xe(G):[],he=T?we(G,a.entityDomainFilter,e=>Ut(t.hass,e)):[],Y=T&&a.entityTarget&&G.find(e=>e.id===a.entityTarget)||null,ge=Y?Y.domain:a.entityTarget.split(".",1)[0]||"",me=T?Z[ge]||[]:[],U=I.some(e=>e.token===a.routeTarget)?a.routeTarget:I[0]?.token||a.routeTarget,_e=I.find(e=>e.token===U)||ut.find(e=>e.token===U),wt=S?_e?.label||t.t("dialogs.sc_default_shortcut"):$?P[String(z)]||t.t("dialogs.pinned_page_slot",{page:z+1}):Y?.name||a.entityTarget||t.t("dialogs.sc_default_entity_action"),It=S?te[U]||"mdi:apps":$?"mdi:folder-open":Y?.icon||"mdi:flash",L=at.get(t),ot=L&&L.timer!==null?L.committedQuery:a.iconSearch;L&&L.timer===null&&(L.committedQuery=a.iconSearch);let Q=J(a.icon),At=J(ot),be=Q||(bt(At)?At:It),ye=ot.trim().length>0,{items:nt,totalMatches:R}=Re(ot,a.iconStyleFilter),Lt=O(7447,t.hass,0),fe=oe(a.badgeStyle,a.accent),$e=re.map(e=>e.value),ve=pt.map(e=>e.token),Rt=a.badgeStyle==="inverted"?"inverted":"glass",lt=t.state?.system_config?.custom_colors||[],ct=[...ht.map(e=>e.token),...lt.map(e=>e.hex.toUpperCase())],K=a.accent||"default",it=ct.includes(K),st=mt(a.accent)?E(a.accent):"",Se=st||"#38bdf8",Dt=e=>{k(t),t.shortcutModal={...t.shortcutModal,iconStyleFilter:e},t.host.requestUpdate()},Ot=e=>{let o=e==="inverted"?"inverted":"";t.shortcutModal={...t.shortcutModal,badgeStyle:o},t.host.requestUpdate()},v=e=>{let o=E(e),n=e==="default"?"":o||e;t.shortcutModal={...t.shortcutModal,accent:n},t.host.requestUpdate()},Ht=e=>{let o=lt.findIndex(n=>n.hex.toUpperCase()===e.toUpperCase());return o>=0?`#shortcut-accent-custom-${o}`:`#shortcut-accent-${e||"default"}`},V=!l&&!$&&A<2,M=l?["route","entity"]:V?["route","entity"]:["route","entity","page"],W=(e,o)=>{t.shortcutModal={...t.shortcutModal,kind:e},t.host.requestUpdate(),o&&requestAnimationFrame(()=>{o.focus()})},rt=e=>{if(e.key!=="ArrowLeft"&&e.key!=="ArrowRight"&&e.key!=="Home"&&e.key!=="End")return;e.preventDefault();let o=e.currentTarget.parentElement,c=!!o&&typeof getComputedStyle=="function"&&getComputedStyle(o).direction==="rtl"?-1:1,u=Math.max(0,M.indexOf(a.kind)),p=u;e.key==="Home"?p=0:e.key==="End"?p=M.length-1:e.key==="ArrowRight"?p=(u+c+M.length)%M.length:p=(u-c+M.length)%M.length;let m=M[p]??"route",j=o?.querySelector(`#shortcut-tab-${m}`);W(m,j)};return s`<dialog
    id="latter-shortcut-modal"
    aria-labelledby="latter-shortcut-title"
    closedby="any"
    @cancel=${g.onCancel}
    @close=${h}
    @pointerdown=${g.onPointerDown}
    @click=${g.onClick}
    class="studio-dialog shortcut-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-shortcut-title" class="dialog-title">${x}</h1>
      ${t.modalError?s`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${t.modalError}</span></div>
          </div>`:_}

      <div role="tablist" aria-label=${t.t("dialogs.sc_type_aria")} class="scope-tabs">
        <button
          type="button"
          id="shortcut-tab-route"
          role="tab"
          aria-selected=${S?"true":"false"}
          aria-controls="shortcut-tabpanel"
          tabindex=${S?"0":"-1"}
          @click=${()=>W("route")}
          @keydown=${rt}
          class="scope-tab ${S?"active":""}"
        >
          ${l?t.t("dialogs.sc_tab_subpage"):t.t("dialogs.sc_tab_app_page")}
        </button>
        <button
          type="button"
          id="shortcut-tab-entity"
          role="tab"
          aria-selected=${T?"true":"false"}
          aria-controls="shortcut-tabpanel"
          tabindex=${T?"0":"-1"}
          @click=${()=>W("entity")}
          @keydown=${rt}
          class="scope-tab ${T?"active":""}"
        >
          ${t.t("dialogs.sc_tab_entity")}
        </button>
        ${l?_:s`<button
              type="button"
              id="shortcut-tab-page"
              role="tab"
              aria-selected=${$?"true":"false"}
              aria-controls="shortcut-tabpanel"
              tabindex=${$?"0":"-1"}
              ?disabled=${V}
              title=${V?t.t("dialogs.page_jump_needs_two_pages"):_}
              @click=${()=>{V||W("page")}}
              @keydown=${rt}
              class="scope-tab ${$?"active":""}"
            >
              ${t.t("dialogs.sc_tab_page")}
            </button>`}
      </div>
      ${!l&&A<2?s`<p class="row-description">${t.t("dialogs.page_jump_needs_two_pages")}</p>`:_}

      <div
        id="shortcut-tabpanel"
        role="tabpanel"
        aria-labelledby=${S?"shortcut-tab-route":$?"shortcut-tab-page":"shortcut-tab-entity"}
        class="stack"
      >
        ${S?s`<div class="stacked-field">
              <label for="shortcut-route-select">
                ${l?t.t("dialogs.sc_target_subpage"):t.t("dialogs.sc_target_app_page")}
              </label>
              <select
                id="shortcut-route-select"
                .value=${b(U)}
                @change=${e=>{let o=e.currentTarget.value;t.shortcutModal={...t.shortcutModal,routeTarget:o},t.host.requestUpdate()}}
              >
                ${H.map(e=>s`<optgroup label=${e.group}>
                    ${e.items.map(o=>s`<option
                        value=${o.token}
                        .selected=${b(o.token===U)}
                      >
                        ${o.label}
                      </option>`)}
                  </optgroup>`)}
              </select>
            </div>`:$?s`<div class="stacked-field">
                <label for="shortcut-page-target-select">
                  ${t.t("dialogs.sc_target_page_label")}
                </label>
                <select
                  id="shortcut-page-target-select"
                  .value=${b(String(z))}
                  @change=${e=>{let o=Math.max(0,Math.min(A-1,Number(e.currentTarget.value)||0));t.shortcutModal={...t.shortcutModal,pageTarget:o},t.host.requestUpdate()}}
                >
                  ${xt.map(e=>{let o=P[String(e)],n=o?t.t("dialogs.sc_page_titled_option",{page:e+1,title:o}):t.t("dialogs.pinned_page_slot",{page:e+1});return s`<option
                      value=${String(e)}
                      .selected=${b(e===z)}
                    >
                      ${n}
                    </option>`})}
                </select>
              </div>`:s`<div class="stacked-field">
                <label for="shortcut-domain-filter">
                  ${t.t("dialogs.sc_domain_filter")}
                </label>
                <select
                  id="shortcut-domain-filter"
                  .value=${b(a.entityDomainFilter)}
                  @change=${e=>{let o=e.currentTarget.value,n=G.filter(m=>o==="all"||m.domain===o),c=n.some(m=>m.id===a.entityTarget)?a.entityTarget:n[0]?.id||"",u=c.split(".",1)[0]||o,p=Z[u]?.[0]?.action||"";t.shortcutModal={...t.shortcutModal,entityDomainFilter:o,entityTarget:c,action:p,confirm:p==="none"||p==="inspect"?!1:a.confirm},t.host.requestUpdate()}}
                >
                  <option value="all" .selected=${b(a.entityDomainFilter==="all")}>
                    ${t.t("dialogs.sc_all_domains")}
                  </option>
                  ${pe.map(e=>s`<option
                      value=${e}
                      .selected=${b(e===a.entityDomainFilter)}
                    >
                      ${Zt(e,o=>t.t(o))}
                    </option>`)}
                </select>
              </div>
              <div class="stacked-field">
                <span class="field-label">
                  ${t.t("dialogs.shortcut_entity_label")}
                </span>
                ${Qt({id:"shortcut-entity-select",value:a.entityTarget,options:he,ariaLabel:t.t("dialogs.shortcut_entity_label"),placeholder:t.t("combobox.placeholder"),allowClear:!1,host:t.host,overlay:t.localeOverlay,onChange:e=>{let o=e.split(".",1)[0]||"",n=Z[o]||[],c=n.some(u=>u.action===a.action)?a.action:n[0]?.action||"";t.shortcutModal={...t.shortcutModal,entityTarget:e,action:c,confirm:c==="none"||c==="inspect"?!1:a.confirm},t.host.requestUpdate()}})}
              </div>
              <div class="stacked-field">
                <label for="shortcut-action-select">
                  ${t.t("dialogs.sc_action_label")}
                </label>
                <select
                  id="shortcut-action-select"
                  .value=${b(a.action)}
                  @change=${e=>{let o=e.currentTarget.value;t.shortcutModal={...t.shortcutModal,action:o,confirm:o==="none"||o==="inspect"?!1:a.confirm},t.host.requestUpdate()}}
                >
                  ${me.map(e=>s`<option
                      value=${e.action}
                      .selected=${b(e.action===a.action)}
                    >
                      ${t.t(e.labelKey)}
                    </option>`)}
                </select>
              </div>
              ${a.action==="none"||a.action==="inspect"?_:ne({id:"shortcut-confirm-switch",label:t.t("dialogs.sc_confirm_label"),description:l?t.t("dialogs.sc_confirm_dock_desc"):t.t("dialogs.sc_confirm_pinned_desc"),checked:a.confirm,onChange:e=>{t.shortcutModal={...t.shortcutModal,confirm:e},t.host.requestUpdate()}})}`}
      </div>

      <div class="stacked-field">
        <label for="shortcut-label-input">${t.t("dialogs.sc_custom_label")}</label>
        <input
          type="text"
          id="shortcut-label-input"
          maxlength=${String(Nt)}
          placeholder=${wt}
          .value=${X(a.label)}
          @input=${e=>{t.shortcutModal={...t.shortcutModal,label:e.currentTarget.value}}}
        />
      </div>

      <div class="stacked-field">
        <label for="shortcut-icon-input">${t.t("dialogs.sc_icon_label")}</label>
        <div class="shortcut-icon-row">
          <span
            id="shortcut-icon-preview"
            class=${fe}
            style=${Wt(a.accent)||_}
            aria-hidden="true"
          >
            <ha-icon .icon=${be} aria-hidden="true"></ha-icon>
          </span>
          <input
            type="text"
            id="shortcut-icon-input"
            placeholder=${t.t("dialogs.sc_icon_search_placeholder",{total:Lt})}
            .value=${X(a.iconSearch)}
            @input=${e=>{let o=e.currentTarget.value;Ie(t,o)}}
          />
          ${a.icon||a.iconSearch?s`<button
                type="button"
                @click=${()=>{t.shortcutModal={...t.shortcutModal,icon:"",iconSearch:""},k(t),t.host.requestUpdate()}}
                class="btn btn-text btn-compact"
              >
                ${t.t("action.default_icon")}
              </button>`:_}
        </div>
        <div class="shortcut-picker-bar">
          <p class="row-description shortcut-picker-status">
            ${Q?t.t("dialogs.sc_icon_selected",{icon:Q}):t.t("dialogs.sc_icon_default",{icon:It})}
            •
            ${ye?R===0?t.t("dialogs.sc_icon_no_matches"):R>nt.length?t.t("dialogs.sc_icon_showing_subset",{shown:O(nt.length,t.hass,0),total:O(R,t.hass,0)}):R===1?t.t("dialogs.sc_icon_matches_one"):t.t("dialogs.sc_icon_matches_many",{count:O(R,t.hass,0)}):a.iconStyleFilter==="all"?t.t("dialogs.sc_icon_popular",{total:Lt}):t.t("dialogs.sc_icon_popular_filtered",{style:a.iconStyleFilter==="solid"?t.t("dialogs.sc_icon_style_solid").toLowerCase():t.t("dialogs.sc_icon_style_outline").toLowerCase(),total:O(R,t.hass,0)})}
          </p>
          <div
            id="shortcut-icon-style-filter"
            role="radiogroup"
            aria-label=${t.t("dialogs.sc_icon_style_aria")}
            class="segmented shortcut-style-filter"
          >
            ${re.map(e=>{let o=a.iconStyleFilter===e.value;return s`<button
                type="button"
                id=${`shortcut-icon-style-${e.value}`}
                role="radio"
                aria-checked=${o?"true":"false"}
                tabindex=${o?"0":"-1"}
                @click=${()=>Dt(e.value)}
                @keydown=${n=>F(n,$e,a.iconStyleFilter,Dt,c=>`#shortcut-icon-style-${c}`)}
              >
                ${t.t(e.labelKey)}
              </button>`})}
          </div>
        </div>
        <div
          role="group"
          aria-label=${t.t("dialogs.sc_mdi_group_aria")}
          class="mdi-picker-grid"
        >
          ${nt.map(e=>{let o=Q===e;return s`<button
              type="button"
              title=${e}
              aria-label=${De(e)}
              aria-pressed=${o?"true":"false"}
              @click=${()=>{t.shortcutModal={...t.shortcutModal,icon:e},t.host.requestUpdate()}}
              class="mdi-picker-btn ${o?"selected":""}"
            >
              <ha-icon .icon=${e} aria-hidden="true"></ha-icon>
            </button>`})}
        </div>
      </div>

      <div class="stacked-field">
        <span id="shortcut-badge-style-label" class="field-label">
          ${t.t("dialogs.sc_badge_style_label")}
        </span>
        <div
          id="shortcut-badge-style-group"
          role="radiogroup"
          aria-labelledby="shortcut-badge-style-label"
          class="segmented shortcut-badge-style"
        >
          ${pt.map(e=>{let o=Rt===e.token,n=Ae[e.token];return s`<button
              type="button"
              id=${`shortcut-badge-style-${e.token}`}
              role="radio"
              aria-checked=${o?"true":"false"}
              tabindex=${o?"0":"-1"}
              @click=${()=>Ot(e.token)}
              @keydown=${c=>F(c,ve,Rt,Ot,u=>`#shortcut-badge-style-${u||"default"}`)}
            >
              ${n?t.t(n):e.label}
            </button>`})}
        </div>
      </div>

      <div class="stacked-field">
        <span id="shortcut-accent-label" class="field-label">
          ${t.t("dialogs.sc_accent_label")}
        </span>
        <div
          id="shortcut-accent-group"
          role="radiogroup"
          aria-labelledby="shortcut-accent-label"
          class="shortcut-accent-pills"
        >
          ${ht.map((e,o)=>{let n=K===e.token,c=n||!it&&o===0,u=Le[e.token];return s`<button
              type="button"
              id=${`shortcut-accent-${e.token}`}
              role="radio"
              aria-checked=${n?"true":"false"}
              tabindex=${c?"0":"-1"}
              @click=${()=>v(e.token)}
              @keydown=${p=>F(p,ct,it?K:"default",v,Ht)}
              class="accent-pill-btn"
            >
              <span
                class=${`accent-swatch-dot swatch-${e.token}`}
                aria-hidden="true"
              ></span>
              <span>${u?t.t(u):e.label}</span>
            </button>`})}
          ${lt.map((e,o)=>{let n=e.hex.toUpperCase(),c=K===n;return s`<button
              type="button"
              id=${`shortcut-accent-custom-${o}`}
              role="radio"
              aria-checked=${c?"true":"false"}
              tabindex=${c?"0":"-1"}
              @click=${()=>v(n)}
              @keydown=${u=>F(u,ct,it?K:"default",v,Ht)}
              class="accent-pill-btn"
            >
              <span
                class="accent-swatch-dot swatch-custom"
                style="--swatch-color: ${n};"
                aria-hidden="true"
              ></span>
              <span>${e.name}</span>
            </button>`})}
        </div>
        <div class="shortcut-custom-accent-row">
          <label for="shortcut-custom-color-hex" class="field-label">
            ${t.t("dialogs.sc_accent_custom_label")}
          </label>
          <input
            type="color"
            id="shortcut-custom-color-input"
            aria-label=${t.t("dialogs.sc_accent_custom_picker_aria")}
            .value=${b(Se)}
            @input=${e=>{let o=E(e.currentTarget.value);if(!o)return;let n=$t.get(t);if(n||(n={rafId:null,pendingHex:null},$t.set(t,n)),o!==(n.pendingHex??t.shortcutModal.accent)&&(n.pendingHex=o,n.rafId===null)){let c=()=>{n.rafId=null;let u=n.pendingHex;n.pendingHex=null,t.cancelTransientTimer("shortcut_custom_color_raf"),u&&t.shortcutModal.open&&t.host.isConnected!==!1&&v(u)};typeof requestAnimationFrame=="function"?(t.registerTransientTimer("shortcut_custom_color_raf",()=>ft(t)),n.rafId=requestAnimationFrame(c)):c()}}}
            @change=${e=>{ft(t);let o=E(e.currentTarget.value);o&&v(o)}}
          />
          <input
            type="text"
            id="shortcut-custom-color-hex"
            maxlength="7"
            placeholder="#38BDF8"
            aria-label=${t.t("dialogs.sc_accent_custom_hex_aria")}
            .value=${X(st)}
            @input=${e=>{let o=e.currentTarget.value.trim(),n=E(o);n&&v(n)}}
            @change=${e=>{let o=e.currentTarget,n=o.value.trim();if(!n&&mt(t.shortcutModal.accent)){v("default");return}let c=E(n);c?v(c):o.value=st}}
          />
        </div>
      </div>

      ${!l&&y!==null&&kt!==null?(()=>{let e=y,o=P,n=kt,c=ue,u=A,p=Math.max(1,Math.min(e.cols,a.tileColSpan||1)),m=Math.max(1,Math.min(e.rows,a.tileRowSpan||1)),dt=a.editIndex!==null?a.editIndex:-1,j=(i,r)=>{if(a.tileCol===null||a.tileRow===null||_t(n,dt,a.tilePage,a.tileCol,a.tileRow,i,r,e.cols,e.rows))return!0;let f=Math.min(a.tileCol,e.cols-i),D=Math.min(a.tileRow,e.rows-r);return _t(n,dt,a.tilePage,f,D,i,r,e.cols,e.rows)},Te=!j(p,m),Pt=[];for(let i=1;i<=e.rows;i+=1)for(let r=1;r<=e.cols;r+=1)Pt.push({w:r,h:i});let Me=xt;return s`<div class="shortcut-tile-layout">
              <span class="field-label">${t.t("dialogs.sc_tile_layout_label")}</span>
              <div class="shortcut-tile-layout-row">
                <div class="stacked-field shortcut-span-field">
                  <div class="shortcut-span-header">
                    <span id="shortcut-tile-size-label" class="field-label">
                      ${t.t("dialogs.sc_tile_size_label")}
                    </span>
                    <span id="shortcut-tile-size-badge" class="chip">
                      ${t.t("dialogs.sc_tile_size_badge",{cols:p,rows:m})}
                    </span>
                  </div>
                  <div
                    id="shortcut-span-matrix"
                    role="group"
                    aria-label=${t.t("dialogs.sc_tile_size_aria",{cols:e.cols,rows:e.rows})}
                    style="--grid-cols: ${e.cols}; --grid-rows: ${e.rows};"
                    @mouseleave=${i=>{tt(i.currentTarget,p,m,!1,t.t("dialogs.sc_tile_size_badge",{cols:p,rows:m}))}}
                    class="span-matrix"
                  >
                    ${Pt.map(({w:i,h:r})=>{let f=i<=p&&r<=m,D=i===p&&r===m,Ee=!j(i,r);return s`<button
                        type="button"
                        data-span-w=${String(i)}
                        data-span-h=${String(r)}
                        aria-label=${t.t("dialogs.sc_tile_size_cell_aria",{cols:i,rows:r})}
                        aria-pressed=${D?"true":"false"}
                        @mouseenter=${N=>{let q=N.currentTarget.closest("#shortcut-span-matrix");tt(q,i,r,!0,t.t("dialogs.sc_tile_size_badge",{cols:i,rows:r}))}}
                        @focus=${N=>{let q=N.currentTarget.closest("#shortcut-span-matrix");tt(q,i,r,!0,t.t("dialogs.sc_tile_size_badge",{cols:i,rows:r}))}}
                        @blur=${N=>{let q=N.currentTarget.closest("#shortcut-span-matrix");tt(q,p,m,!1,t.t("dialogs.sc_tile_size_badge",{cols:p,rows:m}))}}
                        @click=${()=>{t.shortcutModal={...t.shortcutModal,tileColSpan:i,tileRowSpan:r},t.host.requestUpdate()}}
                        class="span-matrix-cell${f?" selected":""}${Ee?" would-reflow":""}"
                      ></button>`})}
                  </div>
                  ${Te?s`<p class="row-description">
                        ${t.t("dialogs.sc_span_reflow_hint")}
                      </p>`:_}
                </div>

                <div class="stacked-field shortcut-page-field">
                  <label for="shortcut-page-select">${t.t("dialogs.sc_page_label")}</label>
                  <select
                    id="shortcut-page-select"
                    .value=${b(String(a.tilePage))}
                    @change=${i=>{let r=i.currentTarget.value;if(r==="__new__"){let f=u;t.pinnedExtraPages=Math.max(t.pinnedExtraPages,f-c+1),t.shortcutModal={...t.shortcutModal,tilePage:f,tileCol:null,tileRow:null}}else{let f=Math.max(0,Math.min(u-1,Number(r)||0)),D=f!==a.tilePage;t.shortcutModal={...t.shortcutModal,tilePage:f,tileCol:D?null:a.tileCol,tileRow:D?null:a.tileRow}}t.host.requestUpdate()}}
                  >
                    ${Me.map(i=>{let r=o[String(i)],f=r?t.t("dialogs.sc_page_titled_option",{page:i+1,title:r}):t.t("dialogs.pinned_page_slot",{page:i+1});return s`<option
                        value=${String(i)}
                        .selected=${b(i===a.tilePage)}
                      >
                        ${f}
                      </option>`})}
                    ${u<gt?s`<option value="__new__" .selected=${b(!1)}>
                          ${t.t("dialogs.sc_page_new_option")}
                        </option>`:_}
                  </select>
                </div>
              </div>
            </div>`})():_}

      <div class="dialog-actions ${!l&&a.editIndex!==null?"with-secondary":""}">
        ${!l&&a.editIndex!==null?s`<button
              type="button"
              id="shortcut-duplicate-btn"
              ?disabled=${B.length>=Kt}
              @click=${()=>{let e=a.editIndex;if(e===null)return;let o=a.label.trim()||wt;d(),t.entity.duplicatePinnedTile(e),t.announcePolite(t.t("dialogs.pinned_duplicated_status",{item:o}))}}
              class="btn btn-secondary"
            >
              ${t.t("action.duplicate")}
            </button>`:_}
        <div class="dialog-actions-end">
          <button type="button" @click=${d} class="btn btn-secondary">
            ${t.t("action.cancel")}
          </button>
          <button
            type="button"
            id="shortcut-save-btn"
            ?disabled=${!t.can("devices.write")}
            @click=${()=>{!t.shortcutModal.icon.trim()&&t.shortcutModal.iconSearch.trim()&&!bt(J(t.shortcutModal.iconSearch))&&(k(t),t.shortcutModal={...t.shortcutModal,iconSearch:""}),t.entity.saveShortcutModal()}}
            class="btn btn-primary"
          >
            ${t.t("action.save_shortcut")}
          </button>
        </div>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}var Ct=class extends se{static styles=[Gt,le,zt,ce,ie,Yt];disconnectedCallback(){let a=this.store;a&&(k(a),a.cancelTransientTimer("shortcut_custom_color_raf")),Et(),super.disconnectedCallback()}updated(a){let d=this.store;d&&this.syncNativeDialog("latter-shortcut-modal",!!d.shortcutModal.open,!!d.confirmModal.open)}render(){let a=this.store;return a?de(a):_}};typeof customElements<"u"&&!customElements.get("latter-shortcut-modal")&&customElements.define("latter-shortcut-modal",Ct);export{Ct as LatterShortcutModal};
