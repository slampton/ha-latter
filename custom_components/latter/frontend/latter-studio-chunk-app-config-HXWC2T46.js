// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as x,b as A,c as Q,d as ee}from"./latter-studio-chunk-chunk-UWJATESO.js";import{m as we,n as M}from"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{c as E,d as D,e as K}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import"./latter-studio-chunk-chunk-QZFC6OT2.js";import{l as be,m as fe}from"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as s,d as S,i as H,j as q,q as me,r as U,t as ue,u as pe}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{$ as de,Ba as re,Ca as _e,G as ce,Ia as J,Wa as V,Xa as ge,b as B,j as le,k as te,l as oe,m as ne,ma as se,na as Y,r as ie,ya as Z}from"./latter-studio-chunk-chunk-PO635SOY.js";var ve=600;function ke(e){let i=e.state?.config||{},b=e.entity.getPref("world_clocks"),u=Q(b?.value??i.world_clocks??"");if(u.length>=Y)return!1;let r=e.host?.renderRoot??null,k=r?.getElementById("cfg-world_clock_new_label"),_=r?.getElementById("cfg-world_clocks_add"),c=A(k?.value??e.worldClockNewLabel),h=(_?.value??e.worldClockNewZone).trim();return!c||!x(h)||u.some(l=>l.iana===h&&l.label.toLowerCase()===c.toLowerCase())?!1:(e.worldClockNewLabel="",e.worldClockNewZone="",k&&(k.value=""),_&&(_.value=""),e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`),e.entity.stageDeviceSetting("world_clocks",ee([...u,{label:c,iana:h}])),!0)}function ye(e){let b=e.state?.config||{},u=ie,r=new Set(u.map(a=>a.iana)),k=e.entity.getPref("local_clock_label"),_=A(k?.value??b.local_clock_label??""),c=e.entity.getPref("show_utc_clock"),h=c?!!c.value:!!b.show_utc_clock,f=e.entity.getPref("world_clocks"),l=Q(f?.value??b.world_clocks??""),d=l.length>=Y;for(;e.worldClockRowKeys.length<l.length;)e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`);e.worldClockRowKeys.length>l.length&&(e.worldClockRowKeys.length=l.length);let g=a=>{let o=a&&!r.has(a)?s`<option value=${a} .selected=${H(!0)}>${a}</option>`:S;return s`${o}${u.map(m=>s`<option value=${m.iana} .selected=${H(m.iana===a)}>${m.label}</option>`)}`},p=(a,o,m)=>{e.entity.stageDeviceSetting("world_clocks",ee(a),o,m)},w=(a,o,m,P,y=!0)=>{if(a<0||a>=l.length)return;let C=l[a];if(!C)return;let $=(o.iana??C.iana).trim();if(!x($))return;let j=o.label!==void 0?A(o.label,32,y):C.label;if(!j.trim()||l.some((G,X)=>X!==a&&G.iana===$&&G.label.toLowerCase()===j.trim().toLowerCase()))return;let Se=l.map((G,X)=>X===a?{label:j.trim(),iana:$}:{...G});p(Se,m,P)},L=(a,o)=>{if(a<0||o<0||a>=l.length||o>=l.length||a===o)return;let m=[...l],[P]=m.splice(a,1);if(P){if(m.splice(o,0,P),e.worldClockRowKeys.length===l.length){let[y]=e.worldClockRowKeys.splice(a,1);y!==void 0&&e.worldClockRowKeys.splice(o,0,y)}p(m)}},v=a=>{a>=0&&a<e.worldClockRowKeys.length&&e.worldClockRowKeys.splice(a,1),p(l.filter((o,m)=>m!==a))},n=()=>e.host?.renderRoot??null,T=()=>{if(d)return;let a=n(),o=a?.getElementById("cfg-world_clock_new_label"),m=a?.getElementById("cfg-world_clocks_add"),P=A(o?.value??e.worldClockNewLabel),y=(m?.value??e.worldClockNewZone).trim();if(!P){e.showToast(e.t("dialogs.toast_enter_city"),!0),o?.focus();return}if(!x(y)){e.showToast(e.t("dialogs.toast_select_tz"),!0),m?.focus();return}if(l.some($=>$.iana===y&&$.label.toLowerCase()===P.toLowerCase())){e.showToast(e.t("dialogs.toast_dup_world_clock"),!0);return}e.worldClockNewLabel="",e.worldClockNewZone="",o&&(o.value=""),m&&(m.value=""),e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`),p([...l,{label:P,iana:y}],"btn-world_clock_add")},R=e.entity.getPref("time_format"),F=e.entity.getPrefSpec("time_format"),I=R?.options&&R.options.length>0?R.options:F?.options||[],W=R?.value??b.time_format,t=W!=null&&String(W).trim()!==""?String(W):Z(e.hass);return s`<div class="settings-list">
    ${I.length>0?D({id:"cfg-modal-time_format",label:e.tPrefLabel("time_format"),description:e.t("dev_interface.time_format_desc"),value:I.includes(t)?t:I[0],rawOptions:I.map(a=>({value:a,label:e.tPrefOption("time_format",a)})),onChange:a=>e.entity.stageDeviceSetting("time_format",a,"cfg-modal-time_format")}):S}
    ${E({id:"time-local-clock-label",label:e.t("dialogs.local_clock_label"),forId:"cfg-modal-local_clock_label",description:e.t("dialogs.local_clock_desc"),control:s`<input
        type="text"
        id="cfg-modal-local_clock_label"
        maxlength=${String(B.clock_label_max_bytes)}
        enterkeyhint="done"
        placeholder=${e.t("dialogs.optional_label_placeholder")}
        .value=${q(_)}
        @input=${a=>{let o=A(a.currentTarget.value,B.clock_label_max_bytes,!1);e.entity.stageDeviceSetting("local_clock_label",o,"cfg-modal-local_clock_label",ve)}}
        @change=${a=>{let o=a.currentTarget,m=A(o.value);o.value=m,e.entity.stageDeviceSetting("local_clock_label",m,"cfg-modal-local_clock_label")}}
        @keydown=${a=>{if(!U(a))return;a.preventDefault();let o=a.currentTarget,m=A(o.value);o.value=m,e.entity.stageDeviceSetting("local_clock_label",m,"cfg-modal-local_clock_label"),e.entity.flushAllPendingSettings()}}
      />`})}
    ${K({id:"cfg-modal-show_utc_clock",label:e.t("dialogs.show_utc_label"),description:e.t("dialogs.show_utc_desc"),checked:h,onChange:a=>{e.entity.stageDeviceSetting("show_utc_clock",a,"cfg-modal-show_utc_clock")}})}
    ${E({id:"time-world-clocks",label:e.t("dialogs.world_clocks_label"),description:e.t("dialogs.world_clocks_desc"),stacked:!0,control:s`<div class="stack">
        ${l.length>0?we({id:"world-clocks-list",ariaLabel:e.t("dialogs.world_clocks_aria"),items:l,getKey:(a,o)=>e.worldClockRowKeys[o]||`wc-row-${o}`,getLabel:a=>a.label,onReorder:L,overlay:e.localeOverlay,renderContent:(a,o)=>{let m=`cfg-world_clock_${o+1}_label`,P=`cfg-world_clock_${o+1}_zone`;return s`<div class="list-row-main">
                  <div class="stacked-field">
                    <label for=${m}>
                      ${e.t("dialogs.world_clock_city_label",{index:o+1})}
                    </label>
                    <input
                      type="text"
                      id=${m}
                      maxlength=${String(B.clock_label_max_bytes)}
                      enterkeyhint="done"
                      placeholder=${e.t("dialogs.city_label_placeholder")}
                      .value=${q(a.label)}
                      @input=${y=>{let C=A(y.currentTarget.value,B.clock_label_max_bytes,!1);C.trim()&&w(o,{label:C},m,ve,!1)}}
                      @change=${y=>{let C=y.currentTarget,$=A(C.value);if(!$){C.value=a.label,e.showToast(e.t("dialogs.toast_city_empty"),!0);return}C.value=$,w(o,{label:$},m)}}
                      @keydown=${y=>{if(!U(y))return;y.preventDefault();let C=y.currentTarget,$=A(C.value);if(!$){C.value=a.label,e.showToast(e.t("dialogs.toast_city_empty"),!0);return}C.value=$,w(o,{label:$},m),e.entity.flushAllPendingSettings()}}
                    />
                  </div>
                  <div class="stacked-field">
                    <label for=${P}>
                      ${e.t("dialogs.world_clock_zone_label",{index:o+1})}
                    </label>
                    <select
                      id=${P}
                      .value=${H(a.iana)}
                      @change=${y=>w(o,{iana:y.currentTarget.value},P)}
                    >
                      ${g(a.iana)}
                    </select>
                  </div>
                </div>`},renderActions:(a,o)=>me(e.t("action.remove_item",{item:`${a.label} (${a.iana})`}),()=>v(o))}):S}
        <div class="list-row">
          <div class="list-row-main">
            <div class="stacked-field">
              <label for="cfg-world_clock_new_label">
                ${e.t("dialogs.new_city_label")}
              </label>
              <input
                type="text"
                id="cfg-world_clock_new_label"
                maxlength=${String(B.clock_label_max_bytes)}
                enterkeyhint="done"
                placeholder=${e.t("dialogs.city_label_placeholder")}
                ?disabled=${d}
                .value=${q(e.worldClockNewLabel)}
                @input=${a=>{e.worldClockNewLabel=a.currentTarget.value,e.host.requestUpdate()}}
                @keydown=${a=>{U(a)&&(a.preventDefault(),T())}}
              />
            </div>
            <div class="stacked-field">
              <label for="cfg-world_clocks_add">${e.t("dialogs.add_time_zone")}</label>
              <select
                id="cfg-world_clocks_add"
                ?disabled=${d}
                .value=${H(e.worldClockNewZone)}
                @change=${a=>{e.worldClockNewZone=a.currentTarget.value,e.host.requestUpdate()}}
              >
                <option value="" .selected=${H(!e.worldClockNewZone)}>
                  ${d?e.t("dialogs.max_world_clocks"):e.t("dialogs.select_tz_placeholder")}
                </option>
                ${d?S:g(e.worldClockNewZone)}
              </select>
            </div>
          </div>
          <button
            type="button"
            id="btn-world_clock_add"
            ?disabled=${!e.can("devices.write")||d}
            @click=${()=>T()}
            class="btn btn-primary"
          >
            ${e.t("action.add")}
          </button>
        </div>
      </div>`})}
  </div>`}var N="idle";function he(e){return N==="ready"?"ready":N==="loading"?"loading":N==="error"?"error":(N="loading",import("./latter-studio-chunk-latter-pinned-grid-editor-AQ2GOFON.js").then(()=>{N="ready",e.host.requestUpdate()}).catch(()=>{N="error",e.host.requestUpdate()}),"loading")}function z(e,i,b){let u=e.filter(c=>fe(c,b)),r=new Map(u.map(c=>[c.token,c])),k=new Set,_=[];for(let c of i){let h=r.get(c);!h||k.has(c)||(k.add(c),_.push({token:c,label:h.label,enabled:!0}))}for(let c of u)k.has(c.token)||_.push({token:c.token,label:c.label,enabled:!1});return _}function ae(e,i,b){let u=e.entity.getPref(i),r=e.entity.getPrefSpec(i);return u?.options&&u.options.length>0?u.options:r?.options||[]}function Ce(e,i,b){let u=e.entity.getPref(i),r=e.state?.config?.[i],k=e.entity.getPrefSpec(i),_=u?.value??r,c=i==="time_format"?Z(e.hass):k?.default??"",h=_!=null&&String(_).trim()!==""?String(_):String(c);return b.length>0&&!b.includes(h)?b[0]??h:h}function O(e,i,b,u,r){let k=ae(e,i,u);if(k.length===0)return S;let _=Ce(e,i,k);return D({id:b||void 0,label:e.tPrefLabel(i),description:r,value:_,rawOptions:k.map(c=>({value:c,label:e.tPrefOption(i,c)})),onChange:c=>e.entity.stageDeviceSetting(i,c,b||void 0)})}function $e(e){let i=e.appConfigModal.app;if(!i)return S;let b=e.state,u=b?.config||{},r=b?.capabilities,k=e.t(de[i]),_,c=S,h=!0;if(i==="pinned"){h=!1;let f=he(e);f==="error"?_=s`<div role="alert" class="alert alert-error">
        <div class="alert-body">
          <span>${e.t("shell.chunk_load_failed")}</span>
        </div>
        <div class="alert-actions">
          <button
            type="button"
            class="btn btn-secondary btn-compact"
            @click=${()=>{N="idle",he(e),e.host.requestUpdate()}}
          >
            ${e.t("shell.retry")}
          </button>
        </div>
      </div>`:f==="loading"?_=s`<div class="loading-state" role="status">${e.t("shell.loading_view")}</div>`:_=s`<latter-pinned-grid-editor .store=${e}></latter-pinned-grid-editor>`}else if(i==="home_hub"){let f=e.entity.getEnabledHomeCategories(),l=z(te,f,r),d=e.entity.getSystemBroadcastSpeakers(),g=e.entity.getBroadcastSpeakers(),p=new Map((b?.catalog?.ma_speakers||[]).map(n=>[n.id,n])),w=n=>J(p.get(n)?.name,n),L=new Set(g),v=[...g.map(n=>({token:n,label:w(n),enabled:!0})),...d.filter(n=>!L.has(n)).map(n=>({token:n,label:w(n),enabled:!1}))];_=s`<div class="settings-list">
      ${E({label:e.t("dialogs.home_cats_label"),description:e.t("dialogs.home_cats_desc"),stacked:!0,control:M({id:"home-categories-pills",ariaLabel:e.t("dialogs.home_cats_label"),items:l,onToggle:(n,T)=>e.entity.toggleHomeCategoryToken(n,T),onReorder:(n,T)=>e.entity.reorderHomeCategories(n,T),overlay:e.localeOverlay})})}
      ${E({id:"home-broadcast-speakers-row",label:e.t("dialogs.broadcast_speakers_label"),description:e.t("dialogs.broadcast_speakers_desc"),stacked:!0,control:d.length>0?M({id:"broadcast-speakers-pills",ariaLabel:e.t("dialogs.broadcast_speakers_label"),items:v,onToggle:(n,T)=>e.entity.toggleBroadcastSpeaker(n,T),onReorder:(n,T)=>e.entity.reorderBroadcastSpeakers(n,T),overlay:e.localeOverlay}):s`<p class="empty-state">
                ${e.t("dialogs.broadcast_speakers_empty_system")}
              </p>`})}
      ${O(e,"nav_bar_overflow","cfg-modal-hh-nav_bar_overflow",r,e.t("dialogs.nav_bar_overflow_desc"))}
    </div>`,c=s`<button
      type="button"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-whole-home")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(i==="cameras"){let f=e.entity.getSystemCameraEntities(),l=e.entity.getVisibleCameras(),d=e.entity.getCarouselCameras(),g=new Map((b?.catalog?.cameras||[]).map(t=>[t.id,t])),p=b?.system_config?.camera_configs||{},w=t=>String(p[t]?.label||"").trim()||J(g.get(t)?.name,t),L=new Set(l),v=[...l.map(t=>({token:t,label:w(t),enabled:!0})),...f.filter(t=>!L.has(t)).map(t=>({token:t,label:w(t),enabled:!1}))],n=new Set(d),T=[...d.map(t=>({token:t,label:w(t),enabled:!0})),...l.filter(t=>!n.has(t)).map(t=>({token:t,label:w(t),enabled:!1}))],R=e.entity.getPinnedCamera(),F=R?w(R):"",I=ae(e,"camera_default_view",r),W=Ce(e,"camera_default_view",I);_=s`<div class="settings-list">
      ${f.length>0?D({id:"cfg-modal-camera_pinned_entity",label:e.t("dialogs.camera_pinned_label"),description:e.t("dialogs.camera_pinned_desc"),value:R,rawOptions:[{value:"",label:e.t("dialogs.camera_pinned_none")},...l.map(t=>({value:t,label:w(t)}))],onChange:t=>e.entity.setPinnedCamera(t)}):S}
      ${I.length>0?D({id:"cfg-modal-camera_default_view",label:e.tPrefLabel("camera_default_view"),description:e.t("dialogs.camera_default_view_desc"),value:W==="Pinned"&&!R?"Grid":W,rawOptions:I.map(t=>({value:t,disabled:t==="Pinned"&&!R,label:t==="Pinned"&&R?e.t("dialogs.camera_default_pinned_option",{camera:F}):e.tPrefOption("camera_default_view",t)})),onChange:t=>e.entity.stageDeviceSetting("camera_default_view",t,"cfg-modal-camera_default_view")}):S}
      ${O(e,"camera_framing","cfg-modal-camera_framing",r,e.t("dialogs.camera_framing_desc"))}
      ${O(e,"camera_carousel_interval","cfg-modal-camera_carousel_interval",r,e.t("dialogs.camera_carousel_interval_desc"))}
      ${O(e,"camera_stream_mode","cfg-modal-camera_stream_mode",r,e.t("dialogs.camera_stream_mode_desc"))}
      ${O(e,"camera_hud_timeout","cfg-modal-camera_hud_timeout",r,e.t("dialogs.camera_hud_timeout_desc"))}
      ${r?.hw_jpeg===!0?O(e,"camera_doorbell_popup","cfg-modal-camera_doorbell_popup",r,e.t("dialogs.camera_doorbell_popup_desc")):S}
      ${E({id:"camera-visible-row",label:e.t("dialogs.camera_visible_label"),description:e.t("dialogs.camera_visible_desc"),stacked:!0,control:f.length>0?M({id:"camera-visible-pills",ariaLabel:e.t("dialogs.camera_visible_label"),items:v,onToggle:(t,a)=>e.entity.toggleVisibleCamera(t,a),onReorder:(t,a)=>e.entity.reorderVisibleCameras(t,a),overlay:e.localeOverlay}):s`<p class="empty-state">${e.t("dialogs.cameras_empty_system")}</p>`})}
      ${f.length>0?E({id:"camera-carousel-row",label:e.t("dialogs.camera_carousel_label"),description:e.t("dialogs.camera_carousel_desc"),stacked:!0,control:M({id:"camera-carousel-pills",ariaLabel:e.t("dialogs.camera_carousel_label"),items:T,onToggle:(t,a)=>e.entity.toggleCarouselCamera(t,a),onReorder:(t,a)=>e.entity.reorderCarouselCameras(t,a),overlay:e.localeOverlay})}):S}
    </div>`,c=s`<button
      type="button"
      id="btn-cameras-open-shared"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-cameras-doorbell")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(i==="area"){let f=e.entity.getEnabledAreaCategories(),l=z(le,f,r);_=s`<div class="settings-list">
      ${E({label:e.t("dialogs.area_cats_label"),description:e.t("dialogs.area_cats_desc"),stacked:!0,control:M({id:"area-categories-pills",ariaLabel:e.t("dialogs.area_cats_label"),items:l,onToggle:(d,g)=>e.entity.toggleAreaCategoryToken(d,g),onReorder:(d,g)=>e.entity.reorderAreaCategories(d,g),overlay:e.localeOverlay})})}
      ${O(e,"nav_bar_overflow","cfg-modal-nav_bar_overflow",r,e.t("dialogs.nav_bar_overflow_desc"))}
    </div>`,c=s`<button
      type="button"
      id="btn-area-open-pinned"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-area-pinned")}}
      class="btn btn-text"
    >
      ${e.t("dialogs.manage_area_pinned")}
    </button>`}else if(i==="music")_=s`<div class="settings-list">
      ${["music_default_tab","album_art_style","music_overlay_style","music_auto_open","album_sort_order","artist_album_sort_order","podcast_sort_order"].map(l=>O(e,l,`cfg-modal-${l}`,r,l==="music_auto_open"?e.t("dialogs.music_auto_open_desc"):l==="music_default_tab"?e.t("dialogs.music_default_tab_desc"):l==="album_art_style"?e.t("dialogs.music_album_art_style_desc"):l==="music_overlay_style"?e.t("dialogs.music_overlay_style_desc"):void 0))}
    </div>`,c=s`<button
      type="button"
      id="btn-music-open-audio"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openDeviceSection("audio_voice","card-music-playback")}}
      class="btn btn-text"
    >
      ${e.t("dialogs.configure_music_speaker")}
    </button>`;else if(i==="remote"){let f=b?.system_config?.remote_groups||[],l=(b?.system_devices||[]).find(p=>p.subentry_id===e.activeSubentryId),d=String(u.device_remote_group||l?.device_remote_group||"area_auto").trim()||"area_auto",g=[{value:"area_auto",label:e.t("dialogs.remote_follow_area")},...f.map(p=>({value:`group:${p.id}`,label:e.t("dialogs.remote_group_option",{name:p.name})})),{value:"all",label:e.t("dialogs.remote_all_system")}];if(!g.some(p=>p.value===d)){let p=d.startsWith("group:")?d.slice(6):d;g.push({value:d,label:e.t("dialogs.remote_missing_group",{id:p})})}_=s`<div class="settings-list">
      ${D({id:"cfg-modal-device_remote_group",label:e.t("dialogs.remote_group_label"),description:e.t("dialogs.remote_group_desc"),value:d,rawOptions:g,onChange:p=>e.entity.stageDeviceSetting("device_remote_group",p,"cfg-modal-device_remote_group")})}
    </div>`,c=s`<button
      type="button"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("remotes","card-remote-groups")}}
      class="btn btn-text"
    >
      ${e.t("dialogs.manage_remote_groups")}
    </button>`}else if(i==="weather"){let l=e.entity.getPref("weather_app_background")?.value??u.weather_app_background,d=V(l,!0);_=s`<div class="settings-list">
      ${K({id:"cfg-modal-weather_app_background",label:e.t("dialogs.weather_bg_label"),description:e.t("dialogs.weather_bg_desc"),checked:d,onChange:g=>e.entity.stageDeviceSetting("weather_app_background",g,"cfg-modal-weather_app_background")})}
    </div>`,c=s`<button
      type="button"
      id="btn-weather-open-shared"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-whole-home")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(i==="time")h=!1,_=ye(e);else if(i==="clock"){let l=e.entity.getPref("show_clock_seconds")?.value??u.show_clock_seconds,d=V(l,!0),g=e.entity.getPref("clock_show_weather")?.value??u.clock_show_weather,p=V(g,!0),w=e.entity.getPref("clock_show_alarm")?.value??u.clock_show_alarm,L=V(w,!0);_=s`<div class="settings-list">
      ${O(e,"clock_face","cfg-modal-clock_face",r)}
      ${O(e,"time_format","cfg-modal-time_format",r)}
      ${K({id:"cfg-modal-show_clock_seconds",label:e.tPrefLabel("show_clock_seconds"),description:e.t("dialogs.show_clock_seconds_desc"),checked:d,onChange:v=>e.entity.stageDeviceSetting("show_clock_seconds",v,"cfg-modal-show_clock_seconds")})}
      ${K({id:"cfg-modal-clock_show_weather",label:e.tPrefLabel("clock_show_weather"),description:e.t("dialogs.clock_show_weather_desc"),checked:p,onChange:v=>e.entity.stageDeviceSetting("clock_show_weather",v,"cfg-modal-clock_show_weather")})}
      ${K({id:"cfg-modal-clock_show_alarm",label:e.tPrefLabel("clock_show_alarm"),description:e.t("dialogs.clock_show_alarm_desc"),checked:L,onChange:v=>e.entity.stageDeviceSetting("clock_show_alarm",v,"cfg-modal-clock_show_alarm")})}
    </div>`}else if(i==="calendar"){let f=e.entity.getPref("calendar_lookahead_days"),l=ge(f?.value??u.calendar_lookahead_days??30),d=ae(e,"calendar_week_start",r),g=d.length>0?d:se,w=e.entity.getPref("calendar_week_start")?.value??u.calendar_week_start,L=w!=null&&String(w).trim()!==""?String(w):re(e.hass),v=g.includes(L)?L:g[0]||"Sunday";_=s`<div class="settings-list">
      ${O(e,"calendar_default_tab","cfg-modal-calendar_default_tab",r,e.t("dialogs.calendar_default_tab_desc"))}
      ${D({id:"cfg-modal-calendar_lookahead_days",label:e.t("dialogs.calendar_lookahead_label"),description:e.t("dialogs.calendar_lookahead_desc"),value:String(l),rawOptions:ce.map(n=>({value:String(n),label:e.t("dev_display.cal_days",{days:_e(n,e.hass,0)})})),onChange:n=>e.entity.stageDeviceSetting("calendar_lookahead_days",Number(n),"cfg-modal-calendar_lookahead_days")})}
      ${D({id:"cfg-modal-calendar_week_start",label:e.t("dialogs.calendar_week_start_label"),description:e.t("dialogs.calendar_week_start_desc"),value:v,rawOptions:g.map(n=>({value:n,label:e.tPrefOption("calendar_week_start",n)})),onChange:n=>e.entity.stageDeviceSetting("calendar_week_start",n,"cfg-modal-calendar_week_start")})}
    </div>`,c=s`<button
      type="button"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-calendars")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(i==="tools"){let f=e.can("devices.write"),l=e.entity.getEnabledToolsItems(),d=z(oe,l,r).map(g=>f?g:{...g,disabled:!0});_=s`<div class="settings-list">
      ${E({label:e.t("dialogs.tools_label"),description:e.t("dialogs.tools_desc"),stacked:!0,control:M({id:"tools-items-pills",ariaLabel:e.t("dialogs.tools_label"),items:d,onToggle:(g,p)=>e.entity.toggleToolItemToken(g,p),onReorder:f?(g,p)=>e.entity.reorderToolsItems(g,p):void 0,overlay:e.localeOverlay})})}
    </div>`}else{let f=e.can("devices.write"),l=be({required_cap:"games"},b?.live,e.localeOverlay),d=!f||!l.supported,g=e.entity.getEnabledGamesItems(),p=z(ne,g,r).map(v=>d?{...v,disabled:!0}:v),w=e.t("dialogs.games_desc"),L=l.hint?`${w} (${l.hint})`:w;_=s`<div class="settings-list">
      ${E({label:e.t("dialogs.games_label"),description:L,stacked:!0,control:M({id:"games-items-pills",ariaLabel:e.t("dialogs.games_label"),items:p,onToggle:(v,n)=>e.entity.toggleGameItemToken(v,n),onReorder:d?void 0:(v,n)=>e.entity.reorderGamesItems(v,n),overlay:e.localeOverlay})})}
    </div>`}return s`<div class="dialog-body">
    <h1 id="latter-app-config-title" class="dialog-title">${k}</h1>
    ${e.modalError?s`<div role="alert" class="alert alert-error">
          <div class="alert-body"><span>${e.modalError}</span></div>
        </div>`:S}
    ${_}
    <div class="dialog-actions">
      ${c}
      <button
        type="button"
        id="app-config-done-btn"
        @click=${()=>{i==="time"&&ke(e),e.entity.closeAppConfigModal()}}
        class="btn ${h?"btn-primary":"btn-secondary"}"
      >
        ${e.t("action.done")}
      </button>
    </div>
  </div>`}function Ge(e){let i=()=>{e.appConfigModal.open&&e.entity.closeAppConfigModal()},b=k=>{ue(k)||i()},u=pe(i),r=e.appConfigModal.open&&e.appConfigModal.app==="pinned";return s`<dialog
    id="latter-app-config-modal"
    aria-labelledby="latter-app-config-title"
    closedby="any"
    @cancel=${u.onCancel}
    @close=${b}
    @pointerdown=${u.onPointerDown}
    @click=${u.onClick}
    class="studio-dialog ${r?"grid-editor-dialog":"shortcut-dialog"}"
  >
    ${e.appConfigModal.open?s`${$e(e)}
          <div
            data-dialog-live-polite
            role="status"
            aria-live="polite"
            aria-atomic="true"
            class="sr-only"
          ></div>`:S}
  </dialog>`}export{z as buildOrderedPillItems,Ge as renderAppConfigDialog,$e as renderAppConfigModalBody};
