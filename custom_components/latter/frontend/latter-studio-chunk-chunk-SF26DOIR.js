// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{$a as xe,A as x,B as me,C as X,D as K,E as s,F as P,G as u,Ga as ne,H as A,Ha as ie,I as Q,J as Z,K as J,Ka as ve,L as y,M as q,N as k,Oa as H,Pa as ge,Qa as ye,Ra as N,Ta as oe,Xa as $e,_a as F,ab as U,bb as _e,cb as we,eb as V,k as ue,la as ee,m as pe,nb as Ie,oa as he,ob as re,pa as D,ra as te,ta as T,w as j,x as fe,ya as E,z as be}from"./latter-studio-chunk-chunk-WHJ46DUJ.js";function Ze(e){let t=`${e.id}-title`,n=`${e.id}-desc`,i=!!e.busy,o=$e(e.onCancel,()=>i),a=()=>{e.open&&!i&&e.onCancel()};if(!e.open)return s`<dialog
      id=${e.id}
      aria-labelledby=${t}
      aria-describedby=${n}
      closedby=${i?"none":"any"}
      @cancel=${o.onCancel}
      @close=${a}
      @pointerdown=${o.onPointerDown}
      @click=${o.onClick}
      class="studio-dialog confirm-dialog"
    >
      ${u}
    </dialog>`;let r=e.danger!==!1,l=e.blastRadiusCount,d=e.blastRadiusLabel||(l!=null&&l>0?l===1?x("confirm.blast_radius_one",void 0,e.overlay):x("confirm.blast_radius_many",{count:l},e.overlay):"");return s`<dialog
    id=${e.id}
    aria-labelledby=${t}
    aria-describedby=${n}
    closedby=${i?"none":"any"}
    @cancel=${o.onCancel}
    @close=${a}
    @pointerdown=${o.onPointerDown}
    @click=${o.onClick}
    class="studio-dialog confirm-dialog"
  >
    <div
      data-dialog-live-polite
      role="status"
      aria-live="polite"
      aria-atomic="true"
      class="sr-only"
    ></div>
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id=${t} class="dialog-title">${e.title}</h1>
        ${d?s`<span class="chip ${r?"chip-warning":"chip-primary"} confirm-blast-badge">
              ${d}
            </span>`:u}
      </div>
      ${e.errorMessage?s`<div role="alert" class="alert alert-error">${e.errorMessage}</div>`:u}
      ${e.extraBody&&e.extraBody!==u?e.extraBody:u}
      <p id=${n} class="dialog-text">${e.consequence}</p>
      <div class="dialog-actions${e.onDownloadBackupFirst?" with-secondary":""}">
        ${e.onDownloadBackupFirst?s`<button
              type="button"
              ?disabled=${i}
              @click=${e.onDownloadBackupFirst}
              class="btn btn-text btn-compact"
            >
              ${e.downloadBackupLabel||x("action.download_backup_first",void 0,e.overlay)}
            </button>`:u}
        <div class="dialog-actions-end">
          <button
            type="button"
            ?autofocus=${r}
            ?disabled=${i}
            @click=${e.onCancel}
            class="btn btn-secondary"
          >
            ${e.cancelLabel||x("action.cancel",void 0,e.overlay)}
          </button>
          <button
            type="button"
            id=${e.confirmButtonId||u}
            ?disabled=${!!(e.busy||e.confirmDisabled)}
            @click=${e.onConfirm}
            class="btn ${r?"btn-danger-filled":"btn-primary"}"
          >
            ${e.confirmLabel}
          </button>
        </div>
      </div>
    </div>
  </dialog>`}var O=new WeakMap,ae=class extends J{constructor(t){if(super(t),t.type!==Q.PROPERTY)throw new Error("rangeDragSafe() must be used on a property binding")}render(t){return t}update(t,[n]){let i=t.element;return i&&O.has(i)?P:(i&&i.value!==n&&(i.value=n),P)}},se=class extends J{constructor(t){if(super(t),t.type!==Q.PROPERTY)throw new Error("rangeReadoutSafe() must be used on a property binding")}render(t){return t}update(t,[n]){let i=t.element,o=i?.nextElementSibling;return o&&O.has(o)?P:(i&&i.textContent!==n&&(i.textContent=n),P)}},Be=Z(ae),Ke=Z(se);function B(e){return ge({hasDescription:e.hasDescription,...e.descId!==void 0?{descId:e.descId}:{},...e.forId!==void 0?{forId:e.forId}:{},...e.id!==void 0?{id:e.id}:{},...e.label!==void 0?{label:e.label}:{},...e.scopeKey!==void 0?{scopeKey:e.scopeKey}:{}})}function ot(e){let t=e.heading??s`<h2 class="card-title">${e.title||""}</h2>`,n=e.subtitle||e.headerActions&&e.headerActions!==u?s`<div class="card-heading">
            ${t}
            ${e.subtitle?s`<p class="card-subtitle">${e.subtitle}</p>`:u}
          </div>
          ${e.headerActions&&e.headerActions!==u?s`<div class="card-header-actions">${e.headerActions}</div>`:u}`:t,i=e.contentClass?`card-content ${e.contentClass}`:"card-content";return s`<div id=${e.id||u} class="card${e.danger?" danger":""}${e.handoffActive?" handoff-active":""}">
    <div class="card-header">${n}</div>
    <div class=${i}>${e.body}</div>
    ${e.footerActions&&e.footerActions!==u?s`<div class="card-actions">${e.footerActions}</div>`:u}
  </div>`}function w(e){let t=!!(e.description&&e.description!==u),n=B({descId:e.descId,forId:e.forId,id:e.id,label:e.label,scopeKey:e.scopeKey,hasDescription:t}),i=e.labelHtml??(e.forId?s`<label for=${e.forId} class="row-label">${e.label||""}</label>`:s`<span class="row-label">${e.label||""}</span>`);return s`<div id=${e.id||u} class="settings-row${e.stacked?" stacked":""}">
    <div class="settings-row-text">
      ${i}
      ${t?s`<p id=${n} class="row-description">${e.description}</p>`:u}
    </div>
    <div class="settings-row-control" ${n?ye(n):u}>
      ${e.control}
    </div>
  </div>`}function rt(e){let t=String(e.value??""),n=B({descId:e.descId,forId:e.id,id:e.rowId,label:e.label,scopeKey:e.scopeKey,hasDescription:!!(e.description&&e.description!==u)});return w({id:e.rowId,label:e.label,forId:e.id,description:e.description,descId:n||void 0,scopeKey:e.scopeKey,control:s`<select
      id=${e.id||u}
      aria-label=${e.id?u:e.ariaLabel||e.label}
      aria-describedby=${n||u}
      ?disabled=${!!e.disabled}
      .value=${y(t)}
      @change=${i=>e.onChange(i.currentTarget.value)}
    >
      ${e.rawOptions?e.rawOptions.map(i=>s`<option value=${i.value} ?disabled=${!!i.disabled} .selected=${y(i.value===t)}>
                ${i.label}
              </option>`):N(e.choices,t,e.emptyOptionLabel,void 0,e.includeEmptyOption??!0)}
    </select>`})}function Le(e){let t=B({descId:e.descId,forId:e.id,id:e.rowId,label:e.label,scopeKey:e.scopeKey,hasDescription:!!(e.description&&e.description!==u)});return w({id:e.rowId,label:e.label,forId:e.id,description:e.description,descId:t||void 0,scopeKey:e.scopeKey,control:s`<input
      type="checkbox"
      id=${e.id||u}
      role="switch"
      aria-label=${e.id?u:e.ariaLabel||e.label}
      aria-describedby=${t||u}
      ?disabled=${!!e.disabled}
      .checked=${y(e.checked)}
      @change=${n=>e.onChange(n.currentTarget.checked)}
      class="switch"
    />`})}function M(e){let t=e.step??1,n=e.maximumFractionDigits??(Number.isInteger(t)?0:1),i=e.unit===":00",o=e.is24h??D(e.hass).startsWith("24"),a=!i&&e.unit?e.unit==="%"?"%":` ${e.unit}`:"",r=h=>e.formatValue?e.formatValue(h):i?te(h,o,e.hass):`${T(h,e.hass,n)}${a}`,l=r(e.value),d=h=>{let m=h.currentTarget,p=Number(m.value);O.set(m,Number.isFinite(p)?p:e.value)},c=h=>{let m=h.currentTarget;O.delete(m)},f=h=>{let m=h.currentTarget,p=Number(m.value);if(!Number.isFinite(p))return;O.has(m)&&O.set(m,p);let g=r(p);m.setAttribute("aria-valuetext",g);let $=m.previousElementSibling;$&&$.classList.contains("kv-value")&&($.textContent=g),e.onInput?.(p)},b=h=>{let m=h.currentTarget;O.delete(m);let p=Number(m.value);Number.isFinite(p)&&e.onCommit(p)};return s`<span class="kv-value" .textContent=${Ke(l)}></span>
    <input
      type="range"
      id=${e.id||u}
      aria-label=${e.ariaLabel||u}
      aria-describedby=${e.ariaDescribedBy||u}
      aria-valuetext=${y(l)}
      min=${String(e.min)}
      max=${String(e.max)}
      step=${String(t)}
      ?disabled=${!!e.disabled}
      .value=${Be(String(e.value))}
      @pointerdown=${d}
      @pointerup=${c}
      @pointercancel=${c}
      @lostpointercapture=${c}
      @blur=${c}
      @input=${f}
      @change=${b}
    />`}function at(e){let t=B({descId:e.descId,forId:e.id,id:e.rowId,label:e.label,scopeKey:e.scopeKey,hasDescription:!!(e.description&&e.description!==u)});return w({id:e.rowId,label:e.label,forId:e.id,description:e.description,descId:t||void 0,scopeKey:e.scopeKey,control:M({...e,ariaLabel:e.id?void 0:e.ariaLabel||e.label,ariaDescribedBy:t||e.ariaDescribedBy})})}function le(e){let t=e.is24h??D(e.hass).startsWith("24"),n=(Math.round(e.value)%24+24)%24,i=e.mixed?"__mixed__":String(n);return s`<select
    id=${e.id||u}
    aria-label=${e.ariaLabel||u}
    aria-describedby=${e.ariaDescribedBy||u}
    ?disabled=${!!e.disabled}
    .value=${y(i)}
    @change=${o=>{let a=o.currentTarget.value;if(a==="__mixed__")return;let r=Number(a);Number.isFinite(r)&&e.onCommit((Math.round(r)%24+24)%24)}}
  >
    ${e.mixed?s`<option value="__mixed__" .selected=${y(!0)} disabled>
          ${e.mixedLabel||x("batch.mixed_badge",void 0,e.overlay)}
        </option>`:u}
    ${Array.from({length:24},(o,a)=>{let r=String(a);return s`<option value=${r} .selected=${y(!e.mixed&&a===n)}>
        ${te(a,t,e.hass)}
      </option>`})}
  </select>`}function Se(e){let t=B({descId:e.descId,forId:e.id,id:e.rowId,label:e.label,scopeKey:e.scopeKey,hasDescription:!!(e.description&&e.description!==u)});return w({id:e.rowId,label:e.label,forId:e.id,description:e.description,descId:t||void 0,scopeKey:e.scopeKey,control:le({...e,ariaLabel:e.id?void 0:e.ariaLabel||e.label,ariaDescribedBy:t||e.ariaDescribedBy})})}var qe=16,Te=new WeakMap,G=null;function Ne(){if(!G){let e=typeof navigator<"u"?navigator.language:void 0;try{G=new Intl.Collator(e||void 0,{numeric:!0,sensitivity:"base"})}catch{G=new Intl.Collator(void 0,{numeric:!0,sensitivity:"base"})}}return G}function Fe(e,t){if(!e)return!0;if(e.length>t.length)return!1;let n=0;for(let i=0;i<t.length&&n<e.length;i+=1)t.charCodeAt(i)===e.charCodeAt(n)&&(n+=1);return n===e.length}function Ce(e,t,n=80){let i=e||[],o=Math.max(1,n),a=String(t||"").trim().toLowerCase();if(!a)return{items:i.slice(0,o),totalMatches:i.length};let r=e?Te.get(e):void 0,l=`${o}|${a}`,d=r?.get(l);if(d)return d;let c=a.split(/\s+/).filter(Boolean),f=[];for(let m of i){let p=String(m.id||"").toLowerCase(),g=p.includes(".")?p.split(".",2)[1]??p:p,$=String(m.name||m.id||"").toLowerCase(),I=String(m.area_name||"").toLowerCase(),S=String(m.domain||(p.includes(".")?p.split(".",1)[0]??"":"")).toLowerCase(),R=`${$} ${I} ${p} ${S}`,v=!0,L=!1;for(let C of c)if(!R.includes(C)){if(Fe(C,`${$} ${p}`)){L=!0;continue}v=!1;break}if(!v)continue;let _=4;L||($===a||p===a||g===a?_=0:$.startsWith(a)||g.startsWith(a)||p.startsWith(a)?_=1:$.includes(a)||I.includes(a)?_=2:_=3),f.push({item:m,rank:_,labelLow:$})}let b=Ne();f.sort((m,p)=>m.rank-p.rank||b.compare(m.labelLow,p.labelLow)||b.compare(m.item.id,p.item.id));let h={items:f.slice(0,o).map(m=>m.item),totalMatches:f.length};if(e){if(!r)r=new Map,Te.set(e,r);else if(r.size>=qe){let m=r.keys().next().value;m!==void 0&&r.delete(m)}r.set(l,h)}return h}function Ue(e){return e==="primary"?"chip chip-primary":e==="success"?"chip chip-success":e==="warning"?"chip chip-warning":e==="error"?"chip chip-error":"chip"}function Re(e){let t=e;if(typeof t.hidePopover=="function")try{(!e.matches||e.matches(":popover-open"))&&t.hidePopover()}catch{}}function Ve(e){let t=e;if(typeof t.showPopover=="function")try{(!e.matches||!e.matches(":popover-open"))&&t.showPopover()}catch{}}var W=class extends A{static shadowRootOptions={...A.shadowRootOptions,delegatesFocus:!0};static styles=[F,U,V];static properties={config:{attribute:!1,noAccessor:!0},descriptionText:{attribute:!1,noAccessor:!0}};_config=null;_descriptionText="";get config(){return this._config}set config(t){let n=this._config;this._config=t,this.requestUpdate("config",n)}get descriptionText(){return this._descriptionText}set descriptionText(t){let n=String(t||"");if(n===this._descriptionText)return;let i=this._descriptionText;this._descriptionText=n,this.requestUpdate("descriptionText",i)}connectedCallback(){if(Object.prototype.hasOwnProperty.call(this,"config")){let t=this.config;delete this.config,this.config=t}super.connectedCallback()}isOpen=!1;query="";activeIndex=0;lastComboboxId="";popoverAttached=!1;popoverRafId=null;boundListbox=null;onGlobalScroll=t=>{t.target!==this.boundListbox&&this.scheduleReposition()};onGlobalResize=()=>{this.scheduleReposition()};disconnectedCallback(){this.detachPopoverListeners(),this.isOpen=!1,this.query="",this.activeIndex=0,super.disconnectedCallback()}scheduleReposition(){if(!(!this.popoverAttached||!this.boundListbox)){if(typeof requestAnimationFrame!="function"){this.positionPopover(this.boundListbox);return}this.popoverRafId===null&&(this.popoverRafId=requestAnimationFrame(()=>{this.popoverRafId=null,this.popoverAttached&&this.boundListbox&&this.positionPopover(this.boundListbox)}))}}attachPopoverListeners(t){if(this.popoverAttached&&this.boundListbox===t)return;this.detachPopoverListeners(),this.popoverAttached=!0,this.boundListbox=t,typeof globalThis.addEventListener=="function"&&(globalThis.addEventListener("scroll",this.onGlobalScroll,{capture:!0,passive:!0}),globalThis.addEventListener("resize",this.onGlobalResize,{passive:!0}));let n=typeof globalThis.window<"u"?globalThis.window.visualViewport:null;n&&typeof n.addEventListener=="function"&&(n.addEventListener("resize",this.onGlobalResize,{passive:!0}),n.addEventListener("scroll",this.onGlobalResize,{passive:!0}))}detachPopoverListeners(){if(this.popoverRafId!==null&&typeof cancelAnimationFrame=="function"&&(cancelAnimationFrame(this.popoverRafId),this.popoverRafId=null),this.popoverAttached){typeof globalThis.removeEventListener=="function"&&(globalThis.removeEventListener("scroll",this.onGlobalScroll,!0),globalThis.removeEventListener("resize",this.onGlobalResize));let t=typeof globalThis.window<"u"?globalThis.window.visualViewport:null;t&&typeof t.removeEventListener=="function"&&(t.removeEventListener("resize",this.onGlobalResize),t.removeEventListener("scroll",this.onGlobalResize))}this.boundListbox&&(Re(this.boundListbox),this.boundListbox=null),this.popoverAttached=!1}positionPopover(t){if(!t.isConnected){this.detachPopoverListeners();return}let n=this.renderRoot.querySelector(".combobox-input-wrap");if(!n||typeof n.getBoundingClientRect!="function")return;let i=n.getBoundingClientRect(),o=4,a=8,r=typeof globalThis.window<"u"?globalThis.window.visualViewport:null,l=r&&r.width>0?r.width:typeof globalThis.innerWidth=="number"&&globalThis.innerWidth>0?globalThis.innerWidth:1024,d=r&&r.height>0?r.height:typeof globalThis.innerHeight=="number"&&globalThis.innerHeight>0?globalThis.innerHeight:768,c=r?r.offsetTop:0,f=r?r.offsetLeft:0,b=Math.min(Math.max(i.width,160),Math.max(160,l-a*2)),h=Math.max(f+a,Math.min(i.left,f+l-b-a)),m=Math.max(0,c+d-i.bottom-o-a),p=Math.max(0,i.top-(c+a)-o),g=m<180&&p>m,$=Math.max(96,Math.min(280,Math.floor(g?p:m))),I=Math.min($,t.scrollHeight>0?t.scrollHeight:$),S=g?Math.max(c+a,i.top-o-I):Math.min(Math.max(c+a,c+d-a-48),i.bottom+o);t.style.setProperty("--combobox-top",`${Math.round(S)}px`),t.style.setProperty("--combobox-left",`${Math.round(h)}px`),t.style.setProperty("--combobox-width",`${Math.round(b)}px`),t.style.setProperty("--combobox-max-h",`${Math.round($)}px`)}willUpdate(t){let n=this.config?.id||"";this.lastComboboxId&&this.lastComboboxId!==n&&(this.detachPopoverListeners(),this.isOpen=!1,this.query="",this.activeIndex=0),this.lastComboboxId=n}updated(t){let n=this.renderRoot.querySelector("ul[role='listbox']");if(!n||!this.isOpen){this.detachPopoverListeners(),n&&Re(n);return}this.attachPopoverListeners(n),Ve(n),this.positionPopover(n),typeof queueMicrotask=="function"&&queueMicrotask(()=>{this.isOpen&&this.boundListbox===n&&n.isConnected&&this.positionPopover(n)})}scrollActiveIntoView(t){requestAnimationFrame(()=>{this.renderRoot.querySelector(`#${CSS.escape(t)}`)?.scrollIntoView?.({block:"nearest"})})}getClosedDisplayValue(){let t=this.config;if(!t)return"";let n=String(t.value??"").trim();if(!n)return"";let i=(t.options||[]).find(o=>o.id===n);return i?i.name||i.id:x("common.missing_suffix",{id:n},t.overlay)}openMenu(t){let n=this.config;if(!n||n.disabled||this.isOpen)return;this.isOpen=!0,this.query="",t&&(t.value="");let i=String(n.value??"").trim(),o=Math.max(1,n.maxResults??80),a=i?(n.options||[]).slice(0,o).findIndex(r=>r.id===i):-1;this.activeIndex=a>=0?a:0,n.onUiChange?.(),this.requestUpdate()}closeMenu(t){if(!this.isOpen)return;this.isOpen=!1,this.query="",this.detachPopoverListeners();let n=this.renderRoot.querySelector("input[role='combobox']"),i=this.getClosedDisplayValue();n&&(n.value=i,t?.restoreFocus&&n.focus?.(),t?.selectText&&i&&typeof n.select=="function"&&n.select()),this.config?.onUiChange?.(),this.requestUpdate()}commitSelection(t){let n=this.config;if(!n)return;let i=String(n.value??"").trim();this.isOpen=!1,this.query="",this.activeIndex=0,this.detachPopoverListeners(),t!==i&&n.onChange(t),n.onUiChange?.(),this.requestUpdate()}render(){let t=this.config;if(!t)return u;let n=String(t.value??"").trim(),i=t.options||[],o=t.maxResults??80,a=this.getClosedDisplayValue(),r=this.isOpen?Ce(i,this.query,o):{items:[],totalMatches:0},l=r.items,d=r.totalMatches,c=this.isOpen&&l.length>0?Math.max(0,Math.min(l.length-1,this.activeIndex)):-1,f=`${t.id}-listbox`,b=v=>`${t.id}-opt-${v}`,h=this.isOpen&&c>=0?b(c):"",m=v=>{let L=v.currentTarget;this.isOpen=!0,this.query=L.value,this.activeIndex=0,t.onUiChange?.(),this.requestUpdate()},p=v=>{let L=v.currentTarget;if(v.key==="ArrowDown"){if(v.preventDefault(),!this.isOpen){this.openMenu(L),this.scrollActiveIntoView(b(this.activeIndex));return}if(l.length>0){let _=(c+1)%l.length;this.activeIndex=_,this.requestUpdate(),this.scrollActiveIntoView(b(_))}return}if(v.key==="ArrowUp"){if(v.preventDefault(),!this.isOpen){this.isOpen=!0,this.query="",L.value="";let _=Math.min(i.length,Math.max(1,o)),C=Math.max(0,_-1);this.activeIndex=C,this.requestUpdate(),this.scrollActiveIntoView(b(C));return}if(l.length>0){let _=(c-1+l.length)%l.length;this.activeIndex=_,this.requestUpdate(),this.scrollActiveIntoView(b(_))}return}if(this.isOpen&&v.key==="Home"&&l.length>0){v.preventDefault(),this.activeIndex=0,this.requestUpdate(),this.scrollActiveIntoView(b(0));return}if(this.isOpen&&v.key==="End"&&l.length>0){v.preventDefault();let _=l.length-1;this.activeIndex=_,this.requestUpdate(),this.scrollActiveIntoView(b(_));return}if(v.key==="Enter"&&!v.isComposing&&v.keyCode!==229){if(this.isOpen){v.preventDefault(),v.stopPropagation();let _=c>=0?l[c]:void 0;_&&this.commitSelection(_.id)}return}if(v.key==="Tab"&&this.isOpen){this.closeMenu();return}v.key==="Escape"&&this.isOpen&&(v.preventDefault(),v.stopPropagation(),this.closeMenu({selectText:!0}))},g=v=>{v.key==="Escape"&&this.isOpen&&(v.preventDefault(),v.stopPropagation(),this.closeMenu({restoreFocus:!0}))},$=v=>{let L=v.currentTarget,_=v.relatedTarget;if(_&&L.contains(_)){_ instanceof Element&&_.classList.contains("combobox-clear")&&this.isOpen&&this.closeMenu();return}this.isOpen&&this.closeMenu()},I=t.allowClear!==!1&&!!n&&!t.disabled,S=t.placeholder||(n?a:t.emptyOptionLabel||x("combobox.placeholder",void 0,t.overlay)),R=this._descriptionText?`${t.id}-shadow-desc`:"";return s`<div @focusout=${$} @keydown=${g} class="combobox">
      ${R?s`<span id=${R} class="sr-only">${this._descriptionText}</span>`:u}
      <div class="combobox-input-wrap">
        <input
          type="text"
          id=${t.id}
          role="combobox"
          autocomplete="off"
          spellcheck="false"
          aria-autocomplete="list"
          aria-expanded=${this.isOpen?"true":"false"}
          aria-controls=${f}
          aria-activedescendant=${h||u}
          aria-label=${t.ariaLabel||u}
          aria-describedby=${R||u}
          placeholder=${S}
          ?disabled=${!!t.disabled}
          .value=${this.isOpen?y(this.query):y(a)}
          @focus=${v=>this.openMenu(v.currentTarget)}
          @click=${v=>this.openMenu(v.currentTarget)}
          @input=${m}
          @keydown=${p}
        />
        ${I?s`<button
              type="button"
              aria-label=${x("combobox.clear",void 0,t.overlay)}
              @focus=${()=>this.closeMenu()}
              @mousedown=${v=>v.preventDefault()}
              @click=${()=>this.commitSelection("")}
              class="combobox-clear"
            >
              ×
            </button>`:u}
      </div>
      <ul
        id=${f}
        role="listbox"
        popover="manual"
        aria-label=${t.ariaLabel||x("combobox.placeholder",void 0,t.overlay)}
        @mousedown=${v=>v.preventDefault()}
        class="combobox-listbox${this.isOpen?"":" hidden"}"
      >
        ${this.isOpen?s`${l.length===0?s`<li role="presentation" class="combobox-empty">
                    ${x("combobox.no_matches",void 0,t.overlay)}
                  </li>`:k(l,v=>v.id,(v,L)=>{let _=v.domain||(v.id.includes(".")?v.id.split(".",1)[0]??"":""),C=v.id===n,Ae=L===c;return s`<li
                        id=${b(L)}
                        role="option"
                        aria-selected=${C?"true":"false"}
                        @pointerenter=${()=>{this.activeIndex!==L&&(this.activeIndex=L,this.requestUpdate())}}
                        @mousedown=${He=>He.preventDefault()}
                        @click=${()=>this.commitSelection(v.id)}
                        class="combobox-option${Ae?" active":""}"
                      >
                        <div class="combobox-option-main">
                          <span class="combobox-option-title">${v.name||v.id}</span>
                          <span class="combobox-option-id">${v.id}</span>
                        </div>
                        <span class="combobox-option-chips">
                          ${v.area_name?s`<span class="chip">${v.area_name}</span>`:u}
                          ${_?s`<span class="chip">${_}</span>`:u}
                          ${v.state_label?s`<span class=${Ue(v.state_tone)}
                                >${v.state_label}</span
                              >`:u}
                        </span>
                      </li>`})}
              ${d>l.length?s`<li role="presentation" class="combobox-footer">
                    ${x("combobox.showing_top",{shown:l.length,total:d},t.overlay)}
                  </li>`:u}`:u}
      </ul>
      <span role="status" aria-live="polite" class="sr-only">
        ${this.isOpen&&l.length===0?x("combobox.no_matches",void 0,t.overlay):""}
      </span>
    </div>`}};typeof customElements<"u"&&!customElements.get("latter-entity-combobox")&&customElements.define("latter-entity-combobox",W);function mt(e){return s`<latter-entity-combobox
    data-combobox-id=${e.id}
    .config=${e}
  ></latter-entity-combobox>`}function Ee(e){if(e.length===0)return;let t=e.some(i=>i.has_imu===!0),n=e.some(i=>i.has_imu===!1);return t&&!n?!0:!t&&n?!1:void 0}function It(e,t){let n=ue[e.id];if(n){let i=n.has_imu===null?Ee(t):n.has_imu,o=n.hw_jpeg===null?t.length>0?t.some(a=>a.hw_jpeg===!0):n.default_hw_jpeg??!0:n.hw_jpeg;return{...typeof n.is_round=="boolean"?{is_round:n.is_round}:{},...i!==void 0?{has_imu:i}:{},...typeof n.has_battery=="boolean"?{has_battery:n.has_battery}:{},...typeof n.has_ble_beacon=="boolean"?{has_ble_beacon:n.has_ble_beacon}:{},...typeof n.is_roaming_device=="boolean"?{is_roaming_device:n.is_roaming_device}:{},...typeof o=="boolean"?{hw_jpeg:o}:{},...typeof n.grid_cols=="number"?{grid_cols:n.grid_cols}:{},...typeof n.grid_rows=="number"?{grid_rows:n.grid_rows}:{}}}if(t.length>0){let i=t.some(a=>typeof a.is_round=="boolean")?t.some(a=>a.is_round===!0):void 0,o=Ee(t);return{...i!==void 0?{is_round:i}:{},...o!==void 0?{has_imu:o}:{},has_battery:t.some(a=>a.has_battery!==!1),has_ble_beacon:t.some(a=>a.has_ble!==!1),is_roaming_device:t.some(a=>a.is_roaming!==!1),hw_jpeg:t.some(a=>a.hw_jpeg===!0)}}return{hw_jpeg:!0}}function Ge(e,t){return t?e?`${e} (${t})`:t:e}function Oe(e,t,n){let o=`${n?.idPrefix??"cfg-"}${t.key}`,a=e.localeOverlay,r=pe[t.key],l=Ie({min_protocol_rev:t.min_protocol_rev??r?.min_protocol_rev,required_cap:t.required_cap??r?.required_cap},e.state?.live,a),d=e.can("devices.write"),c=!l.supported||!d,f=Ge(n?.description,l.hint),b=n?.labelOverride||me(t.key,t.label||E(t.key),a),h=t.domain,m=t.value;if(h==="switch"){let p=!!m;return w({id:n?.rowId,label:b,forId:o,description:f,control:s`<input
        type="checkbox"
        id=${o}
        role="switch"
        ?disabled=${c}
        .checked=${y(p)}
        @change=${g=>{let $=g.currentTarget.checked;e.entity.stageDeviceSetting(t.key,$,o)}}
        class="switch"
      />`})}if(h==="select"){let p=t.options||[],g=String(m??""),$=p.includes(g);return w({id:n?.rowId,label:b,forId:o,description:f,control:s`<select
        id=${o}
        ?disabled=${c}
        .value=${y(g)}
        @change=${I=>{let S=I.currentTarget.value;e.entity.stageDeviceSetting(t.key,S,o)}}
      >
        ${!$&&g!==""?s`<option value=${g} .selected=${y(!0)} disabled>
              ${ie(t.key,g,X(t.key,g,a))}
            </option>`:u}
        ${p.map(I=>s`<option value=${I} .selected=${y(I===g)}>
              ${ie(t.key,I,X(t.key,I,a))}
            </option>`)}
      </select>`})}if(h==="number"){let p=t.min??0,g=t.max??100,$=t.step??1,I=Number.isFinite(Number(m))?Number(m):p;return t.unit===":00"?Se({id:o,label:b,description:f,value:I,is24h:H(e),disabled:c,hass:e.hass,onCommit:S=>e.entity.stageDeviceSetting(t.key,S,o)}):g-p<=250?w({label:b,forId:o,description:f,control:M({id:o,value:I,min:p,max:g,step:$,unit:t.unit,is24h:H(e),disabled:c,formatValue:t.key in ee?ne:void 0,hass:e.hass,onCommit:S=>e.entity.stageDeviceSetting(t.key,S,o)})}):w({label:b,forId:o,description:f,control:s`<input
          type="number"
          id=${o}
          min=${String(p)}
          max=${String(g)}
          step=${String($)}
          ?disabled=${c}
          .value=${q(String(I))}
          @change=${S=>{let R=Number(S.currentTarget.value);Number.isFinite(R)&&e.entity.stageDeviceSetting(t.key,R,o)}}
        />
        ${t.unit?s`<span class="help-text">${t.unit}</span>`:u}`})}return u}function Lt(e,t,n,i,o,a){let r=e.entity.getPrefSpec(n);if(!r||!re(r,o))return u;let l=r.options||[],d=a&&a.length>0?l.filter(p=>!a.includes(p)):l;if(d.length===0)return u;let c=String(r.default??d[0]),f=d.includes(c)?c:String(d[0]),b=typeof i=="string"&&d.includes(i)?i:f,h=e.tPrefLabel(n,r.label),m=!e.can("groups.write");return w({label:h,control:s`<select
      aria-label=${e.t("groups.for_group_aria",{label:h,group:t.name})}
      ?disabled=${m}
      .value=${y(b)}
      @change=${p=>{e.groups.updateGroupBaseline(t.id,{[n]:p.currentTarget.value})}}
    >
      ${d.map(p=>s`<option value=${p} .selected=${y(p===b)}>
          ${e.tPrefOption(n,p)}
        </option>`)}
    </select>`})}function St(e,t,n,i,o,a=!0){if(!a)return u;let r=e.entity.getPrefSpec(n);if(r&&!re(r,o))return u;let l=r?!!r.default:!0,d=i!=null?!!i:l,c=e.tPrefLabel(n,r?.label);return Le({label:c,ariaLabel:e.t("groups.for_group_aria",{label:c,group:t.name}),disabled:!e.can("groups.write"),checked:d,onChange:f=>{e.groups.updateGroupBaseline(t.id,{[n]:f})}})}function Tt(e,t,n,i,o,a,r=!1){let l=i!=null?String(i):a,d=o.some(m=>m.value===l),c=!d&&i!==void 0&&i!==null&&l!=="",f=d||c?l:a,b=c&&n.endsWith("_cycle_minutes")&&Number.isFinite(Number(f))?j((m,p)=>e.t(m,p),Number(f),e.t("dev_display.rot_custom_minutes",{minutes:T(Number(f),e.hass,0)})):f,h=e.tPrefLabel(n);return w({label:h,control:s`<select
      aria-label=${e.t("groups.for_group_aria",{label:h,group:t.name})}
      ?disabled=${!e.can("groups.write")}
      .value=${y(f)}
      @change=${m=>{let p=m.currentTarget.value,g=r?Number(p)||0:p;e.groups.updateGroupBaseline(t.id,{[n]:g})}}
    >
      ${c?s`<option value=${f} .selected=${y(!0)} disabled>${b}</option>`:u}
      ${o.map(m=>s`<option value=${m.value} .selected=${y(m.value===f)}>
            ${m.label}
          </option>`)}
    </select>`})}function Rt(e){let{store:t,rowId:n,controlId:i,label:o,value:a,values:r,disabled:l,onChange:d}=e,c=be((b,h)=>t.t(b,h),r),f=c.some(b=>b.value===a);return w({...n?{id:n}:{},label:o,forId:i,control:s`<select
      id=${i}
      ?disabled=${!!l}
      .value=${y(String(a))}
      @change=${b=>d(Number(b.currentTarget.value)||0)}
    >
      ${f?u:s`<option value=${String(a)} .selected=${y(!0)} disabled>
            ${j((b,h)=>t.t(b,h),a,t.t("dev_display.rot_custom_minutes",{minutes:T(a,t.hass,0)}))}
          </option>`}
      ${c.map(b=>s`<option
          value=${String(b.value)}
          .selected=${y(b.value===a)}
        >
          ${b.label}
        </option>`)}
    </select>`})}function Ct(e){let{store:t,fc:n,prefKey:i,label:o,curState:a,mixed:r,staged:l,statusBadge:d,formatOptionLabel:c}=e,f=!t.can("groups.write");if(n.domain==="select"&&n.options&&n.options.length){let b=n.options.filter(p=>!(i==="camera_default_view"&&p==="Pinned"));if(!b.length)return null;let h=r&&!l?"__mixed__":a,m=!(r&&!l)&&!!h&&!b.includes(h);return s`${d}
      <select
        aria-label=${o}
        ?disabled=${f}
        .value=${y(h)}
        @change=${p=>{let g=p.currentTarget.value;g!=="__mixed__"&&i&&t.groups.stageBatchSetting(i,g)}}
      >
        ${r&&!l?s`<option value="__mixed__" .selected=${y(!0)} disabled>
              ${t.t("batch.mixed_badge")}
            </option>`:u}
        ${m?s`<option value=${h} .selected=${y(!0)} disabled>
              ${c(h)}
            </option>`:u}
        ${b.map(p=>{let g=c(p);return s`<option
            value=${p}
            .selected=${y(!(r&&!l)&&p===a)}
          >
            ${g}
          </option>`})}
      </select>`}if(n.domain==="switch")return s`${d}
      <input
        type="checkbox"
        role="switch"
        aria-label=${o}
        ?disabled=${f}
        .checked=${y(!r&&a==="on")}
        @change=${h=>{i&&t.groups.stageBatchSetting(i,h.currentTarget.checked)}}
        class="switch"
      />`;if(n.domain==="number"&&i==="calendar_lookahead_days"){let b=String(ve(a)),h=r&&!l?"__mixed__":b,m=fe((p,g)=>t.t(p,g));return s`${d}
      <select
        aria-label=${o}
        ?disabled=${f}
        .value=${y(h)}
        @change=${p=>{let g=p.currentTarget.value;g!=="__mixed__"&&i&&t.groups.stageBatchSetting(i,Number(g)||30)}}
      >
        ${r&&!l?s`<option value="__mixed__" .selected=${y(!0)} disabled>
              ${t.t("batch.mixed_badge")}
            </option>`:u}
        ${m.map(p=>{let g=String(p.value);return s`<option
            value=${g}
            .selected=${y(!(r&&!l)&&g===b)}
          >
            ${t.t("dev_display.cal_days",{days:T(p.value,t.hass,0)})}
          </option>`})}
      </select>`}if(n.domain==="number"){let b=n.min??0,h=n.max??100,m=n.step??1,p=Number.isFinite(Number(a))?Number(a):b,g=i in ee?ne:i==="screensaver_brightness"?$=>$<=0?t.t("common.auto"):`${T($,t.hass,0)}%`:void 0;return n.unit===":00"?s`${d}
          ${le({ariaLabel:o,value:p,is24h:D(t.hass).startsWith("24"),disabled:f,hass:t.hass,mixed:r&&!l,mixedLabel:t.t("batch.mixed_badge"),onCommit:$=>{i&&t.groups.stageBatchSetting(i,$)}})}`:s`${d}
          ${M({ariaLabel:o,value:p,min:b,max:h,step:m,unit:n.unit,is24h:D(t.hass).startsWith("24"),disabled:f,formatValue:g,hass:t.hass,onCommit:$=>{i&&t.groups.stageBatchSetting(i,$)}})}`}return null}function Y(e){if(e)for(let t of e.querySelectorAll(".dragging, .drag-over-before, .drag-over-after"))t.classList.remove("dragging","drag-over-before","drag-over-after")}function We(e,t,n,i){let o=n?t+1:t;return o>e&&(o-=1),Math.max(0,Math.min(i-1,o))}function de(e,t,n){if(e.hasPendingMove=!1,!e.itemRects.length)return;let i=null,o=e.fromIndex,a=1/0,r=!1;for(let d of e.itemRects)if(e.orientation==="vertical"){let c=Math.abs(n-d.midY);c<a&&(a=c,i=d.el,o=d.idx,r=n>d.midY)}else{let c=Math.hypot(t-d.midX,(n-d.midY)*1.5);c<a&&(a=c,i=d.el,o=d.idx,r=e.isRtl?t<d.midX:t>d.midX)}e.overIndex=o,e.insertAfter=r;let l=i&&o!==e.fromIndex?i:null;(l!==e.lastMarkedRow||r!==e.lastMarkedAfter)&&(e.lastMarkedRow&&e.lastMarkedRow.classList.remove("drag-over-before","drag-over-after"),l&&l.classList.add(r?"drag-over-after":"drag-over-before"),e.lastMarkedRow=l,e.lastMarkedAfter=r)}var z=class extends A{static styles=[F,xe,U,_e,we,V];static properties={mode:{type:String,noAccessor:!0},listOptions:{attribute:!1,noAccessor:!0},pillOptions:{attribute:!1,noAccessor:!0},descriptionText:{attribute:!1,noAccessor:!0}};_mode="list";_listOptions=null;_pillOptions=null;_descriptionText="";get descriptionText(){return this._descriptionText}set descriptionText(t){let n=String(t||"");if(n===this._descriptionText)return;let i=this._descriptionText;this._descriptionText=n,this.requestUpdate("descriptionText",i)}get mode(){return this._mode}set mode(t){let n=this._mode;n!==t&&(this._mode=t,this.requestUpdate("mode",n))}get listOptions(){return this._listOptions}set listOptions(t){let n=this._listOptions;this._listOptions=t,this.requestUpdate("listOptions",n)}get pillOptions(){return this._pillOptions}set pillOptions(t){let n=this._pillOptions;this._pillOptions=t,this.requestUpdate("pillOptions",n)}_upgradeProp(t){if(Object.prototype.hasOwnProperty.call(this,t)){let n=this[t];delete this[t],this[t]=n}}connectedCallback(){this._upgradeProp("mode"),this._upgradeProp("listOptions"),this._upgradeProp("pillOptions"),super.connectedCallback()}activeDrag=null;liveStatus="";disconnectedCallback(){this.cancelDrag(),this.liveStatus="",super.disconnectedCallback()}detachDragKeyCancel(t){t?.rafId!==null&&t?.rafId!==void 0&&typeof cancelAnimationFrame=="function"&&(cancelAnimationFrame(t.rafId),t.rafId=null),t?.onKeyCancel&&typeof globalThis.removeEventListener=="function"&&globalThis.removeEventListener("keydown",t.onKeyCancel,!0)}cancelDrag(){let t=this.activeDrag;if(t){if(this.activeDrag=null,this.detachDragKeyCancel(t),t.handleEl)try{typeof t.handleEl.hasPointerCapture=="function"&&t.handleEl.hasPointerCapture(t.pointerId)&&t.handleEl.releasePointerCapture(t.pointerId)}catch{}Y(t.listEl??null)}}announceReorder(t,n,i,o){let a=x("common.reordered_status",{item:t,position:n+1,total:i},o);this.liveStatus=a;let r=this.renderRoot.querySelector("[data-sortable-live]");r&&(r.textContent=a)}buildDragHandlers(t){let n=(r,l)=>{if(!this.activeDrag||this.activeDrag.listId!==t.listId||this.activeDrag.pointerId!==l)return;let d=this.activeDrag;this.activeDrag=null,this.detachDragKeyCancel(d);let c=r?.closest("[data-sortable-list]");if(r)try{typeof r.hasPointerCapture=="function"&&r.hasPointerCapture(l)&&r.releasePointerCapture(l)}catch{}Y(c)},i=r=>{if(r.button!==0||t.total<=1)return;let l=r.currentTarget,d=l.closest("[data-sortable-index]"),c=l.closest("[data-sortable-list]");if(!d||!c)return;r.preventDefault(),this.activeDrag&&this.cancelDrag();try{l.setPointerCapture(r.pointerId)}catch{}let f=p=>{p.key==="Escape"&&(p.preventDefault(),p.stopPropagation(),n(l,r.pointerId))};typeof globalThis.addEventListener=="function"&&globalThis.addEventListener("keydown",f,!0);let b=Array.from(c.querySelectorAll(":scope > [data-sortable-index]")),h=[];for(let p of b){let g=Number(p.dataset.sortableIndex);if(!Number.isFinite(g))continue;let $=p.getBoundingClientRect();!$.width&&!$.height||h.push({el:p,idx:g,midX:$.left+$.width/2,midY:$.top+$.height/2})}let m=t.orientation==="horizontal"&&typeof getComputedStyle=="function"&&getComputedStyle(c).direction==="rtl";this.activeDrag={listId:t.listId,pointerId:r.pointerId,orientation:t.orientation,fromIndex:t.idx,overIndex:t.idx,insertAfter:!1,isRtl:m,itemRects:h,rafId:null,pendingX:r.clientX,pendingY:r.clientY,hasPendingMove:!1,lastMarkedRow:null,lastMarkedAfter:!1,listEl:c,handleEl:l,onKeyCancel:f},Y(c),d.classList.add("dragging")},o=r=>{if(!this.activeDrag||this.activeDrag.listId!==t.listId||this.activeDrag.pointerId!==r.pointerId)return;let l=this.activeDrag;if(l.pendingX=r.clientX,l.pendingY=r.clientY,l.hasPendingMove=!0,typeof requestAnimationFrame!="function"){de(l,l.pendingX,l.pendingY);return}l.rafId===null&&(l.rafId=requestAnimationFrame(()=>{l.rafId=null,this.activeDrag===l&&l.hasPendingMove&&de(l,l.pendingX,l.pendingY)}))},a=(r,l)=>{if(!this.activeDrag||this.activeDrag.listId!==t.listId||this.activeDrag.pointerId!==r.pointerId)return;let d=this.activeDrag;!l&&d.hasPendingMove&&de(d,d.pendingX,d.pendingY),this.activeDrag=null,this.detachDragKeyCancel(d);let c=r.currentTarget,f=c.closest("[data-sortable-list]");try{typeof c.hasPointerCapture=="function"&&c.hasPointerCapture(r.pointerId)&&c.releasePointerCapture(r.pointerId)}catch{}if(Y(f),l)return;let b=We(d.fromIndex,d.overIndex,d.insertAfter,t.total);b!==d.fromIndex&&(t.onReorder(d.fromIndex,b),this.announceReorder(t.itemLabel,b,t.total,t.overlay))};return{onPointerDown:i,onPointerMove:o,onPointerUp:r=>a(r,!1),onPointerCancel:r=>a(r,!0)}}triggerKeyboardMove(t){t.onReorder(t.fromIndex,t.toIndex),this.announceReorder(t.itemLabel,t.toIndex,t.total,t.overlay),requestAnimationFrame(()=>{let n=this.renderRoot.querySelector(`[data-sortable-list="${CSS.escape(t.listId)}"]`);if(!n||!n.isConnected)return;let i=n.querySelector(`[data-sortable-key="${CSS.escape(t.itemKey)}"]`);if(!i||!i.isConnected)return;let o=i.querySelector(`button[data-move-dir="${t.preferredDir}"]:not(:disabled)`);if(o){o.focus({preventScroll:!0});return}i.querySelector("button[data-move-dir]:not(:disabled), button:not(:disabled)")?.focus({preventScroll:!0})})}renderListMode(t){let n=t.items.length;return n===0?s`<div data-sortable-list=${t.id} class="sortable-list">
        ${typeof t.emptyState=="string"?s`<p class="empty-state">${t.emptyState}</p>`:t.emptyState||u}
        <span
          data-sortable-live
          role="status"
          aria-live="polite"
          class="sr-only"
          .textContent=${y(this.liveStatus)}
        ></span>
      </div>`:s`<div
      data-sortable-list=${t.id}
      role="group"
      aria-label=${t.ariaLabel||u}
      class="sortable-list"
    >
      ${k(t.items,(i,o)=>String(t.getKey(i,o)),(i,o)=>{let a=String(t.getKey(i,o)),r=t.getLabel(i,o),l=t.canMoveItem?t.canMoveItem(i,o):!0,d=typeof t.rowClass=="function"?t.rowClass(i,o):t.rowClass||"",c=this.buildDragHandlers({listId:t.id,orientation:"vertical",idx:o,total:n,itemLabel:r,overlay:t.overlay,onReorder:t.onReorder}),f=l&&n>1?s`<button
                  type="button"
                  tabindex="-1"
                  aria-hidden="true"
                  @pointerdown=${c.onPointerDown}
                  @pointermove=${c.onPointerMove}
                  @pointerup=${c.onPointerUp}
                  @pointercancel=${c.onPointerCancel}
                  @lostpointercapture=${c.onPointerCancel}
                  class="drag-handle"
                >
                  ≡
                </button>`:u,b=s`<div class="sortable-row-actions">
            ${l&&n>1?s`<button
                    type="button"
                    data-move-dir="prev"
                    aria-label=${x("action.move_up",{item:r},t.overlay)}
                    ?disabled=${o===0}
                    @click=${()=>this.triggerKeyboardMove({listId:t.id,itemKey:a,itemLabel:r,preferredDir:"prev",fromIndex:o,toIndex:o-1,total:n,overlay:t.overlay,onReorder:t.onReorder})}
                    class="btn-icon"
                  >
                    ↑
                  </button>
                  <button
                    type="button"
                    data-move-dir="next"
                    aria-label=${x("action.move_down",{item:r},t.overlay)}
                    ?disabled=${o===n-1}
                    @click=${()=>this.triggerKeyboardMove({listId:t.id,itemKey:a,itemLabel:r,preferredDir:"next",fromIndex:o,toIndex:o+1,total:n,overlay:t.overlay,onReorder:t.onReorder})}
                    class="btn-icon"
                  >
                    ↓
                  </button>`:u}
            ${t.renderActions?t.renderActions(i,o):u}
          </div>`;return t.renderHeader?s`<div
              data-sortable-key=${a}
              data-sortable-index=${String(o)}
              class="sortable-row sortable-row-stacked${d?` ${d}`:""}"
            >
              <div class="sortable-row-head">
                ${f}
                <div class="sortable-row-title">${t.renderHeader(i,o)}</div>
                ${b}
              </div>
              <div class="sortable-row-content">${t.renderContent(i,o)}</div>
            </div>`:s`<div
            data-sortable-key=${a}
            data-sortable-index=${String(o)}
            class="sortable-row${d?` ${d}`:""}"
          >
            ${f}
            <div class="sortable-row-content">${t.renderContent(i,o)}</div>
            ${b}
          </div>`})}
      <span
        data-sortable-live
        role="status"
        aria-live="polite"
        class="sr-only"
        .textContent=${y(this.liveStatus)}
      ></span>
    </div>`}renderPillsMode(t){let n=t.items.filter(d=>d.enabled),i=t.items.filter(d=>!d.enabled),o=n.length,a=t.onReorder,r=!!(a&&o>1),l=this._descriptionText?`${t.id}-shadow-desc`:"";return s`<div
      data-sortable-list=${t.id}
      role="group"
      aria-label=${t.ariaLabel||u}
      aria-describedby=${l||u}
      class="pill-list"
    >
      ${l?s`<span id=${l} class="sr-only">${this._descriptionText}</span>`:u}
      ${k(n,d=>d.token,(d,c)=>{let f=a?this.buildDragHandlers({listId:t.id,orientation:"horizontal",idx:c,total:o,itemLabel:d.label,overlay:t.overlay,onReorder:a}):null;return s`<span
            data-sortable-key=${d.token}
            data-sortable-index=${r?String(c):u}
            class="pill enabled"
          >
            ${r&&f?s`<button
                  type="button"
                  tabindex="-1"
                  aria-hidden="true"
                  @pointerdown=${f.onPointerDown}
                  @pointermove=${f.onPointerMove}
                  @pointerup=${f.onPointerUp}
                  @pointercancel=${f.onPointerCancel}
                  @lostpointercapture=${f.onPointerCancel}
                  class="drag-handle"
                >
                  ≡
                </button>`:u}
            ${r&&a?s`<button
                  type="button"
                  data-move-dir="prev"
                  aria-label=${x("action.move_earlier",{item:d.label},t.overlay)}
                  ?disabled=${c===0}
                  @click=${()=>this.triggerKeyboardMove({listId:t.id,itemKey:d.token,itemLabel:d.label,preferredDir:"prev",fromIndex:c,toIndex:c-1,total:o,overlay:t.overlay,onReorder:a})}
                  class="pill-move"
                >
                  ‹
                </button>`:u}
            <button
              type="button"
              aria-pressed="true"
              ?disabled=${!!d.disabled}
              @click=${()=>t.onToggle(d.token,!1)}
              class="pill-toggle"
            >
              ${d.label}
            </button>
            ${r&&a?s`<button
                  type="button"
                  data-move-dir="next"
                  aria-label=${x("action.move_later",{item:d.label},t.overlay)}
                  ?disabled=${c===o-1}
                  @click=${()=>this.triggerKeyboardMove({listId:t.id,itemKey:d.token,itemLabel:d.label,preferredDir:"next",fromIndex:c,toIndex:c+1,total:o,overlay:t.overlay,onReorder:a})}
                  class="pill-move"
                >
                  ›
                </button>`:u}
          </span>`})}
      ${k(i,d=>`off:${d.token}`,d=>s`<span class="pill">
          <button
            type="button"
            aria-pressed="false"
            ?disabled=${!!d.disabled}
            @click=${()=>t.onToggle(d.token,!0)}
            class="pill-toggle"
          >
            ${d.label}
          </button>
        </span>`)}
      <span
        data-sortable-live
        role="status"
        aria-live="polite"
        class="sr-only"
        .textContent=${y(this.liveStatus)}
      ></span>
    </div>`}render(){return this.mode==="pills"&&this.pillOptions?this.renderPillsMode(this.pillOptions):this.listOptions?this.renderListMode(this.listOptions):u}};typeof customElements<"u"&&!customElements.get("latter-sortable-list")&&customElements.define("latter-sortable-list",z);function ke(e){return s`<latter-sortable-list
    id=${e.id}
    mode="list"
    .listOptions=${e}
  ></latter-sortable-list>`}function Bt(e){return s`<latter-sortable-list
    id=${e.id}
    mode="pills"
    .pillOptions=${e}
  ></latter-sortable-list>`}function Yt(e){if(!e.items.length)return s`<div id=${e.id} class="stack">
      <p class="empty-state">${e.emptyStateText}</p>
    </div>`;let t=(n,i,o=!0)=>s`<div
    class="stacked-field list-row-grow"
  >
    ${o&&e.slotLabel?s`<span class="field-label">${e.slotLabel(i)}</span>`:u}
    <select
      aria-label=${e.selectAriaLabel}
      .value=${y(n)}
      @change=${a=>e.onChange(i,a.currentTarget.value)}
    >
      ${N(e.choices,n,e.emptyOptionLabel)}
    </select>
    ${e.slotMeta?e.slotMeta(n,i):u}
  </div>`;return e.onReorder?ke({id:e.id,items:e.items,getKey:(n,i)=>n?`ent:${n}`:`empty:${i}`,getLabel:(n,i)=>e.slotLabel?e.slotLabel(i):n||`${e.selectAriaLabel} ${i+1}`,onReorder:e.onReorder,renderHeader:e.stacked?(n,i)=>e.slotLabel?s`<span class="field-label">${e.slotLabel(i)}</span>`:u:void 0,renderContent:(n,i)=>t(n,i,!e.stacked),renderActions:(n,i)=>s`
        ${e.extraActions?e.extraActions(n,i):u}
        ${oe(e.removeAriaLabel,()=>e.onRemove(i))}
      `}):s`<div id=${e.id} class="stack">
    ${e.items.map((n,i)=>s`<div class="list-row">
        ${t(n,i)}
        ${e.extraActions?e.extraActions(n,i):u}
        ${oe(e.removeAriaLabel,()=>e.onRemove(i))}
      </div>`)}
  </div>`}function Me(e){let n=e.state?.locale_strings;return n&&typeof n=="object"?n:null}function Pe(e,t,n){let i=Me(e),o=E(t.name||t.entity_id),a=t.domain,r=String(t.state??""),l=r==="unavailable"||r==="unknown"||!e.can("devices.operate");if(a==="switch"){let c=r==="on",f=b=>{let h=b.currentTarget.checked;e.entity.espAction(t.entity_id,h?"turn_on":"turn_off",h?"on":"off")};return w({label:o,control:s`<input
        type="checkbox"
        role="switch"
        aria-label=${o}
        ?disabled=${l}
        .checked=${y(c)}
        @change=${f}
        class="switch"
      />`})}if(a==="select"){let c=t.options||[],f=c.includes(r),b=h=>{let m=h.currentTarget.value;e.entity.espSelect(t.entity_id,m)};return w({label:o,control:s`<select aria-label=${o} ?disabled=${l} .value=${y(r)} @change=${b}>
        ${!f&&(l||r!=="")?s`<option value=${r} .selected=${y(!0)} disabled>
              ${l?x("common.unknown",void 0,i):r}
            </option>`:u}
        ${c.map(h=>s`<option value=${h} .selected=${y(h===r)}>
              ${h}
            </option>`)}
      </select>`})}if(a==="number"){let c=t.min??0,f=t.max??100,b=t.step??1,h=Number.isFinite(Number(r))?Number(r):c,m=p=>{e.entity.espNumber(t.entity_id,p)};return f-c<=250?w({label:o,...n?{description:n}:{},control:M({ariaLabel:o,value:h,min:c,max:f,step:b,unit:t.unit,is24h:H(e),disabled:l,hass:e.hass,onCommit:m})}):w({label:o,control:s`<input
          type="number"
          aria-label=${o}
          min=${String(c)}
          max=${String(f)}
          step=${String(b)}
          ?disabled=${l}
          .value=${q(String(h))}
          @change=${p=>{let g=Number(p.currentTarget.value);Number.isFinite(g)&&m(g)}}
        />
        ${t.unit?s`<span class="help-text">${t.unit}</span>`:u}`})}if(a==="button"){let c=r==="unavailable"||!e.can("devices.operate"),f=o.toLowerCase().includes("restart")?x("sync.restarting_device",void 0,i):x("sync.triggered_action",{label:o},i);return w({label:o,control:s`<button
        type="button"
        ?disabled=${c}
        @click=${()=>{t.device_command?e.entity.runDeviceAction(t.device_command,f):e.entity.espAction(t.entity_id,"press",void 0,f)}}
        class="btn btn-secondary btn-compact"
      >
        ${x("action.run",void 0,i)}
      </button>`})}if(a==="update"){let c=!l&&r==="on",b=((e.state?.system_devices||[]).find(m=>m.subentry_id===e.activeSubentryId)||(e.state?.system_devices||[]).find(m=>m.is_current))?.is_online===!1,h=l?x("common.unknown",void 0,i):c?x("status.update",void 0,i):x("status.up_to_date",void 0,i);return w({label:o,control:s`<span class="chip ${c?"chip-warning":""}">${h}</span>
        ${c?s`<button
              type="button"
              ?disabled=${b||!e.can("devices.operate")}
              @click=${()=>{e.entity.espAction(t.entity_id,"install")}}
              class="btn btn-primary btn-compact"
            >
              ${x("action.install",void 0,i)}
            </button>`:u}`})}let d=l?"\u2014":t.unit&&Number.isFinite(Number(r))?`${T(Number(r),e.hass)} ${t.unit}`:r||"\u2014";return s`<div class="kv-row">
    <span>${o}</span>
    <strong>${d}</strong>
  </div>`}function zt(e,t,n,i){return Oe(e,t,n&&typeof n=="object"?n:{labelOverride:n,description:i})}var De={find_my:0,voice:1,screensaver:2,hibernate:3,restart:4,other:5};function ce(e){let t=(e.name||"").toLowerCase(),n=e.entity_id.includes(".")?(e.entity_id.split(".",2)[1]??e.entity_id).toLowerCase():e.entity_id.toLowerCase();return e.device_class==="identify"||t.includes("find my")||n.endsWith("find_my_device")||n.includes("_find_my")?"find_my":e.device_class==="restart"||t.includes("restart")||n.endsWith("_actions_restart_device")?"restart":t.includes("screensaver")||n.includes("screensaver")?"screensaver":t.includes("hibernate")||n.includes("hibernate")?"hibernate":t.includes("voice")||t.includes("assist")||n.includes("trigger_voice")||n.includes("trigger_va")?"voice":"other"}function Ye(e){return e==="find_my"?s`<svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2m0 18a8 8 0 1 1 8-8 8 8 0 0 1-8 8m0-14a6 6 0 1 0 6 6 6 6 0 0 0-6-6m0 10a4 4 0 1 1 4-4 4 4 0 0 1-4 4m0-6a2 2 0 1 0 2 2 2 2 0 0 0-2-2Z"
      />
    </svg>`:e==="voice"?s`<svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 2a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V5a3 3 0 0 1 3-3m7 9c0 3.53-2.61 6.44-6 6.93V21h-2v-3.07c-3.39-.49-6-3.4-6-6.93h2a5 5 0 0 0 10 0h2Z"
      />
    </svg>`:e==="screensaver"?s`<svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M20 3H4a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h6v2H7v2h10v-2h-3v-2h6a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2m0 13H4V5h16v11M11.2 6.8a3.8 3.8 0 1 0 2.4 6 3.5 3.5 0 0 1-2.4-6m5.3-.6.65 1.65 1.65.65-1.65.65-.65 1.65-.65-1.65-1.65-.65 1.65-.65.65-1.65Z"
      />
    </svg>`:e==="hibernate"?s`<svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M16.56 5.44l-1.45 1.45A5.969 5.969 0 0 1 18 12a6 6 0 0 1-6 6 6 6 0 0 1-6-6c0-2.17 1.16-4.06 2.88-5.12L7.44 5.44A7.961 7.961 0 0 0 4 12a8 8 0 0 0 8 8 8 8 0 0 0 8-8c0-2.72-1.36-5.12-3.44-6.56M13 3h-2v10h2V3Z"
      />
    </svg>`:e==="restart"?s`<svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M17.65 6.35A7.958 7.958 0 0 0 12 4c-4.42 0-7.99 3.58-7.99 8s3.57 8 7.99 8c3.73 0 6.84-2.55 7.73-6h-2.08A5.99 5.99 0 0 1 12 18c-3.31 0-6-2.69-6-6s2.69-6 6-6c1.66 0 3.14.69 4.22 1.78L13 11h7V4l-2.35 2.35Z"
      />
    </svg>`:s`<svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M7 2h10l-3.5 7H17l-7 13v-8H6l1-12Z" />
  </svg>`}function ze(e){return e.toSorted((t,n)=>{let i=De[ce(t)],o=De[ce(n)];return i!==o?i-o:he(`${t.name||""} ${t.entity_id}`,`${n.name||""} ${n.entity_id}`)})}function jt(e,t,n=!1){if(!t.length)return u;let i=Me(e),o=ze(t),a=e.can("devices.operate");return s`<div
    class="quick-action-grid"
    role="group"
    aria-label=${x("card.quick_actions",void 0,i)}
  >
    ${o.map(r=>{let l=ce(r),d=E(r.name||r.entity_id),c=n||!a||String(r.state??"")==="unavailable",f=l==="restart"?x("sync.restarting_device",void 0,i):l==="hibernate"?x("sync.hibernating_device",void 0,i):x("sync.triggered_action",{label:d},i),b=()=>{r.device_command?e.entity.runDeviceAction(r.device_command,f):e.entity.espAction(r.entity_id,"press",void 0,f)};return s`<button
        type="button"
        data-entity-id=${r.entity_id}
        ?disabled=${c}
        @click=${b}
        class="btn btn-secondary quick-action-btn"
      >
        ${Ye(l)}
        <span>${d}</span>
      </button>`})}
  </div>`}function nn(e){let t=e.state;if((t?.config||{}).kind==="ble_tag")return u;let i=(t?.system_devices||[]).find(l=>l.subentry_id===e.activeSubentryId)||(t?.system_devices||[]).find(l=>l.is_current);if(i?.is_online!==!1)return u;let o=!!t?.live?.is_ble_sleep_expected,a=t?.capabilities?.has_battery??i?.has_battery,r=o?"offline.device_sleeping_title":a===!1?"offline.device_banner_title_mains":"offline.device_banner_title";return s`<div
    id="device-offline-banner"
    role="region"
    aria-label=${e.t(r)}
    class="alert offline-banner"
  >
    <div class="offline-banner-body">
      <strong>${e.t(r)}</strong>
      <span>${e.t("offline.device_banner_body")}</span>
    </div>
    <span class="chip">
      ${o?e.t("status.sleeping"):e.t("status.offline")}
    </span>
  </div>`}function on(e){let t=e.state;if((t?.config||{}).kind==="ble_tag")return u;let i=t?.live;if(!i?.firmware_outdated)return u;let o=i.proto_rev!==null&&i.proto_rev!==void 0?String(i.proto_rev):String(i.core_rev||"").trim(),a=t?.system_info?.min_protocol_rev?String(t.system_info.min_protocol_rev):"",r=o&&a?e.t("firmware.outdated_banner_detail",{reported:o,required:a}):a?e.t("firmware.outdated_banner_min",{required:a}):e.t("firmware.outdated_banner_body"),d=((t?.system_devices||[]).find(f=>f.subentry_id===e.activeSubentryId)||(t?.system_devices||[]).find(f=>f.is_current))?.is_online===!1,c=!!(i.fw_update_available&&i.fw_update_entity);return s`<div
    id="device-firmware-outdated-banner"
    role="region"
    aria-label=${e.t("status.firmware_update_required")}
    class="alert alert-warning"
  >
    <div class="alert-body">
      <strong>${e.t("status.firmware_update_required")}</strong>
      <span>${r}</span>
    </div>
    ${o?s`<span class="chip chip-warning">${o}</span>`:u}
    ${c?s`<button
          type="button"
          ?disabled=${d}
          @click=${()=>{e.entity.triggerHeaderFirmwareUpdate()}}
          class="btn btn-primary btn-compact"
        >
          ${e.t("shell.install_update")}
        </button>`:s`<button
          type="button"
          @click=${()=>e.openDeviceInHa(!1)}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("action.open_esphome_device")}
        </button>`}
  </div>`}function rn(e,t,n){if(t.domain==="switch"||t.domain==="number"||t.domain==="button"||t.domain==="update")return Pe(e,t,n);let i=E(t.name||t.entity_id),o=String(t.state??""),a=o==="unavailable"||o==="unknown";if(t.domain==="select"){let l=t.options||[],d=l.includes(o),c=f=>{e.entity.espSelect(t.entity_id,f.currentTarget.value)};return w({label:i,control:s`<select aria-label=${i} ?disabled=${a} .value=${y(o)} @change=${c}>
        ${!d&&(a||o!=="")?s`<option value=${o} .selected=${y(!0)} disabled>
              ${a?e.t("common.unknown"):K(e.hass,t.entity_id,o)}
            </option>`:u}
        ${l.map(f=>s`<option value=${f} .selected=${y(f===o)}>
              ${K(e.hass,t.entity_id,f)}
            </option>`)}
      </select>`})}let r=a?e.t("common.unknown"):t.unit&&Number.isFinite(Number(o))?`${T(Number(o),e.hass)} ${t.unit}`:K(e.hass,t.entity_id,o);return s`<div class="kv-row">
    <span>${i}</span>
    <strong>${r}</strong>
  </div>`}export{mt as a,Ze as b,ot as c,w as d,rt as e,Le as f,at as g,It as h,Lt as i,St as j,Tt as k,Rt as l,Ct as m,ke as n,Bt as o,Yt as p,zt as q,jt as r,nn as s,on as t,rn as u};
