// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{b as w,d as g,i as S,j as H,t as F,u as k}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{La as I,Ma as _,Na as R,Oa as P,c as E}from"./latter-studio-chunk-chunk-PO635SOY.js";function U(e){let t=e.getContext("2d");if(!t)return;let a=e.width,d=a/2,c=t.createImageData(a,a),r=c.data;for(let s=0;s<a;s+=1)for(let u=0;u<a;u+=1){let h=u-d,p=s-d,C=Math.sqrt(h*h+p*p),f=(s*a+u)*4;if(C>d){r[f+3]=0;continue}let b=Math.min(1,C/d),W=(Math.atan2(p,h)*180/Math.PI+360)%360,[y,m,T]=_(W,b,1);r[f]=y,r[f+1]=m,r[f+2]=T,r[f+3]=255}t.putImageData(c,0,0)}function L(e,t){let a=e.getBoundingClientRect();if(!a.width||!a.height)return null;let d=a.width/2,c=a.height/2,r=t.clientX-a.left-d,s=t.clientY-a.top-c,u=Math.min(d,c),h=Math.min(1,Math.sqrt(r*r+s*s)/u),p=(Math.atan2(s,r)*180/Math.PI+360)%360;return R(p,h,1)}var $=new WeakMap;function q(e){let t=$.get(e);return t||(t={rafId:null,pendingHex:null},$.set(e,t)),t}function x(e){let t=$.get(e);t&&(t.rafId!==null&&typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(t.rafId),t.rafId=null,t.pendingHex=null),e.cancelTransientTimer("color_wheel_raf")}function M(e,t){let a=t.pendingHex;t.pendingHex=null,a&&e.colorWheelModal.open&&e.host.isConnected!==!1&&a!==e.colorWheelModal.hex&&(e.colorWheelModal={...e.colorWheelModal,hex:a},e.host.requestUpdate())}function z(e,t){if(t.colorWheelModal.open&&!t.colorWheelModal.painted){let a=e.getElementById("latter-cw-canvas");a&&(U(a),t.colorWheelModal.painted=!0)}else t.colorWheelModal.open||(x(t),t.colorWheelModal.painted&&(t.colorWheelModal.painted=!1))}function G(e){let t=e.colorWheelModal,a=()=>{e.colorWheelModal.open&&!e.colorWheelModal.busy&&(x(e),e.clearFieldError("latter-cw-hex"),e.tools.closeColorWheelModal())},d=l=>{F(l)||a()},c=k(a,()=>e.colorWheelModal.busy);if(!t.open)return w`<dialog
      id="latter-cw-modal"
      aria-labelledby="latter-cw-title"
      closedby=${t.busy?"none":"any"}
      @cancel=${c.onCancel}
      @close=${d}
      @pointerdown=${c.onPointerDown}
      @click=${c.onClick}
      class="studio-dialog"
    >
      ${g}
    </dialog>`;let r=l=>{let n=l,o=n.currentTarget;o.setPointerCapture?.(n.pointerId);let i=L(o,n);i&&i!==e.colorWheelModal.hex&&(x(e),e.colorWheelModal={...e.colorWheelModal,hex:i},e.host.requestUpdate())},s=l=>{let n=l;if(n.buttons===0)return;let o=n.currentTarget,i=L(o,n);if(!i)return;let v=q(e),D=v.pendingHex??e.colorWheelModal.hex;i!==D&&(v.pendingHex=i,v.rafId===null&&(typeof requestAnimationFrame=="function"?(e.registerTransientTimer("color_wheel_raf",()=>x(e)),v.rafId=requestAnimationFrame(()=>{v.rafId=null,M(e,v),e.cancelTransientTimer("color_wheel_raf")})):M(e,v)))},u=l=>{let n=l,o=n.currentTarget;o.hasPointerCapture?.(n.pointerId)&&o.releasePointerCapture(n.pointerId);let i=$.get(e);i&&(i.rafId!==null&&typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(i.rafId),i.rafId=null,M(e,i),e.cancelTransientTimer("color_wheel_raf"))},h=l=>{let n=l.toUpperCase();e.clearFieldError("latter-cw-hex");let o=q(e),i=o.pendingHex??e.colorWheelModal.hex;n!==i&&(o.pendingHex=n,o.rafId===null&&(typeof requestAnimationFrame=="function"?(e.registerTransientTimer("color_wheel_raf",()=>x(e)),o.rafId=requestAnimationFrame(()=>{o.rafId=null,M(e,o),e.cancelTransientTimer("color_wheel_raf")})):M(e,o)))},p=l=>{h(l.currentTarget.value)},C=l=>{let n=l.currentTarget.value.toUpperCase();x(e),e.clearFieldError("latter-cw-hex"),n!==e.colorWheelModal.hex&&(e.colorWheelModal={...e.colorWheelModal,hex:n},e.host.requestUpdate())},f=l=>{let n=l.currentTarget.value.toUpperCase();I(n)&&e.clearFieldError("latter-cw-hex"),e.colorWheelModal={...e.colorWheelModal,hex:n},e.host.requestUpdate()},b=l=>{e.colorWheelModal={...e.colorWheelModal,name:l.currentTarget.value}},W=I(t.hex),y=W?t.hex:P(e.host),m=e.fieldErrors["latter-cw-hex"]||"",T=!!m||t.hex.trim()!==""&&!W;return w`<dialog
    id="latter-cw-modal"
    aria-labelledby="latter-cw-title"
    closedby=${t.busy?"none":"any"}
    @cancel=${c.onCancel}
    @close=${d}
    @pointerdown=${c.onPointerDown}
    @click=${c.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-cw-title" class="dialog-title">${e.t("dialogs.cw_title")}</h1>
      ${e.modalError?w`<div role="alert" class="alert alert-error">${e.modalError}</div>`:g}
      <div class="color-wheel" aria-hidden="true">
        <canvas
          id="latter-cw-canvas"
          width="220"
          height="220"
          @pointerdown=${r}
          @pointermove=${s}
          @pointerup=${u}
          @pointercancel=${u}
          @lostpointercapture=${u}
        ></canvas>
      </div>
      <div class="color-hex-row">
        <input
          type="color"
          id="latter-cw-native"
          aria-label=${e.t("dialogs.cw_color_aria")}
          .value=${S(y)}
          @input=${p}
          @change=${C}
        />
        <input
          type="text"
          id="latter-cw-hex"
          aria-label=${e.t("dialogs.cw_hex_aria")}
          aria-invalid=${T?"true":g}
          aria-describedby=${m?"latter-cw-hex-error":g}
          placeholder="#RRGGBB"
          maxlength="7"
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          .value=${H(t.hex)}
          @input=${f}
        />
      </div>
      ${m?w`<span id="latter-cw-hex-error" class="field-error-text">${m}</span>`:g}
      <div class="stacked-field">
        <label for="latter-cw-name">${e.t("dialogs.cw_name_label")}</label>
        <input
          type="text"
          id="latter-cw-name"
          maxlength=${String(E.custom_color_name_max_len)}
          placeholder=${e.t("dialogs.cw_name_placeholder")}
          .value=${H(t.name)}
          @input=${b}
        />
      </div>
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
          ?disabled=${t.busy||!(t.targetScope==="device"?e.can("devices.write"):e.can("system.write"))}
          @click=${()=>{e.tools.saveColorWheelSelection()}}
          class="btn btn-primary"
        >
          ${e.t("action.save_color")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}export{x as cancelColorWheelRaf,G as renderColorWheelDialog,z as syncColorWheelCanvas};
