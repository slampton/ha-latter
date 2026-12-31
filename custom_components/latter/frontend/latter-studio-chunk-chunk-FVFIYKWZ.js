// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{c as I,d as V,e as ne,f as A,g as he,h as ge,i as ye}from"./latter-studio-chunk-chunk-FH3XYC43.js";import{a as K}from"./latter-studio-chunk-chunk-5E5URMMY.js";import{a as G,c as N,t as _e,u as $e,v as xe}from"./latter-studio-chunk-chunk-QZFC6OT2.js";import{l as ve,m as F}from"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as d,d as g,e as M,i as _,j as P,k as O,l as D,o as be,q as te}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ca as E,Ha as R,Ia as me,J as X,K as se,La as q,M as le,N as w,O as ce,P as Q,Q as H,Ta as J,Ua as ee,Xa as fe,b as k,ca as B,da as de,ea as ue,q as re,s as ae,sa as Z,xa as pe,ya as U}from"./latter-studio-chunk-chunk-PO635SOY.js";var De=16,we=new WeakMap,W=null;function Ae(){if(!W){let t=typeof navigator<"u"?navigator.language:void 0;try{W=new Intl.Collator(t||void 0,{numeric:!0,sensitivity:"base"})}catch{W=new Intl.Collator(void 0,{numeric:!0,sensitivity:"base"})}}return W}function He(t,e){if(!t)return!0;if(t.length>e.length)return!1;let n=0;for(let o=0;o<e.length&&n<t.length;o+=1)e.charCodeAt(o)===t.charCodeAt(n)&&(n+=1);return n===t.length}function Le(t,e,n=80){let o=t||[],i=Math.max(1,n),a=String(e||"").trim().toLowerCase();if(!a)return{items:o.slice(0,i),totalMatches:o.length};let r=t?we.get(t):void 0,s=`${i}|${a}`,l=r?.get(s);if(l)return l;let c=a.split(/\s+/).filter(Boolean),u=[];for(let b of o){let m=String(b.id||"").toLowerCase(),v=m.includes(".")?m.split(".",2)[1]??m:m,f=String(b.name||b.id||"").toLowerCase(),$=String(b.area_name||"").toLowerCase(),S=String(b.domain||(m.includes(".")?m.split(".",1)[0]??"":"")).toLowerCase(),T=`${f} ${$} ${m} ${S}`,h=!0,L=!1;for(let C of c)if(!T.includes(C)){if(He(C,`${f} ${m}`)){L=!0;continue}h=!1;break}if(!h)continue;let x=4;L||(f===a||m===a||v===a?x=0:f.startsWith(a)||v.startsWith(a)||m.startsWith(a)?x=1:f.includes(a)||$.includes(a)?x=2:x=3),u.push({item:b,rank:x,labelLow:f})}let p=Ae();u.sort((b,m)=>b.rank-m.rank||p.compare(b.labelLow,m.labelLow)||p.compare(b.item.id,m.item.id));let y={items:u.slice(0,i).map(b=>b.item),totalMatches:u.length};if(t){if(!r)r=new Map,we.set(t,r);else if(r.size>=De){let b=r.keys().next().value;b!==void 0&&r.delete(b)}r.set(s,y)}return y}function Be(t){return t==="primary"?"chip chip-primary":t==="success"?"chip chip-success":t==="warning"?"chip chip-warning":t==="error"?"chip chip-error":"chip"}function Se(t){let e=t;if(typeof e.hidePopover=="function")try{(!t.matches||t.matches(":popover-open"))&&e.hidePopover()}catch{}}function Ue(t){let e=t;if(typeof e.showPopover=="function")try{(!t.matches||!t.matches(":popover-open"))&&e.showPopover()}catch{}}var z=class extends M{static shadowRootOptions={...M.shadowRootOptions,delegatesFocus:!0};static styles=[K,G,N];static properties={config:{attribute:!1,noAccessor:!0},descriptionText:{attribute:!1,noAccessor:!0}};_config=null;_descriptionText="";get config(){return this._config}set config(e){let n=this._config;this._config=e,this.requestUpdate("config",n)}get descriptionText(){return this._descriptionText}set descriptionText(e){let n=String(e||"");if(n===this._descriptionText)return;let o=this._descriptionText;this._descriptionText=n,this.requestUpdate("descriptionText",o)}connectedCallback(){if(Object.prototype.hasOwnProperty.call(this,"config")){let e=this.config;delete this.config,this.config=e}super.connectedCallback()}isOpen=!1;query="";activeIndex=0;lastComboboxId="";popoverAttached=!1;popoverRafId=null;boundListbox=null;onGlobalScroll=e=>{e.target!==this.boundListbox&&this.scheduleReposition()};onGlobalResize=()=>{this.scheduleReposition()};disconnectedCallback(){this.detachPopoverListeners(),this.isOpen=!1,this.query="",this.activeIndex=0,super.disconnectedCallback()}scheduleReposition(){if(!(!this.popoverAttached||!this.boundListbox)){if(typeof requestAnimationFrame!="function"){this.positionPopover(this.boundListbox);return}this.popoverRafId===null&&(this.popoverRafId=requestAnimationFrame(()=>{this.popoverRafId=null,this.popoverAttached&&this.boundListbox&&this.positionPopover(this.boundListbox)}))}}attachPopoverListeners(e){if(this.popoverAttached&&this.boundListbox===e)return;this.detachPopoverListeners(),this.popoverAttached=!0,this.boundListbox=e,typeof globalThis.addEventListener=="function"&&(globalThis.addEventListener("scroll",this.onGlobalScroll,{capture:!0,passive:!0}),globalThis.addEventListener("resize",this.onGlobalResize,{passive:!0}));let n=typeof globalThis.window<"u"?globalThis.window.visualViewport:null;n&&typeof n.addEventListener=="function"&&(n.addEventListener("resize",this.onGlobalResize,{passive:!0}),n.addEventListener("scroll",this.onGlobalResize,{passive:!0}))}detachPopoverListeners(){if(this.popoverRafId!==null&&typeof cancelAnimationFrame=="function"&&(cancelAnimationFrame(this.popoverRafId),this.popoverRafId=null),this.popoverAttached){typeof globalThis.removeEventListener=="function"&&(globalThis.removeEventListener("scroll",this.onGlobalScroll,!0),globalThis.removeEventListener("resize",this.onGlobalResize));let e=typeof globalThis.window<"u"?globalThis.window.visualViewport:null;e&&typeof e.removeEventListener=="function"&&(e.removeEventListener("resize",this.onGlobalResize),e.removeEventListener("scroll",this.onGlobalResize))}this.boundListbox&&(Se(this.boundListbox),this.boundListbox=null),this.popoverAttached=!1}positionPopover(e){if(!e.isConnected){this.detachPopoverListeners();return}let n=this.renderRoot.querySelector(".combobox-input-wrap");if(!n||typeof n.getBoundingClientRect!="function")return;let o=n.getBoundingClientRect(),i=4,a=8,r=typeof globalThis.window<"u"?globalThis.window.visualViewport:null,s=r&&r.width>0?r.width:typeof globalThis.innerWidth=="number"&&globalThis.innerWidth>0?globalThis.innerWidth:1024,l=r&&r.height>0?r.height:typeof globalThis.innerHeight=="number"&&globalThis.innerHeight>0?globalThis.innerHeight:768,c=r?r.offsetTop:0,u=r?r.offsetLeft:0,p=Math.min(Math.max(o.width,160),Math.max(160,s-a*2)),y=Math.max(u+a,Math.min(o.left,u+s-p-a)),b=Math.max(0,c+l-o.bottom-i-a),m=Math.max(0,o.top-(c+a)-i),v=b<180&&m>b,f=Math.max(96,Math.min(280,Math.floor(v?m:b))),$=Math.min(f,e.scrollHeight>0?e.scrollHeight:f),S=v?Math.max(c+a,o.top-i-$):Math.min(Math.max(c+a,c+l-a-48),o.bottom+i);e.style.setProperty("--combobox-top",`${Math.round(S)}px`),e.style.setProperty("--combobox-left",`${Math.round(y)}px`),e.style.setProperty("--combobox-width",`${Math.round(p)}px`),e.style.setProperty("--combobox-max-h",`${Math.round(f)}px`)}willUpdate(e){let n=this.config?.id||"";this.lastComboboxId&&this.lastComboboxId!==n&&(this.detachPopoverListeners(),this.isOpen=!1,this.query="",this.activeIndex=0),this.lastComboboxId=n}updated(e){let n=this.renderRoot.querySelector("ul[role='listbox']");if(!n||!this.isOpen){this.detachPopoverListeners(),n&&Se(n);return}this.attachPopoverListeners(n),Ue(n),this.positionPopover(n),typeof queueMicrotask=="function"&&queueMicrotask(()=>{this.isOpen&&this.boundListbox===n&&n.isConnected&&this.positionPopover(n)})}scrollActiveIntoView(e){requestAnimationFrame(()=>{this.renderRoot.querySelector(`#${CSS.escape(e)}`)?.scrollIntoView?.({block:"nearest"})})}getClosedDisplayValue(){let e=this.config;if(!e)return"";let n=String(e.value??"").trim();if(!n)return"";let o=(e.options||[]).find(i=>i.id===n);return o?o.name||o.id:w("common.missing_suffix",{id:n},e.overlay)}openMenu(e){let n=this.config;if(!n||n.disabled||this.isOpen)return;this.isOpen=!0,this.query="",e&&(e.value="");let o=String(n.value??"").trim(),i=Math.max(1,n.maxResults??80),a=o?(n.options||[]).slice(0,i).findIndex(r=>r.id===o):-1;this.activeIndex=a>=0?a:0,n.onUiChange?.(),this.requestUpdate()}closeMenu(e){if(!this.isOpen)return;this.isOpen=!1,this.query="",this.detachPopoverListeners();let n=this.renderRoot.querySelector("input[role='combobox']"),o=this.getClosedDisplayValue();n&&(n.value=o,e?.restoreFocus&&n.focus?.(),e?.selectText&&o&&typeof n.select=="function"&&n.select()),this.config?.onUiChange?.(),this.requestUpdate()}commitSelection(e){let n=this.config;if(!n)return;let o=String(n.value??"").trim();this.isOpen=!1,this.query="",this.activeIndex=0,this.detachPopoverListeners(),e!==o&&n.onChange(e),n.onUiChange?.(),this.requestUpdate()}render(){let e=this.config;if(!e)return g;let n=String(e.value??"").trim(),o=e.options||[],i=e.maxResults??80,a=this.getClosedDisplayValue(),r=this.isOpen?Le(o,this.query,i):{items:[],totalMatches:0},s=r.items,l=r.totalMatches,c=this.isOpen&&s.length>0?Math.max(0,Math.min(s.length-1,this.activeIndex)):-1,u=`${e.id}-listbox`,p=h=>`${e.id}-opt-${h}`,y=this.isOpen&&c>=0?p(c):"",b=h=>{let L=h.currentTarget;this.isOpen=!0,this.query=L.value,this.activeIndex=0,e.onUiChange?.(),this.requestUpdate()},m=h=>{let L=h.currentTarget;if(h.key==="ArrowDown"){if(h.preventDefault(),!this.isOpen){this.openMenu(L),this.scrollActiveIntoView(p(this.activeIndex));return}if(s.length>0){let x=(c+1)%s.length;this.activeIndex=x,this.requestUpdate(),this.scrollActiveIntoView(p(x))}return}if(h.key==="ArrowUp"){if(h.preventDefault(),!this.isOpen){this.isOpen=!0,this.query="",L.value="";let x=Math.min(o.length,Math.max(1,i)),C=Math.max(0,x-1);this.activeIndex=C,this.requestUpdate(),this.scrollActiveIntoView(p(C));return}if(s.length>0){let x=(c-1+s.length)%s.length;this.activeIndex=x,this.requestUpdate(),this.scrollActiveIntoView(p(x))}return}if(this.isOpen&&h.key==="Home"&&s.length>0){h.preventDefault(),this.activeIndex=0,this.requestUpdate(),this.scrollActiveIntoView(p(0));return}if(this.isOpen&&h.key==="End"&&s.length>0){h.preventDefault();let x=s.length-1;this.activeIndex=x,this.requestUpdate(),this.scrollActiveIntoView(p(x));return}if(h.key==="Enter"&&!h.isComposing&&h.keyCode!==229){if(this.isOpen){h.preventDefault(),h.stopPropagation();let x=c>=0?s[c]:void 0;x&&this.commitSelection(x.id)}return}if(h.key==="Tab"&&this.isOpen){this.closeMenu();return}h.key==="Escape"&&this.isOpen&&(h.preventDefault(),h.stopPropagation(),this.closeMenu({selectText:!0}))},v=h=>{h.key==="Escape"&&this.isOpen&&(h.preventDefault(),h.stopPropagation(),this.closeMenu({restoreFocus:!0}))},f=h=>{let L=h.currentTarget,x=h.relatedTarget;if(x&&L.contains(x)){x instanceof Element&&x.classList.contains("combobox-clear")&&this.isOpen&&this.closeMenu();return}this.isOpen&&this.closeMenu()},$=e.allowClear!==!1&&!!n&&!e.disabled,S=e.placeholder||(n?a:e.emptyOptionLabel||w("combobox.placeholder",void 0,e.overlay)),T=this._descriptionText?`${e.id}-shadow-desc`:"";return d`<div @focusout=${f} @keydown=${v} class="combobox">
      ${T?d`<span id=${T} class="sr-only">${this._descriptionText}</span>`:g}
      <div class="combobox-input-wrap">
        <input
          type="text"
          id=${e.id}
          role="combobox"
          autocomplete="off"
          spellcheck="false"
          aria-autocomplete="list"
          aria-expanded=${this.isOpen?"true":"false"}
          aria-controls=${u}
          aria-activedescendant=${y||g}
          aria-label=${e.ariaLabel||g}
          aria-describedby=${T||g}
          placeholder=${S}
          ?disabled=${!!e.disabled}
          .value=${this.isOpen?_(this.query):_(a)}
          @focus=${h=>this.openMenu(h.currentTarget)}
          @click=${h=>this.openMenu(h.currentTarget)}
          @input=${b}
          @keydown=${m}
        />
        ${$?d`<button
              type="button"
              aria-label=${w("combobox.clear",void 0,e.overlay)}
              @focus=${()=>this.closeMenu()}
              @mousedown=${h=>h.preventDefault()}
              @click=${()=>this.commitSelection("")}
              class="combobox-clear"
            >
              ×
            </button>`:g}
      </div>
      <ul
        id=${u}
        role="listbox"
        popover="manual"
        aria-label=${e.ariaLabel||w("combobox.placeholder",void 0,e.overlay)}
        @mousedown=${h=>h.preventDefault()}
        class="combobox-listbox${this.isOpen?"":" hidden"}"
      >
        ${this.isOpen?d`${s.length===0?d`<li role="presentation" class="combobox-empty">
                    ${w("combobox.no_matches",void 0,e.overlay)}
                  </li>`:O(s,h=>h.id,(h,L)=>{let x=h.domain||(h.id.includes(".")?h.id.split(".",1)[0]??"":""),C=h.id===n,Me=L===c;return d`<li
                        id=${p(L)}
                        role="option"
                        aria-selected=${C?"true":"false"}
                        @pointerenter=${()=>{this.activeIndex!==L&&(this.activeIndex=L,this.requestUpdate())}}
                        @mousedown=${Pe=>Pe.preventDefault()}
                        @click=${()=>this.commitSelection(h.id)}
                        class="combobox-option${Me?" active":""}"
                      >
                        <div class="combobox-option-main">
                          <span class="combobox-option-title">${h.name||h.id}</span>
                          <span class="combobox-option-id">${h.id}</span>
                        </div>
                        <span class="combobox-option-chips">
                          ${h.area_name?d`<span class="chip">${h.area_name}</span>`:g}
                          ${x?d`<span class="chip">${x}</span>`:g}
                          ${h.state_label?d`<span class=${Be(h.state_tone)}
                                >${h.state_label}</span
                              >`:g}
                        </span>
                      </li>`})}
              ${l>s.length?d`<li role="presentation" class="combobox-footer">
                    ${w("combobox.showing_top",{shown:s.length,total:l},e.overlay)}
                  </li>`:g}`:g}
      </ul>
      <span role="status" aria-live="polite" class="sr-only">
        ${this.isOpen&&s.length===0?w("combobox.no_matches",void 0,e.overlay):""}
      </span>
    </div>`}};typeof customElements<"u"&&!customElements.get("latter-entity-combobox")&&customElements.define("latter-entity-combobox",z);function Ie(t){return d`<latter-entity-combobox
    data-combobox-id=${t.id}
    .config=${t}
  ></latter-entity-combobox>`}function Te(t){if(t.length===0)return;let e=t.some(o=>o.has_imu===!0),n=t.some(o=>o.has_imu===!1);return e&&!n?!0:!e&&n?!1:void 0}function dt(t,e){let n=re[t.id];if(n){let o=n.has_imu===null?Te(e):n.has_imu,i=n.hw_jpeg===null?e.length>0?e.some(a=>a.hw_jpeg===!0):n.default_hw_jpeg??!0:n.hw_jpeg;return{...typeof n.is_round=="boolean"?{is_round:n.is_round}:{},...o!==void 0?{has_imu:o}:{},...typeof n.has_battery=="boolean"?{has_battery:n.has_battery}:{},...typeof n.has_ble_beacon=="boolean"?{has_ble_beacon:n.has_ble_beacon}:{},...typeof n.is_roaming_device=="boolean"?{is_roaming_device:n.is_roaming_device}:{},...typeof i=="boolean"?{hw_jpeg:i}:{},...typeof n.grid_cols=="number"?{grid_cols:n.grid_cols}:{},...typeof n.grid_rows=="number"?{grid_rows:n.grid_rows}:{}}}if(e.length>0){let o=e.some(a=>typeof a.is_round=="boolean")?e.some(a=>a.is_round===!0):void 0,i=Te(e);return{...o!==void 0?{is_round:o}:{},...i!==void 0?{has_imu:i}:{},has_battery:e.some(a=>a.has_battery!==!1),has_ble_beacon:e.some(a=>a.has_ble!==!1),is_roaming_device:e.some(a=>a.is_roaming!==!1),hw_jpeg:e.some(a=>a.hw_jpeg===!0)}}return{hw_jpeg:!0}}function qe(t,e){return e?t?`${t} (${e})`:e:t}function Ce(t,e,n){let i=`${n?.idPrefix??"cfg-"}${e.key}`,a=t.localeOverlay,r=ae[e.key],s=ve({min_protocol_rev:e.min_protocol_rev??r?.min_protocol_rev,required_cap:e.required_cap??r?.required_cap},t.state?.live,a),l=t.can("devices.write"),c=!s.supported||!l,u=qe(n?.description,s.hint),p=n?.labelOverride||ce(e.key,e.label||R(e.key),a),y=e.domain,b=e.value;if(y==="switch"){let m=!!b;return I({id:n?.rowId,label:p,forId:i,description:u,control:d`<input
        type="checkbox"
        id=${i}
        role="switch"
        ?disabled=${c}
        .checked=${_(m)}
        @change=${v=>{let f=v.currentTarget.checked;t.entity.stageDeviceSetting(e.key,f,i)}}
        class="switch"
      />`})}if(y==="select"){let m=e.options||[],v=String(b??""),f=m.includes(v);return I({id:n?.rowId,label:p,forId:i,description:u,control:d`<select
        id=${i}
        ?disabled=${c}
        .value=${_(v)}
        @change=${$=>{let S=$.currentTarget.value;t.entity.stageDeviceSetting(e.key,S,i)}}
      >
        ${!f&&v!==""?d`<option value=${v} .selected=${_(!0)} disabled>
              ${ee(e.key,v,Q(e.key,v,a))}
            </option>`:g}
        ${m.map($=>d`<option value=${$} .selected=${_($===v)}>
              ${ee(e.key,$,Q(e.key,$,a))}
            </option>`)}
      </select>`})}if(y==="number"){let m=e.min??0,v=e.max??100,f=e.step??1,$=Number.isFinite(Number(b))?Number(b):m;return e.unit===":00"?ye({id:i,label:p,description:u,value:$,is24h:D(t),disabled:c,hass:t.hass,onCommit:S=>t.entity.stageDeviceSetting(e.key,S,i)}):v-m<=250?I({label:p,forId:i,description:u,control:A({id:i,value:$,min:m,max:v,step:f,unit:e.unit,is24h:D(t),disabled:c,formatValue:e.key in Z?J:void 0,hass:t.hass,onCommit:S=>t.entity.stageDeviceSetting(e.key,S,i)})}):I({label:p,forId:i,description:u,control:d`<input
          type="number"
          id=${i}
          min=${String(m)}
          max=${String(v)}
          step=${String(f)}
          ?disabled=${c}
          .value=${P(String($))}
          @change=${S=>{let T=Number(S.currentTarget.value);Number.isFinite(T)&&t.entity.stageDeviceSetting(e.key,T,i)}}
        />
        ${e.unit?d`<span class="help-text">${e.unit}</span>`:g}`})}return g}function Ge(t,e,n,o,i,a){let r=t.entity.getPrefSpec(n);if(!r||!F(r,i))return g;let s=r.options||[],l=a&&a.length>0?s.filter(m=>!a.includes(m)):s;if(l.length===0)return g;let c=String(r.default??l[0]),u=l.includes(c)?c:String(l[0]),p=typeof o=="string"&&l.includes(o)?o:u,y=t.tPrefLabel(n,r.label),b=!t.can("groups.write");return I({label:y,control:d`<select
      aria-label=${t.t("groups.for_group_aria",{label:y,group:e.name})}
      ?disabled=${b}
      .value=${_(p)}
      @change=${m=>{t.groups.updateGroupBaseline(e.id,{[n]:m.currentTarget.value})}}
    >
      ${l.map(m=>d`<option value=${m} .selected=${_(m===p)}>
          ${t.tPrefOption(n,m)}
        </option>`)}
    </select>`})}function Ke(t,e,n,o,i,a=!0){if(!a)return g;let r=t.entity.getPrefSpec(n);if(r&&!F(r,i))return g;let s=r?!!r.default:!0,l=o!=null?!!o:s,c=t.tPrefLabel(n,r?.label);return ne({label:c,ariaLabel:t.t("groups.for_group_aria",{label:c,group:e.name}),disabled:!t.can("groups.write"),checked:l,onChange:u=>{t.groups.updateGroupBaseline(e.id,{[n]:u})}})}function ut(t,e,n,o,i,a,r=!1){let s=o!=null?String(o):a,l=i.some(b=>b.value===s),c=!l&&o!==void 0&&o!==null&&s!=="",u=l||c?s:a,p=c&&n.endsWith("_cycle_minutes")&&Number.isFinite(Number(u))?X((b,m)=>t.t(b,m),Number(u),t.t("dev_display.rot_custom_minutes",{minutes:E(Number(u),t.hass,0)})):u,y=t.tPrefLabel(n);return I({label:y,control:d`<select
      aria-label=${t.t("groups.for_group_aria",{label:y,group:e.name})}
      ?disabled=${!t.can("groups.write")}
      .value=${_(u)}
      @change=${b=>{let m=b.currentTarget.value,v=r?Number(m)||0:m;t.groups.updateGroupBaseline(e.id,{[n]:v})}}
    >
      ${c?d`<option value=${u} .selected=${_(!0)} disabled>${p}</option>`:g}
      ${i.map(b=>d`<option value=${b.value} .selected=${_(b.value===u)}>
            ${b.label}
          </option>`)}
    </select>`})}function pt(t,e,n,o,i,a,r,s){let l=i.filter(v=>F(v,s)),c=new Set(l.map(v=>v.token)),u=typeof o=="string"?o:a,p=new Set(u.split(",").map(v=>v.trim()).filter(Boolean)),y=t.tPrefLabel(n),b=t.can("groups.write"),m=v=>{let f=new Set(p);if(f.has(v)){let S=Array.from(p).filter(T=>c.has(T)).length;if(f.size<=r||c.has(v)&&S<=r){let T=n==="tools_items"?"common.keep_one_tool_enabled":n==="games_items"?"common.keep_one_game_enabled":"common.keep_one_category_enabled";t.showToast(t.t(T),!0);return}f.delete(v)}else f.add(v);let $=i.map(S=>S.token).filter(S=>f.has(S));t.groups.updateGroupBaseline(e.id,{[n]:$.join(",")})};return I({label:y,stacked:!0,control:d`<div
      role="group"
      aria-label=${t.t("groups.for_group_aria",{label:y,group:e.name})}
      class="pill-list"
    >
      ${l.map(v=>{let f=p.has(v.token);return d`<span class="pill ${f?"enabled":""}">
          <button
            type="button"
            aria-pressed=${f?"true":"false"}
            ?disabled=${!b}
            @click=${()=>m(v.token)}
            class="pill-toggle"
          >
            ${v.label}
          </button>
        </span>`})}
    </div>`})}function Ne(t,e,n){let o=String(t||""),i=String(e||""),a=String(n||"");return o==="custom"?"custom":o==="collection"&&a?`collection:${a}`:o==="single"&&i?`single:${i}`:!o&&i?`single:${i}`:"off"}function mt(t,e,n){let o=e.id,i=e.device_config||{},a=n==="group_screensaver",r=t.t(a?"groups.screensaver_pool_label":"groups.wallpaper_pool_label"),s=a?"screensaver_photo_mode":"wallpaper_mode",l=a?"screensaver_photo_source":"wallpaper_source",c=a?"screensaver_photo_collection":"wallpaper_collection",u=a?"screensaver_photo_ids":"wallpaper_favorites",p=Ne(i[s],i[l],i[c]),y=t.state?.photo_collections||[],b=t.can("groups.write"),m=[];if(p==="custom")m.push({id:"custom",name:t.t("groups.pool_custom")});else if(p.startsWith("single:")){let f=p.slice(7),$=t.photoKnownMetaCache.get(f);m.push({id:p,name:t.t("groups.pool_photo_prefix",{name:$?.name||f})})}m.push({id:"off",name:t.t("groups.pool_off")},{id:`collection:${B}`,name:t.t("groups.pool_all")},{id:`collection:${de}`,name:t.t("groups.pool_defaults")},{id:`collection:${ue}`,name:t.t("groups.pool_uploads")},...y.map(f=>({id:`collection:${f.id}`,name:t.t("groups.pool_collection_prefix",{name:f.name})})));let v=()=>{let f=String(i[s]||"off"),$=String(i[l]||""),S=String(i[c]||B),T=Array.isArray(i[u])?i[u]:[];t.entity.openPhotoPickerModal(n,{groupId:o,initialMode:f==="collection"?"collection":"photos",initialCollectionId:S||B,initialSelectedIds:f==="single"?$?[$]:[]:f==="custom"?T:$?[$]:[]})};return I({label:r,control:d`<div class="input-action-row">
      ${Ie({id:`grp-${o}-${a?"screensaver":"wallpaper"}-pool`,value:p,options:m,ariaLabel:t.t("groups.for_group_aria",{label:r,group:e.name}),allowClear:!1,disabled:!b,maxResults:80,host:t.host,overlay:t.localeOverlay,onChange:f=>{f!=="custom"&&(f.startsWith("collection:")?t.groups.updateGroupBaseline(o,{[s]:"collection",[c]:f.slice(11),[l]:""}):f.startsWith("single:")?t.groups.updateGroupBaseline(o,{[s]:"single",[l]:f.slice(7),[c]:""}):t.groups.updateGroupBaseline(o,{[s]:"off",[l]:"",[c]:""}))}})}
      <button
        type="button"
        ?disabled=${!b}
        @click=${v}
        class="btn btn-secondary btn-compact"
      >
        ${t.t("photo_picker.choose_photo_btn")}
      </button>
    </div>`})}function ft(t,e){let n=e.id,o=e.device_config||{},i=t.can("groups.write"),a=Number(o.screensaver_brightness??0),r=Number.isFinite(a)&&a>=1?Math.min(100,Math.max(1,Math.round(a))):0,s=r===0;return d`${ne({label:t.t("dev_display.screensaver_auto_brightness_label"),ariaLabel:t.t("groups.for_group_aria",{label:t.t("dev_display.screensaver_auto_brightness_label"),group:e.name}),disabled:!i,checked:s,onChange:l=>{t.groups.updateGroupBaseline(n,{screensaver_brightness:l?0:20})}})}
    ${s?g:he({label:t.tPrefLabel("screensaver_brightness"),ariaLabel:t.t("groups.for_group_aria",{label:t.tPrefLabel("screensaver_brightness"),group:e.name}),disabled:!i,value:r,min:1,max:100,step:1,unit:"%",is24h:U(t.hass).startsWith("24"),hass:t.hass,onCommit:l=>{t.groups.updateGroupBaseline(n,{screensaver_brightness:l})}})}`}function bt(t,e,n){let o=e.id,i=e.device_config||{},a=t.can("groups.write"),r=String(i.screensaver_camera_layout??"Grid")==="Single"?"Single":"Grid",s=t.state?.system_config?.camera_entities||[],l=t.state?.system_config?.camera_configs||{},c=new Map((t.state?.catalog?.cameras||[]).map(f=>[f.id,f])),u=f=>String(l[f]?.label||"").trim()||me(c.get(f)?.name,f),p=String(i.screensaver_camera_entity||"").trim(),y=s.includes(p)?p:"",b=Array.isArray(i.screensaver_camera_grid_entities)?i.screensaver_camera_grid_entities.map(f=>String(f||"").trim()).filter((f,$,S)=>f&&s.includes(f)&&S.indexOf(f)===$).slice(0,k.screensaver_camera_grid_max):[],m=b.length>0,v=["dev_display.screensaver_camera_slot_0","dev_display.screensaver_camera_slot_1","dev_display.screensaver_camera_slot_2","dev_display.screensaver_camera_slot_3"];return d`${Ge(t,e,"screensaver_camera_layout",i.screensaver_camera_layout,n)}
    ${r==="Single"&&s.length>0?V({label:t.t("groups.screensaver_camera_entity_label"),ariaLabel:t.t("groups.for_group_aria",{label:t.t("groups.screensaver_camera_entity_label"),group:e.name}),disabled:!a,value:y,rawOptions:[{value:"",label:t.t("dev_display.screensaver_camera_single_auto")},...s.map(f=>({value:f,label:u(f)}))],onChange:f=>{t.groups.updateGroupBaseline(o,{screensaver_camera_entity:f})}}):g}
    ${r==="Grid"&&s.length>1?d`${V({label:t.t("groups.screensaver_camera_grid_label"),ariaLabel:t.t("groups.for_group_aria",{label:t.t("groups.screensaver_camera_grid_label"),group:e.name}),disabled:!a,value:m?"custom":"auto",rawOptions:[{value:"auto",label:t.t("dev_display.screensaver_camera_grid_auto")},{value:"custom",label:t.t("dev_display.screensaver_camera_grid_custom")}],onChange:f=>{t.groups.updateGroupBaseline(o,{screensaver_camera_grid_entities:f==="custom"?s.slice(0,k.screensaver_camera_grid_max):[]})}})}
          ${m?v.slice(0,Math.min(k.screensaver_camera_grid_max,s.length)).map((f,$)=>{let S=b[$]||"",T=new Set(b.filter((h,L)=>L!==$));return V({label:t.t(f),ariaLabel:t.t("groups.for_group_aria",{label:t.t(f),group:e.name}),disabled:!a,value:S,rawOptions:[...$>0?[{value:"",label:t.t("dev_display.screensaver_camera_slot_empty")}]:[],...s.map(h=>({value:h,label:u(h),disabled:T.has(h)}))],onChange:h=>{let L=[...b];for(;L.length<=$;)L.push("");L[$]=h;let x=[];for(let C of L)C&&s.includes(C)&&!x.includes(C)&&x.push(C);t.groups.updateGroupBaseline(o,{screensaver_camera_grid_entities:x.slice(0,k.screensaver_camera_grid_max)})}})}):g}`:g}
    ${Ke(t,e,"screensaver_camera_clock",i.screensaver_camera_clock,n)}`}function vt(t,e){let n=e.id,o=e.device_config||{},i=t.can("groups.write"),a=typeof o.device_custom_color=="string"?o.device_custom_color:null,r=q(a)?String(a).toUpperCase():"#3898FF";return I({label:t.tPrefLabel("device_custom_color"),control:d`<div class="color-inline-group">
      <input
        type="color"
        aria-label=${t.t("groups.for_group_aria",{label:t.tPrefLabel("device_custom_color"),group:e.name})}
        ?disabled=${!i}
        .value=${_(r)}
        @change=${s=>{let l=s.currentTarget.value.toUpperCase();q(l)&&t.groups.updateGroupBaseline(n,{device_custom_color:l})}}
      />
      <input
        type="text"
        maxlength="7"
        placeholder="#RRGGBB"
        spellcheck="false"
        autocorrect="off"
        autocapitalize="none"
        aria-label=${t.t("dialogs.cw_hex_aria")}
        ?disabled=${!i}
        .value=${P(r)}
        @change=${s=>{let l=s.currentTarget,c=l.value.trim().toUpperCase();q(c)?(l.value=c,t.groups.updateGroupBaseline(n,{device_custom_color:c})):l.value=r}}
      />
    </div>`})}function ht(t){let{store:e,rowId:n,controlId:o,label:i,value:a,values:r,disabled:s,onChange:l}=t,c=le((p,y)=>e.t(p,y),r),u=c.some(p=>p.value===a);return I({...n?{id:n}:{},label:i,forId:o,control:d`<select
      id=${o}
      ?disabled=${!!s}
      .value=${_(String(a))}
      @change=${p=>l(Number(p.currentTarget.value)||0)}
    >
      ${u?g:d`<option value=${String(a)} .selected=${_(!0)} disabled>
            ${X((p,y)=>e.t(p,y),a,e.t("dev_display.rot_custom_minutes",{minutes:E(a,e.hass,0)}))}
          </option>`}
      ${c.map(p=>d`<option
          value=${String(p.value)}
          .selected=${_(p.value===a)}
        >
          ${p.label}
        </option>`)}
    </select>`})}function gt(t){let{store:e,fc:n,prefKey:o,label:i,curState:a,mixed:r,staged:s,statusBadge:l,formatOptionLabel:c}=t,u=!e.can("groups.write");if(n.domain==="select"&&n.options&&n.options.length){let p=n.options.filter(m=>!(o==="camera_default_view"&&m==="Pinned"));if(!p.length)return null;let y=r&&!s?"__mixed__":a,b=!(r&&!s)&&!!y&&!p.includes(y);return d`${l}
      <select
        aria-label=${i}
        ?disabled=${u}
        .value=${_(y)}
        @change=${m=>{let v=m.currentTarget.value;v!=="__mixed__"&&o&&e.groups.stageBatchSetting(o,v)}}
      >
        ${r&&!s?d`<option value="__mixed__" .selected=${_(!0)} disabled>
              ${e.t("batch.mixed_badge")}
            </option>`:g}
        ${b?d`<option value=${y} .selected=${_(!0)} disabled>
              ${c(y)}
            </option>`:g}
        ${p.map(m=>{let v=c(m);return d`<option
            value=${m}
            .selected=${_(!(r&&!s)&&m===a)}
          >
            ${v}
          </option>`})}
      </select>`}if(n.domain==="switch")return d`${l}
      <input
        type="checkbox"
        role="switch"
        aria-label=${i}
        ?disabled=${u}
        .checked=${_(!r&&a==="on")}
        @change=${y=>{o&&e.groups.stageBatchSetting(o,y.currentTarget.checked)}}
        class="switch"
      />`;if(n.domain==="number"&&o==="calendar_lookahead_days"){let p=String(fe(a)),y=r&&!s?"__mixed__":p,b=se((m,v)=>e.t(m,v));return d`${l}
      <select
        aria-label=${i}
        ?disabled=${u}
        .value=${_(y)}
        @change=${m=>{let v=m.currentTarget.value;v!=="__mixed__"&&o&&e.groups.stageBatchSetting(o,Number(v)||30)}}
      >
        ${r&&!s?d`<option value="__mixed__" .selected=${_(!0)} disabled>
              ${e.t("batch.mixed_badge")}
            </option>`:g}
        ${b.map(m=>{let v=String(m.value);return d`<option
            value=${v}
            .selected=${_(!(r&&!s)&&v===p)}
          >
            ${e.t("dev_display.cal_days",{days:E(m.value,e.hass,0)})}
          </option>`})}
      </select>`}if(n.domain==="number"){let p=n.min??0,y=n.max??100,b=n.step??1,m=Number.isFinite(Number(a))?Number(a):p,v=o in Z?J:o==="screensaver_brightness"?f=>f<=0?e.t("common.auto"):`${E(f,e.hass,0)}%`:void 0;return n.unit===":00"?d`${l}
          ${ge({ariaLabel:i,value:m,is24h:U(e.hass).startsWith("24"),disabled:u,hass:e.hass,mixed:r&&!s,mixedLabel:e.t("batch.mixed_badge"),onCommit:f=>{o&&e.groups.stageBatchSetting(o,f)}})}`:d`${l}
          ${A({ariaLabel:i,value:m,min:p,max:y,step:b,unit:n.unit,is24h:U(e.hass).startsWith("24"),disabled:u,formatValue:v,hass:e.hass,onCommit:f=>{o&&e.groups.stageBatchSetting(o,f)}})}`}return null}function Y(t){if(t)for(let e of t.querySelectorAll(".dragging, .drag-over-before, .drag-over-after"))e.classList.remove("dragging","drag-over-before","drag-over-after")}function Fe(t,e,n,o){let i=n?e+1:e;return i>t&&(i-=1),Math.max(0,Math.min(o-1,i))}function ie(t,e,n){if(t.hasPendingMove=!1,!t.itemRects.length)return;let o=null,i=t.fromIndex,a=1/0,r=!1;for(let l of t.itemRects)if(t.orientation==="vertical"){let c=Math.abs(n-l.midY);c<a&&(a=c,o=l.el,i=l.idx,r=n>l.midY)}else{let c=Math.hypot(e-l.midX,(n-l.midY)*1.5);c<a&&(a=c,o=l.el,i=l.idx,r=t.isRtl?e<l.midX:e>l.midX)}t.overIndex=i,t.insertAfter=r;let s=o&&i!==t.fromIndex?o:null;(s!==t.lastMarkedRow||r!==t.lastMarkedAfter)&&(t.lastMarkedRow&&t.lastMarkedRow.classList.remove("drag-over-before","drag-over-after"),s&&s.classList.add(r?"drag-over-after":"drag-over-before"),t.lastMarkedRow=s,t.lastMarkedAfter=r)}var j=class extends M{static styles=[K,_e,G,$e,xe,N];static properties={mode:{type:String,noAccessor:!0},listOptions:{attribute:!1,noAccessor:!0},pillOptions:{attribute:!1,noAccessor:!0},descriptionText:{attribute:!1,noAccessor:!0}};_mode="list";_listOptions=null;_pillOptions=null;_descriptionText="";get descriptionText(){return this._descriptionText}set descriptionText(e){let n=String(e||"");if(n===this._descriptionText)return;let o=this._descriptionText;this._descriptionText=n,this.requestUpdate("descriptionText",o)}get mode(){return this._mode}set mode(e){let n=this._mode;n!==e&&(this._mode=e,this.requestUpdate("mode",n))}get listOptions(){return this._listOptions}set listOptions(e){let n=this._listOptions;this._listOptions=e,this.requestUpdate("listOptions",n)}get pillOptions(){return this._pillOptions}set pillOptions(e){let n=this._pillOptions;this._pillOptions=e,this.requestUpdate("pillOptions",n)}_upgradeProp(e){if(Object.prototype.hasOwnProperty.call(this,e)){let n=this[e];delete this[e],this[e]=n}}connectedCallback(){this._upgradeProp("mode"),this._upgradeProp("listOptions"),this._upgradeProp("pillOptions"),super.connectedCallback()}activeDrag=null;liveStatus="";disconnectedCallback(){this.cancelDrag(),this.liveStatus="",super.disconnectedCallback()}detachDragKeyCancel(e){e?.rafId!==null&&e?.rafId!==void 0&&typeof cancelAnimationFrame=="function"&&(cancelAnimationFrame(e.rafId),e.rafId=null),e?.onKeyCancel&&typeof globalThis.removeEventListener=="function"&&globalThis.removeEventListener("keydown",e.onKeyCancel,!0)}cancelDrag(){let e=this.activeDrag;if(e){if(this.activeDrag=null,this.detachDragKeyCancel(e),e.handleEl)try{typeof e.handleEl.hasPointerCapture=="function"&&e.handleEl.hasPointerCapture(e.pointerId)&&e.handleEl.releasePointerCapture(e.pointerId)}catch{}Y(e.listEl??null)}}announceReorder(e,n,o,i){let a=w("common.reordered_status",{item:e,position:n+1,total:o},i);this.liveStatus=a;let r=this.renderRoot.querySelector("[data-sortable-live]");r&&(r.textContent=a)}buildDragHandlers(e){let n=(r,s)=>{if(!this.activeDrag||this.activeDrag.listId!==e.listId||this.activeDrag.pointerId!==s)return;let l=this.activeDrag;this.activeDrag=null,this.detachDragKeyCancel(l);let c=r?.closest("[data-sortable-list]");if(r)try{typeof r.hasPointerCapture=="function"&&r.hasPointerCapture(s)&&r.releasePointerCapture(s)}catch{}Y(c)},o=r=>{if(r.button!==0||e.total<=1)return;let s=r.currentTarget,l=s.closest("[data-sortable-index]"),c=s.closest("[data-sortable-list]");if(!l||!c)return;r.preventDefault(),this.activeDrag&&this.cancelDrag();try{s.setPointerCapture(r.pointerId)}catch{}let u=m=>{m.key==="Escape"&&(m.preventDefault(),m.stopPropagation(),n(s,r.pointerId))};typeof globalThis.addEventListener=="function"&&globalThis.addEventListener("keydown",u,!0);let p=Array.from(c.querySelectorAll(":scope > [data-sortable-index]")),y=[];for(let m of p){let v=Number(m.dataset.sortableIndex);if(!Number.isFinite(v))continue;let f=m.getBoundingClientRect();!f.width&&!f.height||y.push({el:m,idx:v,midX:f.left+f.width/2,midY:f.top+f.height/2})}let b=e.orientation==="horizontal"&&typeof getComputedStyle=="function"&&getComputedStyle(c).direction==="rtl";this.activeDrag={listId:e.listId,pointerId:r.pointerId,orientation:e.orientation,fromIndex:e.idx,overIndex:e.idx,insertAfter:!1,isRtl:b,itemRects:y,rafId:null,pendingX:r.clientX,pendingY:r.clientY,hasPendingMove:!1,lastMarkedRow:null,lastMarkedAfter:!1,listEl:c,handleEl:s,onKeyCancel:u},Y(c),l.classList.add("dragging")},i=r=>{if(!this.activeDrag||this.activeDrag.listId!==e.listId||this.activeDrag.pointerId!==r.pointerId)return;let s=this.activeDrag;if(s.pendingX=r.clientX,s.pendingY=r.clientY,s.hasPendingMove=!0,typeof requestAnimationFrame!="function"){ie(s,s.pendingX,s.pendingY);return}s.rafId===null&&(s.rafId=requestAnimationFrame(()=>{s.rafId=null,this.activeDrag===s&&s.hasPendingMove&&ie(s,s.pendingX,s.pendingY)}))},a=(r,s)=>{if(!this.activeDrag||this.activeDrag.listId!==e.listId||this.activeDrag.pointerId!==r.pointerId)return;let l=this.activeDrag;!s&&l.hasPendingMove&&ie(l,l.pendingX,l.pendingY),this.activeDrag=null,this.detachDragKeyCancel(l);let c=r.currentTarget,u=c.closest("[data-sortable-list]");try{typeof c.hasPointerCapture=="function"&&c.hasPointerCapture(r.pointerId)&&c.releasePointerCapture(r.pointerId)}catch{}if(Y(u),s)return;let p=Fe(l.fromIndex,l.overIndex,l.insertAfter,e.total);p!==l.fromIndex&&(e.onReorder(l.fromIndex,p),this.announceReorder(e.itemLabel,p,e.total,e.overlay))};return{onPointerDown:o,onPointerMove:i,onPointerUp:r=>a(r,!1),onPointerCancel:r=>a(r,!0)}}triggerKeyboardMove(e){e.onReorder(e.fromIndex,e.toIndex),this.announceReorder(e.itemLabel,e.toIndex,e.total,e.overlay),requestAnimationFrame(()=>{let n=this.renderRoot.querySelector(`[data-sortable-list="${CSS.escape(e.listId)}"]`);if(!n||!n.isConnected)return;let o=n.querySelector(`[data-sortable-key="${CSS.escape(e.itemKey)}"]`);if(!o||!o.isConnected)return;let i=o.querySelector(`button[data-move-dir="${e.preferredDir}"]:not(:disabled)`);if(i){i.focus({preventScroll:!0});return}o.querySelector("button[data-move-dir]:not(:disabled), button:not(:disabled)")?.focus({preventScroll:!0})})}renderListMode(e){let n=e.items.length;return n===0?d`<div data-sortable-list=${e.id} class="sortable-list">
        ${typeof e.emptyState=="string"?d`<p class="empty-state">${e.emptyState}</p>`:e.emptyState||g}
        <span
          data-sortable-live
          role="status"
          aria-live="polite"
          class="sr-only"
          .textContent=${_(this.liveStatus)}
        ></span>
      </div>`:d`<div
      data-sortable-list=${e.id}
      role="group"
      aria-label=${e.ariaLabel||g}
      class="sortable-list"
    >
      ${O(e.items,(o,i)=>String(e.getKey(o,i)),(o,i)=>{let a=String(e.getKey(o,i)),r=e.getLabel(o,i),s=e.canMoveItem?e.canMoveItem(o,i):!0,l=typeof e.rowClass=="function"?e.rowClass(o,i):e.rowClass||"",c=this.buildDragHandlers({listId:e.id,orientation:"vertical",idx:i,total:n,itemLabel:r,overlay:e.overlay,onReorder:e.onReorder}),u=s&&n>1?d`<button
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
                </button>`:g,p=d`<div class="sortable-row-actions">
            ${s&&n>1?d`<button
                    type="button"
                    data-move-dir="prev"
                    aria-label=${w("action.move_up",{item:r},e.overlay)}
                    ?disabled=${i===0}
                    @click=${()=>this.triggerKeyboardMove({listId:e.id,itemKey:a,itemLabel:r,preferredDir:"prev",fromIndex:i,toIndex:i-1,total:n,overlay:e.overlay,onReorder:e.onReorder})}
                    class="btn-icon"
                  >
                    ↑
                  </button>
                  <button
                    type="button"
                    data-move-dir="next"
                    aria-label=${w("action.move_down",{item:r},e.overlay)}
                    ?disabled=${i===n-1}
                    @click=${()=>this.triggerKeyboardMove({listId:e.id,itemKey:a,itemLabel:r,preferredDir:"next",fromIndex:i,toIndex:i+1,total:n,overlay:e.overlay,onReorder:e.onReorder})}
                    class="btn-icon"
                  >
                    ↓
                  </button>`:g}
            ${e.renderActions?e.renderActions(o,i):g}
          </div>`;return e.renderHeader?d`<div
              data-sortable-key=${a}
              data-sortable-index=${String(i)}
              class="sortable-row sortable-row-stacked${l?` ${l}`:""}"
            >
              <div class="sortable-row-head">
                ${u}
                <div class="sortable-row-title">${e.renderHeader(o,i)}</div>
                ${p}
              </div>
              <div class="sortable-row-content">${e.renderContent(o,i)}</div>
            </div>`:d`<div
            data-sortable-key=${a}
            data-sortable-index=${String(i)}
            class="sortable-row${l?` ${l}`:""}"
          >
            ${u}
            <div class="sortable-row-content">${e.renderContent(o,i)}</div>
            ${p}
          </div>`})}
      <span
        data-sortable-live
        role="status"
        aria-live="polite"
        class="sr-only"
        .textContent=${_(this.liveStatus)}
      ></span>
    </div>`}renderPillsMode(e){let n=e.items.filter(l=>l.enabled),o=e.items.filter(l=>!l.enabled),i=n.length,a=e.onReorder,r=!!(a&&i>1),s=this._descriptionText?`${e.id}-shadow-desc`:"";return d`<div
      data-sortable-list=${e.id}
      role="group"
      aria-label=${e.ariaLabel||g}
      aria-describedby=${s||g}
      class="pill-list"
    >
      ${s?d`<span id=${s} class="sr-only">${this._descriptionText}</span>`:g}
      ${O(n,l=>l.token,(l,c)=>{let u=a?this.buildDragHandlers({listId:e.id,orientation:"horizontal",idx:c,total:i,itemLabel:l.label,overlay:e.overlay,onReorder:a}):null;return d`<span
            data-sortable-key=${l.token}
            data-sortable-index=${r?String(c):g}
            class="pill enabled"
          >
            ${r&&u?d`<button
                  type="button"
                  tabindex="-1"
                  aria-hidden="true"
                  @pointerdown=${u.onPointerDown}
                  @pointermove=${u.onPointerMove}
                  @pointerup=${u.onPointerUp}
                  @pointercancel=${u.onPointerCancel}
                  @lostpointercapture=${u.onPointerCancel}
                  class="drag-handle"
                >
                  ≡
                </button>`:g}
            ${r&&a?d`<button
                  type="button"
                  data-move-dir="prev"
                  aria-label=${w("action.move_earlier",{item:l.label},e.overlay)}
                  ?disabled=${c===0}
                  @click=${()=>this.triggerKeyboardMove({listId:e.id,itemKey:l.token,itemLabel:l.label,preferredDir:"prev",fromIndex:c,toIndex:c-1,total:i,overlay:e.overlay,onReorder:a})}
                  class="pill-move"
                >
                  ‹
                </button>`:g}
            <button
              type="button"
              aria-pressed="true"
              ?disabled=${!!l.disabled}
              @click=${()=>e.onToggle(l.token,!1)}
              class="pill-toggle"
            >
              ${l.label}
            </button>
            ${r&&a?d`<button
                  type="button"
                  data-move-dir="next"
                  aria-label=${w("action.move_later",{item:l.label},e.overlay)}
                  ?disabled=${c===i-1}
                  @click=${()=>this.triggerKeyboardMove({listId:e.id,itemKey:l.token,itemLabel:l.label,preferredDir:"next",fromIndex:c,toIndex:c+1,total:i,overlay:e.overlay,onReorder:a})}
                  class="pill-move"
                >
                  ›
                </button>`:g}
          </span>`})}
      ${O(o,l=>`off:${l.token}`,l=>d`<span class="pill">
          <button
            type="button"
            aria-pressed="false"
            ?disabled=${!!l.disabled}
            @click=${()=>e.onToggle(l.token,!0)}
            class="pill-toggle"
          >
            ${l.label}
          </button>
        </span>`)}
      <span
        data-sortable-live
        role="status"
        aria-live="polite"
        class="sr-only"
        .textContent=${_(this.liveStatus)}
      ></span>
    </div>`}render(){return this.mode==="pills"&&this.pillOptions?this.renderPillsMode(this.pillOptions):this.listOptions?this.renderListMode(this.listOptions):g}};typeof customElements<"u"&&!customElements.get("latter-sortable-list")&&customElements.define("latter-sortable-list",j);function Ee(t){return d`<latter-sortable-list
    id=${t.id}
    mode="list"
    .listOptions=${t}
  ></latter-sortable-list>`}function Ot(t){return d`<latter-sortable-list
    id=${t.id}
    mode="pills"
    .pillOptions=${t}
  ></latter-sortable-list>`}function qt(t){if(!t.items.length)return d`<div id=${t.id} class="stack">
      <p class="empty-state">${t.emptyStateText}</p>
    </div>`;let e=!!t.disabled,n=(o,i,a=!0)=>d`<div
    class="stacked-field list-row-grow"
  >
    ${a&&t.slotLabel?d`<span class="field-label">${t.slotLabel(i)}</span>`:g}
    <select
      aria-label=${t.selectAriaLabel}
      ?disabled=${e}
      .value=${_(o)}
      @change=${r=>t.onChange(i,r.currentTarget.value)}
    >
      ${be(t.choices,o,t.emptyOptionLabel)}
    </select>
    ${t.slotMeta?t.slotMeta(o,i):g}
  </div>`;return t.onReorder&&!e?Ee({id:t.id,items:t.items,getKey:(o,i)=>o?`ent:${o}`:`empty:${i}`,getLabel:(o,i)=>t.slotLabel?t.slotLabel(i):o||`${t.selectAriaLabel} ${i+1}`,onReorder:t.onReorder,renderHeader:t.stacked?(o,i)=>t.slotLabel?d`<span class="field-label">${t.slotLabel(i)}</span>`:g:void 0,renderContent:(o,i)=>n(o,i,!t.stacked),renderActions:(o,i)=>d`
        ${t.extraActions?t.extraActions(o,i):g}
        ${te(t.removeAriaLabel,()=>t.onRemove(i),e)}
      `}):d`<div id=${t.id} class="stack">
    ${t.items.map((o,i)=>d`<div class="list-row">
        ${n(o,i)}
        ${t.extraActions?t.extraActions(o,i):g}
        ${te(t.removeAriaLabel,()=>t.onRemove(i),e)}
      </div>`)}
  </div>`}function Oe(t){let n=t.state?.locale_strings;return n&&typeof n=="object"?n:null}function ke(t,e,n){let o=Oe(t),i=R(e.name||e.entity_id),a=e.domain,r=String(e.state??""),s=r==="unavailable"||r==="unknown"||!t.can("devices.operate");if(a==="switch"){let c=r==="on",u=p=>{let y=p.currentTarget.checked;t.entity.espAction(e.entity_id,y?"turn_on":"turn_off",y?"on":"off")};return I({label:i,control:d`<input
        type="checkbox"
        role="switch"
        aria-label=${i}
        ?disabled=${s}
        .checked=${_(c)}
        @change=${u}
        class="switch"
      />`})}if(a==="select"){let c=e.options||[],u=c.includes(r),p=y=>{let b=y.currentTarget.value;t.entity.espSelect(e.entity_id,b)};return I({label:i,control:d`<select aria-label=${i} ?disabled=${s} .value=${_(r)} @change=${p}>
        ${!u&&(s||r!=="")?d`<option value=${r} .selected=${_(!0)} disabled>
              ${s?w("common.unknown",void 0,o):r}
            </option>`:g}
        ${c.map(y=>d`<option value=${y} .selected=${_(y===r)}>
              ${y}
            </option>`)}
      </select>`})}if(a==="number"){let c=e.min??0,u=e.max??100,p=e.step??1,y=Number.isFinite(Number(r))?Number(r):c,b=m=>{t.entity.espNumber(e.entity_id,m)};return u-c<=250?I({label:i,...n?{description:n}:{},control:A({ariaLabel:i,value:y,min:c,max:u,step:p,unit:e.unit,is24h:D(t),disabled:s,hass:t.hass,onCommit:b})}):I({label:i,control:d`<input
          type="number"
          aria-label=${i}
          min=${String(c)}
          max=${String(u)}
          step=${String(p)}
          ?disabled=${s}
          .value=${P(String(y))}
          @change=${m=>{let v=Number(m.currentTarget.value);Number.isFinite(v)&&b(v)}}
        />
        ${e.unit?d`<span class="help-text">${e.unit}</span>`:g}`})}if(a==="button"){let c=r==="unavailable"||!t.can("devices.operate"),u=i.toLowerCase().includes("restart")?w("sync.restarting_device",void 0,o):w("sync.triggered_action",{label:i},o);return I({label:i,control:d`<button
        type="button"
        ?disabled=${c}
        @click=${()=>{e.device_command?t.entity.runDeviceAction(e.device_command,u):t.entity.espAction(e.entity_id,"press",void 0,u)}}
        class="btn btn-secondary btn-compact"
      >
        ${w("action.run",void 0,o)}
      </button>`})}if(a==="update"){let c=!s&&r==="on",p=((t.state?.system_devices||[]).find(b=>b.subentry_id===t.activeSubentryId)||(t.state?.system_devices||[]).find(b=>b.is_current))?.is_online===!1,y=s?w("common.unknown",void 0,o):c?w("status.update",void 0,o):w("status.up_to_date",void 0,o);return I({label:i,control:d`<span class="chip ${c?"chip-warning":""}">${y}</span>
        ${c?d`<button
              type="button"
              ?disabled=${p||!t.can("devices.operate")}
              @click=${()=>{t.entity.espAction(e.entity_id,"install")}}
              class="btn btn-primary btn-compact"
            >
              ${w("action.install",void 0,o)}
            </button>`:g}`})}let l=s?"\u2014":e.unit&&Number.isFinite(Number(r))?`${E(Number(r),t.hass)} ${e.unit}`:r||"\u2014";return d`<div class="kv-row">
    <span>${i}</span>
    <strong>${l}</strong>
  </div>`}function Gt(t,e,n,o){return Ce(t,e,n&&typeof n=="object"?n:{labelOverride:n,description:o})}var Re={find_my:0,voice:1,screensaver:2,hibernate:3,restart:4,other:5};function oe(t){let e=(t.name||"").toLowerCase(),n=t.entity_id.includes(".")?(t.entity_id.split(".",2)[1]??t.entity_id).toLowerCase():t.entity_id.toLowerCase();return t.device_class==="identify"||e.includes("find my")||n.endsWith("find_my_device")||n.includes("_find_my")?"find_my":t.device_class==="restart"||e.includes("restart")||n.endsWith("_actions_restart_device")?"restart":e.includes("screensaver")||n.includes("screensaver")?"screensaver":e.includes("hibernate")||n.includes("hibernate")?"hibernate":e.includes("voice")||e.includes("assist")||n.includes("trigger_voice")||n.includes("trigger_va")?"voice":"other"}function Ve(t){return t==="find_my"?d`<svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2m0 18a8 8 0 1 1 8-8 8 8 0 0 1-8 8m0-14a6 6 0 1 0 6 6 6 6 0 0 0-6-6m0 10a4 4 0 1 1 4-4 4 4 0 0 1-4 4m0-6a2 2 0 1 0 2 2 2 2 0 0 0-2-2Z"
      />
    </svg>`:t==="voice"?d`<svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 2a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0V5a3 3 0 0 1 3-3m7 9c0 3.53-2.61 6.44-6 6.93V21h-2v-3.07c-3.39-.49-6-3.4-6-6.93h2a5 5 0 0 0 10 0h2Z"
      />
    </svg>`:t==="screensaver"?d`<svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M20 3H4a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h6v2H7v2h10v-2h-3v-2h6a2 2 0 0 0 2-2V5a2 2 0 0 0-2-2m0 13H4V5h16v11M11.2 6.8a3.8 3.8 0 1 0 2.4 6 3.5 3.5 0 0 1-2.4-6m5.3-.6.65 1.65 1.65.65-1.65.65-.65 1.65-.65-1.65-1.65-.65 1.65-.65.65-1.65Z"
      />
    </svg>`:t==="hibernate"?d`<svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M16.56 5.44l-1.45 1.45A5.969 5.969 0 0 1 18 12a6 6 0 0 1-6 6 6 6 0 0 1-6-6c0-2.17 1.16-4.06 2.88-5.12L7.44 5.44A7.961 7.961 0 0 0 4 12a8 8 0 0 0 8 8 8 8 0 0 0 8-8c0-2.72-1.36-5.12-3.44-6.56M13 3h-2v10h2V3Z"
      />
    </svg>`:t==="restart"?d`<svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M17.65 6.35A7.958 7.958 0 0 0 12 4c-4.42 0-7.99 3.58-7.99 8s3.57 8 7.99 8c3.73 0 6.84-2.55 7.73-6h-2.08A5.99 5.99 0 0 1 12 18c-3.31 0-6-2.69-6-6s2.69-6 6-6c1.66 0 3.14.69 4.22 1.78L13 11h7V4l-2.35 2.35Z"
      />
    </svg>`:d`<svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M7 2h10l-3.5 7H17l-7 13v-8H6l1-12Z" />
  </svg>`}function We(t){return t.toSorted((e,n)=>{let o=Re[oe(e)],i=Re[oe(n)];return o!==i?o-i:pe(`${e.name||""} ${e.entity_id}`,`${n.name||""} ${n.entity_id}`)})}function Kt(t,e,n=!1){if(!e.length)return g;let o=Oe(t),i=We(e),a=t.can("devices.operate");return d`<div
    class="quick-action-grid"
    role="group"
    aria-label=${w("card.quick_actions",void 0,o)}
  >
    ${i.map(r=>{let s=oe(r),l=R(r.name||r.entity_id),c=n||!a||String(r.state??"")==="unavailable",u=s==="restart"?w("sync.restarting_device",void 0,o):s==="hibernate"?w("sync.hibernating_device",void 0,o):w("sync.triggered_action",{label:l},o),p=()=>{r.device_command?t.entity.runDeviceAction(r.device_command,u):t.entity.espAction(r.entity_id,"press",void 0,u)};return d`<button
        type="button"
        data-entity-id=${r.entity_id}
        ?disabled=${c}
        @click=${p}
        class="btn btn-secondary quick-action-btn"
      >
        ${Ve(s)}
        <span>${l}</span>
      </button>`})}
  </div>`}function jt(t){let e=t.state;if((e?.config||{}).kind==="ble_tag")return g;let o=(e?.system_devices||[]).find(s=>s.subentry_id===t.activeSubentryId)||(e?.system_devices||[]).find(s=>s.is_current);if(o?.is_online!==!1)return g;let i=!!e?.live?.is_ble_sleep_expected,a=e?.capabilities?.has_battery??o?.has_battery,r=i?"offline.device_sleeping_title":a===!1?"offline.device_banner_title_mains":"offline.device_banner_title";return d`<div
    id="device-offline-banner"
    role="region"
    aria-label=${t.t(r)}
    class="alert offline-banner"
  >
    <div class="offline-banner-body">
      <strong>${t.t(r)}</strong>
      <span>${t.t("offline.device_banner_body")}</span>
    </div>
    <span class="chip">
      ${i?t.t("status.sleeping"):t.t("status.offline")}
    </span>
  </div>`}function Xt(t){let e=t.state;if((e?.config||{}).kind==="ble_tag")return g;let o=e?.live;if(!o?.firmware_outdated)return g;let i=o.proto_rev!==null&&o.proto_rev!==void 0?String(o.proto_rev):String(o.core_rev||"").trim(),a=e?.system_info?.min_protocol_rev?String(e.system_info.min_protocol_rev):"",r=i&&a?t.t("firmware.outdated_banner_detail",{reported:i,required:a}):a?t.t("firmware.outdated_banner_min",{required:a}):t.t("firmware.outdated_banner_body"),l=((e?.system_devices||[]).find(u=>u.subentry_id===t.activeSubentryId)||(e?.system_devices||[]).find(u=>u.is_current))?.is_online===!1,c=!!(o.fw_update_available&&o.fw_update_entity);return d`<div
    id="device-firmware-outdated-banner"
    role="region"
    aria-label=${t.t("status.firmware_update_required")}
    class="alert alert-warning"
  >
    <div class="alert-body">
      <strong>${t.t("status.firmware_update_required")}</strong>
      <span>${r}</span>
    </div>
    ${i?d`<span class="chip chip-warning">${i}</span>`:g}
    ${c?d`<button
          type="button"
          ?disabled=${l}
          @click=${()=>{t.entity.triggerHeaderFirmwareUpdate()}}
          class="btn btn-primary btn-compact"
        >
          ${t.t("shell.install_update")}
        </button>`:d`<button
          type="button"
          @click=${()=>t.openDeviceInHa(!1)}
          class="btn btn-secondary btn-compact"
        >
          ${t.t("action.open_esphome_device")}
        </button>`}
  </div>`}function Qt(t,e,n){if(e.domain==="switch"||e.domain==="number"||e.domain==="button"||e.domain==="update")return ke(t,e,n);let o=R(e.name||e.entity_id),i=String(e.state??""),a=i==="unavailable"||i==="unknown";if(e.domain==="select"){let s=e.options||[],l=s.includes(i),c=u=>{t.entity.espSelect(e.entity_id,u.currentTarget.value)};return I({label:o,control:d`<select aria-label=${o} ?disabled=${a} .value=${_(i)} @change=${c}>
        ${!l&&(a||i!=="")?d`<option value=${i} .selected=${_(!0)} disabled>
              ${a?t.t("common.unknown"):H(t.hass,e.entity_id,i)}
            </option>`:g}
        ${s.map(u=>d`<option value=${u} .selected=${_(u===i)}>
              ${H(t.hass,e.entity_id,u)}
            </option>`)}
      </select>`})}let r=a?t.t("common.unknown"):e.unit&&Number.isFinite(Number(i))?`${E(Number(i),t.hass)} ${e.unit}`:H(t.hass,e.entity_id,i);return d`<div class="kv-row">
    <span>${o}</span>
    <strong>${r}</strong>
  </div>`}export{Ie as a,dt as b,Ge as c,Ke as d,ut as e,pt as f,mt as g,ft as h,bt as i,vt as j,ht as k,gt as l,Ee as m,Ot as n,qt as o,Gt as p,Kt as q,jt as r,Xt as s,Qt as t};
