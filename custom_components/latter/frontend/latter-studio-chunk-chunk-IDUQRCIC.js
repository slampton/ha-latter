// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{b as a,c as $,d as i,f as p,g as x,h as R,i as f,m as k,n as E,o as O,u as H}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as S,M as g,xa as C,za as T}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";function q(e){let n=`${e.id}-title`,r=`${e.id}-desc`,d=!!e.busy,t=H(e.onCancel,()=>d),o=()=>{e.open&&!d&&e.onCancel()};if(!e.open)return a`<dialog
      id=${e.id}
      aria-labelledby=${n}
      aria-describedby=${r}
      closedby=${d?"none":"any"}
      @cancel=${t.onCancel}
      @close=${o}
      @pointerdown=${t.onPointerDown}
      @click=${t.onClick}
      class="studio-dialog confirm-dialog"
    >
      ${i}
    </dialog>`;let c=e.danger!==!1,b=e.blastRadiusCount,y=e.blastRadiusLabel||(b!=null&&b>0?b===1?g("confirm.blast_radius_one",void 0,e.overlay):g("confirm.blast_radius_many",{count:b},e.overlay):"");return a`<dialog
    id=${e.id}
    aria-labelledby=${n}
    aria-describedby=${r}
    closedby=${d?"none":"any"}
    @cancel=${t.onCancel}
    @close=${o}
    @pointerdown=${t.onPointerDown}
    @click=${t.onClick}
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
        <h1 id=${n} class="dialog-title">${e.title}</h1>
        ${y?a`<span class="chip ${c?"chip-warning":"chip-primary"} confirm-blast-badge">
              ${y}
            </span>`:i}
      </div>
      ${e.errorMessage?a`<div role="alert" class="alert alert-error">${e.errorMessage}</div>`:i}
      ${e.extraBody&&e.extraBody!==i?e.extraBody:i}
      <p id=${r} class="dialog-text">${e.consequence}</p>
      <div class="dialog-actions${e.onDownloadBackupFirst?" with-secondary":""}">
        ${e.onDownloadBackupFirst?a`<button
              type="button"
              ?disabled=${d}
              @click=${e.onDownloadBackupFirst}
              class="btn btn-text btn-compact"
            >
              ${e.downloadBackupLabel||g("action.download_backup_first",void 0,e.overlay)}
            </button>`:i}
        <div class="dialog-actions-end">
          <button
            type="button"
            ?autofocus=${c}
            ?disabled=${d}
            @click=${e.onCancel}
            class="btn btn-secondary"
          >
            ${e.cancelLabel||g("action.cancel",void 0,e.overlay)}
          </button>
          <button
            type="button"
            id=${e.confirmButtonId||i}
            ?disabled=${!!(e.busy||e.confirmDisabled)}
            @click=${e.onConfirm}
            class="btn ${c?"btn-danger-filled":"btn-primary"}"
          >
            ${e.confirmLabel}
          </button>
        </div>
      </div>
    </div>
  </dialog>`}var m=new WeakMap,D=class extends R{constructor(n){if(super(n),n.type!==p.PROPERTY)throw new Error("rangeDragSafe() must be used on a property binding")}render(n){return n}update(n,[r]){let d=n.element;return d&&m.has(d)?$:(d&&d.value!==r&&(d.value=r),$)}},L=class extends R{constructor(n){if(super(n),n.type!==p.PROPERTY)throw new Error("rangeReadoutSafe() must be used on a property binding")}render(n){return n}update(n,[r]){let d=n.element,t=d?.nextElementSibling;return t&&m.has(t)?$:(d&&d.textContent!==r&&(d.textContent=r),$)}},A=x(D),M=x(L);function v(e){return k({hasDescription:e.hasDescription,...e.descId!==void 0?{descId:e.descId}:{},...e.forId!==void 0?{forId:e.forId}:{},...e.id!==void 0?{id:e.id}:{},...e.label!==void 0?{label:e.label}:{},...e.scopeKey!==void 0?{scopeKey:e.scopeKey}:{}})}function Q(e){let n=e.heading??a`<h2 class="card-title">${e.title||""}</h2>`,r=e.subtitle||e.headerActions&&e.headerActions!==i?a`<div class="card-heading">
            ${n}
            ${e.subtitle?a`<p class="card-subtitle">${e.subtitle}</p>`:i}
          </div>
          ${e.headerActions&&e.headerActions!==i?a`<div class="card-header-actions">${e.headerActions}</div>`:i}`:n,d=e.contentClass?`card-content ${e.contentClass}`:"card-content";return a`<div id=${e.id||i} class="card${e.danger?" danger":""}${e.handoffActive?" handoff-active":""}">
    <div class="card-header">${r}</div>
    <div class=${d}>${e.body}</div>
    ${e.footerActions&&e.footerActions!==i?a`<div class="card-actions">${e.footerActions}</div>`:i}
  </div>`}function I(e){let n=!!(e.description&&e.description!==i),r=v({descId:e.descId,forId:e.forId,id:e.id,label:e.label,scopeKey:e.scopeKey,hasDescription:n}),d=e.labelHtml??(e.forId?a`<label for=${e.forId} class="row-label">${e.label||""}</label>`:a`<span class="row-label">${e.label||""}</span>`);return a`<div id=${e.id||i} class="settings-row${e.stacked?" stacked":""}">
    <div class="settings-row-text">
      ${d}
      ${n?a`<p id=${r} class="row-description">${e.description}</p>`:i}
    </div>
    <div class="settings-row-control" ${r?E(r):i}>
      ${e.control}
    </div>
  </div>`}function U(e){let n=String(e.value??""),r=v({descId:e.descId,forId:e.id,id:e.rowId,label:e.label,scopeKey:e.scopeKey,hasDescription:!!(e.description&&e.description!==i)});return I({id:e.rowId,label:e.label,forId:e.id,description:e.description,descId:r||void 0,scopeKey:e.scopeKey,control:a`<select
      id=${e.id||i}
      aria-label=${e.id?i:e.ariaLabel||e.label}
      aria-describedby=${r||i}
      ?disabled=${!!e.disabled}
      .value=${f(n)}
      @change=${d=>e.onChange(d.currentTarget.value)}
    >
      ${e.rawOptions?e.rawOptions.map(d=>a`<option value=${d.value} ?disabled=${!!d.disabled} .selected=${f(d.value===n)}>
                ${d.label}
              </option>`):O(e.choices,n,e.emptyOptionLabel,void 0,e.includeEmptyOption??!0)}
    </select>`})}function X(e){let n=v({descId:e.descId,forId:e.id,id:e.rowId,label:e.label,scopeKey:e.scopeKey,hasDescription:!!(e.description&&e.description!==i)});return I({id:e.rowId,label:e.label,forId:e.id,description:e.description,descId:n||void 0,scopeKey:e.scopeKey,control:a`<input
      type="checkbox"
      id=${e.id||i}
      role="switch"
      aria-label=${e.id?i:e.ariaLabel||e.label}
      aria-describedby=${n||i}
      ?disabled=${!!e.disabled}
      .checked=${f(e.checked)}
      @change=${r=>e.onChange(r.currentTarget.checked)}
      class="switch"
    />`})}function P(e){let n=e.step??1,r=e.maximumFractionDigits??(Number.isInteger(n)?0:1),d=e.unit===":00",t=e.is24h??C(e.hass).startsWith("24"),o=!d&&e.unit?e.unit==="%"?"%":` ${e.unit}`:"",c=s=>e.formatValue?e.formatValue(s):d?T(s,t,e.hass):`${S(s,e.hass,r)}${o}`,b=c(e.value),y=s=>{let l=s.currentTarget,u=Number(l.value);m.set(l,Number.isFinite(u)?u:e.value)},h=s=>{let l=s.currentTarget;m.delete(l)},K=s=>{let l=s.currentTarget,u=Number(l.value);if(!Number.isFinite(u))return;m.has(l)&&m.set(l,u);let B=c(u);l.setAttribute("aria-valuetext",B);let w=l.previousElementSibling;w&&w.classList.contains("kv-value")&&(w.textContent=B),e.onInput?.(u)},_=s=>{let l=s.currentTarget;m.delete(l);let u=Number(l.value);Number.isFinite(u)&&e.onCommit(u)};return a`<span class="kv-value" .textContent=${M(b)}></span>
    <input
      type="range"
      id=${e.id||i}
      aria-label=${e.ariaLabel||i}
      aria-describedby=${e.ariaDescribedBy||i}
      aria-valuetext=${f(b)}
      min=${String(e.min)}
      max=${String(e.max)}
      step=${String(n)}
      ?disabled=${!!e.disabled}
      .value=${A(String(e.value))}
      @pointerdown=${y}
      @pointerup=${h}
      @pointercancel=${h}
      @lostpointercapture=${h}
      @blur=${h}
      @input=${K}
      @change=${_}
    />`}function Z(e){let n=v({descId:e.descId,forId:e.id,id:e.rowId,label:e.label,scopeKey:e.scopeKey,hasDescription:!!(e.description&&e.description!==i)});return I({id:e.rowId,label:e.label,forId:e.id,description:e.description,descId:n||void 0,scopeKey:e.scopeKey,control:P({...e,ariaLabel:e.id?void 0:e.ariaLabel||e.label,ariaDescribedBy:n||e.ariaDescribedBy})})}function F(e){let n=e.is24h??C(e.hass).startsWith("24"),r=(Math.round(e.value)%24+24)%24,d=e.mixed?"__mixed__":String(r);return a`<select
    id=${e.id||i}
    aria-label=${e.ariaLabel||i}
    aria-describedby=${e.ariaDescribedBy||i}
    ?disabled=${!!e.disabled}
    .value=${f(d)}
    @change=${t=>{let o=t.currentTarget.value;if(o==="__mixed__")return;let c=Number(o);Number.isFinite(c)&&e.onCommit((Math.round(c)%24+24)%24)}}
  >
    ${e.mixed?a`<option value="__mixed__" .selected=${f(!0)} disabled>
          ${e.mixedLabel||g("batch.mixed_badge",void 0,e.overlay)}
        </option>`:i}
    ${Array.from({length:24},(t,o)=>{let c=String(o);return a`<option value=${c} .selected=${f(!e.mixed&&o===r)}>
        ${T(o,n,e.hass)}
      </option>`})}
  </select>`}function ee(e){let n=v({descId:e.descId,forId:e.id,id:e.rowId,label:e.label,scopeKey:e.scopeKey,hasDescription:!!(e.description&&e.description!==i)});return I({id:e.rowId,label:e.label,forId:e.id,description:e.description,descId:n||void 0,scopeKey:e.scopeKey,control:F({...e,ariaLabel:e.id?void 0:e.ariaLabel||e.label,ariaDescribedBy:n||e.ariaDescribedBy})})}export{q as a,Q as b,I as c,U as d,X as e,P as f,Z as g,F as h,ee as i};
