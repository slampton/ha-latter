// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as x,b as O,c as ee,d as ae}from"./latter-studio-chunk-chunk-VXY44FZI.js";import{m as fe,n as D}from"./latter-studio-chunk-chunk-SXOGTIS3.js";import{c as E,d as I,e as K}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import{l as ue,m as be}from"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as c,d as $,i as H,j as q,q as ge,r as U,t as me,u as pe}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Aa as _e,G as de,Ha as Q,Va as N,_ as se,b as V,j as te,k as oe,l as ne,la as re,m as ie,ma as J,r as ce,xa as Z}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var we=600;function ve(e){let n=e.state?.config||{},b=e.entity.getPref("world_clocks"),u=ee(b?.value??n.world_clocks??"");if(u.length>=J)return!1;let d=e.host?.renderRoot??null,h=d?.getElementById("cfg-world_clock_new_label"),r=d?.getElementById("cfg-world_clocks_add"),i=O(h?.value??e.worldClockNewLabel),C=(r?.value??e.worldClockNewZone).trim();return!i||!x(C)||u.some(l=>l.iana===C&&l.label.toLowerCase()===i.toLowerCase())?!1:(e.worldClockNewLabel="",e.worldClockNewZone="",h&&(h.value=""),r&&(r.value=""),e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`),e.entity.stageDeviceSetting("world_clocks",ae([...u,{label:i,iana:C}])),!0)}function ke(e){let b=e.state?.config||{},u=ce,d=new Set(u.map(a=>a.iana)),h=e.entity.getPref("local_clock_label"),r=O(h?.value??b.local_clock_label??""),i=e.entity.getPref("show_utc_clock"),C=i?!!i.value:!!b.show_utc_clock,f=e.entity.getPref("world_clocks"),l=ee(f?.value??b.world_clocks??""),s=l.length>=J;for(;e.worldClockRowKeys.length<l.length;)e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`);e.worldClockRowKeys.length>l.length&&(e.worldClockRowKeys.length=l.length);let _=a=>{let o=a&&!d.has(a)?c`<option value=${a} .selected=${H(!0)}>${a}</option>`:$;return c`${o}${u.map(p=>c`<option value=${p.iana} .selected=${H(p.iana===a)}>${p.label}</option>`)}`},g=(a,o,p)=>{e.entity.stageDeviceSetting("world_clocks",ae(a),o,p)},k=(a,o,p,P,y=!0)=>{if(a<0||a>=l.length)return;let S=l[a];if(!S)return;let T=(o.iana??S.iana).trim();if(!x(T))return;let X=o.label!==void 0?O(o.label,32,y):S.label;if(!X.trim()||l.some((G,Y)=>Y!==a&&G.iana===T&&G.label.toLowerCase()===X.trim().toLowerCase()))return;let ye=l.map((G,Y)=>Y===a?{label:X.trim(),iana:T}:{...G});g(ye,p,P)},L=(a,o)=>{if(a<0||o<0||a>=l.length||o>=l.length||a===o)return;let p=[...l],[P]=p.splice(a,1);if(P){if(p.splice(o,0,P),e.worldClockRowKeys.length===l.length){let[y]=e.worldClockRowKeys.splice(a,1);y!==void 0&&e.worldClockRowKeys.splice(o,0,y)}g(p)}},v=a=>{a>=0&&a<e.worldClockRowKeys.length&&e.worldClockRowKeys.splice(a,1),g(l.filter((o,p)=>p!==a))},m=()=>e.host?.renderRoot??null,w=()=>{if(s)return;let a=m(),o=a?.getElementById("cfg-world_clock_new_label"),p=a?.getElementById("cfg-world_clocks_add"),P=O(o?.value??e.worldClockNewLabel),y=(p?.value??e.worldClockNewZone).trim();if(!P){e.showToast(e.t("dialogs.toast_enter_city"),!0),o?.focus();return}if(!x(y)){e.showToast(e.t("dialogs.toast_select_tz"),!0),p?.focus();return}if(l.some(T=>T.iana===y&&T.label.toLowerCase()===P.toLowerCase())){e.showToast(e.t("dialogs.toast_dup_world_clock"),!0);return}e.worldClockNewLabel="",e.worldClockNewZone="",o&&(o.value=""),p&&(p.value=""),e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`),g([...l,{label:P,iana:y}],"btn-world_clock_add")},R=e.entity.getPref("time_format"),j=e.entity.getPrefSpec("time_format"),M=R?.options&&R.options.length>0?R.options:j?.options||[],W=R?.value??b.time_format,t=W!=null&&String(W).trim()!==""?String(W):Z(e.hass);return c`<div class="settings-list">
    ${M.length>0?I({id:"cfg-modal-time_format",label:e.tPrefLabel("time_format"),description:e.t("dev_interface.time_format_desc"),value:M.includes(t)?t:M[0],rawOptions:M.map(a=>({value:a,label:e.tPrefOption("time_format",a)})),onChange:a=>e.entity.stageDeviceSetting("time_format",a,"cfg-modal-time_format")}):$}
    ${E({id:"time-local-clock-label",label:e.t("dialogs.local_clock_label"),forId:"cfg-modal-local_clock_label",description:e.t("dialogs.local_clock_desc"),control:c`<input
        type="text"
        id="cfg-modal-local_clock_label"
        maxlength=${String(V.clock_label_max_bytes)}
        enterkeyhint="done"
        placeholder=${e.t("dialogs.optional_label_placeholder")}
        .value=${q(r)}
        @input=${a=>{let o=O(a.currentTarget.value,V.clock_label_max_bytes,!1);e.entity.stageDeviceSetting("local_clock_label",o,"cfg-modal-local_clock_label",we)}}
        @change=${a=>{let o=a.currentTarget,p=O(o.value);o.value=p,e.entity.stageDeviceSetting("local_clock_label",p,"cfg-modal-local_clock_label")}}
        @keydown=${a=>{if(!U(a))return;a.preventDefault();let o=a.currentTarget,p=O(o.value);o.value=p,e.entity.stageDeviceSetting("local_clock_label",p,"cfg-modal-local_clock_label"),e.entity.flushAllPendingSettings()}}
      />`})}
    ${K({id:"cfg-modal-show_utc_clock",label:e.t("dialogs.show_utc_label"),description:e.t("dialogs.show_utc_desc"),checked:C,onChange:a=>{e.entity.stageDeviceSetting("show_utc_clock",a,"cfg-modal-show_utc_clock")}})}
    ${E({id:"time-world-clocks",label:e.t("dialogs.world_clocks_label"),description:e.t("dialogs.world_clocks_desc"),stacked:!0,control:c`<div class="stack">
        ${l.length>0?fe({id:"world-clocks-list",ariaLabel:e.t("dialogs.world_clocks_aria"),items:l,getKey:(a,o)=>e.worldClockRowKeys[o]||`wc-row-${o}`,getLabel:a=>a.label,onReorder:L,overlay:e.localeOverlay,renderContent:(a,o)=>{let p=`cfg-world_clock_${o+1}_label`,P=`cfg-world_clock_${o+1}_zone`;return c`<div class="list-row-main">
                  <div class="stacked-field">
                    <label for=${p}>
                      ${e.t("dialogs.world_clock_city_label",{index:o+1})}
                    </label>
                    <input
                      type="text"
                      id=${p}
                      maxlength=${String(V.clock_label_max_bytes)}
                      enterkeyhint="done"
                      placeholder=${e.t("dialogs.city_label_placeholder")}
                      .value=${q(a.label)}
                      @input=${y=>{let S=O(y.currentTarget.value,V.clock_label_max_bytes,!1);S.trim()&&k(o,{label:S},p,we,!1)}}
                      @change=${y=>{let S=y.currentTarget,T=O(S.value);if(!T){S.value=a.label,e.showToast(e.t("dialogs.toast_city_empty"),!0);return}S.value=T,k(o,{label:T},p)}}
                      @keydown=${y=>{if(!U(y))return;y.preventDefault();let S=y.currentTarget,T=O(S.value);if(!T){S.value=a.label,e.showToast(e.t("dialogs.toast_city_empty"),!0);return}S.value=T,k(o,{label:T},p),e.entity.flushAllPendingSettings()}}
                    />
                  </div>
                  <div class="stacked-field">
                    <label for=${P}>
                      ${e.t("dialogs.world_clock_zone_label",{index:o+1})}
                    </label>
                    <select
                      id=${P}
                      .value=${H(a.iana)}
                      @change=${y=>k(o,{iana:y.currentTarget.value},P)}
                    >
                      ${_(a.iana)}
                    </select>
                  </div>
                </div>`},renderActions:(a,o)=>ge(e.t("action.remove_item",{item:`${a.label} (${a.iana})`}),()=>v(o))}):$}
        <div class="list-row">
          <div class="list-row-main">
            <div class="stacked-field">
              <label for="cfg-world_clock_new_label">
                ${e.t("dialogs.new_city_label")}
              </label>
              <input
                type="text"
                id="cfg-world_clock_new_label"
                maxlength=${String(V.clock_label_max_bytes)}
                enterkeyhint="done"
                placeholder=${e.t("dialogs.city_label_placeholder")}
                ?disabled=${s}
                .value=${q(e.worldClockNewLabel)}
                @input=${a=>{e.worldClockNewLabel=a.currentTarget.value,e.host.requestUpdate()}}
                @keydown=${a=>{U(a)&&(a.preventDefault(),w())}}
              />
            </div>
            <div class="stacked-field">
              <label for="cfg-world_clocks_add">${e.t("dialogs.add_time_zone")}</label>
              <select
                id="cfg-world_clocks_add"
                ?disabled=${s}
                .value=${H(e.worldClockNewZone)}
                @change=${a=>{e.worldClockNewZone=a.currentTarget.value,e.host.requestUpdate()}}
              >
                <option value="" .selected=${H(!e.worldClockNewZone)}>
                  ${s?e.t("dialogs.max_world_clocks"):e.t("dialogs.select_tz_placeholder")}
                </option>
                ${s?$:_(e.worldClockNewZone)}
              </select>
            </div>
          </div>
          <button
            type="button"
            id="btn-world_clock_add"
            ?disabled=${!e.can("devices.write")||s}
            @click=${()=>w()}
            class="btn btn-primary"
          >
            ${e.t("action.add")}
          </button>
        </div>
      </div>`})}
  </div>`}var B="idle";function he(e){return B==="ready"?"ready":B==="loading"?"loading":B==="error"?"error":(B="loading",import("./latter-studio-chunk-latter-pinned-grid-editor-UFHOTYJM.js").then(()=>{B="ready",e.host.requestUpdate()}).catch(()=>{B="error",e.host.requestUpdate()}),"loading")}function z(e,n,b){let u=e.filter(i=>be(i,b)),d=new Map(u.map(i=>[i.token,i])),h=new Set,r=[];for(let i of n){let C=d.get(i);!C||h.has(i)||(h.add(i),r.push({token:i,label:C.label,enabled:!0}))}for(let i of u)h.has(i.token)||r.push({token:i.token,label:i.label,enabled:!1});return r}function F(e,n,b){let u=e.entity.getPref(n),d=e.entity.getPrefSpec(n);return u?.options&&u.options.length>0?u.options:d?.options||[]}function le(e,n,b){let u=e.entity.getPref(n),d=e.state?.config?.[n],h=e.entity.getPrefSpec(n),r=u?.value??d,i=n==="time_format"?Z(e.hass):h?.default??"",C=r!=null&&String(r).trim()!==""?String(r):String(i);return b.length>0&&!b.includes(C)?b[0]??C:C}function A(e,n,b,u,d){let h=F(e,n,u);if(h.length===0)return $;let r=le(e,n,h);return I({id:b||void 0,label:e.tPrefLabel(n),description:d,value:r,rawOptions:h.map(i=>({value:i,label:e.tPrefOption(n,i)})),onChange:i=>e.entity.stageDeviceSetting(n,i,b||void 0)})}function Ce(e){let n=e.appConfigModal.app;if(!n)return $;let b=e.state,u=b?.config||{},d=b?.capabilities,h=e.t(se[n]),r,i=$,C=!0;if(n==="pinned"){C=!1;let f=he(e);f==="error"?r=c`<div role="alert" class="alert alert-error">
        <div class="alert-body">
          <span>${e.t("shell.chunk_load_failed")}</span>
        </div>
        <div class="alert-actions">
          <button
            type="button"
            class="btn btn-secondary btn-compact"
            @click=${()=>{B="idle",he(e),e.host.requestUpdate()}}
          >
            ${e.t("shell.retry")}
          </button>
        </div>
      </div>`:f==="loading"?r=c`<div class="loading-state" role="status">${e.t("shell.loading_view")}</div>`:r=c`<latter-pinned-grid-editor .store=${e}></latter-pinned-grid-editor>`}else if(n==="home_hub"){let f=e.entity.getEnabledHomeCategories(),l=z(oe,f,d),s=e.entity.getSystemBroadcastSpeakers(),_=e.entity.getBroadcastSpeakers(),g=new Map((b?.catalog?.ma_speakers||[]).map(m=>[m.id,m])),k=m=>Q(g.get(m)?.name,m),L=new Set(_),v=[..._.map(m=>({token:m,label:k(m),enabled:!0})),...s.filter(m=>!L.has(m)).map(m=>({token:m,label:k(m),enabled:!1}))];r=c`<div class="settings-list">
      ${E({label:e.t("dialogs.home_cats_label"),description:e.t("dialogs.home_cats_desc"),stacked:!0,control:D({id:"home-categories-pills",ariaLabel:e.t("dialogs.home_cats_label"),items:l,onToggle:(m,w)=>e.entity.toggleHomeCategoryToken(m,w),onReorder:(m,w)=>e.entity.reorderHomeCategories(m,w),overlay:e.localeOverlay})})}
      ${E({id:"home-broadcast-speakers-row",label:e.t("dialogs.broadcast_speakers_label"),description:e.t("dialogs.broadcast_speakers_desc"),stacked:!0,control:s.length>0?D({id:"broadcast-speakers-pills",ariaLabel:e.t("dialogs.broadcast_speakers_label"),items:v,onToggle:(m,w)=>e.entity.toggleBroadcastSpeaker(m,w),onReorder:(m,w)=>e.entity.reorderBroadcastSpeakers(m,w),overlay:e.localeOverlay}):c`<p class="empty-state">
                ${e.t("dialogs.broadcast_speakers_empty_system")}
              </p>`})}
      ${A(e,"nav_bar_overflow","cfg-modal-hh-nav_bar_overflow",d,e.t("dialogs.nav_bar_overflow_desc"))}
    </div>`,i=c`<button
      type="button"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-whole-home")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(n==="cameras"){let f=e.entity.getSystemCameraEntities(),l=e.entity.getVisibleCameras(),s=e.entity.getCarouselCameras(),_=new Map((b?.catalog?.cameras||[]).map(t=>[t.id,t])),g=b?.system_config?.camera_configs||{},k=t=>String(g[t]?.label||"").trim()||Q(_.get(t)?.name,t),L=new Set(l),v=[...l.map(t=>({token:t,label:k(t),enabled:!0})),...f.filter(t=>!L.has(t)).map(t=>({token:t,label:k(t),enabled:!1}))],m=new Set(s),w=[...s.map(t=>({token:t,label:k(t),enabled:!0})),...l.filter(t=>!m.has(t)).map(t=>({token:t,label:k(t),enabled:!1}))],R=e.entity.getPinnedCamera(),j=R?k(R):"",M=F(e,"camera_default_view",d),W=le(e,"camera_default_view",M);r=c`<div class="settings-list">
      ${f.length>0?I({id:"cfg-modal-camera_pinned_entity",label:e.t("dialogs.camera_pinned_label"),description:e.t("dialogs.camera_pinned_desc"),value:R,rawOptions:[{value:"",label:e.t("dialogs.camera_pinned_none")},...l.map(t=>({value:t,label:k(t)}))],onChange:t=>e.entity.setPinnedCamera(t)}):$}
      ${M.length>0?I({id:"cfg-modal-camera_default_view",label:e.tPrefLabel("camera_default_view"),description:e.t("dialogs.camera_default_view_desc"),value:W==="pinned"&&!R?"grid":W,rawOptions:M.map(t=>({value:t,disabled:t==="pinned"&&!R,label:t==="pinned"&&R?e.t("dialogs.camera_default_pinned_option",{camera:j}):e.tPrefOption("camera_default_view",t)})),onChange:t=>e.entity.stageDeviceSetting("camera_default_view",t,"cfg-modal-camera_default_view")}):$}
      ${A(e,"camera_framing","cfg-modal-camera_framing",d,e.t("dialogs.camera_framing_desc"))}
      ${A(e,"camera_carousel_interval","cfg-modal-camera_carousel_interval",d,e.t("dialogs.camera_carousel_interval_desc"))}
      ${A(e,"camera_stream_mode","cfg-modal-camera_stream_mode",d,e.t("dialogs.camera_stream_mode_desc"))}
      ${A(e,"camera_hud_timeout","cfg-modal-camera_hud_timeout",d,e.t("dialogs.camera_hud_timeout_desc"))}
      ${d?.hw_jpeg===!0?A(e,"camera_doorbell_popup","cfg-modal-camera_doorbell_popup",d,e.t("dialogs.camera_doorbell_popup_desc")):$}
      ${E({id:"camera-visible-row",label:e.t("dialogs.camera_visible_label"),description:e.t("dialogs.camera_visible_desc"),stacked:!0,control:f.length>0?D({id:"camera-visible-pills",ariaLabel:e.t("dialogs.camera_visible_label"),items:v,onToggle:(t,a)=>e.entity.toggleVisibleCamera(t,a),onReorder:(t,a)=>e.entity.reorderVisibleCameras(t,a),overlay:e.localeOverlay}):c`<p class="empty-state">${e.t("dialogs.cameras_empty_system")}</p>`})}
      ${f.length>0?E({id:"camera-carousel-row",label:e.t("dialogs.camera_carousel_label"),description:e.t("dialogs.camera_carousel_desc"),stacked:!0,control:D({id:"camera-carousel-pills",ariaLabel:e.t("dialogs.camera_carousel_label"),items:w,onToggle:(t,a)=>e.entity.toggleCarouselCamera(t,a),onReorder:(t,a)=>e.entity.reorderCarouselCameras(t,a),overlay:e.localeOverlay})}):$}
    </div>`,i=c`<button
      type="button"
      id="btn-cameras-open-shared"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-cameras-doorbell")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(n==="area"){let f=e.entity.getEnabledAreaCategories(),l=z(te,f,d);r=c`<div class="settings-list">
      ${E({label:e.t("dialogs.area_cats_label"),description:e.t("dialogs.area_cats_desc"),stacked:!0,control:D({id:"area-categories-pills",ariaLabel:e.t("dialogs.area_cats_label"),items:l,onToggle:(s,_)=>e.entity.toggleAreaCategoryToken(s,_),onReorder:(s,_)=>e.entity.reorderAreaCategories(s,_),overlay:e.localeOverlay})})}
      ${A(e,"nav_bar_overflow","cfg-modal-nav_bar_overflow",d,e.t("dialogs.nav_bar_overflow_desc"))}
    </div>`,i=c`<button
      type="button"
      id="btn-area-open-pinned"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-area-pinned")}}
      class="btn btn-text"
    >
      ${e.t("dialogs.manage_area_pinned")}
    </button>`}else if(n==="music")r=c`<div class="settings-list">
      ${["music_default_tab","album_art_style","music_overlay_style","music_auto_open","album_sort_order","artist_album_sort_order","podcast_sort_order"].map(l=>A(e,l,`cfg-modal-${l}`,d,l==="music_auto_open"?e.t("dialogs.music_auto_open_desc"):l==="music_default_tab"?e.t("dialogs.music_default_tab_desc"):l==="album_art_style"?e.t("dialogs.music_album_art_style_desc"):l==="music_overlay_style"?e.t("dialogs.music_overlay_style_desc"):void 0))}
    </div>`,i=c`<button
      type="button"
      id="btn-music-open-audio"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openDeviceSection("audio_voice","card-music-playback")}}
      class="btn btn-text"
    >
      ${e.t("dialogs.configure_music_speaker")}
    </button>`;else if(n==="remote"){let f=b?.system_config?.remote_groups||[],l=(b?.system_devices||[]).find(g=>g.subentry_id===e.activeSubentryId),s=String(u.device_remote_group||l?.device_remote_group||"area_auto").trim()||"area_auto",_=[{value:"area_auto",label:e.t("dialogs.remote_follow_area")},...f.map(g=>({value:`group:${g.id}`,label:e.t("dialogs.remote_group_option",{name:g.name})})),{value:"all",label:e.t("dialogs.remote_all_system")}];if(!_.some(g=>g.value===s)){let g=s.startsWith("group:")?s.slice(6):s;_.push({value:s,label:e.t("dialogs.remote_missing_group",{id:g})})}r=c`<div class="settings-list">
      ${I({id:"cfg-modal-device_remote_group",label:e.t("dialogs.remote_group_label"),description:e.t("dialogs.remote_group_desc"),value:s,rawOptions:_,onChange:g=>e.entity.stageDeviceSetting("device_remote_group",g,"cfg-modal-device_remote_group")})}
    </div>`,i=c`<button
      type="button"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("remotes","card-remote-groups")}}
      class="btn btn-text"
    >
      ${e.t("dialogs.manage_remote_groups")}
    </button>`}else if(n==="weather"){let l=e.entity.getPref("weather_app_background")?.value??u.weather_app_background,s=N(l,!0);r=c`<div class="settings-list">
      ${K({id:"cfg-modal-weather_app_background",label:e.t("dialogs.weather_bg_label"),description:e.t("dialogs.weather_bg_desc"),checked:s,onChange:_=>e.entity.stageDeviceSetting("weather_app_background",_,"cfg-modal-weather_app_background")})}
    </div>`,i=c`<button
      type="button"
      id="btn-weather-open-shared"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-whole-home")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(n==="time")C=!1,r=ke(e);else if(n==="clock"){let l=e.entity.getPref("show_clock_seconds")?.value??u.show_clock_seconds,s=N(l,!0),_=e.entity.getPref("clock_show_weather")?.value??u.clock_show_weather,g=N(_,!0),k=e.entity.getPref("clock_show_alarm")?.value??u.clock_show_alarm,L=N(k,!0);r=c`<div class="settings-list">
      ${A(e,"clock_face","cfg-modal-clock_face",d)}
      ${A(e,"time_format","cfg-modal-time_format",d)}
      ${K({id:"cfg-modal-show_clock_seconds",label:e.tPrefLabel("show_clock_seconds"),description:e.t("dialogs.show_clock_seconds_desc"),checked:s,onChange:v=>e.entity.stageDeviceSetting("show_clock_seconds",v,"cfg-modal-show_clock_seconds")})}
      ${K({id:"cfg-modal-clock_show_weather",label:e.tPrefLabel("clock_show_weather"),description:e.t("dialogs.clock_show_weather_desc"),checked:g,onChange:v=>e.entity.stageDeviceSetting("clock_show_weather",v,"cfg-modal-clock_show_weather")})}
      ${K({id:"cfg-modal-clock_show_alarm",label:e.tPrefLabel("clock_show_alarm"),description:e.t("dialogs.clock_show_alarm_desc"),checked:L,onChange:v=>e.entity.stageDeviceSetting("clock_show_alarm",v,"cfg-modal-clock_show_alarm")})}
    </div>`}else if(n==="calendar"){let f=F(e,"calendar_lookahead_days",d),l=f.length>0?f:de,s=le(e,"calendar_lookahead_days",l),_=F(e,"calendar_week_start",d),g=_.length>0?_:re,L=e.entity.getPref("calendar_week_start")?.value??u.calendar_week_start,v=L!=null&&String(L).trim()!==""?String(L):_e(e.hass),m=g.includes(v)?v:g[0]||"sunday";r=c`<div class="settings-list">
      ${A(e,"calendar_default_tab","cfg-modal-calendar_default_tab",d,e.t("dialogs.calendar_default_tab_desc"))}
      ${I({id:"cfg-modal-calendar_lookahead_days",label:e.t("dialogs.calendar_lookahead_label"),description:e.t("dialogs.calendar_lookahead_desc"),value:s,rawOptions:l.map(w=>({value:w,label:e.tPrefOption("calendar_lookahead_days",w)})),onChange:w=>e.entity.stageDeviceSetting("calendar_lookahead_days",w,"cfg-modal-calendar_lookahead_days")})}
      ${I({id:"cfg-modal-calendar_week_start",label:e.t("dialogs.calendar_week_start_label"),description:e.t("dialogs.calendar_week_start_desc"),value:m,rawOptions:g.map(w=>({value:w,label:e.tPrefOption("calendar_week_start",w)})),onChange:w=>e.entity.stageDeviceSetting("calendar_week_start",w,"cfg-modal-calendar_week_start")})}
    </div>`,i=c`<button
      type="button"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-calendars")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(n==="tools"){let f=e.can("devices.write"),l=e.entity.getEnabledToolsItems(),s=z(ne,l,d).map(_=>f?_:{..._,disabled:!0});r=c`<div class="settings-list">
      ${E({label:e.t("dialogs.tools_label"),description:e.t("dialogs.tools_desc"),stacked:!0,control:D({id:"tools-items-pills",ariaLabel:e.t("dialogs.tools_label"),items:s,onToggle:(_,g)=>e.entity.toggleToolItemToken(_,g),onReorder:f?(_,g)=>e.entity.reorderToolsItems(_,g):void 0,overlay:e.localeOverlay})})}
    </div>`}else{let f=e.can("devices.write"),l=ue({required_cap:"games"},b?.live,e.localeOverlay),s=!f||!l.supported,_=e.entity.getEnabledGamesItems(),g=z(ie,_,d).map(v=>s?{...v,disabled:!0}:v),k=e.t("dialogs.games_desc"),L=l.hint?`${k} (${l.hint})`:k;r=c`<div class="settings-list">
      ${E({label:e.t("dialogs.games_label"),description:L,stacked:!0,control:D({id:"games-items-pills",ariaLabel:e.t("dialogs.games_label"),items:g,onToggle:(v,m)=>e.entity.toggleGameItemToken(v,m),onReorder:s?void 0:(v,m)=>e.entity.reorderGamesItems(v,m),overlay:e.localeOverlay})})}
    </div>`}return c`<div class="dialog-body">
    <h1 id="latter-app-config-title" class="dialog-title">${h}</h1>
    ${e.modalError?c`<div role="alert" class="alert alert-error">
          <div class="alert-body"><span>${e.modalError}</span></div>
        </div>`:$}
    ${r}
    <div class="dialog-actions">
      ${i}
      <button
        type="button"
        id="app-config-done-btn"
        @click=${()=>{n==="time"&&ve(e),e.entity.closeAppConfigModal()}}
        class="btn ${C?"btn-primary":"btn-secondary"}"
      >
        ${e.t("action.done")}
      </button>
    </div>
  </div>`}function He(e){let n=()=>{e.appConfigModal.open&&e.entity.closeAppConfigModal()},b=h=>{me(h)||n()},u=pe(n),d=e.appConfigModal.open&&e.appConfigModal.app==="pinned";return c`<dialog
    id="latter-app-config-modal"
    aria-labelledby="latter-app-config-title"
    closedby="any"
    @cancel=${u.onCancel}
    @close=${b}
    @pointerdown=${u.onPointerDown}
    @click=${u.onClick}
    class="studio-dialog ${d?"grid-editor-dialog":"shortcut-dialog"}"
  >
    ${e.appConfigModal.open?c`${Ce(e)}
          <div
            data-dialog-live-polite
            role="status"
            aria-live="polite"
            aria-atomic="true"
            class="sr-only"
          ></div>`:$}
  </dialog>`}export{z as buildOrderedPillItems,He as renderAppConfigDialog,Ce as renderAppConfigModalBody};
