// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as qt,b as Qn,c as N,d as H,e as ee,f as z,g as bt,h as li,i as ci,j as ri,k as di,l as en,m as pi,n as ot,o as Ke,p as jt,q as ie,r as ui,s as Ie,t as Pa,u as Pe}from"./latter-studio-chunk-chunk-QQQX5UDY.js";import{$ as Ct,A as Ce,Aa as $a,Ba as wa,Ca as $e,Cb as ai,Da as Un,Db as Ja,E as a,Ea as Wn,Eb as Ca,Fa as Kt,Fb as Ta,G as s,Ga as Kn,H as Tn,Ha as Sa,Ia as qn,Ib as ni,Ja as Te,Jb as Ea,Ka as Mt,L as C,M as K,Ma as Xa,N as Se,Na as jn,O as Qa,Oa as zn,Ob as ii,Pb as oi,Ra as it,Rb as si,Sa as ve,T as En,Ta as Ee,U as Ya,Ua as vt,V as Pn,Va as ka,W as Mn,Wa as Le,X as ct,Xa as Ae,Y as Ve,Ya as Lt,Z as rt,Za as At,_ as dt,a as te,aa as Ln,b as W,ba as An,c as gn,ca as In,d as Ut,da as xn,e as _a,ea as Dn,f as ma,fa as Rn,fb as Zn,g as St,ga as On,gb as Yn,h as kt,ha as Tt,ia as Bn,ja as Et,ka as Hn,l as hn,la as fa,ma as Nn,n as fn,na as Vn,o as yn,oa as he,ob as Fe,p as $n,pa as et,pb as fe,q as wn,qa as Fn,qb as Xn,r as Sn,s as kn,sa as ya,t as va,ta as I,tb as Jn,u as ba,ua as Pt,ub as ei,v as ga,va as Wt,w as Cn,wa as Gn,xb as ti,y as ha,ya as We,z as Za,za as le}from"./latter-studio-chunk-chunk-6XFRNQQ7.js";var Po=new Set(["UTC","Etc/UTC","GMT","Etc/GMT","Etc/GMT+0","Etc/GMT-0","Etc/GMT0"]),Mo=/^[A-Za-z0-9_+-]+(?:\/[A-Za-z0-9_+-]+)+$/;function zt(e){let t=String(e||"").trim();return!!(t&&!Po.has(t)&&Mo.test(t))}function xe(e,t=te.clock_label_max_bytes,n=!0){return qn(e,{maxLength:t,byteLimit:!0,trimEdges:n,disallowSemicolon:!0})}function Lo(e){let t=e.split("/").pop()||e;return xe(t.replace(/_/g," "))||e}function Zt(e){let t=[],n=new Set;for(let o of String(e??"").split(";")){let i=o.trim();if(!i)continue;let u=i.indexOf("|");if(u<0)continue;let l=i.slice(0,u),r=i.slice(u+1).trim();if(!zt(r))continue;let g=xe(l)||Lo(r),b=`${g.toLowerCase()}|${r}`;if(!n.has(b)&&(n.add(b),t.push({label:g,iana:r}),t.length>=Tt))break}return t}function tn(e){return e.slice(0,Tt).map(t=>{let n=xe(t.label);return n?`${n}|${t.iana}`:""}).filter(Boolean).join(";")}var _i=600;function mi(e){let t=e.state?.config||{},n=e.entity.getPref("world_clocks"),o=Zt(n?.value??t.world_clocks??"");if(o.length>=Tt)return!1;let i=e.host?.renderRoot??null,u=i?.getElementById("cfg-world_clock_new_label"),l=i?.getElementById("cfg-world_clocks_add"),r=xe(u?.value??e.worldClockNewLabel),g=(l?.value??e.worldClockNewZone).trim();return!r||!zt(g)||o.some(_=>_.iana===g&&_.label.toLowerCase()===r.toLowerCase())?!1:(e.worldClockNewLabel="",e.worldClockNewZone="",u&&(u.value=""),l&&(l.value=""),e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`),e.entity.stageDeviceSetting("world_clocks",tn([...o,{label:r,iana:g}])),!0)}function vi(e){let n=e.state?.config||{},o=hn,i=new Set(o.map(c=>c.iana)),u=e.entity.getPref("local_clock_label"),l=xe(u?.value??n.local_clock_label??""),r=e.entity.getPref("show_utc_clock"),g=r?!!r.value:!!n.show_utc_clock,b=e.entity.getPref("world_clocks"),_=Zt(b?.value??n.world_clocks??""),v=_.length>=Tt;for(;e.worldClockRowKeys.length<_.length;)e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`);e.worldClockRowKeys.length>_.length&&(e.worldClockRowKeys.length=_.length);let m=c=>{let S=c&&!i.has(c)?a`<option value=${c} .selected=${C(!0)}>${c}</option>`:s;return a`${S}${o.map(A=>a`<option value=${A.iana} .selected=${C(A.iana===c)}>${A.label}</option>`)}`},p=(c,S,A)=>{e.entity.stageDeviceSetting("world_clocks",tn(c),S,A)},f=(c,S,A,V,T=!0)=>{if(c<0||c>=_.length)return;let x=_[c];if(!x)return;let L=(S.iana??x.iana).trim();if(!zt(L))return;let G=S.label!==void 0?xe(S.label,32,T):x.label;if(!G.trim()||_.some((B,Z)=>Z!==c&&B.iana===L&&B.label.toLowerCase()===G.trim().toLowerCase()))return;let Y=_.map((B,Z)=>Z===c?{label:G.trim(),iana:L}:{...B});p(Y,A,V)},w=(c,S)=>{if(c<0||S<0||c>=_.length||S>=_.length||c===S)return;let A=[..._],[V]=A.splice(c,1);if(V){if(A.splice(S,0,V),e.worldClockRowKeys.length===_.length){let[T]=e.worldClockRowKeys.splice(c,1);T!==void 0&&e.worldClockRowKeys.splice(S,0,T)}p(A)}},d=c=>{c>=0&&c<e.worldClockRowKeys.length&&e.worldClockRowKeys.splice(c,1),p(_.filter((S,A)=>A!==c))},h=()=>e.host?.renderRoot??null,$=()=>{if(v)return;let c=h(),S=c?.getElementById("cfg-world_clock_new_label"),A=c?.getElementById("cfg-world_clocks_add"),V=xe(S?.value??e.worldClockNewLabel),T=(A?.value??e.worldClockNewZone).trim();if(!V){e.showToast(e.t("dialogs.toast_enter_city"),!0),S?.focus();return}if(!zt(T)){e.showToast(e.t("dialogs.toast_select_tz"),!0),A?.focus();return}if(_.some(L=>L.iana===T&&L.label.toLowerCase()===V.toLowerCase())){e.showToast(e.t("dialogs.toast_dup_world_clock"),!0);return}e.worldClockNewLabel="",e.worldClockNewZone="",S&&(S.value=""),A&&(A.value=""),e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`),p([..._,{label:V,iana:T}],"btn-world_clock_add")},P=e.entity.getPref("time_format"),R=e.entity.getPrefSpec("time_format"),k=P?.options&&P.options.length>0?P.options:R?.options||[],D=P?.value??n.time_format,M=D!=null&&String(D).trim()!==""?String(D):et(e.hass);return a`<div class="settings-list">
    ${k.length>0?ee({id:"cfg-modal-time_format",label:e.tPrefLabel("time_format"),description:e.t("dev_interface.time_format_desc"),value:k.includes(M)?M:k[0],rawOptions:k.map(c=>({value:c,label:e.tPrefOption("time_format",c)})),onChange:c=>e.entity.stageDeviceSetting("time_format",c,"cfg-modal-time_format")}):s}
    ${H({id:"time-local-clock-label",label:e.t("dialogs.local_clock_label"),forId:"cfg-modal-local_clock_label",description:e.t("dialogs.local_clock_desc"),control:a`<input
        type="text"
        id="cfg-modal-local_clock_label"
        maxlength=${String(te.clock_label_max_bytes)}
        enterkeyhint="done"
        placeholder=${e.t("dialogs.optional_label_placeholder")}
        .value=${K(l)}
        @input=${c=>{let S=xe(c.currentTarget.value,te.clock_label_max_bytes,!1);e.entity.stageDeviceSetting("local_clock_label",S,"cfg-modal-local_clock_label",_i)}}
        @change=${c=>{let S=c.currentTarget,A=xe(S.value);S.value=A,e.entity.stageDeviceSetting("local_clock_label",A,"cfg-modal-local_clock_label")}}
        @keydown=${c=>{if(!vt(c))return;c.preventDefault();let S=c.currentTarget,A=xe(S.value);S.value=A,e.entity.stageDeviceSetting("local_clock_label",A,"cfg-modal-local_clock_label"),e.entity.flushAllPendingSettings()}}
      />`})}
    ${z({id:"cfg-modal-show_utc_clock",label:e.t("dialogs.show_utc_label"),description:e.t("dialogs.show_utc_desc"),checked:g,onChange:c=>{e.entity.stageDeviceSetting("show_utc_clock",c,"cfg-modal-show_utc_clock")}})}
    ${H({id:"time-world-clocks",label:e.t("dialogs.world_clocks_label"),description:e.t("dialogs.world_clocks_desc"),stacked:!0,control:a`<div class="stack">
        ${_.length>0?ot({id:"world-clocks-list",ariaLabel:e.t("dialogs.world_clocks_aria"),items:_,getKey:(c,S)=>e.worldClockRowKeys[S]||`wc-row-${S}`,getLabel:c=>c.label,onReorder:w,overlay:e.localeOverlay,renderContent:(c,S)=>{let A=`cfg-world_clock_${S+1}_label`,V=`cfg-world_clock_${S+1}_zone`;return a`<div class="list-row-main">
                  <div class="stacked-field">
                    <label for=${A}>
                      ${e.t("dialogs.world_clock_city_label",{index:S+1})}
                    </label>
                    <input
                      type="text"
                      id=${A}
                      maxlength=${String(te.clock_label_max_bytes)}
                      enterkeyhint="done"
                      placeholder=${e.t("dialogs.city_label_placeholder")}
                      .value=${K(c.label)}
                      @input=${T=>{let x=xe(T.currentTarget.value,te.clock_label_max_bytes,!1);x.trim()&&f(S,{label:x},A,_i,!1)}}
                      @change=${T=>{let x=T.currentTarget,L=xe(x.value);if(!L){x.value=c.label,e.showToast(e.t("dialogs.toast_city_empty"),!0);return}x.value=L,f(S,{label:L},A)}}
                      @keydown=${T=>{if(!vt(T))return;T.preventDefault();let x=T.currentTarget,L=xe(x.value);if(!L){x.value=c.label,e.showToast(e.t("dialogs.toast_city_empty"),!0);return}x.value=L,f(S,{label:L},A),e.entity.flushAllPendingSettings()}}
                    />
                  </div>
                  <div class="stacked-field">
                    <label for=${V}>
                      ${e.t("dialogs.world_clock_zone_label",{index:S+1})}
                    </label>
                    <select
                      id=${V}
                      .value=${C(c.iana)}
                      @change=${T=>f(S,{iana:T.currentTarget.value},V)}
                    >
                      ${m(c.iana)}
                    </select>
                  </div>
                </div>`},renderActions:(c,S)=>Ee(e.t("action.remove_item",{item:`${c.label} (${c.iana})`}),()=>d(S))}):s}
        <div class="list-row">
          <div class="list-row-main">
            <div class="stacked-field">
              <label for="cfg-world_clock_new_label">
                ${e.t("dialogs.new_city_label")}
              </label>
              <input
                type="text"
                id="cfg-world_clock_new_label"
                maxlength=${String(te.clock_label_max_bytes)}
                enterkeyhint="done"
                placeholder=${e.t("dialogs.city_label_placeholder")}
                ?disabled=${v}
                .value=${K(e.worldClockNewLabel)}
                @input=${c=>{e.worldClockNewLabel=c.currentTarget.value,e.host.requestUpdate()}}
                @keydown=${c=>{vt(c)&&(c.preventDefault(),$())}}
              />
            </div>
            <div class="stacked-field">
              <label for="cfg-world_clocks_add">${e.t("dialogs.add_time_zone")}</label>
              <select
                id="cfg-world_clocks_add"
                ?disabled=${v}
                .value=${C(e.worldClockNewZone)}
                @change=${c=>{e.worldClockNewZone=c.currentTarget.value,e.host.requestUpdate()}}
              >
                <option value="" .selected=${C(!e.worldClockNewZone)}>
                  ${v?e.t("dialogs.max_world_clocks"):e.t("dialogs.select_tz_placeholder")}
                </option>
                ${v?s:m(e.worldClockNewZone)}
              </select>
            </div>
          </div>
          <button
            type="button"
            id="btn-world_clock_add"
            ?disabled=${v}
            @click=${()=>$()}
            class="btn btn-primary"
          >
            ${e.t("action.add")}
          </button>
        </div>
      </div>`})}
  </div>`}var an=!1;function Ao(){an||(an=!0,import("./latter-studio-chunk-latter-pinned-grid-editor-2UKHNPQN.js").catch(()=>{an=!1}))}function Ma(e,t,n){let o=e.filter(r=>Fe(r,n)),i=new Map(o.map(r=>[r.token,r])),u=new Set,l=[];for(let r of t){let g=i.get(r);!g||u.has(r)||(u.add(r),l.push({token:r,label:g.label,enabled:!0}))}for(let r of o)u.has(r.token)||l.push({token:r.token,label:r.label,enabled:!1});return l}function nn(e,t,n){let o=e.entity.getPref(t),i=e.entity.getPrefSpec(t);return o?.options&&o.options.length>0?o.options:i?.options||[]}function bi(e,t,n){let o=e.entity.getPref(t),i=e.state?.config?.[t],u=e.entity.getPrefSpec(t),l=o?.value??i,r=t==="time_format"?et(e.hass):u?.default??"",g=l!=null&&String(l).trim()!==""?String(l):String(r);return n.length>0&&!n.includes(g)?n[0]??g:g}function qe(e,t,n,o,i){let u=nn(e,t,o);if(u.length===0)return s;let l=bi(e,t,u);return ee({id:n||void 0,label:e.tPrefLabel(t),description:i,value:l,rawOptions:u.map(r=>({value:r,label:e.tPrefOption(t,r)})),onChange:r=>e.entity.stageDeviceSetting(t,r,n||void 0)})}function gi(e){let t=e.appConfigModal.app;if(!t)return s;let n=e.state,o=n?.config||{},i=n?.capabilities,u=e.t(Mn[t]),l,r=s,g=!0;if(t==="pinned")g=!1,Ao(),l=a`<latter-pinned-grid-editor .store=${e}></latter-pinned-grid-editor>`;else if(t==="home_hub"){let b=e.entity.getEnabledHomeCategories(),_=Ma(ma,b,i),v=e.entity.getSystemBroadcastSpeakers(),m=e.entity.getBroadcastSpeakers(),p=new Map((n?.catalog?.ma_speakers||[]).map(h=>[h.id,h])),f=h=>le(p.get(h)?.name,h),w=new Set(m),d=[...m.map(h=>({token:h,label:f(h),enabled:!0})),...v.filter(h=>!w.has(h)).map(h=>({token:h,label:f(h),enabled:!1}))];l=a`<div class="settings-list">
      ${H({label:e.t("dialogs.home_cats_label"),description:e.t("dialogs.home_cats_desc"),stacked:!0,control:Ke({id:"home-categories-pills",ariaLabel:e.t("dialogs.home_cats_label"),items:_,onToggle:(h,$)=>e.entity.toggleHomeCategoryToken(h,$),onReorder:(h,$)=>e.entity.reorderHomeCategories(h,$),overlay:e.localeOverlay})})}
      ${H({id:"home-broadcast-speakers-row",label:e.t("dialogs.broadcast_speakers_label"),description:e.t("dialogs.broadcast_speakers_desc"),stacked:!0,control:v.length>0?Ke({id:"broadcast-speakers-pills",ariaLabel:e.t("dialogs.broadcast_speakers_label"),items:d,onToggle:(h,$)=>e.entity.toggleBroadcastSpeaker(h,$),onReorder:(h,$)=>e.entity.reorderBroadcastSpeakers(h,$),overlay:e.localeOverlay}):a`<p class="empty-state">
                ${e.t("dialogs.broadcast_speakers_empty_system")}
              </p>`})}
      ${qe(e,"nav_bar_overflow","cfg-modal-hh-nav_bar_overflow",i,e.t("dialogs.nav_bar_overflow_desc"))}
    </div>`,r=a`<button
      type="button"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-whole-home")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(t==="cameras"){let b=e.entity.getSystemCameraEntities(),_=e.entity.getVisibleCameras(),v=e.entity.getCarouselCameras(),m=new Map((n?.catalog?.cameras||[]).map(M=>[M.id,M])),p=n?.system_config?.camera_configs||{},f=M=>String(p[M]?.label||"").trim()||le(m.get(M)?.name,M),w=new Set(_),d=[..._.map(M=>({token:M,label:f(M),enabled:!0})),...b.filter(M=>!w.has(M)).map(M=>({token:M,label:f(M),enabled:!1}))],h=new Set(v),$=[...v.map(M=>({token:M,label:f(M),enabled:!0})),..._.filter(M=>!h.has(M)).map(M=>({token:M,label:f(M),enabled:!1}))],P=e.entity.getPinnedCamera(),R=P?f(P):"",k=nn(e,"camera_default_view",i),D=bi(e,"camera_default_view",k);l=a`<div class="settings-list">
      ${b.length>0?ee({id:"cfg-modal-camera_pinned_entity",label:e.t("dialogs.camera_pinned_label"),description:e.t("dialogs.camera_pinned_desc"),value:P,rawOptions:[{value:"",label:e.t("dialogs.camera_pinned_none")},..._.map(M=>({value:M,label:f(M)}))],onChange:M=>e.entity.setPinnedCamera(M)}):s}
      ${k.length>0?ee({id:"cfg-modal-camera_default_view",label:e.tPrefLabel("camera_default_view"),description:e.t("dialogs.camera_default_view_desc"),value:D==="Pinned"&&!P?"Grid":D,rawOptions:k.map(M=>({value:M,disabled:M==="Pinned"&&!P,label:M==="Pinned"&&P?e.t("dialogs.camera_default_pinned_option",{camera:R}):e.tPrefOption("camera_default_view",M)})),onChange:M=>e.entity.stageDeviceSetting("camera_default_view",M,"cfg-modal-camera_default_view")}):s}
      ${qe(e,"camera_framing","cfg-modal-camera_framing",i,e.t("dialogs.camera_framing_desc"))}
      ${qe(e,"camera_carousel_interval","cfg-modal-camera_carousel_interval",i,e.t("dialogs.camera_carousel_interval_desc"))}
      ${qe(e,"camera_stream_mode","cfg-modal-camera_stream_mode",i,e.t("dialogs.camera_stream_mode_desc"))}
      ${qe(e,"camera_hud_timeout","cfg-modal-camera_hud_timeout",i,e.t("dialogs.camera_hud_timeout_desc"))}
      ${i?.hw_jpeg===!0?qe(e,"camera_doorbell_popup","cfg-modal-camera_doorbell_popup",i,e.t("dialogs.camera_doorbell_popup_desc")):s}
      ${H({id:"camera-visible-row",label:e.t("dialogs.camera_visible_label"),description:e.t("dialogs.camera_visible_desc"),stacked:!0,control:b.length>0?Ke({id:"camera-visible-pills",ariaLabel:e.t("dialogs.camera_visible_label"),items:d,onToggle:(M,c)=>e.entity.toggleVisibleCamera(M,c),onReorder:(M,c)=>e.entity.reorderVisibleCameras(M,c),overlay:e.localeOverlay}):a`<p class="empty-state">${e.t("dialogs.cameras_empty_system")}</p>`})}
      ${b.length>0?H({id:"camera-carousel-row",label:e.t("dialogs.camera_carousel_label"),description:e.t("dialogs.camera_carousel_desc"),stacked:!0,control:Ke({id:"camera-carousel-pills",ariaLabel:e.t("dialogs.camera_carousel_label"),items:$,onToggle:(M,c)=>e.entity.toggleCarouselCamera(M,c),onReorder:(M,c)=>e.entity.reorderCarouselCameras(M,c),overlay:e.localeOverlay})}):s}
    </div>`,r=a`<button
      type="button"
      id="btn-cameras-open-shared"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-cameras-doorbell")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(t==="area"){let b=e.entity.getEnabledAreaCategories(),_=Ma(_a,b,i);l=a`<div class="settings-list">
      ${H({label:e.t("dialogs.area_cats_label"),description:e.t("dialogs.area_cats_desc"),stacked:!0,control:Ke({id:"area-categories-pills",ariaLabel:e.t("dialogs.area_cats_label"),items:_,onToggle:(v,m)=>e.entity.toggleAreaCategoryToken(v,m),onReorder:(v,m)=>e.entity.reorderAreaCategories(v,m),overlay:e.localeOverlay})})}
      ${qe(e,"nav_bar_overflow","cfg-modal-nav_bar_overflow",i,e.t("dialogs.nav_bar_overflow_desc"))}
    </div>`,r=a`<button
      type="button"
      id="btn-area-open-pinned"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-area-pinned")}}
      class="btn btn-text"
    >
      ${e.t("dialogs.manage_area_pinned")}
    </button>`}else if(t==="music")l=a`<div class="settings-list">
      ${["music_default_tab","album_art_style","music_overlay_style","music_auto_open","album_sort_order","artist_album_sort_order","podcast_sort_order"].map(_=>qe(e,_,`cfg-modal-${_}`,i,_==="music_auto_open"?e.t("dialogs.music_auto_open_desc"):_==="music_default_tab"?e.t("dialogs.music_default_tab_desc"):_==="album_art_style"?e.t("dialogs.music_album_art_style_desc"):_==="music_overlay_style"?e.t("dialogs.music_overlay_style_desc"):void 0))}
    </div>`,r=a`<button
      type="button"
      id="btn-music-open-audio"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openDeviceSection("audio_voice","card-music-playback")}}
      class="btn btn-text"
    >
      ${e.t("dialogs.configure_music_speaker")}
    </button>`;else if(t==="remote"){let b=n?.system_config?.remote_groups||[],_=(n?.system_devices||[]).find(p=>p.subentry_id===e.activeSubentryId),v=String(o.device_remote_group||_?.device_remote_group||"area_auto").trim()||"area_auto",m=[{value:"area_auto",label:e.t("dialogs.remote_follow_area")},...b.map(p=>({value:`group:${p.id}`,label:e.t("dialogs.remote_group_option",{name:p.name})})),{value:"all",label:e.t("dialogs.remote_all_system")}];if(!m.some(p=>p.value===v)){let p=v.startsWith("group:")?v.slice(6):v;m.push({value:v,label:e.t("dialogs.remote_missing_group",{id:p})})}l=a`<div class="settings-list">
      ${ee({id:"cfg-modal-device_remote_group",label:e.t("dialogs.remote_group_label"),description:e.t("dialogs.remote_group_desc"),value:v,rawOptions:m,onChange:p=>e.entity.stageDeviceSetting("device_remote_group",p,"cfg-modal-device_remote_group")})}
    </div>`,r=a`<button
      type="button"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("remotes","card-remote-groups")}}
      class="btn btn-text"
    >
      ${e.t("dialogs.manage_remote_groups")}
    </button>`}else if(t==="weather"){let _=e.entity.getPref("weather_app_background")?.value??o.weather_app_background,v=Te(_,!0);l=a`<div class="settings-list">
      ${z({id:"cfg-modal-weather_app_background",label:e.t("dialogs.weather_bg_label"),description:e.t("dialogs.weather_bg_desc"),checked:v,onChange:m=>e.entity.stageDeviceSetting("weather_app_background",m,"cfg-modal-weather_app_background")})}
    </div>`,r=a`<button
      type="button"
      id="btn-weather-open-shared"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-whole-home")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(t==="time")g=!1,l=vi(e);else if(t==="clock"){let _=e.entity.getPref("show_clock_seconds")?.value??o.show_clock_seconds,v=Te(_,!0),m=e.entity.getPref("clock_show_weather")?.value??o.clock_show_weather,p=Te(m,!0),f=e.entity.getPref("clock_show_alarm")?.value??o.clock_show_alarm,w=Te(f,!0);l=a`<div class="settings-list">
      ${qe(e,"clock_face","cfg-modal-clock_face",i)}
      ${qe(e,"time_format","cfg-modal-time_format",i)}
      ${z({id:"cfg-modal-show_clock_seconds",label:e.tPrefLabel("show_clock_seconds"),description:e.t("dialogs.show_clock_seconds_desc"),checked:v,onChange:d=>e.entity.stageDeviceSetting("show_clock_seconds",d,"cfg-modal-show_clock_seconds")})}
      ${z({id:"cfg-modal-clock_show_weather",label:e.tPrefLabel("clock_show_weather"),description:e.t("dialogs.clock_show_weather_desc"),checked:p,onChange:d=>e.entity.stageDeviceSetting("clock_show_weather",d,"cfg-modal-clock_show_weather")})}
      ${z({id:"cfg-modal-clock_show_alarm",label:e.tPrefLabel("clock_show_alarm"),description:e.t("dialogs.clock_show_alarm_desc"),checked:w,onChange:d=>e.entity.stageDeviceSetting("clock_show_alarm",d,"cfg-modal-clock_show_alarm")})}
    </div>`}else if(t==="calendar"){let b=e.entity.getPref("calendar_lookahead_days"),_=Mt(b?.value??o.calendar_lookahead_days??30),v=nn(e,"calendar_week_start",i),m=v.length>0?v:On,f=e.entity.getPref("calendar_week_start")?.value??o.calendar_week_start,w=f!=null&&String(f).trim()!==""?String(f):ya(e.hass),d=m.includes(w)?w:m[0]||"Sunday";l=a`<div class="settings-list">
      ${qe(e,"calendar_default_tab","cfg-modal-calendar_default_tab",i,e.t("dialogs.calendar_default_tab_desc"))}
      ${ee({id:"cfg-modal-calendar_lookahead_days",label:e.t("dialogs.calendar_lookahead_label"),description:e.t("dialogs.calendar_lookahead_desc"),value:String(_),rawOptions:va.map(h=>({value:String(h),label:e.t("dev_display.cal_days",{days:I(h,e.hass,0)})})),onChange:h=>e.entity.stageDeviceSetting("calendar_lookahead_days",Number(h),"cfg-modal-calendar_lookahead_days")})}
      ${ee({id:"cfg-modal-calendar_week_start",label:e.t("dialogs.calendar_week_start_label"),description:e.t("dialogs.calendar_week_start_desc"),value:d,rawOptions:m.map(h=>({value:h,label:e.tPrefOption("calendar_week_start",h)})),onChange:h=>e.entity.stageDeviceSetting("calendar_week_start",h,"cfg-modal-calendar_week_start")})}
    </div>`,r=a`<button
      type="button"
      @click=${()=>{e.entity.closeAppConfigModal(),e.openSystemSection("shared_entities","card-calendars")}}
      class="btn btn-text"
    >
      ${e.t("action.open_shared_entities")}
    </button>`}else if(t==="tools"){let b=e.entity.getEnabledToolsItems(),_=Ma(St,b,i);l=a`<div class="settings-list">
      ${H({label:e.t("dialogs.tools_label"),description:e.t("dialogs.tools_desc"),stacked:!0,control:Ke({id:"tools-items-pills",ariaLabel:e.t("dialogs.tools_label"),items:_,onToggle:(v,m)=>e.entity.toggleToolItemToken(v,m),onReorder:(v,m)=>e.entity.reorderToolsItems(v,m),overlay:e.localeOverlay})})}
    </div>`}else{let b=e.entity.getEnabledGamesItems(),_=Ma(kt,b,i);l=a`<div class="settings-list">
      ${H({label:e.t("dialogs.games_label"),description:e.t("dialogs.games_desc"),stacked:!0,control:Ke({id:"games-items-pills",ariaLabel:e.t("dialogs.games_label"),items:_,onToggle:(v,m)=>e.entity.toggleGameItemToken(v,m),onReorder:(v,m)=>e.entity.reorderGamesItems(v,m),overlay:e.localeOverlay})})}
    </div>`}return a`<div class="dialog-body">
    <h1 id="latter-app-config-title" class="dialog-title">${u}</h1>
    ${e.modalError?a`<div role="alert" class="alert alert-error">
          <div class="alert-body"><span>${e.modalError}</span></div>
        </div>`:s}
    ${l}
    <div class="dialog-actions">
      ${r}
      <button
        type="button"
        id="app-config-done-btn"
        @click=${()=>{t==="time"&&mi(e),e.entity.closeAppConfigModal()}}
        class="btn ${g?"btn-primary":"btn-secondary"}"
      >
        ${e.t("action.done")}
      </button>
    </div>
  </div>`}function hi(e){let t=()=>{e.appConfigModal.open&&e.entity.closeAppConfigModal()},n=u=>{Le(u)||t()},o=Ae(t),i=e.appConfigModal.open&&e.appConfigModal.app==="pinned";return a`<dialog
    id="latter-app-config-modal"
    aria-labelledby="latter-app-config-title"
    closedby="any"
    @cancel=${o.onCancel}
    @close=${n}
    @pointerdown=${o.onPointerDown}
    @click=${o.onClick}
    class="studio-dialog ${i?"grid-editor-dialog":"shortcut-dialog"}"
  >
    ${e.appConfigModal.open?a`${gi(e)}
          <div
            data-dialog-live-polite
            role="status"
            aria-live="polite"
            aria-atomic="true"
            class="sr-only"
          ></div>`:s}
  </dialog>`}function Qt(e,t){let o=(e.state?.catalog?.cameras||[]).find(g=>g.id===t),i=(e.state?.system_config?.camera_configs||{})[t]||{},u=!!o?.is_doorbell,l=!!o?.has_audio,r=!!o?.has_talkback;return{label:String(i.label||"").trim(),showListen:typeof i.show_listen=="boolean"?i.show_listen:u&&l,showTalk:typeof i.show_talk=="boolean"?i.show_talk:u&&r,showReply:typeof i.show_reply=="boolean"?i.show_reply:u&&r,unlockEntity:String(i.unlock_entity||"").trim(),meta:o}}function fi(e,t){let n=String(t||"").trim();if(!n)return;e.modalError="";let o=Qt(e,n);e.cameraConfigModal={open:!0,cameraId:n,label:o.label,showListen:o.showListen,showTalk:o.showTalk,showReply:o.showReply,unlockEntity:o.unlockEntity},e.host.requestUpdate()}function on(e){e.modalError="",e.cameraConfigModal.open&&(e.cameraConfigModal={...e.cameraConfigModal,open:!1},e.host.requestUpdate())}function Io(e){let t=e.cameraConfigModal,n=String(t.cameraId||"").trim();if(!n){on(e);return}let o={...e.state?.system_config?.camera_configs||{}},i={show_listen:!!t.showListen,show_talk:!!t.showTalk,show_reply:!!t.showReply},u=String(t.label||"").replace(/[|\x1e\x1f\r\n]/g," ").trim().slice(0,te.camera_name_max_bytes);u&&(i.label=u);let l=String(t.unlockEntity||"").trim();(l.startsWith("lock.")||l.startsWith("cover."))&&(i.unlock_entity=l),o[n]=i,e.entity.stageSystemSetting("camera_configs",o),on(e)}function yi(e){let t=e.cameraConfigModal,n=()=>{e.cameraConfigModal.open&&on(e)},o=v=>{Le(v)||n()},i=Ae(n);if(!t.open||!t.cameraId)return a`<dialog
      id="latter-camera-config-modal"
      aria-labelledby="latter-cam-cfg-title"
      closedby="any"
      @cancel=${i.onCancel}
      @close=${o}
      @pointerdown=${i.onPointerDown}
      @click=${i.onClick}
      class="studio-dialog"
    >
      ${s}
    </dialog>`;let u=e.state?.catalog||{},l=(u.cameras||[]).find(v=>v.id===t.cameraId),r=le(l?.name,t.cameraId),g=u.locks||[],b=u.garages||[],_=!t.unlockEntity||g.some(v=>v.id===t.unlockEntity)||b.some(v=>v.id===t.unlockEntity);return a`<dialog
    id="latter-camera-config-modal"
    aria-labelledby="latter-cam-cfg-title"
    closedby="any"
    @cancel=${i.onCancel}
    @close=${o}
    @pointerdown=${i.onPointerDown}
    @click=${i.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-cam-cfg-title" class="dialog-title">
          ${e.t("shared.cam_cfg_title")}
        </h1>
      </div>
      <p class="dialog-text">
        ${r!==t.cameraId?`${r} (${t.cameraId})`:t.cameraId}
      </p>
      ${e.modalError?a`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${e.modalError}</span></div>
          </div>`:s}

      <div class="settings-list">
        ${H({label:e.t("shared.cam_cfg_label"),description:e.t("shared.cam_cfg_label_desc"),forId:"cam-cfg-label",control:a`<input
            id="cam-cfg-label"
            type="text"
            maxlength=${String(te.camera_name_max_bytes)}
            placeholder=${r}
            .value=${K(t.label)}
            @input=${v=>{e.cameraConfigModal={...e.cameraConfigModal,label:v.currentTarget.value}}}
          />`})}

        ${z({id:"cam-cfg-listen",label:e.t("shared.cam_cfg_listen"),description:e.t("shared.cam_cfg_listen_desc"),checked:t.showListen,onChange:v=>{e.cameraConfigModal={...e.cameraConfigModal,showListen:v},e.host.requestUpdate()}})}

        ${z({id:"cam-cfg-talk",label:e.t("shared.cam_cfg_talk"),description:l?.has_talkback?e.t("shared.cam_cfg_talk_desc"):e.t("shared.cam_cfg_talk_no_speaker_desc"),checked:t.showTalk,onChange:v=>{e.cameraConfigModal={...e.cameraConfigModal,showTalk:v},e.host.requestUpdate()}})}

        ${z({id:"cam-cfg-reply",label:e.t("shared.cam_cfg_reply"),description:e.t("shared.cam_cfg_reply_desc"),checked:t.showReply,onChange:v=>{e.cameraConfigModal={...e.cameraConfigModal,showReply:v},e.host.requestUpdate()}})}

        ${H({label:e.t("shared.cam_cfg_unlock"),description:e.t("shared.cam_cfg_unlock_desc"),forId:"cam-cfg-unlock",control:a`<select
            id="cam-cfg-unlock"
            .value=${C(t.unlockEntity)}
            @change=${v=>{e.cameraConfigModal={...e.cameraConfigModal,unlockEntity:v.currentTarget.value},e.host.requestUpdate()}}
          >
            <option value="" .selected=${C(!t.unlockEntity)}>
              ${e.t("shared.cam_cfg_unlock_none")}
            </option>
            ${!_&&t.unlockEntity?a`<option value=${t.unlockEntity} .selected=${C(!0)}>${t.unlockEntity}</option>`:s}
            ${g.length?a`<optgroup label=${e.t("shared.door_locks")}>
                  ${g.map(v=>a`<option value=${v.id} .selected=${C(t.unlockEntity===v.id)}>
                      ${le(v.name,v.id)}
                    </option>`)}
                </optgroup>`:s}
            ${b.length?a`<optgroup label=${e.t("shared.garage_doors")}>
                  ${b.map(v=>a`<option value=${v.id} .selected=${C(t.unlockEntity===v.id)}>
                      ${le(v.name,v.id)}
                    </option>`)}
                </optgroup>`:s}
          </select>`})}
      </div>

      <div class="dialog-actions">
        <button type="button" @click=${n} class="btn btn-secondary">
          ${e.t("action.cancel")}
        </button>
        <button
          id="cam-cfg-save"
          type="button"
          @click=${()=>Io(e)}
          class="btn btn-primary"
        >
          ${e.t("action.save")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}function xo(e){let t=e.getContext("2d");if(!t)return;let n=e.width,o=n/2,i=t.createImageData(n,n),u=i.data;for(let l=0;l<n;l+=1)for(let r=0;r<n;r+=1){let g=r-o,b=l-o,_=Math.sqrt(g*g+b*b),v=(l*n+r)*4;if(_>o){u[v+3]=0;continue}let m=Math.min(1,_/o),p=(Math.atan2(b,g)*180/Math.PI+360)%360,[f,w,d]=Un(p,m,1);u[v]=f,u[v+1]=w,u[v+2]=d,u[v+3]=255}t.putImageData(i,0,0)}function $i(e,t){let n=e.getBoundingClientRect();if(!n.width||!n.height)return null;let o=n.width/2,i=n.height/2,u=t.clientX-n.left-o,l=t.clientY-n.top-i,r=Math.min(o,i),g=Math.min(1,Math.sqrt(u*u+l*l)/r),b=(Math.atan2(l,u)*180/Math.PI+360)%360;return Wn(b,g,1)}var La=new WeakMap;function wi(e){let t=La.get(e);return t||(t={rafId:null,pendingHex:null},La.set(e,t)),t}function It(e){let t=La.get(e);t&&(t.rafId!==null&&typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(t.rafId),t.rafId=null,t.pendingHex=null),e.cancelTransientTimer("color_wheel_raf")}function Yt(e,t){let n=t.pendingHex;t.pendingHex=null,n&&e.colorWheelModal.open&&e.host.isConnected!==!1&&n!==e.colorWheelModal.hex&&(e.colorWheelModal={...e.colorWheelModal,hex:n},e.host.requestUpdate())}function Si(e,t){if(t.colorWheelModal.open&&!t.colorWheelModal.painted){let n=e.getElementById("latter-cw-canvas");n&&(xo(n),t.colorWheelModal.painted=!0)}else t.colorWheelModal.open||(It(t),t.colorWheelModal.painted&&(t.colorWheelModal.painted=!1))}function ki(e){let t=e.colorWheelModal,n=()=>{e.colorWheelModal.open&&!e.colorWheelModal.busy&&(It(e),e.clearFieldError("latter-cw-hex"),e.tools.closeColorWheelModal())},o=h=>{Le(h)||n()},i=Ae(n,()=>e.colorWheelModal.busy);if(!t.open)return a`<dialog
      id="latter-cw-modal"
      aria-labelledby="latter-cw-title"
      closedby=${t.busy?"none":"any"}
      @cancel=${i.onCancel}
      @close=${o}
      @pointerdown=${i.onPointerDown}
      @click=${i.onClick}
      class="studio-dialog"
    >
      ${s}
    </dialog>`;let u=h=>{let $=h,P=$.currentTarget;P.setPointerCapture?.($.pointerId);let R=$i(P,$);R&&R!==e.colorWheelModal.hex&&(It(e),e.colorWheelModal={...e.colorWheelModal,hex:R},e.host.requestUpdate())},l=h=>{let $=h;if($.buttons===0)return;let P=$.currentTarget,R=$i(P,$);if(!R)return;let k=wi(e),D=k.pendingHex??e.colorWheelModal.hex;R!==D&&(k.pendingHex=R,k.rafId===null&&(typeof requestAnimationFrame=="function"?(e.registerTransientTimer("color_wheel_raf",()=>It(e)),k.rafId=requestAnimationFrame(()=>{k.rafId=null,Yt(e,k),e.cancelTransientTimer("color_wheel_raf")})):Yt(e,k)))},r=h=>{let $=h,P=$.currentTarget;P.hasPointerCapture?.($.pointerId)&&P.releasePointerCapture($.pointerId);let R=La.get(e);R&&(R.rafId!==null&&typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(R.rafId),R.rafId=null,Yt(e,R),e.cancelTransientTimer("color_wheel_raf"))},g=h=>{let $=h.toUpperCase();e.clearFieldError("latter-cw-hex");let P=wi(e),R=P.pendingHex??e.colorWheelModal.hex;$!==R&&(P.pendingHex=$,P.rafId===null&&(typeof requestAnimationFrame=="function"?(e.registerTransientTimer("color_wheel_raf",()=>It(e)),P.rafId=requestAnimationFrame(()=>{P.rafId=null,Yt(e,P),e.cancelTransientTimer("color_wheel_raf")})):Yt(e,P)))},b=h=>{g(h.currentTarget.value)},_=h=>{let $=h.currentTarget.value.toUpperCase();It(e),e.clearFieldError("latter-cw-hex"),$!==e.colorWheelModal.hex&&(e.colorWheelModal={...e.colorWheelModal,hex:$},e.host.requestUpdate())},v=h=>{let $=h.currentTarget.value.toUpperCase();$e($)&&e.clearFieldError("latter-cw-hex"),e.colorWheelModal={...e.colorWheelModal,hex:$},e.host.requestUpdate()},m=h=>{e.colorWheelModal={...e.colorWheelModal,name:h.currentTarget.value}},p=$e(t.hex),f=p?t.hex:Kt(e.host),w=e.fieldErrors["latter-cw-hex"]||"",d=!!w||t.hex.trim()!==""&&!p;return a`<dialog
    id="latter-cw-modal"
    aria-labelledby="latter-cw-title"
    closedby=${t.busy?"none":"any"}
    @cancel=${i.onCancel}
    @close=${o}
    @pointerdown=${i.onPointerDown}
    @click=${i.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-cw-title" class="dialog-title">${e.t("dialogs.cw_title")}</h1>
      ${e.modalError?a`<div role="alert" class="alert alert-error">${e.modalError}</div>`:s}
      <div class="color-wheel" aria-hidden="true">
        <canvas
          id="latter-cw-canvas"
          width="220"
          height="220"
          @pointerdown=${u}
          @pointermove=${l}
          @pointerup=${r}
          @pointercancel=${r}
          @lostpointercapture=${r}
        ></canvas>
      </div>
      <div class="color-hex-row">
        <input
          type="color"
          id="latter-cw-native"
          aria-label=${e.t("dialogs.cw_color_aria")}
          .value=${C(f)}
          @input=${b}
          @change=${_}
        />
        <input
          type="text"
          id="latter-cw-hex"
          aria-label=${e.t("dialogs.cw_hex_aria")}
          aria-invalid=${d?"true":s}
          aria-describedby=${w?"latter-cw-hex-error":s}
          placeholder="#RRGGBB"
          maxlength="7"
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          .value=${K(t.hex)}
          @input=${v}
        />
      </div>
      ${w?a`<span id="latter-cw-hex-error" class="field-error-text">${w}</span>`:s}
      <div class="stacked-field">
        <label for="latter-cw-name">${e.t("dialogs.cw_name_label")}</label>
        <input
          type="text"
          id="latter-cw-name"
          maxlength=${String(W.custom_color_name_max_len)}
          placeholder=${e.t("dialogs.cw_name_placeholder")}
          .value=${K(t.name)}
          @input=${m}
        />
      </div>
      <div class="dialog-actions">
        <button
          type="button"
          ?disabled=${t.busy}
          @click=${n}
          class="btn btn-secondary"
        >
          ${e.t("action.cancel")}
        </button>
        <button
          type="button"
          ?disabled=${t.busy}
          @click=${()=>{e.tools.saveColorWheelSelection()}}
          class="btn btn-primary"
        >
          ${e.t("action.save_color")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}function Ci(e){let t=e.resetModal,n=()=>{e.resetModal.open&&!e.resetModal.busy&&e.tools.closeResetDeviceModal()},o=l=>{Le(l)||n()},i=Ae(n,()=>e.resetModal.busy),u=e.state?.config?.kind==="ble_tag";return t.open?a`<dialog
    id="latter-reset-modal"
    aria-labelledby="latter-reset-title"
    aria-describedby="latter-reset-desc"
    closedby=${t.busy?"none":"any"}
    @cancel=${i.onCancel}
    @close=${o}
    @pointerdown=${i.onPointerDown}
    @click=${i.onClick}
    class="studio-dialog confirm-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-reset-title" class="dialog-title">
          ${e.t("confirm.reset_device.title")}
        </h1>
        <span class="chip chip-warning confirm-blast-badge">
          ${e.t("confirm.blast_radius_one")}
        </span>
      </div>
      ${e.modalError?a`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${e.modalError}</span></div>
          </div>`:s}
      <div class="settings-list">
        ${u?s:z({id:"latter-reset-device-settings",label:e.t("confirm.reset_device.device_settings"),description:e.t("confirm.reset_device.device_settings_desc"),disabled:t.busy,checked:t.deviceSettings,onChange:l=>{e.resetModal={...e.resetModal,deviceSettings:l},e.host.requestUpdate()}})}
        ${z({id:"latter-reset-latter-options",label:e.t("confirm.reset_device.latter_options"),description:u?e.t("confirm.reset_ble_tag.latter_desc"):e.t("confirm.reset_device.latter_options_desc"),disabled:t.busy,checked:t.latterOptions,onChange:l=>{e.resetModal={...e.resetModal,latterOptions:l},e.host.requestUpdate()}})}
      </div>
      <p id="latter-reset-desc" class="dialog-text">
        ${u?e.t("confirm.reset_ble_tag.body"):e.t("confirm.reset_device.body")}
      </p>
      <div class="dialog-actions with-secondary">
        <button
          type="button"
          ?disabled=${t.busy||!e.activeSubentryId}
          @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}}
          class="btn btn-text btn-compact"
        >
          ${e.t("action.download_backup_first")}
        </button>
        <div class="dialog-actions-end">
          <button
            type="button"
            autofocus
            ?disabled=${t.busy}
            @click=${n}
            class="btn btn-secondary"
          >
            ${e.t("action.cancel")}
          </button>
          <button
            type="button"
            id="latter-reset-confirm-btn"
            ?disabled=${t.busy||(u||!t.deviceSettings)&&!t.latterOptions}
            @click=${()=>{e.tools.confirmResetDevice()}}
            class="btn btn-danger-filled"
          >
            ${e.t("confirm.reset_device.confirm")}
          </button>
        </div>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`:a`<dialog
      id="latter-reset-modal"
      aria-labelledby="latter-reset-title"
      closedby=${t.busy?"none":"any"}
      @cancel=${i.onCancel}
      @close=${o}
      @pointerdown=${i.onPointerDown}
      @click=${i.onClick}
      class="studio-dialog confirm-dialog"
    >
      ${s}
    </dialog>`}function Ti(e){let t=e.addBleModal,n=()=>{e.addBleModal.open&&!e.addBleModal.busy&&(e.clearFieldError("ble-custom-name"),e.clearFieldError("ble-custom-addr"),e.tools.closeAddBleModal())},o=_=>{Le(_)||n()},i=Ae(n,()=>e.addBleModal.busy);if(!t.open)return a`<dialog
      id="latter-add-dev-modal"
      aria-labelledby="latter-add-dev-title"
      closedby=${t.busy?"none":"any"}
      @cancel=${i.onCancel}
      @close=${o}
      @pointerdown=${i.onPointerDown}
      @click=${i.onClick}
      class="studio-dialog"
    >
      ${s}
    </dialog>`;let u=e.state?.catalog?.persons||[],l=e.state?.discovered_ble_devices||[],r=e.fieldErrors["ble-custom-name"]||"",g=e.fieldErrors["ble-custom-addr"]||"",b=_=>{let v=!e.addBleModal.name.trim(),m=!e.addBleModal.address.trim();v?e.setFieldError("ble-custom-name",e.t("discovered.add_ble_missing_fields")):e.clearFieldError("ble-custom-name"),m?e.setFieldError("ble-custom-addr",e.t("discovered.add_ble_missing_fields")):e.clearFieldError("ble-custom-addr"),(v||m)&&_.currentTarget?.closest(".dialog-body")?.querySelector(v?"#ble-custom-name":"#ble-custom-addr")?.focus(),e.tools.confirmAddBleModal()};return a`<dialog
    id="latter-add-dev-modal"
    aria-labelledby="latter-add-dev-title"
    closedby=${t.busy?"none":"any"}
    @cancel=${i.onCancel}
    @close=${o}
    @pointerdown=${i.onPointerDown}
    @click=${i.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-add-dev-title" class="dialog-title">${e.t("dialogs.ble_title")}</h1>
      <p class="dialog-text">${e.t("dialogs.ble_body")}</p>
      ${e.modalError?a`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${e.modalError}</span></div>
          </div>`:s}
      <div class="stacked-field">
        <label for="ble-candidate-picker">${e.t("dialogs.ble_discovered_label")}</label>
        <select
          id="ble-candidate-picker"
          .value=${C(t.candidateAddr)}
          @change=${_=>e.tools.selectBleCandidateInModal(_.currentTarget.value)}
        >
          <option value="" .selected=${C(!t.candidateAddr)}>
            ${e.t("dialogs.ble_enter_manually")}
          </option>
          ${t.candidateAddr&&!l.some(_=>(_.target_address||"")===t.candidateAddr)?a`<option value=${t.candidateAddr} .selected=${C(!0)} disabled>
                ${t.candidateAddr}
              </option>`:s}
          ${l.map(_=>{let v=_.target_address||"",m=_.label||`${_.title||v}${_.area_name?` (${_.area_name})`:""}`;return a`<option value=${v} .selected=${C(v===t.candidateAddr)}>
              ${m}
            </option>`})}
        </select>
      </div>
      <div class="stacked-field">
        <label for="ble-custom-name">${e.t("dialogs.ble_name_label")}</label>
        <input
          type="text"
          id="ble-custom-name"
          maxlength=${String(W.device_group_name_max_len)}
          required
          aria-invalid=${r?"true":s}
          aria-describedby=${r?"ble-custom-name-error":s}
          placeholder=${e.t("dialogs.ble_name_placeholder")}
          .value=${K(t.name)}
          @input=${_=>{e.clearFieldError("ble-custom-name"),e.addBleModal={...e.addBleModal,name:_.currentTarget.value}}}
        />
        ${r?a`<span id="ble-custom-name-error" class="field-error-text">${r}</span>`:s}
      </div>
      <div class="stacked-field">
        <label for="ble-custom-addr">${e.t("dialogs.ble_addr_label")}</label>
        <input
          type="text"
          id="ble-custom-addr"
          maxlength=${String(W.entity_id_max_len)}
          required
          aria-invalid=${g?"true":s}
          aria-describedby=${g?"ble-custom-addr-error ble-custom-addr-help":"ble-custom-addr-help"}
          placeholder=${e.t("dialogs.ble_addr_placeholder")}
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          .value=${K(t.address)}
          @input=${_=>{e.clearFieldError("ble-custom-addr"),e.addBleModal={...e.addBleModal,address:_.currentTarget.value}}}
          class="mono"
        />
        ${g?a`<span id="ble-custom-addr-error" class="field-error-text">${g}</span>`:s}
        <span id="ble-custom-addr-help" class="help-text">${e.t("dialogs.ble_addr_help")}</span>
      </div>
      <div class="stacked-field">
        <label for="ble-custom-person">${e.t("dialogs.ble_person_label")}</label>
        <select
          id="ble-custom-person"
          .value=${C(t.assignedPerson)}
          @change=${_=>{e.addBleModal={...e.addBleModal,assignedPerson:_.currentTarget.value}}}
        >
          ${it(u,t.assignedPerson,e.t("common.unassigned"))}
        </select>
      </div>
      <div class="dialog-actions">
        <button type="button" ?disabled=${t.busy} @click=${n} class="btn btn-secondary">
          ${e.t("action.cancel")}
        </button>
        <button
          type="button"
          ?disabled=${t.busy}
          @click=${b}
          class="btn btn-primary"
        >
          ${e.t("action.add_ble_tag")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}function Ei(e){let t=e.saveGroupModal,n=()=>{e.saveGroupModal.open&&!e.saveGroupModal.busy&&(e.clearFieldError("save-group-name"),e.groups.closeSaveGroupModal())},o=l=>{Le(l)||n()},i=Ae(n,()=>!!e.saveGroupModal.busy);if(!t.open)return a`<dialog
      id="latter-save-group-modal"
      aria-labelledby="latter-save-group-title"
      closedby=${t.busy?"none":"any"}
      @cancel=${i.onCancel}
      @close=${o}
      @pointerdown=${i.onPointerDown}
      @click=${i.onClick}
      class="studio-dialog"
    >
      ${s}
    </dialog>`;let u=e.fieldErrors["save-group-name"]||"";return a`<dialog
    id="latter-save-group-modal"
    aria-labelledby="latter-save-group-title"
    closedby=${t.busy?"none":"any"}
    @cancel=${i.onCancel}
    @close=${o}
    @pointerdown=${i.onPointerDown}
    @click=${i.onClick}
    class="studio-dialog"
  >
    <div class="dialog-body">
      <h1 id="latter-save-group-title" class="dialog-title">
        ${e.t("dialogs.save_group_title")}
      </h1>
      <p class="dialog-text">${e.t("dialogs.save_group_body")}</p>
      ${e.modalError?a`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${e.modalError}</span></div>
          </div>`:s}
      <div class="stacked-field">
        <label for="save-group-name">${e.t("groups.group_name")}</label>
        <input
          type="text"
          id="save-group-name"
          maxlength=${String(W.device_group_name_max_len)}
          required
          aria-invalid=${u?"true":s}
          aria-describedby=${u?"save-group-name-error":s}
          placeholder=${e.t("dialogs.save_group_name_placeholder")}
          .value=${K(t.name)}
          @input=${l=>{e.clearFieldError("save-group-name"),e.saveGroupModal={...e.saveGroupModal,name:l.currentTarget.value}}}
        />
        ${u?a`<span id="save-group-name-error" class="field-error-text">${u}</span>`:s}
      </div>
      <div class="stacked-field">
        <label for="save-group-desc">${e.t("groups.description_optional")}</label>
        <input
          type="text"
          id="save-group-desc"
          maxlength=${String(W.device_group_desc_max_len)}
          placeholder=${e.t("dialogs.save_group_desc_placeholder")}
          .value=${K(t.description)}
          @input=${l=>{e.saveGroupModal={...e.saveGroupModal,description:l.currentTarget.value}}}
        />
      </div>
      <div class="settings-list">
        ${z({id:"save-group-include-display",label:e.t("groups.include_display"),description:e.t("groups.include_display_desc"),checked:!!t.includeDisplay,onChange:l=>{e.saveGroupModal={...e.saveGroupModal,includeDisplay:l},e.host.requestUpdate()}})}
        ${z({id:"save-group-include-interface",label:e.t("groups.include_interface"),description:e.t("groups.include_interface_desc"),checked:!!t.includeInterface,onChange:l=>{e.saveGroupModal={...e.saveGroupModal,includeInterface:l},e.host.requestUpdate()}})}
      </div>
      <div class="dialog-actions">
        <button type="button" ?disabled=${!!t.busy} @click=${n} class="btn btn-secondary">
          ${e.t("action.cancel")}
        </button>
        <button
          type="button"
          id="latter-save-group-confirm-btn"
          ?disabled=${!!t.busy}
          @click=${l=>{e.saveGroupModal.name.trim()?e.clearFieldError("save-group-name"):(e.setFieldError("save-group-name",e.t("groups.enter_name_error")),l.currentTarget?.closest(".dialog-body")?.querySelector("#save-group-name")?.focus()),e.groups.confirmSaveGroupModal()}}
          class="btn btn-primary"
        >
          ${e.t("action.save_group")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}var Do="M10,4H4C2.89,4 2,4.89 2,6V18A2,2 0 0,0 4,20H20A2,2 0 0,0 22,18V8C22,6.89 21.1,6 20,6H12L10,4Z",Xt=W.media_import_batch_max,Jt=ct;function Pi(e){let t=e.mediaImportModal,n=()=>{e.mediaImportModal.open&&!e.mediaImportModal.importing&&e.entity.closeMediaImportModal()},o=$=>{Le($)||n()},i=Ae(n,()=>e.mediaImportModal.importing);if(!t.open)return a`<dialog
      id="latter-media-import-modal"
      aria-labelledby="latter-media-import-title"
      closedby=${t.importing?"none":"any"}
      @cancel=${i.onCancel}
      @close=${o}
      @pointerdown=${i.onPointerDown}
      @click=${i.onClick}
      class="studio-dialog photo-dialog"
    >
      ${s}
    </dialog>`;let u=e.state?.photo_collections||[],l=t.images.filter($=>!$.too_large),r=l.slice(0,Xt),g=new Set(t.selectedPaths),b=r.length>0&&r.every($=>g.has($.relpath)),_=Math.max(1,Math.ceil(t.images.length/Jt)),v=Math.max(1,Math.min(t.page||1,_)),m=t.images.slice((v-1)*Jt,v*Jt),p=t.subpath?t.subpath.split("/").filter(Boolean):[],f=(p.length>0?p[p.length-1]:void 0)??(t.root||e.t("media_import.default_root")),w=$=>{if(!g.has($)&&t.selectedPaths.length>=Xt){e.showToast(e.t("media_import.batch_limit_error",{max:Xt}),!0);return}let P=g.has($)?t.selectedPaths.filter(R=>R!==$):[...t.selectedPaths,$];e.mediaImportModal={...e.mediaImportModal,selectedPaths:P},e.host.requestUpdate()},d=()=>{if(b){e.mediaImportModal={...e.mediaImportModal,selectedPaths:[]},e.host.requestUpdate();return}let $=r.map(P=>P.relpath);e.mediaImportModal={...e.mediaImportModal,selectedPaths:$},l.length>Xt&&e.showToast(e.t("media_import.batch_limit_selected",{max:Xt})),e.host.requestUpdate()},h=t.importing?e.t("media_import.importing_btn"):t.selectedPaths.length===1?e.t("media_import.import_btn_one"):e.t("media_import.import_btn_many",{count:I(t.selectedPaths.length,e.hass,0)});return a`<dialog
    id="latter-media-import-modal"
    aria-labelledby="latter-media-import-title"
    closedby=${t.importing?"none":"any"}
    @cancel=${i.onCancel}
    @close=${o}
    @pointerdown=${i.onPointerDown}
    @click=${i.onClick}
    class="studio-dialog photo-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-media-import-title" class="dialog-title">
          ${e.t("media_import.title")}
        </h1>
        ${t.roots.length>1?a`<select
              id="media-import-root-select"
              aria-label=${e.t("media_import.root_label")}
              ?disabled=${t.loading||t.importing}
              .value=${C(t.root)}
              @change=${$=>{e.entity.browseMediaFolder($.currentTarget.value,"")}}
            >
              ${t.roots.map($=>a`<option value=${$.id} .selected=${C($.id===t.root)}>
                  ${$.name}
                </option>`)}
            </select>`:s}
      </div>

      <p class="dialog-text">${e.t("media_import.subtitle")}</p>

      ${e.modalError?a`<div role="alert" class="alert alert-error">
            <div class="alert-body"><span>${e.modalError}</span></div>
          </div>`:s}

      ${t.error?a`<div role="alert" class="alert alert-error">
            <span>${t.error}</span>
          </div>`:s}

      ${t.roots.length>0?a`<nav class="media-breadcrumbs" aria-label=${e.t("media_import.root_label")}>
            ${t.parentSubpath!==null?a`<button
                  type="button"
                  id="btn-media-up"
                  ?disabled=${t.loading||t.importing}
                  @click=${()=>{e.entity.browseMediaFolder(t.root,t.parentSubpath||"")}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("media_import.up_folder")}
                </button>`:s}
            <button
              type="button"
              ?disabled=${t.loading||t.importing||!t.subpath}
              aria-current=${t.subpath?s:"page"}
              @click=${()=>{e.entity.browseMediaFolder(t.root,"")}}
              class="btn btn-text btn-compact"
            >
              ${t.roots.find($=>$.id===t.root)?.name||t.root}
            </button>
            ${p.map(($,P)=>{let R=p.slice(0,P+1).join("/"),k=P===p.length-1;return a`<span aria-hidden="true">/</span>
                <button
                  type="button"
                  ?disabled=${t.loading||t.importing||k}
                  aria-current=${k?"page":s}
                  @click=${()=>{e.entity.browseMediaFolder(t.root,R)}}
                  class="btn btn-text btn-compact"
                >
                  ${$}
                </button>`})}
            ${l.length>0?a`<button
                  type="button"
                  id="btn-media-select-all"
                  ?disabled=${t.loading||t.importing}
                  @click=${d}
                  class="btn btn-secondary btn-compact"
                >
                  ${b?e.t("media_import.clear_folder_selection"):e.t("media_import.select_all_folder")}
                </button>`:s}
          </nav>`:s}

      <div class="media-scroll-area">
        ${t.loading?a`<div role="status" class="loading-state">${e.t("common.loading")}</div>`:t.roots.length===0&&!t.error?a`<p class="empty-state">${e.t("media_import.empty_roots")}</p>`:t.folders.length===0&&t.images.length===0?a`<p class="empty-state">${e.t("media_import.empty_folder")}</p>`:a`${t.folders.length>0?a`<div class="media-folder-list">
                        ${t.folders.map($=>a`<button
                            type="button"
                            ?disabled=${t.importing}
                            @click=${()=>{e.entity.browseMediaFolder(t.root,$.subpath)}}
                            class="media-folder-btn"
                          >
                            ${ve(Do)}
                            <span>${$.name}</span>
                          </button>`)}
                      </div>`:s}
                  ${t.images.length>0?a`<div class="photo-grid">
                        ${m.map($=>{let P=g.has($.relpath);return a`<div class="photo-tile ${P?"selected":""}">
                            <button
                              type="button"
                              aria-label=${$.name}
                              aria-pressed=${P?"true":"false"}
                              ?disabled=${$.too_large||t.importing}
                              @click=${()=>w($.relpath)}
                              class="photo-tile-thumb-btn"
                            >
                              <span class="photo-tile-check-badge" aria-hidden="true">
                                ${P?"\u2713":""}
                              </span>
                              ${$.thumb_url?a`<img
                                    src=${$.thumb_url}
                                    alt=""
                                    loading="lazy"
                                    decoding="async"
                                    width="180"
                                    height="180"
                                    class="photo-tile-img"
                                  />`:s}
                              ${$.too_large?a`<span class="photo-tile-badge">
                                    ${e.t("media_import.too_large")}
                                  </span>`:$.already_imported?a`<span class="photo-tile-badge">
                                      ${e.t("media_import.already_imported")}
                                    </span>`:s}
                            </button>
                            <div class="photo-tile-meta">
                              <span class="photo-tile-name">${$.name}</span>
                            </div>
                          </div>`})}
                      </div>
                      ${_>1?a`<nav
                            aria-label=${e.t("common.pagination_nav_aria")}
                            class="photo-pagination"
                          >
                            <span class="row-description">
                              ${e.t("photos.page_status",{start:I((v-1)*Jt+1,e.hass,0),end:I(Math.min(v*Jt,t.images.length),e.hass,0),total:I(t.images.length,e.hass,0)})}
                            </span>
                            <div class="photo-toolbar-end">
                              <button
                                type="button"
                                id="btn-media-page-prev"
                                ?disabled=${v<=1||t.importing}
                                @click=${()=>{e.mediaImportModal={...e.mediaImportModal,page:Math.max(1,v-1)},e.host.requestUpdate()}}
                                class="btn btn-secondary btn-compact"
                              >
                                ${e.t("photos.prev_page")}
                              </button>
                              <button
                                type="button"
                                id="btn-media-page-next"
                                ?disabled=${v>=_||t.importing}
                                @click=${()=>{e.mediaImportModal={...e.mediaImportModal,page:Math.min(_,v+1)},e.host.requestUpdate()}}
                                class="btn btn-secondary btn-compact"
                              >
                                ${e.t("photos.next_page")}
                              </button>
                            </div>
                          </nav>`:s}`:s}`}
      </div>

      ${t.images.length>0?a`<div class="stack">
            <div class="input-action-row">
              <select
                id="media-import-collection"
                aria-label=${e.t("media_import.collection_label")}
                ?disabled=${t.importing||t.useNewFolderCollection}
                .value=${C(t.collectionId)}
                @change=${$=>{e.mediaImportModal={...e.mediaImportModal,collectionId:$.currentTarget.value},e.host.requestUpdate()}}
              >
                <option value="" .selected=${C(!t.collectionId)}>
                  ${e.t("photo_upload.no_collection")}
                </option>
                ${u.map($=>a`<option value=${$.id} .selected=${C(t.collectionId===$.id)}>
                    ${$.name}
                  </option>`)}
              </select>
              <button
                type="button"
                id="btn-media-new-col-from-folder"
                aria-pressed=${t.useNewFolderCollection?"true":"false"}
                ?disabled=${t.importing}
                @click=${()=>{let $=!t.useNewFolderCollection;e.mediaImportModal={...e.mediaImportModal,useNewFolderCollection:$,newCollectionName:$?f:""},e.host.requestUpdate()}}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("media_import.new_from_folder")}
              </button>
            </div>
            ${t.useNewFolderCollection?a`<div class="stacked-field">
                  <label for="media-import-new-col-name">
                    ${e.t("media_import.new_collection_name")}
                  </label>
                  <input
                    type="text"
                    id="media-import-new-col-name"
                    maxlength=${String(W.photo_collection_name_max_len)}
                    ?disabled=${t.importing}
                    .value=${K(t.newCollectionName)}
                    @input=${$=>{e.mediaImportModal={...e.mediaImportModal,newCollectionName:$.currentTarget.value}}}
                  />
                </div>`:s}
          </div>`:s}

      ${t.importing&&e.mediaImportProgress?a`<div class="stack">
            <div role="status" class="photo-upload-status">
              <span>
                ${e.t("media_import.progress_batch",{done:I(e.mediaImportProgress.done,e.hass,0),total:I(e.mediaImportProgress.total,e.hass,0)})}
              </span>
            </div>
            <progress
              aria-label=${e.t("media_import.importing_btn")}
              max=${String(Math.max(1,e.mediaImportProgress.total))}
              value=${String(e.mediaImportProgress.done)}
              class="upload-progress"
            ></progress>
          </div>`:s}

      <div class="dialog-actions">
        <button
          type="button"
          ?disabled=${t.importing}
          @click=${n}
          class="btn btn-secondary"
        >
          ${e.t("action.cancel")}
        </button>
        <button
          type="button"
          id="btn-media-import-confirm"
          ?disabled=${t.importing||t.selectedPaths.length===0}
          @click=${()=>{e.entity.importSelectedMedia()}}
          class="btn btn-primary"
        >
          ${h}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}var Mi=ct,Ro=120,Aa=new WeakMap;function sn(e){let t=Aa.get(e);t&&(t.timer!==null&&(clearTimeout(t.timer),t.timer=null),t.committedQuery=e.photoPickerModal.search),e.cancelTransientTimer("photo_picker_search")}function Oo(e,t){let n=Aa.get(e);n||(n={timer:null,committedQuery:e.photoPickerModal.search},Aa.set(e,n)),e.photoPickerModal={...e.photoPickerModal,search:t,page:1},e.cancelTransientTimer("photo_picker_search"),n.timer!==null&&(clearTimeout(n.timer),n.timer=null),n.timer=setTimeout(()=>{n.timer=null,n.committedQuery=e.photoPickerModal.search,e.cancelTransientTimer("photo_picker_search"),e.photoPickerModal.open&&e.host.isConnected!==!1&&e.entity.loadPhotoPickerPage(!0)},Ro),e.registerTransientTimer("photo_picker_search",()=>{sn(e)})}function Li(e){let t=e.photoPickerModal,n=()=>{e.photoPickerModal.open&&!e.photoPickerModal.busy&&(sn(e),e.entity.closePhotoPickerModal())},o=c=>{Le(c)||n()},i=Ae(n,()=>e.photoPickerModal.busy);if(!t.open)return sn(e),a`<dialog
      id="latter-photo-picker-modal"
      aria-labelledby="latter-photo-picker-title"
      closedby=${t.busy?"none":"any"}
      @cancel=${i.onCancel}
      @close=${o}
      @pointerdown=${i.onPointerDown}
      @click=${i.onClick}
      class="studio-dialog photo-dialog"
    >
      ${s}
    </dialog>`;let u=t.target==="screensaver"||t.target==="group_screensaver"||t.target==="batch_screensaver",r=(t.target==="wallpaper"||t.target==="screensaver")&&String(e.state?.config?.display_shape||"square")==="circle"?"circle":"",g=e.state?.photo_collections||[],b=Aa.get(e),_=b&&b.timer!==null?b.committedQuery:t.search;b&&b.timer===null&&(b.committedQuery=t.search);let v=t.items||[],m=t.total??v.length,p=Math.max(1,t.totalPages||1),f=Math.max(1,Math.min(t.page||1,p)),w=t.collectionPreviewItems||[],d=t.collectionPreviewTotal??w.length,h=t.selectedIds,$=new Set(h),P=c=>{if(t.singleOnly){let A=$.has(c)?[]:[c];e.photoPickerModal={...e.photoPickerModal,selectedIds:A},e.host.requestUpdate();return}if(!$.has(c)&&h.length>=W.photo_pool_ids_max){e.showToast(e.t("lists.max_entries_reached",{cap:W.photo_pool_ids_max}),!0);return}let S=$.has(c)?h.filter(A=>A!==c):[...h,c];e.photoPickerModal={...e.photoPickerModal,selectedIds:S},e.host.requestUpdate()},R=!t.busy&&(t.mode==="collection"?!!t.collectionId:h.length>0),k=u?e.t("photo_picker.title_screensaver"):e.t("photo_picker.title_wallpaper"),D=[{id:Ve,label:e.t("photos.filter_all")},{id:rt,label:e.t("photos.filter_defaults")},{id:dt,label:e.t("photos.filter_my_photos")},{id:Ct,label:e.t("photos.filter_uncategorized")}],M=()=>{let c=e.activeSubentryId,S=e.currentScope,A=t.target,V=t.mode,T=[...h],x=t.collectionId,L=t.search,G=t.filterCollection,j=t.page,Y=t.groupId,B=t.singleOnly,Z=t.batchKey,Q=J=>{if(e.currentScope!==S||S==="device"&&e.activeSubentryId!==c)return;let ye=J.length>0&&V==="photos"?B?[J[0]]:Array.from(new Set([...T,...J])).slice(0,W.photo_pool_ids_max):T;e.entity.openPhotoPickerModal(A,{groupId:Y,initialMode:V,initialCollectionId:x,initialSelectedIds:ye,singleOnly:B,batchKey:Z}),e.photoPickerModal={...e.photoPickerModal,search:L,filterCollection:G,page:j},e.entity.loadPhotoPickerPage(!0)};n(),e.entity.openPhotoUploadModal({defaultCollectionId:x.startsWith("col_")?x:"",onComplete:J=>{Q(J)}}),e.photoUploadModal={...e.photoUploadModal,onCancel:()=>{Q([])}}};return a`<dialog
    id="latter-photo-picker-modal"
    aria-labelledby="latter-photo-picker-title"
    closedby=${t.busy?"none":"any"}
    @cancel=${i.onCancel}
    @close=${o}
    @pointerdown=${i.onPointerDown}
    @click=${i.onClick}
    class="studio-dialog photo-dialog"
  >
    <div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-photo-picker-title" class="dialog-title">${k}</h1>
        <button
          type="button"
          id="btn-picker-quick-upload"
          ?disabled=${t.busy}
          @click=${M}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("photos.upload_btn")}
        </button>
      </div>

      ${e.modalError?a`<div role="alert" class="alert alert-error">${e.modalError}</div>`:s}
      ${t.error?a`<div role="alert" class="alert alert-error">${t.error}</div>`:s}

      ${t.singleOnly?s:a`<div
            role="radiogroup"
            aria-label=${e.t("photo_picker.mode_aria")}
            @keydown=${c=>ka(c,["photos","collection"],t.mode,S=>{e.photoPickerModal={...e.photoPickerModal,mode:S},e.entity.loadPhotoPickerPage(!0)},S=>`#btn-picker-mode-${S}`)}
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

      ${t.mode==="collection"?a`<div class="stack">
            <div class="stacked-field">
              <label for="photo-picker-collection-select">
                ${e.t("photo_picker.collection_label")}
              </label>
              <select
                id="photo-picker-collection-select"
                .value=${C(t.collectionId)}
                @change=${c=>{e.photoPickerModal={...e.photoPickerModal,collectionId:c.currentTarget.value},e.entity.loadPhotoPickerPage(!0)}}
              >
                ${D.map(c=>a`<option value=${c.id} .selected=${C(t.collectionId===c.id)}>
                    ${c.label}
                  </option>`)}
                ${g.map(c=>a`<option value=${c.id} .selected=${C(t.collectionId===c.id)}>
                    ${c.name} (${I(c.count,e.hass,0)})
                  </option>`)}
              </select>
            </div>
            <div class="photo-pool-preview">
              ${w.length>0?a`<div class="photo-pool-thumbs">
                    ${w.slice(0,5).map(c=>a`<img
                        src=${c.thumb_url||""}
                        alt=${c.name||c.id}
                        loading="lazy"
                        decoding="async"
                        width="48"
                        height="48"
                        class="photo-pool-thumb ${r}"
                      />`)}
                  </div>`:s}
              <div class="photo-pool-info">
                <span class="photo-pool-title">
                  ${Ta(e,t.collectionId)}
                </span>
                <span class="photo-pool-meta">
                  ${d===1?e.t("sys_overview.photos_count_one"):e.t("sys_overview.photos_count_many",{count:I(d,e.hass,0)})}
                </span>
              </div>
            </div>
          </div>`:a`<div class="stack">
            <search class="photo-toolbar">
              <input
                type="search"
                id="photo-picker-search"
                aria-label=${e.t("photos.search_aria")}
                placeholder=${e.t("photos.search_placeholder")}
                .value=${K(t.search)}
                @input=${c=>{Oo(e,c.currentTarget.value)}}
                class="photo-search-input"
              />
              <select
                id="photo-picker-filter-col"
                aria-label=${e.t("photo_picker.collection_label")}
                .value=${C(t.filterCollection)}
                @change=${c=>{e.photoPickerModal={...e.photoPickerModal,filterCollection:c.currentTarget.value,page:1},e.entity.loadPhotoPickerPage(!0)}}
              >
                ${D.map(c=>a`<option value=${c.id} .selected=${C(t.filterCollection===c.id)}>
                    ${c.label}
                  </option>`)}
                ${g.map(c=>a`<option
                    value=${c.id}
                    .selected=${C(t.filterCollection===c.id)}
                  >
                    ${c.name}
                  </option>`)}
              </select>
            </search>

            <div class="photo-toolbar">
              <span class="row-description">
                ${t.singleOnly?e.t("photo_picker.single_hint"):e.t("photo_picker.custom_hint")}
              </span>
              <span class="chip chip-primary">
                ${h.length===1?e.t("photo_picker.custom_selected_one"):e.t("photo_picker.custom_selected_many",{count:I(h.length,e.hass,0)})}
              </span>
              ${h.length>0?a`<button
                    type="button"
                    id="btn-picker-clear-custom"
                    ?disabled=${t.busy}
                    @click=${()=>{e.photoPickerModal={...e.photoPickerModal,selectedIds:[]},e.host.requestUpdate()}}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("photos.clear_selection")}
                  </button>`:s}
            </div>

            ${t.loading&&v.length===0?a`<p class="loading-state">${e.t("shell.loading")}</p>`:m===0?a`<p class="empty-state">
                    ${_.trim()?e.t("photo_picker.no_search_matches"):e.t("photo_picker.empty")}
                  </p>`:a`<div class="photo-picker-grid">
                    ${v.map(c=>{let S=$.has(c.id),A=c.thumb_url||"";return a`<button
                        type="button"
                        data-photo-id=${c.id}
                        aria-pressed=${S?"true":"false"}
                        @click=${()=>P(c.id)}
                        class="photo-picker-item ${S?"selected":""}"
                      >
                        ${A?a`<img
                              src=${A}
                              alt=""
                              loading="lazy"
                              decoding="async"
                              width="56"
                              height="56"
                              class="photo-picker-thumb ${r}"
                            />`:a`<span class="photo-picker-thumb ${r}" aria-hidden="true"></span>`}
                        <span class="photo-picker-name">${c.name||c.id}</span>
                        ${Ca(c)?a`<span class="chip chip-primary">
                              ${e.t("photos.badge_dynamic")}
                            </span>`:s}
                      </button>`})}
                  </div>
                  ${p>1?a`<nav
                        aria-label=${e.t("common.pagination_nav_aria")}
                        class="photo-pagination"
                      >
                        <span class="row-description">
                          ${e.t("photos.page_status",{start:I((f-1)*Mi+1,e.hass,0),end:I(Math.min(f*Mi,m),e.hass,0),total:I(m,e.hass,0)})}
                        </span>
                        <div class="photo-toolbar-end">
                          <button
                            type="button"
                            id="btn-picker-page-prev"
                            ?disabled=${f<=1||t.busy||t.loading}
                            @click=${()=>{e.photoPickerModal={...e.photoPickerModal,page:Math.max(1,f-1)},e.entity.loadPhotoPickerPage(!0)}}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("photos.prev_page")}
                          </button>
                          <button
                            type="button"
                            id="btn-picker-page-next"
                            ?disabled=${f>=p||t.busy||t.loading}
                            @click=${()=>{e.photoPickerModal={...e.photoPickerModal,page:Math.min(p,f+1)},e.entity.loadPhotoPickerPage(!0)}}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("photos.next_page")}
                          </button>
                        </div>
                      </nav>`:s}`}
          </div>`}

      <div class="dialog-actions">
        <button
          type="button"
          ?disabled=${t.busy}
          @click=${n}
          class="btn btn-secondary"
        >
          ${e.t("action.cancel")}
        </button>
        <button
          type="button"
          id="btn-picker-apply"
          ?disabled=${!R}
          @click=${()=>{e.entity.applyPhotoPickerModal()}}
          class="btn btn-primary"
        >
          ${e.t("photo_picker.apply_btn")}
        </button>
      </div>
    </div>
    <div data-dialog-live-polite role="status" aria-live="polite" aria-atomic="true" class="sr-only"></div>
  </dialog>`}var ln=!1,cn=!1;function Bo(){ln||(ln=!0,import("./latter-studio-chunk-latter-photo-dialogs-TFJE672B.js").catch(()=>{ln=!1}))}function Ho(){cn||(cn=!0,import("./latter-studio-chunk-latter-shortcut-modal-HIGY27GF.js").catch(()=>{cn=!1}))}var Ai=new WeakMap;function No(e){let t=Ai.get(e);return t||(t=[],Ai.set(e,t)),t}function Vo(e){let t=e.activeElement??(typeof document<"u"?document.activeElement:null);for(;t&&t.shadowRoot?.activeElement;)t=t.shadowRoot.activeElement;return typeof HTMLElement>"u"||!(t instanceof HTMLElement)||typeof document<"u"&&(t===document.body||t===document.documentElement)||t===e.host?null:t}function Ii(e){if(!(!e||!e.isConnected||typeof e.focus!="function")&&!("disabled"in e&&e.disabled))try{e.focus({preventScroll:!0})}catch{e.focus()}}function xi(e,t,n){if(n?.syncOpenStates!==!1){let o=!!t.confirmModal.open,i=[["latter-confirm-modal",o],["latter-reset-modal",t.resetModal.open],["latter-add-dev-modal",t.addBleModal.open],["latter-cw-modal",t.colorWheelModal.open],["latter-save-group-modal",t.saveGroupModal.open],["latter-app-config-modal",t.appConfigModal.open],["latter-camera-config-modal",t.cameraConfigModal.open],["latter-media-import-modal",t.mediaImportModal.open],["latter-photo-picker-modal",t.photoPickerModal.open]],u=[...i,["latter-shortcut-modal",t.shortcutModal.open],["latter-photo-upload-modal",t.photoUploadModal.open],["latter-photo-edit-modal",t.photoEditModal.open]],l=null;for(let[v,m]of u)if(o?v==="latter-confirm-modal":m){l=v;break}let r=No(e),g=Vo(e),b=null,_=null;if(l!==null){let v=r.findIndex(m=>m.id===l);v>=0?v<r.length-1&&(b=r[v+1]?.opener?.deref()??null,_=l,r.length=v+1):r.push({id:l,opener:g&&typeof WeakRef=="function"?new WeakRef(g):null})}else r.length>0&&(b=r[0]?.opener?.deref()??null,r.length=0);for(let[v,m]of i){if(o?v==="latter-confirm-modal":m)continue;let f=e.getElementById(v);if(f&&f.open&&typeof f.close=="function"){m&&o&&(f.dataset.suspendedByConfirm="1");try{f.close()}catch{f.removeAttribute("open")}}}for(let[v,m]of i){if(!(o?v==="latter-confirm-modal":m))continue;let f=e.getElementById(v);if(f&&!f.open&&typeof f.showModal=="function"){f.dataset?.suspendedByConfirm&&delete f.dataset.suspendedByConfirm;try{f.showModal()}catch{f.setAttribute("open","")}}}if(b&&b.isConnected)if(_){let v=e.getElementById(_);if(!v)for(let m of["latter-shortcut-modal","latter-photo-upload-dialog","latter-photo-edit-dialog"]){let f=e.querySelector(m)?.shadowRoot?.getElementById(_);if(f){v=f;break}}v&&v.contains(b)&&Ii(b)}else b.closest?.("dialog")||Ii(b)}Si(e,t)}function Di(e){return e.shortcutModal.open&&Ho(),(e.photoUploadModal.open||e.photoEditModal.open)&&Bo(),a`
    ${Ci(e)}
    ${Ti(e)}
    ${ki(e)}
    ${Ei(e)}
    ${hi(e)}
    ${yi(e)}
    ${e.shortcutModal.open?a`<latter-shortcut-modal .store=${e}></latter-shortcut-modal>`:s}
    ${e.photoUploadModal.open?a`<latter-photo-upload-dialog .store=${e}></latter-photo-upload-dialog>`:s}
    ${e.photoEditModal.open?a`<latter-photo-edit-dialog .store=${e}></latter-photo-edit-dialog>`:s}
    ${Pi(e)}
    ${Li(e)}
  `}function Ri(e){let t=e.state,n=t?.config||{},o=t?.capabilities||{},i=t?.live||{},u=e.entity.getPref("wake_word_mode"),l=u?String(u.value)==="Disabled":!1,r=e.entity.getPref("wake_screen_on_assist"),g=e.entity.getSectionItems("voice"),b=g.filter(B=>{if(B.domain==="assist_satellite"||B.domain==="timer_list")return!1;let Z=B.key||B.entity_id&&B.entity_id.split(".").pop()||"";return!(l&&(B.key==="wake_word"||B.key==="wake_word_n"||Z.endsWith("_wake_word")||Z.endsWith("_wake_word_n")))}),_=B=>B.trim().toLowerCase().replace(/[\s_-]+/g,"_"),v=new Set;for(let B of g){let Z=B.key||B.entity_id&&B.entity_id.split(".").pop()||"";if(B.key==="wake_word"||B.key==="wake_word_n"||Z.endsWith("_wake_word")||Z.endsWith("_wake_word_n")){let Q=String(B.state??"").trim(),J=Q.toLowerCase();Q&&J!=="no wake word"&&J!=="none"&&J!=="unknown"&&J!=="unavailable"&&v.add(_(Q))}}let m=l?[]:Hn.flatMap(B=>{let Z=e.entity.getPref(B.sensKey);if(!Z)return[];let Q=e.entity.getPref(B.cutoffKey),J=String(Z.value??"Slightly sensitive"),ye=Z.options||[],de=e.tPrefLabel(B.sensKey,Z.label),De=v.has(_(B.wakeWordName)),oe=`cfg-${B.sensKey}`,be=[H({forId:oe,label:de,labelHtml:a`<label for=${oe} class="row-label row-label-inline">
              <span>${de}</span>
              ${De?a`<span class="chip chip-primary">${e.t("dev_audio.ww_active_chip")}</span>`:s}
            </label>`,control:a`<select
              id=${oe}
              .value=${C(J)}
              @change=${X=>e.entity.stageDeviceSetting(B.sensKey,X.currentTarget.value,oe)}
            >
              ${ye.map(X=>a`<option value=${X} .selected=${C(X===J)}>
                  ${Sa(B.sensKey,X,e.tPrefOption(B.sensKey,X))}
                </option>`)}
            </select>`})];if(J==="Custom"&&Q){let X=Q.min??77,Re=Q.max??254,ge=Q.step??1,ke=Number(Q.value),Be=Number.isFinite(ke)?ke:X,re=e.tPrefLabel(B.cutoffKey,Q.label),pe=`cfg-${B.cutoffKey}`;be.push(bt({id:pe,label:re,ariaLabel:re,description:e.t("dev_audio.ww_cutoff_desc"),value:Be,min:X,max:Re,step:ge,formatValue:Kn,hass:e.hass,onCommit:Oe=>e.entity.stageDeviceSetting(B.cutoffKey,Oe,pe)}))}return be}),p=e.entity.getPrefs(["alert_volume","volume_step_size","game_sound_effects"]),f=B=>{if(B==="alert_volume")return e.t("dev_audio.alert_volume_desc");if(B==="volume_step_size")return e.t("dev_audio.local_volume_step_desc");if(B==="game_sound_effects")return e.t("dev_audio.game_sfx_desc")},w=e.entity.isDevicePrefManagedByGroup("wake_word_mode"),d=!!n.native_ble_tracking&&o.is_roaming_device!==!1,h=Number(n.area_follow_dwell_s??10),$=String(n.ma_player_entity||"").trim(),P=String(i.resolved_ma_player||"").trim(),R=String(i.ma_link_source||"").trim(),k=i.ma_link_matched===!1,D=R==="manual",M=t?.catalog?.ma_players,c=!!((k||D)&&(M&&M.length>0||P||$||k)),S=k?e.t("dev_audio.ma_player_unmatched_desc"):e.t("dev_audio.ma_player_manual_desc",{entity:P||$}),A=String(i.local_speaker||t?.speaker_volume?.entity_id||"").trim(),V=t?.catalog?.ma_speakers||[],T=V;if(A){let B=V.find(Q=>Q.id===A),Z=V.filter(Q=>Q.id!==A);T=B?[B,...Z]:[{id:A,name:A},...Z]}let x=String(n.default_speaker||"").trim()||A,G=((t?.system_devices||[]).find(B=>B.subentry_id===e.activeSubentryId)||(t?.system_devices||[]).find(B=>B.is_current))?.is_online===!1,j=t?.speaker_volume?G?{...t.speaker_volume,state:"unavailable"}:t.speaker_volume:null,Y=!!j||p.length>0;return a`<section id="view-audio_voice">
    ${Ie(e)}

    <div class="columns">
      <div class="column">
        ${N({heading:a`<h2 class="card-title">${e.t("dev_audio.card_voice_wake")}</h2>`,headerActions:w?a`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:w})}
              </span>`:s,contentClass:"settings-list",body:a`${u?ie(e,u,void 0,e.t("dev_audio.wake_word_mode_desc")):s}
            ${b.map(B=>Pe(e,B))}
            ${r?ie(e,r,void 0,e.t("dev_audio.wake_screen_on_assist_desc")):s}
            ${d?a`${z({rowId:"row-sync-device-area",id:"cfg-sync_device_area",label:e.tPrefLabel("sync_device_area"),description:e.t("dev_audio.vfm_desc"),checked:!!n.sync_device_area,onChange:B=>e.entity.stageDeviceSetting("sync_device_area",B,"cfg-sync_device_area")})}
                  ${n.sync_device_area?bt({rowId:"row-area-follow-dwell",id:"cfg-area_follow_dwell_s",label:e.t("dev_audio.vfm_delay_label"),ariaLabel:e.t("dev_audio.vfm_delay_label"),description:e.t("dev_audio.vfm_delay_desc"),value:h,min:W.area_follow_dwell_min_s,max:W.area_follow_dwell_max_s,step:1,unit:"s",hass:e.hass,onCommit:B=>e.entity.stageDeviceSetting("area_follow_dwell_s",B||10,"cfg-area_follow_dwell_s")}):s}`:s}
            ${m.length?a`<details class="sub-collapsible">
                  <summary>${e.t("dev_audio.ww_sensitivity_summary")}</summary>
                  <div class="card-content settings-list">
                    <p class="help-text">${e.t("dev_audio.ww_sensitivity_hint")}</p>
                    ${m}
                  </div>
                </details>`:s}`})}
      </div>

      <div class="column">
        ${N({id:"card-music-playback",handoffActive:e.isHandoffTarget("card-music-playback"),heading:a`<h2 class="card-title">
            ${e.t("dev_audio.card_music_playback")}
          </h2>`,contentClass:"settings-list",body:a`${ee({id:"cfg-default_speaker",label:e.t("dev_audio.default_speaker_label"),description:e.t("dev_audio.default_speaker_desc"),value:x,choices:T,includeEmptyOption:!A,emptyOptionLabel:e.t("dev_audio.default_speaker_area_auto"),onChange:B=>e.entity.stageDeviceSetting("default_speaker",B,"cfg-default_speaker")})}
            ${c?ee({rowId:"row-ma-player-entity",id:"cfg-ma_player_entity",label:e.t("dev_audio.ma_player_label"),description:S,descId:"desc-ma-player-entity",value:$,choices:M,emptyOptionLabel:e.t("dev_audio.ma_player_auto"),onChange:B=>e.entity.stageDeviceSetting("ma_player_entity",B,"cfg-ma_player_entity")}):s}
            ${z({id:"cfg-area_handoff",label:e.tPrefLabel("area_handoff"),description:e.t("dev_audio.area_handoff_desc"),checked:!!n.area_handoff,onChange:B=>e.entity.stageDeviceSetting("area_handoff",B,"cfg-area_handoff")})}`})}
        ${Y?N({id:"card-device-sound",heading:a`<h2 class="card-title">
                ${e.t("dev_audio.card_device_sound")}
              </h2>`,contentClass:"settings-list",body:a`${j?Pe(e,j,e.t("dev_audio.speaker_volume_desc")):s}
                ${p.map(B=>ie(e,B,void 0,f(B.key)))}`}):s}
      </div>
    </div>
  </section>`}function Oi(e,t,n,o,i){let u=i?.previews||[],l=i?.total_count??u.length;if(t==="off"||t==="single"&&!n)return{title:e.t("common.disabled"),meta:e.t("dev_display.pool_off_meta")};if(t==="single"){let g=(u[0]||e.photoKnownMetaCache.get(n)||null)?.name||n;return{title:g,meta:e.t("dev_display.pool_single_meta",{name:g})}}if(t==="collection"){let r=i?.collection_name||Ta(e,o);return{title:r,meta:l===1?e.t("dev_display.pool_collection_one_meta",{collection:r}):e.t("dev_display.pool_collection_meta",{collection:r,count:I(l,e.hass,0)})}}return{title:l===1?e.t("dev_display.pool_custom_one_meta"):e.t("dev_display.pool_custom_meta",{count:I(l,e.hass,0)}),meta:l>0?u.slice(0,3).map(r=>r.name||r.id).join(", ")+(l>3?"\u2026":""):e.t("dev_display.pool_off_meta")}}function Bi(e){let t=e.state,n=t?.config||{},o=t?.live||{},i=(t?.system_config?.custom_colors||[]).filter(O=>$e(O.hex)),l=((t?.system_devices||[]).find(O=>O.subentry_id===e.activeSubentryId)||(t?.system_devices||[]).find(O=>O.is_current))?.is_online===!1,r=String(n.display_shape||"square")==="circle"?"circle":"",g=t?.device_photo_previews||null,b=e.entity.getPref("screensaver_mode"),_=e.entity.getPref("screensaver_style"),v=e.entity.getPref("screensaver_clock_face"),m=e.entity.getPref("screensaver_brightness"),p=e.entity.getPref("screensaver_photo_clock"),f=e.entity.getPref("screensaver_camera_layout"),w=e.entity.getPref("screensaver_camera_clock"),d=e.entity.getPref("clock_show_weather"),h=e.entity.getPref("clock_show_alarm"),P=String(b?.value??n.screensaver_mode??"Docked Only")==="Never",R=String(_?.value??n.screensaver_style??"Clock Face"),k=!P&&R==="Clock Face",D=!P&&R==="Photo Frame",M=!P&&R==="Camera View",c=String(f?.value??n.screensaver_camera_layout??"Grid")==="Single"?"Single":"Grid",S=Te(w?.value??n.screensaver_camera_clock,!1),A=e.entity.getVisibleCameras(),V=t?.system_config?.camera_configs||{},T=new Map((t?.catalog?.cameras||[]).map(O=>[O.id,O])),x=O=>String(V[O]?.label||"").trim()||le(T.get(O)?.name,O),L=String(n.screensaver_camera_entity||"").trim(),G=A.includes(L)?L:"",j=Array.isArray(n.screensaver_camera_grid_entities)?n.screensaver_camera_grid_entities.map(O=>String(O||"").trim()).filter((O,y,U)=>O&&A.includes(O)&&U.indexOf(O)===y).slice(0,te.screensaver_camera_grid_max):[],Y=j.length>0,B=Te(d?.value??n.clock_show_weather,!0),Z=Te(h?.value??n.clock_show_alarm,!0),Q=Number(m?.value??n.screensaver_brightness??0),J=Number.isFinite(Q)&&Q>=1?Math.min(100,Math.max(1,Math.round(Q))):0,ye=J===0,de=Te(p?.value??n.screensaver_photo_clock,!1),De=String(n.screensaver_photo_mode||"off"),oe=String(n.screensaver_photo_source||""),be=String(n.screensaver_photo_collection||""),X=Number(n.screensaver_cycle_minutes??5),Re=!!n.screensaver_shuffle,ge=g?.screensaver,ke=ge?.total_count??0,Be=Oi(e,De,oe,be,ge),re=[];o.active_screensaver_photo_thumb_url&&re.push(o.active_screensaver_photo_thumb_url);for(let O of ge?.previews||[]){let y=O.thumb_url||"";y&&!re.includes(y)&&re.length<3&&re.push(y)}let pe=!!o.screensaver_active,Oe=!!(b||_||m),E=e.entity.getPref("va_visual_profile"),q=!!(e.entity.getPref("bedtime_active")?.value??n.bedtime_active),se=!!(e.entity.getPref("bedtime_schedule")?.value??n.bedtime_schedule),ae=q||se,Me=e.entity.isDevicePrefManagedByGroup("screensaver_mode"),ce=e.entity.isDevicePrefManagedByGroup("va_visual_profile"),ue=e.entity.isDevicePrefManagedByGroup("accent_color"),tt=e.entity.getPref("auto_brightness_mode"),F=String(tt?.value??"").trim(),je=F==="Disabled",ze=F==="Time Schedule",we=F==="Ambient Light",ta=Number(e.entity.getPref("day_brightness")?.value??n.day_brightness??80),aa=Number(e.entity.getPref("night_brightness")?.value??n.night_brightness??20),at=String(o.active_area_id||"").trim(),Ze=String(o.active_area_name||"").trim(),Qe=String(o.active_area_lux_display||"").trim(),ut=String(o.active_area_illuminance_unit||"lx").trim()||"lx",Ye=at?(o.area_presence_grid||[]).find(O=>O.area_id===at):void 0,Ot=String(o.active_area_illuminance_name||Ye?.illuminance_resolved_name||"").trim(),gt=o.active_area_ambient_pct!==null&&o.active_area_ambient_pct!==void 0?Number(o.active_area_ambient_pct):null,ht;if(we)if(Qe&&gt!==null&&Number.isFinite(gt)){let O=jn(gt,aa,ta),y={area:Ze||e.t("common.unknown"),lux:Qe,unit:ut,level:I(gt,e.hass,0),screen:I(O,e.hass,0)};ht=Ot?e.t("dev_display.ambient_live_status_sensor",{...y,sensor:Ot}):e.t("dev_display.ambient_live_status",y)}else Ze&&Ze!=="Unassigned"?ht=e.t("dev_display.ambient_fallback_status",{area:Ze}):ht=e.t("dev_display.ambient_unassigned_status");let na=!!(Ze&&Ze!=="Unassigned"&&Ye&&Ye.illuminance_entity!=="disabled"&&((Ye.illuminance_sensor_choices?.length||0)>0||Ye.illuminance_resolved_entity)),Bt=e.entity.getPrefs(["auto_brightness_mode","manual_brightness","day_brightness","night_brightness","day_start_hour","night_start_hour"]).filter(O=>!(tt&&(je&&(O.key==="day_brightness"||O.key==="night_brightness")||!je&&O.key==="manual_brightness"||!ze&&(O.key==="day_start_hour"||O.key==="night_start_hour")))),Ga=t?.capabilities||{},Ht=e.entity.getPref("accent_color"),He=e.entity.getPrefSpec("glass_style"),ia=!He||Fe(He,Ga),st=ia?e.entity.getPref("glass_style"):void 0,_e=e.can("devices.write"),Ua=e.can("devices.operate"),oa=st?.options&&st.options.length>0?st.options:He?.options&&He.options.length>0?He.options:[],_t=String(st?.value??n.glass_style??He?.default??""),Wa=oa.includes(_t)?_t:String(He?.default??oa[0]??""),sa=Kt(e.host),Ka=$e(sa)?sa.toUpperCase():Kt(null),Ge=$e(n.device_custom_color)?String(n.device_custom_color).toUpperCase():Ka,ft=`--swatch-color:${Ge}`,qa=(e.entity.getPref("home_screen_enabled")?.value??n.home_screen_enabled)!==!1,ja=Te(e.entity.getPref("weather_background")?.value??n.weather_background,!0),Nt=Te(e.entity.getPref("weather_app_background")?.value??n.weather_app_background,!0),la=String(n.wallpaper_source||""),ca=String(n.wallpaper_collection||""),Vt=Number(n.wallpaper_cycle_minutes||0),yt=String(n.wallpaper_mode||"off"),$t=g?.wallpaper,ra=$t?.total_count??0,da=$t?.previews?.[0]||null,pa=yt!=="off"&&(ra>0||!!la),ua=Oi(e,yt,la||da?.id||o.active_wallpaper_id||"",ca,$t),Xe=[];o.active_wallpaper_thumb_url?Xe.push(o.active_wallpaper_thumb_url):da?.thumb_url&&Xe.push(da.thumb_url);for(let O of $t?.previews||[]){let y=O.thumb_url||"";y&&!Xe.includes(y)&&Xe.length<3&&Xe.push(y)}let mt="";if(pa){let O=qa&&ja;O&&Nt?mt=e.t("dev_display.wp_override_home_and_weather"):O?mt=e.t("dev_display.wp_override_home_only"):Nt&&(mt=e.t("dev_display.wp_override_weather_only"))}let nt=e.entity.getPref("wallpaper_scrim"),Ne=e.entity.getPrefSpec("wallpaper_scrim"),Ft=nt?.options&&nt.options.length>0?nt.options:Ne?.options&&Ne.options.length>0?Ne.options:[],Gt=String(nt?.value??n.wallpaper_scrim??Ne?.default??""),za=Ft.includes(Gt)?Gt:String(Ne?.default??Ft[0]??"");return a`<section id="view-display">
    ${Ie(e)}

    <div class="columns">
      <div class="column">
        ${Oe?N({id:"card-screensaver",heading:a`<h2 class="card-title">${e.t("card.screensaver")}</h2>`,subtitle:q?e.t("dev_display.bedtime_screensaver_override_note"):void 0,headerActions:Me||ae?a`${Me?a`<span class="group-managed-hint">
                          ${e.t("dev_common.managed_by_group",{group:Me})}
                        </span>`:s}
                    ${ae?a`<button
                          type="button"
                          id="btn-open-bedtime-mode"
                          class="btn btn-secondary btn-compact"
                          @click=${()=>e.openDeviceSection("power","card-bedtime-mode")}
                        >
                          ${e.t("dev_display.configure_bedtime_mode")}
                        </button>`:s}`:s,footerActions:a`<button
                type="button"
                id="btn-screensaver-sleep-wake"
                class="btn btn-text"
                @click=${()=>e.openDeviceSection("power","card-sleep-wake")}
              >
                ${e.t("dev_display.configure_sleep_wake")}
              </button>`,contentClass:"stack",body:a`<div class="settings-list">
                  ${b?ie(e,b):s}
                  ${!P&&_?ie(e,_):s}
                  ${k&&v?ie(e,v):s}
                  ${k?a`${z({id:"cfg-ss-clock_show_weather",label:e.tPrefLabel("clock_show_weather"),description:e.t("dev_display.ss_clock_show_weather_desc"),checked:B,onChange:O=>e.entity.stageDeviceSetting("clock_show_weather",O,"cfg-ss-clock_show_weather")})}
                        ${z({id:"cfg-ss-clock_show_alarm",label:e.tPrefLabel("clock_show_alarm"),description:e.t("dev_display.ss_clock_show_alarm_desc"),disabled:!_e,checked:Z,onChange:O=>e.entity.stageDeviceSetting("clock_show_alarm",O,"cfg-ss-clock_show_alarm")})}`:s}
                  ${P?s:a`${z({id:"cfg-screensaver_auto_brightness",label:e.t("dev_display.screensaver_auto_brightness_label"),description:e.t("dev_display.screensaver_auto_brightness_desc"),disabled:!_e,checked:ye,onChange:O=>e.entity.stageDeviceSetting("screensaver_brightness",O?0:20,"cfg-screensaver_auto_brightness")})}
                        ${ye?s:bt({id:"cfg-screensaver_brightness",label:e.tPrefLabel("screensaver_brightness"),disabled:!_e,value:J,min:1,max:100,step:1,unit:"%",is24h:et(e.hass).startsWith("24"),hass:e.hass,onCommit:O=>e.entity.stageDeviceSetting("screensaver_brightness",O,"cfg-screensaver_brightness")})}`}
                </div>

                ${D?a`<div id="screensaver-photo-frame-section" class="stack">
                      <div class="photo-pool-preview">
                        ${re.length>0?a`<div class="photo-pool-thumbs">
                              ${re.map(O=>a`<img
                                  src=${O}
                                  alt=""
                                  loading="lazy"
                                  decoding="async"
                                  width="48"
                                  height="48"
                                  class="photo-pool-thumb ${r}"
                                />`)}
                            </div>`:s}
                        <div class="photo-pool-info">
                          <span class="photo-pool-title">
                            ${e.t("dev_display.screensaver_pool_label")}
                          </span>
                          <span class="photo-pool-meta">
                            ${ke>0?Be.meta:e.t("dev_display.screensaver_pool_empty")}
                          </span>
                        </div>
                        <div class="photo-pool-actions">
                          <button
                            type="button"
                            id="btn-choose-ss-photos"
                            ?disabled=${!_e}
                            @click=${()=>e.entity.openPhotoPickerModal("screensaver")}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("dev_display.screensaver_choose_photos")}
                          </button>
                        </div>
                      </div>

                      <div class="settings-list">
                        ${en({store:e,controlId:"cfg-screensaver_cycle_minutes",label:e.tPrefLabel("screensaver_cycle_minutes"),value:X,values:ga,disabled:!_e,onChange:O=>{e.entity.setScreensaverRotation(O)}})}
                        ${z({id:"cfg-screensaver_shuffle",label:e.tPrefLabel("screensaver_shuffle"),description:e.t("dev_display.screensaver_shuffle_desc"),disabled:!_e,checked:Re,onChange:O=>{e.entity.setScreensaverRotation(X,O)}})}
                        ${p?ie(e,p):z({id:"cfg-screensaver_photo_clock",label:e.tPrefLabel("screensaver_photo_clock"),description:e.t("dev_display.screensaver_photo_clock_desc"),disabled:!_e,checked:de,onChange:O=>e.entity.stageDeviceSetting("screensaver_photo_clock",O,"cfg-screensaver_photo_clock")})}
                      </div>
                    </div>`:s}

                ${M?a`<div id="screensaver-camera-view-section" class="stack">
                      ${A.length===0?a`<div id="screensaver-camera-empty-hint" class="alert">
                            <div class="alert-body">
                              <span>${e.t("dev_display.screensaver_camera_empty")}</span>
                            </div>
                            <button
                              type="button"
                              id="btn-ss-configure-cameras"
                              @click=${()=>e.openSystemSection("shared_entities","card-cameras-doorbell")}
                              class="btn btn-secondary btn-compact"
                            >
                              ${e.t("dev_display.screensaver_camera_configure")}
                            </button>
                          </div>`:s}

                      <div class="settings-list">
                        ${H({label:e.tPrefLabel("screensaver_camera_layout"),forId:"cfg-screensaver_camera_layout",control:a`<select
                            id="cfg-screensaver_camera_layout"
                            ?disabled=${!_e}
                            .value=${C(c)}
                            @change=${O=>e.entity.stageDeviceSetting("screensaver_camera_layout",O.currentTarget.value,"cfg-screensaver_camera_layout")}
                          >
                            <option value="Grid" .selected=${C(c==="Grid")}>
                              ${e.t("dev_display.screensaver_camera_layout_grid")}
                            </option>
                            <option value="Single" .selected=${C(c==="Single")}>
                              ${e.t("dev_display.screensaver_camera_layout_single")}
                            </option>
                          </select>`})}

                        ${c==="Single"&&A.length>0?H({label:e.t("dev_display.screensaver_camera_single_label"),description:e.t("dev_display.screensaver_camera_single_desc"),forId:"cfg-screensaver_camera_entity",control:a`<select
                                id="cfg-screensaver_camera_entity"
                                ?disabled=${!_e}
                                .value=${C(G)}
                                @change=${O=>e.entity.stageDeviceSetting("screensaver_camera_entity",O.currentTarget.value,"cfg-screensaver_camera_entity")}
                              >
                                <option value="" .selected=${C(G==="")}>
                                  ${e.t("dev_display.screensaver_camera_single_auto")}
                                </option>
                                ${A.map(O=>a`<option
                                    value=${O}
                                    .selected=${C(G===O)}
                                  >
                                    ${x(O)}
                                  </option>`)}
                              </select>`}):s}

                        ${c==="Grid"&&A.length>1?a`${H({label:e.t("dev_display.screensaver_camera_grid_label"),forId:"cfg-screensaver_camera_grid_mode",control:a`<select
                                  id="cfg-screensaver_camera_grid_mode"
                                  ?disabled=${!_e}
                                  .value=${C(Y?"custom":"auto")}
                                  @change=${O=>{let y=O.currentTarget.value;e.entity.stageDeviceSetting("screensaver_camera_grid_entities",y==="custom"?A.slice(0,te.screensaver_camera_grid_max):[],"cfg-screensaver_camera_grid_mode")}}
                                >
                                  <option value="auto" .selected=${C(!Y)}>
                                    ${e.t("dev_display.screensaver_camera_grid_auto")}
                                  </option>
                                  <option value="custom" .selected=${C(Y)}>
                                    ${e.t("dev_display.screensaver_camera_grid_custom")}
                                  </option>
                                </select>`})}
                              ${Y?["dev_display.screensaver_camera_slot_0","dev_display.screensaver_camera_slot_1","dev_display.screensaver_camera_slot_2","dev_display.screensaver_camera_slot_3"].slice(0,Math.min(te.screensaver_camera_grid_max,A.length)).map((O,y)=>{let U=j[y]||"",ne=new Set(j.filter((me,Je)=>Je!==y));return H({label:e.t(O),forId:`cfg-screensaver_camera_grid_${y}`,control:a`<select
                                          id=${`cfg-screensaver_camera_grid_${y}`}
                                          ?disabled=${!_e}
                                          .value=${C(U)}
                                          @change=${me=>{let Je=me.currentTarget.value,lt=[...j];for(;lt.length<=y;)lt.push("");lt[y]=Je;let Ue=[];for(let wt of lt)wt&&A.includes(wt)&&!Ue.includes(wt)&&Ue.push(wt);e.entity.stageDeviceSetting("screensaver_camera_grid_entities",Ue.slice(0,te.screensaver_camera_grid_max),`cfg-screensaver_camera_grid_${y}`)}}
                                        >
                                          ${y>0?a`<option
                                                value=""
                                                .selected=${C(U==="")}
                                              >
                                                ${e.t("dev_display.screensaver_camera_slot_empty")}
                                              </option>`:s}
                                          ${A.map(me=>a`<option
                                              value=${me}
                                              .selected=${C(U===me)}
                                              ?disabled=${ne.has(me)}
                                            >
                                              ${x(me)}
                                            </option>`)}
                                        </select>`})}):s}`:s}

                        ${z({id:"cfg-screensaver_camera_clock",label:e.tPrefLabel("screensaver_camera_clock"),description:e.t("dev_display.screensaver_camera_clock_desc"),disabled:!_e,checked:S,onChange:O=>e.entity.stageDeviceSetting("screensaver_camera_clock",O,"cfg-screensaver_camera_clock")})}
                      </div>
                    </div>`:s}

                ${P?s:a`<div class="settings-list">
                      ${H({id:"row-screensaver-preview",label:pe?e.t("dev_overview.qa_exit_screensaver"):e.t("dev_display.screensaver_preview_label"),description:pe?e.t("dev_display.screensaver_exit_desc"):void 0,control:a`<button
                          type="button"
                          id="btn-screensaver-preview"
                          ?disabled=${l||!Ua}
                          @click=${()=>{let O=pe?"deactivate_screensaver":"activate_screensaver",y=pe?e.t("dev_overview.qa_exit_screensaver"):e.t("dev_overview.qa_activate_screensaver");e.entity.runDeviceAction(O,e.t("sync.triggered_action",{label:y}))}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${pe?e.t("dev_display.exit_screensaver_btn"):e.t("dev_display.preview_btn")}
                        </button>`})}
                    </div>`}`}):s}

        ${E?N({heading:a`<h2 class="card-title">
                ${e.t("dev_display.card_voice_assistant")}
              </h2>`,headerActions:ce?a`<span class="group-managed-hint">
                    ${e.t("dev_common.managed_by_group",{group:ce})}
                  </span>`:s,contentClass:"settings-list",body:ie(e,E,void 0,e.t("dev_display.voice_visual_profile_desc"))}):s}

        ${Bt.length?N({id:"card-brightness",heading:a`<h2 class="card-title">${e.t("card.brightness")}</h2>`,subtitle:q?e.t("dev_display.bedtime_brightness_override_note"):ht,headerActions:we||ae?a`${ae?a`<button
                          type="button"
                          id="btn-brightness-bedtime-mode"
                          class="btn btn-secondary btn-compact"
                          @click=${()=>e.openDeviceSection("power","card-bedtime-mode")}
                        >
                          ${e.t("dev_display.configure_bedtime_mode")}
                        </button>`:s}
                    ${we?a`<button
                          type="button"
                          id="btn-configure-ambient-light"
                          class="btn btn-secondary btn-compact"
                          @click=${()=>{at&&e.openFusionAreas.add(at),e.openSystemSection("area_tracking",at?`area-box-${at}`:"card-area-presence")}}
                        >
                          ${e.t("dev_display.configure_ambient_light")}
                        </button>`:s}`:s,contentClass:"settings-list",body:Bt.map(O=>{let y=we&&O.key==="day_brightness"?e.t("dev_display.bright_brightness_label"):we&&O.key==="night_brightness"?e.t("dev_display.dark_brightness_label"):void 0,U;return O.key==="auto_brightness_mode"?we?U=e.t("dev_display.auto_brightness_ambient_desc"):ze?U=e.t("dev_display.auto_brightness_schedule_desc"):je?U=e.t("dev_display.auto_brightness_disabled_desc"):U=e.t("dev_display.auto_brightness_sun_desc"):we&&O.key==="day_brightness"?U=na?e.t("dev_display.bright_brightness_area_desc",{lux:Xa(Number(Ye.illuminance_bright_lux??40),e.hass),unit:ut,area:Ze}):e.t("dev_display.bright_brightness_desc"):we&&O.key==="night_brightness"&&(U=na?e.t("dev_display.dark_brightness_area_desc",{lux:Xa(Number(Ye.illuminance_dark_lux??.5),e.hass),unit:ut,area:Ze}):e.t("dev_display.dark_brightness_desc")),ie(e,O,y,U)})}):s}
      </div>

      <div class="column">
        ${N({heading:a`<h2 class="card-title">${e.t("card.colors")}</h2>`,headerActions:ue?a`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:ue})}
              </span>`:s,contentClass:"settings-list",body:a`${Ht?ie(e,Ht):s}
            ${H({label:e.t("dev_display.custom_color_label"),forId:"dev-custom-color-select",description:e.t("dev_display.custom_color_desc"),control:a`<span class="swatch" style=${ft} aria-hidden="true"></span>
                <select
                  id="dev-custom-color-select"
                  ?disabled=${!_e}
                  .value=${C(Ge)}
                  @change=${O=>{let y=O.currentTarget.value;$e(y)&&e.entity.applyDeviceCustomColor(y,!0)}}
                >
                  ${i.length?a`
                        ${i.some(O=>O.hex.toUpperCase()===Ge)?s:a`<option value=${Ge} .selected=${C(!0)}>
                              ${e.t("dev_display.current_color_option",{hex:Ge})}
                            </option>`}
                        ${i.map(O=>{let y=O.hex.toUpperCase();return a`<option value=${y} .selected=${C(y===Ge)}>
                            ${O.name||y} (${y})
                          </option>`})}
                      `:a`<option value=${Ge} .selected=${C(!0)}>
                        ${e.t("dev_display.current_color_option",{hex:Ge})}
                      </option>`}
                </select>
                <button
                  type="button"
                  ?disabled=${!_e}
                  @click=${()=>e.tools.openColorWheelModal("device")}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("dev_display.add_color_btn")}
                </button>`})}
            ${ia&&(st||He)?ie(e,st??{key:"glass_style",label:He?.label||"Glass style",section:"display",group_tier:He?.group_tier??"display",domain:"select",value:Wa,options:[...oa]},{description:e.t("dev_display.glass_style_desc")}):s}`})}

        ${N({id:"card-device-wallpapers",heading:a`<h2 class="card-title">${e.t("card.wallpapers")}</h2>`,subtitle:e.t("dev_display.wallpapers_subtitle"),headerActions:a`${ue?a`<span class="group-managed-hint">
                  ${e.t("dev_common.managed_by_group",{group:ue})}
                </span>`:s}
            <button
              type="button"
              id="btn-manage-photo-library"
              @click=${()=>e.openSystemSection("photos")}
              class="btn btn-text btn-compact"
            >
              ${e.t("dev_display.manage_photo_library")}
            </button>`,contentClass:"stack",body:a`<div id="wp-status-row" class="photo-pool-preview">
              ${Xe.length>0?a`<div class="photo-pool-thumbs">
                    ${Xe.map(O=>a`<img
                        src=${O}
                        alt=""
                        loading="lazy"
                        decoding="async"
                        width="48"
                        height="48"
                        class="photo-pool-thumb ${r}"
                      />`)}
                  </div>`:s}
              <div class="photo-pool-info">
                <span class="photo-pool-title">${ua.title}</span>
                <span class="photo-pool-meta">${ua.meta}</span>
              </div>
              <div class="photo-pool-actions">
                <button
                  type="button"
                  id="btn-choose-wallpaper"
                  ?disabled=${!_e}
                  @click=${()=>e.entity.openPhotoPickerModal("wallpaper")}
                  class="btn btn-primary btn-compact"
                >
                  ${e.t("dev_display.choose_wallpaper")}
                </button>
                ${pa?a`<button
                      type="button"
                      id="btn-turn-off-wp"
                      ?disabled=${!_e}
                      @click=${()=>{e.entity.setDevicePhotoPool({target:"wallpaper",mode:"off",cycleMinutes:0},e.t("dev_display.turn_off_wallpaper"))}}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("dev_display.turn_off_wallpaper")}
                    </button>`:s}
              </div>
            </div>

            ${yt==="collection"||yt==="custom"||Vt>0?a`<div class="settings-list">
                  ${en({store:e,rowId:"wp-rotation-row",controlId:"cfg-wallpaper_cycle_minutes",label:e.t("dev_display.rotation_interval_label"),value:Vt,values:ba,disabled:!_e,onChange:O=>{e.entity.setWallpaperRotation(O)}})}
                </div>`:s}

            <div class="settings-list">
              ${ie(e,nt??{key:"wallpaper_scrim",label:Ne?.label||"Wallpaper contrast scrim",section:"display",group_tier:Ne?.group_tier??"display",domain:"select",value:za,options:[...Ft]},{rowId:"wp-scrim-row",description:e.t("dev_display.wallpaper_scrim_desc")})}
            </div>

            ${mt?a`<div id="wp-weather-override-note" class="alert">
                  <div class="alert-body">
                    <span>${mt}</span>
                  </div>
                  <button
                    type="button"
                    id="btn-wp-open-interface"
                    @click=${()=>e.openDeviceSection("interface","card-home-screen")}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("dev_display.open_interface")}
                  </button>
                </div>`:s}`})}
      </div>
    </div>
  </section>`}var Hi=new WeakMap,Fo=new Map,Go=new Map(gn.map(e=>[e.token,e]));function Uo(e){if(!e||e.length===0)return Fo;let t=Hi.get(e);return t||(t=new Map(e.map(n=>[n.id,n])),Hi.set(e,t)),t}function Ia(e){return oi(e)}function Ni(e,t,n){let o=`dev_interface.activity_src_${t}`,i=e.t(o);return i===o?n:i}function Vi(e){let t=e.state,n=t?.config||{},o=t?.capabilities||{},i=t?.system_config?.remote_groups||[],u=e.entity.getPref("home_screen_enabled"),l=u?!!u.value:n.home_screen_enabled!==!1,r=e.entity.getPref("start_screen"),g=r?.options&&r.options.length>0?r.options:In,b=(l?g:g.filter(y=>y!=="Home")).map(y=>({value:y,label:e.tPrefOption("start_screen",y)})),_=String(r?.value??n.start_screen??(l?"Home":"Time App")),v=!l&&_==="Home"?"Time App":_,m=l?null:Pn[v]||null,p=e.entity.getPref("home_clock_tap_action"),f=(p?.options&&p.options.length>0?p.options:xn).map(y=>({value:y,label:e.tPrefOption("home_clock_tap_action",y)})),w=String(p?.value??n.home_clock_tap_action??"Time App"),d=e.entity.getPref("home_date_tap_action"),h=(d?.options&&d.options.length>0?d.options:Dn).map(y=>({value:y,label:e.tPrefOption("home_date_tap_action",y)})),$=String(d?.value??n.home_date_tap_action??"Overview"),P=e.entity.getPref("home_weather_tap_action"),R=(P?.options&&P.options.length>0?P.options:Rn).map(y=>({value:y,label:e.tPrefOption("home_weather_tap_action",y)})),k=String(P?.value??n.home_weather_tap_action??"Current Weather"),D=e.entity.getPref("return_to_home_timeout"),M=(D?.options&&D.options.length>0?D.options:Nn).map(y=>({value:y,label:e.tPrefOption("return_to_home_timeout",y)})),c=String(D?.value??n.return_to_home_timeout??"30s"),S=n.activity_card!==!1,A=e.entity.getEnabledActivitySources(),V=new Set(A),T=new Map(Ut.map(y=>[y.token,y])),x=[...A.map(y=>T.get(y)).filter(y=>!!(y&&Fe(y,o))).map(y=>({token:y.token,label:Ni(e,y.token,y.label),enabled:!0})),...Ut.filter(y=>!V.has(y.token)&&Fe(y,o)).map(y=>({token:y.token,label:Ni(e,y.token,y.label),enabled:!1}))],L=e.entity.getDockItems(),G=e.entity.getPinnedItems(),j=e.entity.getEnabledHomeCategories(),Y=e.entity.getEnabledAreaCategories(),B=e.entity.getEnabledToolsItems(),Z=new Map(St.map(y=>[y.token,y])),Q=B.filter(y=>{let U=Z.get(y);return U?Fe(U,o):!0}).length,J=e.entity.getEnabledGamesItems(),ye=new Map(kt.map(y=>[y.token,y])),de=J.filter(y=>{let U=ye.get(y);return U?Fe(U,o):!0}).length,De=(t?.system_devices||[]).find(y=>y.subentry_id===e.activeSubentryId),oe=String(n.device_remote_group||De?.device_remote_group||"area_auto").trim()||"area_auto",be=e.entity.getPref("album_art_style"),X=String(be?.value??n.album_art_style??"Full Screen"),Re=e.tPrefOption("album_art_style",X),ge=e.entity.getPref("album_sort_order"),ke=String(ge?.value??n.album_sort_order??"Alphabetical"),Be=e.tPrefOption("album_sort_order",ke),re=e.entity.getPref("show_utc_clock"),pe=re?!!re.value:!!n.show_utc_clock,Oe=e.entity.getPref("world_clocks"),E=Zt(Oe?.value??n.world_clocks??"").length,q=e.entity.getPref("clock_face"),se=e.entity.getPrefSpec("clock_face"),ae=q?.options&&q.options.length>0?q.options:se?.options||[],Me=String(q?.value??n.clock_face??"Minimal Digital"),ce=(ae.length>0&&!ae.includes(Me)?ae[0]:void 0)??Me,ue=ae.map(y=>({value:y,label:e.tPrefOption("clock_face",y)})),tt=e.tPrefOption("clock_face",ce),F=e.entity.getPref("time_format"),je=e.entity.getPrefSpec("time_format"),ze=F?.options&&F.options.length>0?F.options:je?.options||[],we=F?.value??n.time_format,ta=we!=null&&String(we).trim()!==""?String(we):et(e.hass),aa=(ze.length>0&&!ze.includes(ta)?ze[0]:void 0)??ta,at=ze.map(y=>({value:y,label:e.tPrefOption("time_format",y)})),Ze=aa.startsWith("24")?e.t("dev_interface.clock_24h"):e.t("dev_interface.clock_12h"),Qe=(y,U=!0)=>{let ne=e.entity.getPref(y);return Te(ne?.value??n[y],U)},ut=Qe("home_show_time",!0),Ye=Qe("home_show_date",!0),Ot=Qe("home_show_weather",!0),gt=e.entity.getPrefSpec("home_show_battery")||{capability:"battery"},ht=Fe(gt,o),na=Qe("home_show_battery",!0),bn=Qe("wake_greeting",!0),Bt=Qe("weather_background",!0),Ga=["home_sun","home_moon"].map(y=>{let U=e.entity.getPref(y);return{token:y,label:e.tPrefLabel(y,U?.label),enabled:Qe(y,!0)}}),Ht=()=>ue.length>0?ee({id:"cfg-clock_face",label:e.tPrefLabel("clock_face"),description:e.t("dev_interface.clock_face_desc"),value:ce,rawOptions:ue,onChange:y=>{e.entity.stageDeviceSetting("clock_face",y,"cfg-clock_face")}}):s,He=e.entity.getPref("calendar_default_tab"),ia=String(He?.value??n.calendar_default_tab??"Overview"),st=e.tPrefOption("calendar_default_tab",ia),_e=e.entity.getPref("calendar_lookahead_days"),Ua=Mt(_e?.value??n.calendar_lookahead_days??30),_t=e.entity.getPref("calendar_week_start")?.value??n.calendar_week_start,Wa=_t!=null&&String(_t).trim()!==""?String(_t):ya(e.hass),sa=e.tPrefOption("calendar_week_start",Wa==="Monday"?"Monday":"Sunday"),Ka=e.entity.getSystemCameraEntities(),Ge=e.entity.getVisibleCameras(),ft=e.entity.getPinnedCamera(),qa=t?.system_config?.camera_configs||{},ja=new Map((t?.catalog?.cameras||[]).map(y=>[y.id,y])),Nt=ft?String(qa[ft]?.label||"").trim()||le(ja.get(ft)?.name,ft):"",la=e.entity.getPref("camera_default_view"),ca=String(la?.value??n.camera_default_view??"Grid"),Vt=ca==="Pinned"&&Nt?e.t("dialogs.camera_default_pinned_option",{camera:Nt}):e.tPrefOption("camera_default_view",ca),yt=e.entity.getPref("camera_framing"),$t=String(yt?.value??n.camera_framing??"Uncropped"),ra=e.tPrefOption("camera_framing",$t),pa=e.entity.getPref("weather_app_background")?.value??n.weather_app_background,ua=Te(pa,!0),Xe=y=>{switch(y){case"app:pinned":{if(G.length===0)return e.t("dev_interface.pinned_empty_meta");let U=ei(o),ne=ti(G,U.cols,U.rows).pageCount;return e.t("dev_interface.pinned_count_meta",{count:I(G.length,e.hass,0),shortcutWord:G.length===1?e.t("dev_interface.word_shortcut_one"):e.t("dev_interface.word_shortcut_many"),pages:I(ne,e.hass,0),pageWord:ne===1?e.t("dev_interface.word_page_one"):e.t("dev_interface.word_page_many")})}case"app:music":return e.t("dev_interface.music_meta",{art:Re,albums:Be});case"app:home_hub":return j.length===1?e.t("dev_interface.categories_enabled_one"):e.t("dev_interface.categories_enabled_many",{count:I(j.length,e.hass,0)});case"app:cameras":return Ka.length===0?e.t("dev_interface.cameras_empty_meta"):Ge.length===1?e.t("dev_interface.cameras_meta_one",{view:Vt,framing:ra}):e.t("dev_interface.cameras_meta_many",{view:Vt,framing:ra,count:I(Ge.length,e.hass,0)});case"app:area":return Y.length===1?e.t("dev_interface.categories_enabled_one"):e.t("dev_interface.categories_enabled_many",{count:I(Y.length,e.hass,0)});case"app:remote":{if(oe==="all")return e.t("dev_interface.remote_all");if(oe.startsWith("group:")){let U=oe.slice(6);return i.find(ne=>ne.id===U)?.name||U}return e.t("dev_interface.remote_follow_area")}case"app:weather":return ua?e.t("dev_interface.weather_meta_live_sky"):e.t("dev_interface.weather_meta_wallpaper");case"app:time":return pe&&E>0?E===1?e.t("dev_interface.time_utc_world_one"):e.t("dev_interface.time_utc_world_many",{count:I(E,e.hass,0)}):E>0?E===1?e.t("dev_interface.time_world_one"):e.t("dev_interface.time_world_many",{count:I(E,e.hass,0)}):pe?e.t("dev_interface.time_local_utc"):e.t("dev_interface.time_local");case"app:clock":return`${tt} \u2022 ${Ze}`;case"app:calendar":return e.t("dev_interface.calendar_meta",{tab:st,days:I(Ua,e.hass,0),weekday:sa});case"app:tools":return Q===1?e.t("dev_interface.tools_enabled_one"):e.t("dev_interface.tools_enabled_many",{count:I(Q,e.hass,0)});case"app:games":return de===1?e.t("dev_interface.games_enabled_one"):e.t("dev_interface.games_enabled_many",{count:I(de,e.hass,0)});default:return y}},mt=Uo(t?.catalog?.shortcut_entities),nt=Go,Ne=e.entity.isDevicePrefManagedByGroup("home_screen_enabled"),Ft=new Set(L.filter(y=>Ia(y)).map(y=>y.target)),Gt=En.filter(y=>!Ft.has(y)),za=(()=>{let y=new Map;return L.map(U=>{let ne=Ia(U)?`native:${U.target}`:`custom:${U.kind}:${U.target}:${U.action}:${U.label}:${U.icon}`,me=(y.get(ne)||0)+1;return y.set(ne,me),me===1?ne:`${ne}#${me}`})})(),O=y=>{if(Ia(y))return{title:nt.get(y.target)?.label||y.target,meta:Xe(y.target),icon:Ea[y.target]||"mdi:apps"};if(y.kind==="route"){let Ue=nt.get(y.target),wt=y.label||Ue?.label||y.target,Eo=Ue?`${Ue.group} \u2022 ${Ue.label}`:y.target;return{title:wt,meta:e.t("dev_interface.custom_route_meta",{target:Eo}),icon:y.icon||Ea[y.target]||"mdi:apps"}}let U=mt.get(y.target),ne=y.target.split(".",1)[0]||"",me=ni(ne,y.action,Ue=>e.t(Ue)),Je=y.label||U?.name||y.target,lt=y.confirm?e.t("dev_interface.custom_entity_confirm_meta",{action:me,target:y.target}):e.t("dev_interface.custom_entity_tap_meta",{action:me,target:y.target});return{title:Je,meta:lt,icon:y.icon||U?.icon||"mdi:flash"}};return a`<section id="view-interface">
    ${Ie(e)}

    <div class="columns">
      <div class="column">
        ${N({id:"card-home-screen",handoffActive:e.isHandoffTarget("card-home-screen"),heading:a`<h2 class="card-title">${e.t("card.home_screen")}</h2>`,headerActions:Ne?a`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:Ne})}
              </span>`:s,contentClass:"settings-list",body:a`${z({id:"cfg-home_screen_enabled",label:e.tPrefLabel("home_screen_enabled"),description:e.t("dev_interface.enable_home_desc"),checked:l,onChange:y=>{e.entity.stageDeviceSetting("home_screen_enabled",y,"cfg-home_screen_enabled")}})}
            ${H({label:e.tPrefLabel("start_screen"),forId:"cfg-start_screen",description:l?e.t("dev_interface.start_screen_multi_desc"):e.t("dev_interface.start_screen_single_desc"),control:a`<select
                  id="cfg-start_screen"
                  .value=${C(v)}
                  @change=${y=>{e.entity.stageDeviceSetting("start_screen",y.currentTarget.value,"cfg-start_screen")}}
                >
                  ${b.map(y=>a`<option value=${y.value} .selected=${C(y.value===v)}>
                        ${y.label}
                      </option>`)}
                </select>
                ${m?a`<button
                      type="button"
                      id="btn-configure-start-screen"
                      @click=${()=>e.entity.openAppConfigModal(m)}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("action.configure")}
                    </button>`:s}`})}
            ${l?ee({id:"cfg-return_to_home_timeout",label:e.tPrefLabel("return_to_home_timeout"),description:e.t("dev_interface.return_timeout_desc"),value:c,rawOptions:M,onChange:y=>{e.entity.stageDeviceSetting("return_to_home_timeout",y,"cfg-return_to_home_timeout")}}):s}
            ${at.length>0?ee({id:"cfg-time_format",label:e.tPrefLabel("time_format"),description:e.t("dev_interface.time_format_desc"),value:aa,rawOptions:at,onChange:y=>{e.entity.stageDeviceSetting("time_format",y,"cfg-time_format")}}):s}
            ${(!l||!ut)&&v==="Clock Face"?Ht():s}
            ${l?a`<h3 class="subsection-title">
                    ${e.t("dev_interface.section_home_elements")}
                  </h3>
                  ${z({id:"cfg-home_show_time",label:e.tPrefLabel("home_show_time"),checked:ut,onChange:y=>{e.entity.stageDeviceSetting("home_show_time",y,"cfg-home_show_time")}})}
                  ${ut?a`${ee({id:"cfg-home_clock_tap_action",label:e.tPrefLabel("home_clock_tap_action"),description:e.t("dev_interface.home_clock_tap_desc"),value:w,rawOptions:f,onChange:y=>{e.entity.stageDeviceSetting("home_clock_tap_action",y,"cfg-home_clock_tap_action")}})}
                        ${w==="Clock Face"||v==="Clock Face"?Ht():s}`:s}
                  ${z({id:"cfg-home_show_date",label:e.tPrefLabel("home_show_date"),checked:Ye,onChange:y=>{e.entity.stageDeviceSetting("home_show_date",y,"cfg-home_show_date")}})}
                  ${Ye?ee({id:"cfg-home_date_tap_action",label:e.tPrefLabel("home_date_tap_action"),description:e.t("dev_interface.home_date_tap_desc"),value:$,rawOptions:h,onChange:y=>{e.entity.stageDeviceSetting("home_date_tap_action",y,"cfg-home_date_tap_action")}}):s}
                  ${z({id:"cfg-home_show_weather",label:e.tPrefLabel("home_show_weather"),checked:Ot,onChange:y=>{e.entity.stageDeviceSetting("home_show_weather",y,"cfg-home_show_weather")}})}
                  ${Ot?ee({id:"cfg-home_weather_tap_action",label:e.tPrefLabel("home_weather_tap_action"),description:e.t("dev_interface.home_weather_tap_desc"),value:k,rawOptions:R,onChange:y=>{e.entity.stageDeviceSetting("home_weather_tap_action",y,"cfg-home_weather_tap_action")}}):s}
                  ${ht?z({id:"cfg-home_show_battery",label:e.tPrefLabel("home_show_battery"),checked:na,onChange:y=>{e.entity.stageDeviceSetting("home_show_battery",y,"cfg-home_show_battery")}}):s}
                  ${z({id:"cfg-wake_greeting",label:e.tPrefLabel("wake_greeting"),description:e.t("dev_interface.wake_greeting_desc"),checked:bn,onChange:y=>{e.entity.stageDeviceSetting("wake_greeting",y,"cfg-wake_greeting")}})}
                  ${z({id:"cfg-activity_card",label:e.tPrefLabel("activity_card"),description:e.t("dev_interface.activity_card_desc"),checked:S,onChange:y=>e.entity.stageDeviceSetting("activity_card",y,"cfg-activity_card")})}
                  ${S?H({id:"activity-sources",label:e.tPrefLabel("activity_sources"),description:e.t("dev_interface.activity_sources_desc"),stacked:!0,control:Ke({id:"activity-sources-pills",ariaLabel:e.tPrefLabel("activity_sources"),items:x,onToggle:(y,U)=>{e.entity.toggleActivitySource(y,U)},onReorder:(y,U)=>{e.entity.reorderActivitySources(y,U)},overlay:e.localeOverlay})}):s}
                  <h3 class="subsection-title">
                    ${e.t("dev_interface.section_home_background")}
                  </h3>
                  ${z({id:"cfg-weather_background",label:e.tPrefLabel("weather_background"),description:e.t("dev_interface.weather_bg_desc"),checked:Bt,onChange:y=>{e.entity.stageDeviceSetting("weather_background",y,"cfg-weather_background")}})}
                  ${Bt?H({id:"weather-celestial-bodies",label:e.t("dev_interface.sun_moon_label"),description:e.t("dev_interface.sun_moon_desc"),control:Ke({id:"weather-celestial-pills",ariaLabel:e.t("dev_interface.sun_moon_label"),items:Ga,onToggle:(y,U)=>{e.entity.stageDeviceSetting(y,U)},overlay:e.localeOverlay})}):s}`:s}`})}
      </div>

      <div class="column">
        ${l?N({id:"card-app-dock",heading:a`<h2 class="card-title">${e.t("card.app_dock")}</h2>`,headerActions:Ne?a`<span class="group-managed-hint">
                    ${e.t("dev_common.managed_by_group",{group:Ne})}
                  </span>`:s,contentClass:"stack",body:a`<p class="row-description">
                  ${e.t("dev_interface.app_dock_desc")}
                </p>
                <div id="dock-shortcuts-container" class="stack">
                  ${ot({id:"dock-shortcuts-list",ariaLabel:e.t("dev_interface.active_dock_aria"),items:L,rowClass:"dock-row",getKey:(y,U)=>za[U]??String(U),getLabel:y=>O(y).title,onReorder:(y,U)=>{e.entity.reorderShortcutItems("dock_items",y,U)},renderContent:y=>{let U=O(y);return a`<div class="input-action-row">
                        <span
                          class=${ii(y.badge_style,y.accent)}
                          style=${Jn(y.accent)||s}
                          aria-hidden="true"
                        >
                          <ha-icon .icon=${U.icon} aria-hidden="true"></ha-icon>
                        </span>
                        <div class="shortcut-item-info">
                          <span class="shortcut-item-title">${U.title}</span>
                          <span class="shortcut-item-meta">${U.meta}</span>
                        </div>
                      </div>`},renderActions:(y,U)=>{let ne=O(y);if(Ia(y)){let me=Ya[y.target];return a`${me?a`<button
                                type="button"
                                aria-label=${e.t("action.configure_item",{item:ne.title})}
                                @click=${()=>e.entity.openAppConfigModal(me)}
                                class="btn btn-secondary btn-compact"
                              >
                                ${e.t("action.configure")}
                              </button>`:s}
                          <input
                            type="checkbox"
                            role="switch"
                            aria-label=${e.t("dev_interface.show_on_dock_aria",{title:ne.title})}
                            .checked=${C(!0)}
                            @change=${Je=>e.entity.toggleNativeDockApp(y.target,Je.currentTarget.checked)}
                            class="switch"
                          />`}return a`<button
                          type="button"
                          aria-label=${e.t("action.edit_item",{item:ne.title})}
                          @click=${()=>e.entity.openShortcutModal("dock_items",U)}
                          class="btn btn-secondary btn-compact"
                        >
                          ${e.t("action.edit")}
                        </button>
                        ${Ee(e.t("action.remove_item",{item:ne.title}),()=>e.entity.removeShortcutItem("dock_items",U))}`},overlay:e.localeOverlay})}
                  <div class="dock-row shortcut-item-locked">
                    <span class="shortcut-icon-badge" aria-hidden="true">
                      <ha-icon .icon=${"mdi:cog"} aria-hidden="true"></ha-icon>
                    </span>
                    <div class="shortcut-item-info">
                      <span class="shortcut-item-title">
                        ${e.t("dev_interface.settings_title")}
                      </span>
                      <span class="shortcut-item-meta">
                        ${e.t("dev_interface.settings_locked_meta")}
                      </span>
                    </div>
                  </div>
                </div>
                <div class="shortcut-toolbar">
                  <button
                    type="button"
                    id="btn-add-dock-item"
                    ?disabled=${L.length>=Qa}
                    @click=${()=>e.entity.openShortcutModal("dock_items",null)}
                    class="btn btn-secondary"
                  >
                    ${e.t("action.add_custom_shortcut")}
                  </button>
                  <button
                    type="button"
                    id="btn-reset-dock-items"
                    @click=${()=>e.entity.requestResetDockItems()}
                    class="btn btn-text"
                  >
                    ${e.t("action.reset_default_dock")}
                  </button>
                </div>
                ${Gt.length>0?a`<div
                      id="dock-hidden-native-apps"
                      class="stack"
                      role="group"
                      aria-label=${e.t("dev_interface.hidden_from_dock")}
                    >
                      <h3 class="subsection-title">
                        ${e.t("dev_interface.hidden_from_dock")}
                      </h3>
                      ${Se(Gt,y=>y,y=>{let ne=nt.get(y)?.label||y,me=Ea[y]||"mdi:apps",Je=Ya[y];return a`<div class="dock-row shortcut-item-hidden">
                            <span class="shortcut-icon-badge" aria-hidden="true">
                              <ha-icon .icon=${me} aria-hidden="true"></ha-icon>
                            </span>
                            <div class="shortcut-item-info">
                              <span class="shortcut-item-title">${ne}</span>
                              <span class="shortcut-item-meta">${Xe(y)}</span>
                            </div>
                            ${Je?a`<button
                                  type="button"
                                  aria-label=${e.t("action.configure_item",{item:ne})}
                                  @click=${()=>e.entity.openAppConfigModal(Je)}
                                  class="btn btn-secondary btn-compact"
                                >
                                  ${e.t("action.configure")}
                                </button>`:s}
                            <input
                              type="checkbox"
                              role="switch"
                              aria-label=${e.t("dev_interface.show_on_dock_aria",{title:ne})}
                              ?disabled=${L.length>=Qa}
                              .checked=${C(!1)}
                              @change=${lt=>e.entity.toggleNativeDockApp(y,lt.currentTarget.checked)}
                              class="switch"
                            />
                          </div>`})}
                    </div>`:s}`}):s}
      </div>
    </div>
  </section>`}function rn(e,t){let{curDevEntry:n,isBleOnly:o}=t,i=e.state,u=i?.config||{},l=String(u.effective_ble_category||n?.ble_category||"ble_tag"),r=String(u.ble_category||"auto").trim().toLowerCase(),g=r==="phone"||r==="ble_tag"?r:"auto",b=i?.device_groups||[],_=String(u.device_group||"custom").trim()||"custom",v=_==="custom"||b.some(w=>w.id===_)?_:"custom",m=i?.system_config?.remote_groups||[],p=String(u.device_remote_group||n?.device_remote_group||"area_auto").trim()||"area_auto",f=e.t("dev_overview.remote_follow_area");if(p==="all")f=e.t("dev_overview.remote_all_system");else if(p.startsWith("group:")){let w=p.slice(6);f=m.find(d=>d.id===w)?.name||w}return N({id:"card-device-assignments",title:e.t("card.assignments"),contentClass:"settings-list",body:a`${o?H({label:e.t("dev_overview.device_category_label"),forId:"cfg-ble_category",description:e.t("dev_overview.device_category_desc"),control:a`<select
              id="cfg-ble_category"
              .value=${C(g)}
              @change=${w=>e.entity.stageDeviceSetting("ble_category",w.currentTarget.value,"cfg-ble_category")}
            >
              <option value="auto" .selected=${C(g==="auto")}>
                ${e.t("dev_overview.auto_category_option",{category:l==="phone"?e.t("status.phone"):e.t("status.ble_tag")})}
              </option>
              <option value="phone" .selected=${C(g==="phone")}>
                ${e.t("status.phone")}
              </option>
              <option value="ble_tag" .selected=${C(g==="ble_tag")}>
                ${e.t("status.ble_tag")}
              </option>
            </select>`}):H({label:e.t("dev_overview.device_group_label"),forId:"cfg-device_group",description:v==="custom"?e.t("dev_overview.device_group_custom_desc"):e.t("dev_overview.device_group_preset_desc"),control:a`<select
                id="cfg-device_group"
                .value=${C(v)}
                @change=${w=>e.entity.stageDeviceSetting("device_group",w.currentTarget.value,"cfg-device_group")}
              >
                <option value="custom" .selected=${C(v==="custom")}>
                  ${e.t("common.custom")}
                </option>
                ${b.map(w=>a`<option value=${w.id} .selected=${C(w.id===v)}>
                      ${w.name}
                    </option>`)}
              </select>
              ${v==="custom"?a`<button
                    type="button"
                    id="btn-save-custom-group"
                    @click=${()=>e.groups.openSaveGroupModal()}
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("action.save_custom_group")}
                  </button>`:s}
              <button
                type="button"
                id="btn-manage-groups"
                @click=${()=>e.openManageGroups(v)}
                class="btn btn-text btn-compact"
              >
                ${e.t("action.manage_groups")}
              </button>`})}
      ${ee({id:"cfg-assigned_person",label:e.t("dev_overview.assigned_person_label"),description:e.t("dev_overview.assigned_person_desc"),value:u.assigned_person,choices:i?.catalog?.persons,emptyOptionLabel:e.t("dev_overview.unassigned_option"),onChange:w=>e.entity.stageDeviceSetting("assigned_person",w,"cfg-assigned_person")})}
      ${o?s:H({label:e.t("dev_overview.remote_group_label"),description:e.t("dev_overview.remote_group_desc"),control:a`<span class="chip">${f}</span>
              <button
                type="button"
                id="btn-configure-remote-group"
                @click=${()=>e.entity.openAppConfigModal("remote")}
                class="btn btn-text btn-compact"
              >
                ${e.t("action.configure")}
              </button>`})}`})}var Fi=5;function Wo(e,t){return[...t].toSorted((n,o)=>{if(!!n.is_winner!=!!o.is_winner)return n.is_winner?-1:1;let i=n.is_fresh!==!1,u=o.is_fresh!==!1;if(i!==u)return i?-1:1;let l=n.effective_rssi!==null&&n.effective_rssi!==void 0&&Number.isFinite(Number(n.effective_rssi))?Number(n.effective_rssi):-999,r=o.effective_rssi!==null&&o.effective_rssi!==void 0&&Number.isFinite(Number(o.effective_rssi))?Number(o.effective_rssi):-999;if(l!==r)return r-l;let g=n.area_name||n.scanner_name||n.scanner_source||"",b=o.area_name||o.scanner_name||o.scanner_source||"";return he(g,b,e.hass)})}function Gi(e,t){let{curDevEntry:n}=t,o=Wo(e,n?.ble_survey_rows||[]),i=o.slice(0,Fi),u=o.slice(Fi),l=r=>{let g=r.area_name||r.scanner_name||r.scanner_source||e.t("common.unknown"),b=r.scanner_name||r.scanner_source||"",_=r.effective_rssi!==null&&r.effective_rssi!==void 0&&Number.isFinite(Number(r.effective_rssi)),v=_?Number(r.effective_rssi):null,m=_?`${I(v,e.hass,0)} dBm`:e.t("signal.no_reading"),p=r.distance_m!==null&&r.distance_m!==void 0&&Number.isFinite(Number(r.distance_m))?` \u2022 ~${Wt(Number(r.distance_m),e.hass)}`:"",f=[];b&&b.toLowerCase()!==g.toLowerCase()&&f.push(b),r.age_seconds!==null&&r.age_seconds!==void 0&&Number.isFinite(Number(r.age_seconds))?f.push(`${Gn(Number(r.age_seconds),e.hass)}${r.is_fresh===!1?e.t("presence_sys.stale_suffix"):""}`):r.is_fresh===!1&&f.push(e.t("presence_sys.stale_suffix").trim());let d=`--signal-pct:${_?wa(v):0}%`,h=r.is_winner?"status-dot online":"status-dot";return a`<div class="ble-proxy-row">
      <div class="ble-proxy-row-head">
        <span class="ble-proxy-row-title">
          <span class=${h} aria-hidden="true"></span>
          <span>${g}</span>
          ${r.is_winner?a`<span class="chip chip-primary">${e.t("dev_overview.closest_badge")}</span>`:s}
        </span>
        <span class="ble-proxy-row-metric">${m}${p}</span>
      </div>
      ${f.length>0?a`<span class="ble-proxy-row-meta">${f.join(" \u2022 ")}</span>`:s}
      ${_?a`<span class="signal-track" aria-hidden="true">
            <span
              class="signal-fill${v!==null&&v<-80?" low":""}"
              style=${d}
            ></span>
          </span>`:s}
    </div>`};return N({id:"card-ble-nearby-proxies",title:e.t("card.nearby_proxies"),headerActions:o.length>0?a`<span class="chip ${o.some(r=>r.is_winner)?"chip-primary":""}">
            ${o.length===1?e.t("sys_overview.proxies_one"):e.t("sys_overview.proxies_many",{count:I(o.length,e.hass,0)})}
          </span>`:s,contentClass:"stack",body:o.length>0?a`${i.map(l)}
            ${u.length>0?a`<details id="overview-more-proxies-drawer" class="sub-collapsible">
                  <summary>
                    ${e.t("dev_overview.more_proxies_drawer",{count:I(u.length,e.hass,0)})}
                  </summary>
                  <div class="card-content stack">${u.map(l)}</div>
                </details>`:s}`:a`<div class="stack">
            <p class="empty-state">${e.t("dev_overview.no_nearby_proxies")}</p>
            <div class="input-action-row">
              <button
                type="button"
                @click=${()=>e.switchView("presence")}
                class="btn btn-text btn-compact"
              >
                ${e.t("dev_overview.open_in_presence")}
              </button>
            </div>
          </div>`,footerActions:o.length>0?a`<button
            type="button"
            @click=${()=>e.switchView("presence")}
            class="btn btn-text"
          >
            ${e.t("dev_overview.open_in_presence")}
          </button>`:s})}function xa(e){if(e.device_command)return e.device_command;if(e.device_class==="identify")return"find_my";if(e.device_class==="restart")return"restart";let t=(e.key||e.entity_id.split(".",2)[1]||"").toLowerCase();return t==="find_my"||t.endsWith("_find_my_device")||t.endsWith("_find_my")?"find_my":t==="trigger_va"||t.endsWith("_trigger_voice_assistant")||t.endsWith("_trigger_va")?"trigger_va":t==="activate_screensaver"||t.endsWith("_activate_screensaver")?"activate_screensaver":t==="deactivate_screensaver"||t.endsWith("_deactivate_screensaver")?"deactivate_screensaver":t==="hibernate"||t.endsWith("_hibernate_device")||t.endsWith("_hibernate")?"hibernate":t==="restart"||t.endsWith("_actions_restart_device")?"restart":""}function Ko(e,t,n){switch(t){case"find_my":return e.t("dev_overview.qa_find_my");case"trigger_va":return e.t("dev_overview.qa_trigger_va");case"activate_screensaver":return e.t("dev_overview.qa_activate_screensaver");case"deactivate_screensaver":return e.t("dev_overview.qa_exit_screensaver");case"restart":return e.t("dev_overview.qa_restart");default:return We(n)}}function qo(e,t){let n=e.hass?.states?.[t]?.attributes?.friendly_name,o=typeof n=="string"?n.trim():"";if(o)return o;let i=(e.state?.catalog?.ma_speakers||[]).find(l=>l.id===t)?.name||"",u=` (${t})`;if(i.endsWith(u)){let l=i.slice(0,-u.length).trim();if(l)return l}return i.trim()||t}function Ui(e,t){let{isBleOnly:n,isOffline:o}=t;if(n)return s;let i=e.state,u=i?.config||{},l=i?.live||{},r=e.entity.getSectionItems("actions"),g=r.filter(S=>S.domain==="button"),b=(i?.quick_actions||[]).map(S=>{let A=S.device_command||S.key,V=S.device_class||(A==="find_my"?"identify":A==="restart"?"restart":void 0);return{entity_id:`cmd:${S.key}`,domain:"button",name:Ko(e,A,S.label),state:S.state,key:S.key,device_command:S.device_command,...V!==void 0?{device_class:V}:{}}}),_=new Set(b.map(S=>xa(S)).filter(Boolean)),v=g.filter(S=>{let A=xa(S);return!A||!_.has(A)}),m=b.concat(v),p=m.filter(S=>xa(S)!=="restart"),f=m.find(S=>xa(S)==="restart")||null,w=i?.speaker_volume?.entity_id||"",d=r.filter(S=>S.domain!=="button");i?.speaker_volume&&!d.some(S=>S.entity_id===w)&&d.push(i.speaker_volume);let h=String(l.local_speaker||w).trim(),$=String(u.default_speaker||"").trim(),R=!!($&&$!==h)?e.t("dev_overview.speaker_volume_desc_remote",{speaker:qo(e,$)}):e.t("dev_overview.speaker_volume_desc"),k=e.entity.getPref("do_not_disturb"),D=o?d.map(S=>({...S,state:"unavailable"})):d,M=p.length>0||!!k||D.length>0||!!f,c=()=>{f&&e.entity.requestRestartDevice(f)};return N({id:"card-device-quick-actions",title:e.t("card.quick_actions"),contentClass:"settings-list",body:M?a`${ui(e,p,o)}
          ${k?ie(e,k):s}
          ${D.map(S=>Pe(e,S,w&&S.entity_id===w?R:void 0))}
          ${f?H({id:"row-restart-device",label:e.t("dev_overview.restart_device"),description:e.t("dev_overview.restart_device_desc"),control:a`<button
                  type="button"
                  id="btn-restart-device"
                  data-entity-id=${f.entity_id}
                  ?disabled=${o||String(f.state??"")==="unavailable"}
                  @click=${c}
                  class="btn btn-danger btn-compact"
                >
                  ${e.t("dev_overview.restart_btn")}
                </button>`}):s}`:a`<p class="empty-state">${e.t("dev_overview.empty_quick_actions")}</p>`})}var jo="M12,6.5A2.5,2.5 0 0,1 14.5,9A2.5,2.5 0 0,1 12,11.5A2.5,2.5 0 0,1 9.5,9A2.5,2.5 0 0,1 12,6.5M12,2A7,7 0 0,1 19,9C19,14.25 12,22 12,22C12,22 5,14.25 5,9A7,7 0 0,1 12,2M12,4A5,5 0 0,0 7,9C7,10 7,12 12,18.71C17,12 17,10 17,9A5,5 0 0,0 12,4Z",zo="M16,20H8V6H16M16.67,4H15V2H9V4H7.33A1.33,1.33 0 0,0 6,5.33V20.67C6,21.4 6.6,22 7.33,22H16.67A1.33,1.33 0 0,0 18,20.67V5.33C18,4.6 17.4,4 16.67,4Z",Zo="M16,7V3H14V7H10V3H8V7H8C7,7 6,8 6,9V14.5L9.5,18V21H14.5V18L18,14.5V9C18,8 17,7 16,7M16,13.67L12.5,17.17V19H11.5V17.17L8,13.67V9H16V13.67Z",Qo="M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12C22,10.84 21.79,9.69 21.39,8.61L19.79,10.21C19.93,10.8 20,11.4 20,12A8,8 0 0,1 12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4C12.6,4 13.2,4.07 13.79,4.21L15.4,2.6C14.31,2.21 13.16,2 12,2M19,2A2,2 0 0,0 17,4A2,2 0 0,0 19,6A2,2 0 0,0 21,4A2,2 0 0,0 19,2M12,6A6,6 0 0,0 6,12A6,6 0 0,0 12,18A6,6 0 0,0 18,12H16A4,4 0 0,1 12,16A4,4 0 0,1 8,12A4,4 0 0,1 12,8V6M12,10A2,2 0 0,0 10,12A2,2 0 0,0 12,14A2,2 0 0,0 14,12A2,2 0 0,0 12,10Z",Yo="M12,21L15.6,16.2C14.6,15.45 13.35,15 12,15C10.65,15 9.4,15.45 8.4,16.2L12,21M12,3C7.95,3 4.21,4.34 1.2,6.6L3,9C5.5,7.12 8.62,6 12,6C15.38,6 18.5,7.12 21,9L22.8,6.6C19.79,4.34 16.05,3 12,3M12,9C9.3,9 6.81,9.89 4.8,11.4L6.6,13.8C8.1,12.67 9.97,12 12,12C14.03,12 15.9,12.67 17.4,13.8L19.2,11.4C17.19,9.89 14.7,9 12,9Z",Xo="M14.88,16.29L13,18.17V14.41M13,5.83L14.88,7.71L13,9.58M17.71,7.71L12,2H11V9.58L6.41,5L5,6.41L10.59,12L5,17.58L6.41,19L11,14.41V22H12L17.71,16.29L13.41,12L17.71,7.71Z",Jo="M17,17H7V7H17M21,11V9H19V7C19,5.89 18.1,5 17,5H15V3H13V5H11V3H9V5H7C5.89,5 5,5.89 5,7V9H3V11H5V13H3V15H5V17A2,2 0 0,0 7,19H9V21H11V19H13V21H15V19H17A2,2 0 0,0 19,17V15H21V13H19V11M15,15H9V9H15V15Z",es="M21.41,11.58L12.41,2.58C12.05,2.22 11.55,2 11,2H4C2.9,2 2,2.9 2,4V11C2,11.55 2.22,12.05 2.59,12.42L11.59,21.42C11.95,21.78 12.45,22 13,22C13.55,22 14.05,21.78 14.41,21.41L21.41,14.41C21.78,14.05 22,13.55 22,13C22,12.45 21.77,11.94 21.41,11.58M13,20.01L4,11V4H11V3.99L20,12.99L13,20.01M6.5,5A1.5,1.5 0 0,1 8,6.5A1.5,1.5 0 0,1 6.5,8A1.5,1.5 0 0,1 5,6.5A1.5,1.5 0 0,1 6.5,5Z";function ts(e,t){return t===null||!Number.isFinite(t)?e.t("signal.no_reading"):t>=-60?e.t("signal.excellent"):t>=-70?e.t("signal.good"):t>=-80?e.t("signal.fair"):e.t("signal.weak")}function Wi(e,t){let{curDevEntry:n,winRow:o,isBleOnly:i,hasOpenInHa:u}=t,l=e.state,r=l?.config||{},g=l?.live||{},b=l?.links||{},_=l?.capabilities||{},v=l?.esphome,m=!!(_.has_battery||n?.has_battery),p=!i&&m&&n?.battery_level!==null&&n?.battery_level!==void 0&&Number.isFinite(Number(n.battery_level)),f=p?Math.max(0,Math.min(100,Math.round(Number(n?.battery_level)))):0,w=`--signal-pct:${f}%`,d=n?.is_charging?e.t("status.charging"):n?.is_usb_connected?e.t("status.plugged_in"):p?e.t("status.on_battery"):e.t("dev_overview.waiting_for_reading"),h=o||(n?.ble_survey_rows||[]).find(ge=>ge.is_winner),$=n?.ble_winning_rssi!==null&&n?.ble_winning_rssi!==void 0?Number(n.ble_winning_rssi):h&&h.effective_rssi!==null&&h.effective_rssi!==void 0?Number(h.effective_rssi):null,P=n?.ble_winning_distance_m!==null&&n?.ble_winning_distance_m!==void 0?Number(n.ble_winning_distance_m):h&&h.distance_m!==null&&h.distance_m!==void 0?Number(h.distance_m):null,R=null;!i&&n?.wifi_rssi!==null&&n?.wifi_rssi!==void 0?R=Number(n.wifi_rssi):i&&$!==null&&Number.isFinite($)&&(R=$);let k=R!==null&&Number.isFinite(R),D=k?`${I(R,e.hass,0)} dBm`:e.t("common.unknown"),c=`--signal-pct:${k?wa(R):0}%`,S=!!n?.has_assigned_area,A=S?n?.area_label||g.active_area_name||e.t("common.unknown"):g.active_area_name||e.t("common.unknown"),V=String(r.effective_ble_category||n?.ble_category||"ble_tag"),T=g.ble_closest_proxy&&P!==null&&Number.isFinite(P)?` (~${Wt(P,e.hass)})`:"",x=!!((i||_.has_ble_beacon&&r.native_ble_tracking)&&g.ble_closest_proxy),L=i?V==="phone"?e.t("status.phone"):e.t("status.ble_tag"):S?e.t("status.stationary"):e.t("status.roaming"),G=x?`${L} \u2022 ${g.ble_closest_proxy}${T}`:L,j=String(g.device_sw_version||v?.device?.sw_version||"").replace(/^v/i,""),Y=j?`v${j}`:e.t("common.unknown"),B=(v?.sections||[]).flatMap(ge=>(ge.items||[]).filter(ke=>ke.domain==="update")),Z=String(g.fw_update_entity||B[0]?.entity_id||"").trim(),Q=Z?B.find(ge=>ge.entity_id===Z):B[0],J=String(Q?.state??(Z?e.hass?.states?.[Z]?.state:"")??"").trim(),ye=!!(Z&&J&&J!=="unavailable"&&J!=="unknown"),de=n?.is_online!==!1,De=g.firmware_outdated?e.t("status.firmware_update_required"):de&&g.fw_update_available?e.t("status.update"):de&&ye?e.t("status.up_to_date"):e.t("common.unknown"),oe="chip",be="status-dot",X=e.t("common.unknown");i?n?.status_code==="online"||n?.is_online||h||$!==null?(oe="chip chip-success",be="status-dot online",X=e.t("status.online")):n?.status_code==="scanning"?X=e.t("status.scanning"):n?.status_code==="away"?X=e.t("status.away"):n?.status_label&&(X=n.status_label):n?.is_online&&g.firmware_outdated?(oe="chip chip-warning",be="status-dot update",X=e.t("status.firmware_update_required")):n?.is_online&&g.fw_update_available?(oe="chip chip-warning",be="status-dot update",X=e.t("status.update")):n?.is_online?(oe="chip chip-success",be="status-dot online",X=e.t("status.online")):n?.is_online===!1&&(X=g.is_ble_sleep_expected?e.t("status.sleeping"):e.t("status.offline"));let Re=m?a`<span class="status-tile-head">
          ${ve(zo)}
          <span>${e.t("dev_overview.tile_battery")}</span>
        </span>
        <strong class="status-tile-value">
          ${p?Pt(n?.battery_level,e.hass):e.t("common.unknown")}
        </strong>
        <span class="status-tile-meta">${d}</span>
        ${p?a`<span class="signal-track" aria-hidden="true">
              <span
                class="signal-fill${f<=20&&!n?.is_charging?" low":""}"
                style=${w}
              ></span>
            </span>`:s}`:a`<span class="status-tile-head">
          ${ve(Zo)}
          <span>${e.t("dev_overview.tile_power")}</span>
        </span>
        <strong class="status-tile-value">${e.t("status.plugged_in")}</strong>
        <span class="status-tile-meta">
          ${e.t("status.sleep_wake_active")}
        </span>`;return N({id:"card-device-status",heading:a`<h2 class="card-title">${e.t("card.status")}</h2>`,headerActions:a`${u?a`<button
            type="button"
            id="btn-open-in-ha"
            @click=${()=>e.openDeviceInHa(i)}
            class="btn btn-text btn-compact"
          >
            ${!i&&b.esphome_device_id?e.t("action.open_esphome_device"):e.t("action.open_device_page")}
          </button>`:s}
      ${e.activeSubentryId?a`<button
            type="button"
            id="btn-overview-download-backup"
            @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}}
            class="btn btn-text btn-compact"
          >
            ${e.t("action.download_backup")}
          </button>`:s}
      <span id="st-status-chip" class=${oe}>
        <span class=${be} aria-hidden="true"></span>${X}
      </span>`,contentClass:"stack",body:a`<div class="status-tiles">
      <button
        type="button"
        @click=${()=>e.switchView("presence")}
        class="status-tile"
      >
        <span class="status-tile-head">
          ${ve(jo)}
          <span id="st-area-label">
            ${S?e.t("dev_overview.tile_area"):e.t("dev_overview.tile_current_area")}
          </span>
        </span>
        <strong class="status-tile-value">${A}</strong>
        <span class="status-tile-meta">${G}</span>
      </button>

      ${i?a`<button
            type="button"
            @click=${()=>e.switchView("presence")}
            class="status-tile"
          >
            <span class="status-tile-head">
              ${ve(Qo)}
              <span>${e.t("dev_overview.tile_closest_proxy")}</span>
            </span>
            <strong class="status-tile-value">
              ${g.ble_closest_proxy||e.t("common.unknown")}
            </strong>
            <span class="status-tile-meta">
              ${P!==null&&Number.isFinite(P)?`~${Wt(P,e.hass)}`:e.t("dev_overview.ble_presence_meta")}
            </span>
          </button>`:e.deviceHasView("power")?a`<button
              type="button"
              @click=${()=>e.switchView("power")}
              class="status-tile"
            >
              ${Re}
            </button>`:a`<div class="status-tile">${Re}</div>`}

      <button
        type="button"
        @click=${()=>i?e.switchView("presence"):e.openDeviceSection("system","card-device-diagnostics")}
        class="status-tile"
      >
        <span class="status-tile-head">
          ${ve(i?Xo:Yo)}
          <span id="st-wifi-label">
            ${i?e.t("dev_overview.tile_ble_signal"):e.t("dev_overview.tile_wifi_signal")}
          </span>
        </span>
        <strong class="status-tile-value">${D}</strong>
        <span class="status-tile-meta">${ts(e,R)}</span>
        ${k?a`<span class="signal-track" aria-hidden="true">
              <span
                class="signal-fill${R!==null&&R<-80?" low":""}"
                style=${c}
              ></span>
            </span>`:s}
      </button>

      ${i?a`<button
            type="button"
            @click=${()=>e.openDeviceSection("presence","card-ble-identity")}
            class="status-tile"
          >
            <span class="status-tile-head">
              ${ve(es)}
              <span>${e.t("dev_overview.tile_ble_target")}</span>
            </span>
            <strong class="status-tile-value">
              <code>${r.ble_target_address||e.t("common.unknown")}</code>
            </strong>
            <span class="status-tile-meta">
              ${e.t("dev_overview.ble_address_meta")}
            </span>
          </button>`:a`<button
            type="button"
            @click=${()=>e.openDeviceSection("system","card-device-diagnostics")}
            class="status-tile"
          >
            <span class="status-tile-head">
              ${ve(Jo)}
              <span>${e.t("dev_overview.tile_firmware")}</span>
            </span>
            <strong class="status-tile-value">${Y}</strong>
            <span class="status-tile-meta">${De}</span>
          </button>`}
    </div>`})}var Ki=[{time:"07:00",enabled:!1,recurrence:1},{time:"08:30",enabled:!1,recurrence:2}];function as(e){let t=(e||"").trim(),n=/^(\d{1,2}):(\d{2})\|([01])\|([0-3])$/.exec(t);if(!n)return null;let o=Number(n[1]),i=Number(n[2]);return o<0||o>23||i<0||i>59?null:{time:`${String(o).padStart(2,"0")}:${String(i).padStart(2,"0")}`,enabled:n[3]==="1",recurrence:Number(n[4])}}function qi(e){if(e==null)return Ki.map(i=>({...i}));let t=String(e).trim();if(!t)return[];let n=t.split(";").map(i=>i.trim()).filter(i=>i.length>0).slice(0,Et);if(n.length===0)return[];let o=[];for(let i of n){let u=as(i);if(!u)return Ki.map(l=>({...l}));o.push(u)}return o}function Da(e){return e.slice(0,Et).map(t=>`${t.time}|${t.enabled?1:0}|${t.recurrence}`).join(";")}function dn(e){let t=Math.max(0,Math.floor(Number(e)||0)),n=Math.floor(t/3600),o=Math.floor(t%3600/60),i=t%60;return n>0?`${String(n).padStart(2,"0")}:${String(o).padStart(2,"0")}:${String(i).padStart(2,"0")}`:`${String(o).padStart(2,"0")}:${String(i).padStart(2,"0")}`}var ji=new WeakMap;function ns(e,t){let n=e.activeSubentryId||"",o=ji.get(e);for((!o||o.subentryId!==n)&&(o={subentryId:n,keys:[],seq:0},ji.set(e,o));o.keys.length<t;)o.keys.push(`alarm-slot-${++o.seq}`);return o.keys.length>t&&(o.keys.length=t),o}function zi(e,t){let{isBleOnly:n,isOffline:o}=t,i=e.state,u=i?.config||{},l=i?.live||{};if(n)return s;let r=e.entity.getPref("alarms_summary"),g=r?.value!==void 0?r.value:u.alarms_summary!==void 0?u.alarms_summary:Bn,b=qi(g),_=ns(e,b.length),v=(S,A,V)=>{if(S<0||S>=b.length)return;let T=b.map(G=>({...G})),x=T[S];if(!x)return;let L={...x,...A};/^\d{2}:\d{2}$/.test(L.time)&&(T[S]=L,e.entity.stageDeviceSetting("alarms_summary",Da(T),V))},m=()=>{if(b.length>=Et)return;_.keys.push(`alarm-slot-${++_.seq}`);let S=[...b.map(A=>({...A})),{time:"08:00",enabled:!1,recurrence:0}];e.entity.stageDeviceSetting("alarms_summary",Da(S),`cfg-alarm_${S.length}_time`)},p=S=>{if(S<0||S>=b.length)return;_.keys.splice(S,1);let A=b.filter((V,T)=>T!==S).map(V=>({...V}));e.entity.stageDeviceSetting("alarms_summary",Da(A))},f=e.activeTimerRemainingSec(),w=e.activeStopwatchElapsedSec(),d=!!(l.timer_running||l.timer_paused),h=!!(l.stopwatch_running||l.stopwatch_paused),$=!!l.alarm_ringing,P=b.filter(S=>S.enabled).toSorted((S,A)=>he(S.time,A.time,e.hass)),R=zn(e),k=P[0],D=k?e.t("dev_overview.alarms_enabled_summary",{count:I(P.length,e.hass,0),nextTime:Fn(k.time,R,e.hass)}):e.t("common.all_off"),M=k?"chip chip-primary":"chip",c=[{value:0,label:e.t("dev_overview.alarm_rec_daily")},{value:1,label:e.t("dev_overview.alarm_rec_weekdays")},{value:2,label:e.t("dev_overview.alarm_rec_weekends")},{value:3,label:e.t("dev_overview.alarm_rec_once")}];return N({id:"card-device-timers-alarms",title:e.t("card.timers_alarms"),body:a`${$?a`<div id="overview-ringing-alert" role="alert" class="alert alert-warning">
            <span>${e.t("dev_overview.ringing_alert_text")}</span>
            <button
              type="button"
              id="btn-dismiss-ringing"
              ?disabled=${o}
              @click=${()=>{e.entity.runDeviceAction("dismiss_ringing",e.t("dev_overview.dismissed_ringing_toast"))}}
              class="btn btn-secondary btn-compact"
            >
              ${e.t("action.dismiss")}
            </button>
          </div>`:s}
      <div class="settings-list">
        ${H({id:"overview-active-timer",label:e.t("dev_overview.active_timer_label"),description:d?void 0:e.t("dev_overview.no_active_timer"),control:d?a`<span class="chip ${l.timer_running?"chip-primary":""}">
                  ${l.timer_running?e.t("dev_overview.running"):e.t("dev_overview.paused")}
                </span>
                <strong class="kv-value">
                  ${dn(f)}
                </strong>
                <button
                  type="button"
                  id="btn-cancel-timer"
                  ?disabled=${o}
                  @click=${()=>{e.entity.runDeviceAction("cancel_timer",e.t("dev_overview.cancelled_timer_toast"))}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("dev_overview.cancel_timer")}
                </button>`:a`<span class="kv-value">${e.t("common.unknown")}</span>`})}
        ${H({id:"overview-stopwatch",label:e.t("dev_overview.stopwatch_label"),description:h?void 0:e.t("dev_overview.not_running"),control:h?a`<span class="chip ${l.stopwatch_running?"chip-primary":""}">
                  ${l.stopwatch_running?e.t("dev_overview.running"):e.t("dev_overview.paused")}
                </span>
                <strong class="kv-value">
                  ${dn(w)}
                </strong>
                <button
                  type="button"
                  id="btn-reset-stopwatch"
                  ?disabled=${o}
                  @click=${()=>{e.entity.runDeviceAction("reset_stopwatch",e.t("dev_overview.reset_stopwatch_toast"))}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("dev_overview.reset_stopwatch")}
                </button>`:a`<span class="kv-value">${e.t("common.unknown")}</span>`})}
        <details
          id="overview-alarms-drawer"
          class="sub-collapsible summary-row"
          ?open=${e.overviewAlarmsOpen}
          @toggle=${S=>{e.overviewAlarmsOpen=S.currentTarget.open}}
        >
          <summary>
            <span class="row-label">${e.t("dev_overview.alarms_label")}</span>
            <span class="summary-row-end">
              <span id="overview-alarms-chip" class=${M}>
                ${D}
              </span>
              <span class="summary-chevron" aria-hidden="true">▾</span>
            </span>
          </summary>
          <div id="overview-alarms" class="card-content stack">
            <p class="row-description">${e.t("dev_overview.alarms_desc")}</p>
            <div
              class="stack"
              role="group"
              aria-label=${e.t("dev_overview.alarms_group_aria")}
            >
              ${b.length===0?a`<p class="row-description">${e.t("dev_overview.no_alarms_configured")}</p>`:Se(b,(S,A)=>_.keys[A]??`alarm-slot-${A}`,(S,A)=>{let V=`cfg-alarm_${A+1}_time`,T=`cfg-alarm_${A+1}_recurrence`,x=`cfg-alarm_${A+1}_enabled`;return a`<div class="list-row">
                        <div class="list-row-main">
                          <div class="stacked-field">
                            <label for=${V}>
                              ${e.t("dev_overview.alarm_time_label",{index:A+1})}
                            </label>
                            <input
                              type="time"
                              id=${V}
                              step="60"
                              .value=${K(S.time)}
                              @change=${L=>{let G=L.currentTarget.value;G&&v(A,{time:G.slice(0,5)},V)}}
                            />
                          </div>
                          <div class="stacked-field">
                            <label for=${T}>
                              ${e.t("dev_overview.alarm_schedule_label",{index:A+1})}
                            </label>
                            <select
                              id=${T}
                              .value=${C(String(S.recurrence))}
                              @change=${L=>v(A,{recurrence:Number(L.currentTarget.value)},T)}
                            >
                              ${c.map(L=>a`<option
                                    value=${String(L.value)}
                                    .selected=${C(L.value===S.recurrence)}
                                  >
                                    ${L.label}
                                  </option>`)}
                            </select>
                          </div>
                        </div>
                        <label for=${x} class="inline-switch">
                          <span>${e.t("common.enabled")}</span>
                          <input
                            type="checkbox"
                            id=${x}
                            .checked=${C(S.enabled)}
                            @change=${L=>v(A,{enabled:L.currentTarget.checked},x)}
                            role="switch"
                            class="switch"
                          />
                        </label>
                        <button
                          type="button"
                          class="btn btn-secondary btn-compact"
                          @click=${()=>p(A)}
                        >
                          ${e.t("dev_overview.delete_alarm")}
                        </button>
                      </div>`})}
              ${b.length<Et?a`<div>
                    <button
                      type="button"
                      id="btn-add-alarm"
                      class="btn btn-secondary btn-compact"
                      @click=${()=>m()}
                    >
                      ${e.t("dev_overview.add_alarm")}
                    </button>
                  </div>`:s}
            </div>
          </div>
        </details>
      </div>`})}function pt(e){let t=e.state,n=t?.config||{},o=t?.live||{},i=t?.links||{},u=n.kind==="ble_tag",l=(t?.system_devices||[]).find(d=>d.subentry_id===e.activeSubentryId)||(t?.system_devices||[]).find(d=>d.is_current),r=!u&&l?.is_online===!1,g=(l?.ble_survey_rows||[]).find(d=>d.is_winner),b=(t?.issues||[]).filter(d=>d.subentry_id&&d.subentry_id===e.activeSubentryId),_=b.some(d=>d.severity==="error"||d.severity==="critical"),v=u?o.ble_transmitter_status:null,m=String(v?.state||"").trim(),p=!!v&&!!m&&m.toLowerCase()!=="transmitting",f=!!(i.esphome_device_id||i.latter_device_id),w=e.entity.getSectionItems("other");return a`<section id="view-dashboard" class="stack">
    ${Ie(e)}
    ${Pa(e)}

    ${b.length?a`<div
          role="region"
          aria-label=${e.t("status.needs_attention")}
          class="alert ${_?"alert-error":"alert-warning"}"
        >
          <div class="alert-body">
            <strong>${e.t("status.needs_attention")}</strong>
            <ul class="alert-list">
              ${b.map(d=>a`<li>${$a(d,e.hass)}</li>`)}
            </ul>
          </div>
          <button
            type="button"
            @click=${()=>e.openHaPage("/config/repairs")}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("action.open_repairs")}
          </button>
        </div>`:s}

    ${p?a`<div
          id="ble-transmitter-off-banner"
          role="region"
          aria-label=${e.t("offline.ble_tx_off_title",{state:m})}
          class="alert alert-warning"
        >
          <div class="alert-body">
            <strong>${e.t("offline.ble_tx_off_title",{state:m})}</strong>
            <span>${e.t("offline.ble_tx_off_body")}</span>
          </div>
        </div>`:s}

    ${Wi(e,{curDevEntry:l,winRow:g,isBleOnly:u,hasOpenInHa:f})}

    <div class="columns">
      <div class="column">
        ${u?rn(e,{curDevEntry:l,isBleOnly:u}):Ui(e,{isBleOnly:u,isOffline:r})}
      </div>

      <div class="column">
        ${u?Gi(e,{curDevEntry:l}):a`${rn(e,{curDevEntry:l,isBleOnly:u})}
              ${zi(e,{isBleOnly:u,isOffline:r})}`}
        ${w.length?N({title:e.t("card.sensors_controls"),contentClass:"settings-list",body:w.map(d=>Pe(e,d))}):s}
      </div>
    </div>
  </section>`}var Zi=new Set(["button","switch","select","number"]);function Qi(e){let n=e.state?.capabilities?.has_battery===!1,o=e.entity.getPrefs(["tap_to_wake","pickup_to_wake","battery_screen_timeout","docked_idle_timeout","battery_hibernate_timeout"]),i=e.entity.getPrefs(["do_not_disturb","notify_wake_policy","dnd_allow_critical"]),u=e.entity.getPrefs(["bedtime_active","bedtime_display","bedtime_brightness","bedtime_mute_wake_word","bedtime_schedule","bedtime_start_hour","bedtime_end_hour"]),l=!!u.find(w=>w.key==="bedtime_schedule")?.value,r=u.filter(w=>l||w.key!=="bedtime_start_hour"&&w.key!=="bedtime_end_hour"),g=e.entity.getSectionItems("battery"),b=g.filter(w=>Zi.has(w.domain)),_=g.filter(w=>!Zi.has(w.domain)),v=g.length>0,m=!o.length&&!i.length&&!r.length&&!v,p=e.entity.isDevicePrefManagedByGroup("docked_idle_timeout")||e.entity.isDevicePrefManagedByGroup("tap_to_wake"),f=w=>{switch(w){case"tap_to_wake":return e.t("dev_power.tap_to_wake_desc");case"pickup_to_wake":return e.t("dev_power.pickup_to_wake_desc");case"battery_screen_timeout":return e.t("dev_power.battery_screen_timeout_desc");case"docked_idle_timeout":return n?e.t("dev_power.idle_screen_timeout_desc"):e.t("dev_power.docked_idle_timeout_desc");case"battery_hibernate_timeout":return e.t("dev_power.battery_hibernate_timeout_desc");case"do_not_disturb":return e.t("dev_power.do_not_disturb_desc");case"bedtime_active":return e.t("dev_power.bedtime_mode_desc");case"bedtime_schedule":return e.t("dev_power.bedtime_schedule_desc");case"bedtime_display":return e.t("dev_power.bedtime_idle_display_desc");default:return}};return a`<section id="view-power">
    ${Ie(e)}

    <div class="columns">
      <div class="column">
        ${o.length?a`<div
              id="card-sleep-wake"
              class="card${e.isHandoffTarget("card-sleep-wake")?" handoff-active":""}"
              data-entity-card
            >
              <div class="card-header">
                <div class="card-heading">
                  <h2 class="card-title">${e.t("dev_power.card_sleep_wake")}</h2>
                </div>
                ${p?a`<div class="card-header-actions">
                      <span class="group-managed-hint">
                        ${e.t("dev_common.managed_by_group",{group:p})}
                      </span>
                    </div>`:s}
              </div>
              <div class="card-content settings-list">
                ${o.map(w=>ie(e,w,w.key==="docked_idle_timeout"&&n?e.t("dev_power.idle_screen_timeout_label"):void 0,f(w.key)))}
              </div>
            </div>`:m?N({title:e.t("view.power"),body:a`<p class="empty-state">${e.t("dev_power.empty")}</p>`}):s}
        ${v?N({id:"card-power-battery",title:e.t("dev_power.card_power_battery"),contentClass:"stack",body:a`${b.length?a`<div class="settings-list">
                      ${b.map(w=>Pe(e,w))}
                    </div>`:s}
                ${_.length?a`<div class="kv-list">
                      ${_.map(w=>Pe(e,w))}
                    </div>`:s}`}):s}
      </div>
      <div class="column">
        ${i.length?N({id:"card-dnd-notifications",title:e.t("dev_power.card_dnd_notifications"),subtitle:e.t("dev_power.card_dnd_notifications_subtitle"),contentClass:"settings-list",body:a`${i.map(w=>ie(e,w,void 0,f(w.key)))}`}):s}
        ${r.length?N({id:"card-bedtime-mode",handoffActive:e.isHandoffTarget("card-bedtime-mode"),title:e.t("dev_power.card_bedtime"),subtitle:e.t("dev_power.card_bedtime_subtitle"),contentClass:"settings-list",body:a`${r.map(w=>ie(e,w,void 0,f(w.key)))}`}):s}
      </div>
    </div>
  </section>`}var xt=3.28084;function Yi(e){let t=e.state,n=t?.config||{},o=t?.system_config,i=String(e.hass?.config?.unit_system?.length||"").toLowerCase(),u=i==="mi"||i==="ft",l=n.kind==="ble_tag",r=l||!!n.native_ble_tracking,g=t?.live?.ble_detected_ref_power,b=g!=null&&Number.isFinite(Number(g)),_=b?e.t("dev_presence.ref_power_placeholder_detected",{dbm:I(Number(g),e.hass,0)}):e.t("common.auto"),v=n.ble_ref_power!==null&&n.ble_ref_power!==void 0?String(n.ble_ref_power):"",m=l?t?.live?.ble_transmitter_status:null,p=String(m?.tx_power||"").trim(),f=String(m?.advertise_mode||"").trim(),w=p.toLowerCase().replace(/[^a-z]/g,""),d=f.toLowerCase().replace(/[^a-z]/g,""),h=!!m&&(w==="ultralow"||w==="low"||d==="lowpower"),$=e.entity.getPref("ble_beacon_mode"),P=e.entity.isDevicePrefManagedByGroup("ble_beacon_mode"),R=()=>a`<div class="stacked-field">
      <label for="cfg-ble_target_address">
        ${e.t("dev_presence.target_addr_label")}
      </label>
      <input
        type="text"
        id="cfg-ble_target_address"
        spellcheck="false"
        autocorrect="off"
        autocapitalize="none"
        aria-describedby="ble-target-addr-help"
        placeholder=${e.t("dev_presence.target_addr_placeholder")}
        .value=${K(String(n.ble_target_address||""))}
        @change=${k=>e.entity.stageDeviceSetting("ble_target_address",k.currentTarget.value.trim(),"cfg-ble_target_address")}
      />
      <span id="ble-target-addr-help" class="help-text">
        ${l?e.t("dev_presence.target_addr_help_ble_tag"):e.t("dev_presence.target_addr_help")}
      </span>
    </div>
    <div class="stacked-field">
      <label for="cfg-ble_ref_power">
        ${e.t("dev_presence.ref_power_label")}
      </label>
      <input
        type="number"
        id="cfg-ble_ref_power"
        min=${String(W.ble_ref_power_min_dbm)}
        max=${String(W.ble_ref_power_max_dbm)}
        step="1"
        aria-describedby="ble-ref-power-help"
        placeholder=${_}
        .value=${K(v)}
        @change=${k=>{let D=k.currentTarget,M=D.value.trim();if(M===""){e.entity.stageDeviceSetting("ble_ref_power",null,"cfg-ble_ref_power");return}let c=Number(M);if(!Number.isFinite(c)){D.value=v;return}let S=Math.max(W.ble_ref_power_min_dbm,Math.min(W.ble_ref_power_max_dbm,Math.round(c)));D.value=String(S),e.entity.stageDeviceSetting("ble_ref_power",S,"cfg-ble_ref_power")}}
      />
      <span id="ble-ref-power-help" class="help-text">
        ${e.t("dev_presence.ref_power_help")}
      </span>
    </div>`;return a`<section id="view-presence">
    ${Ie(e)}

    <div class="columns">
      <div class="column">
        ${N({title:e.t("dev_presence.card_area_tracking"),headerActions:P&&r&&$?a`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:P})}
              </span>`:s,footerActions:a`<button
            type="button"
            id="btn-presence-open-areas"
            @click=${()=>e.openSystemSection("area_tracking","card-area-presence")}
            class="btn btn-text"
          >
            ${e.t("dev_presence.open_area_presence")}
          </button>`,contentClass:"settings-list",body:a`${l?s:z({id:"cfg-native_ble_tracking",label:e.t("dev_presence.track_ble_label"),description:e.t("dev_presence.track_ble_desc"),checked:!!n.native_ble_tracking,onChange:k=>e.entity.stageDeviceSetting("native_ble_tracking",k,"cfg-native_ble_tracking")})}
            ${r?a`${l?s:z({id:"cfg-ble_auto_switch",label:e.tPrefLabel("ble_auto_switch"),description:e.t("dev_presence.auto_switch_desc"),checked:!!n.ble_auto_switch,onChange:k=>e.entity.stageDeviceSetting("ble_auto_switch",k,"cfg-ble_auto_switch")})}
                  ${ee({id:"cfg-default_area",label:e.t("dev_presence.fallback_area_label"),description:e.t("dev_presence.fallback_area_desc"),value:n.default_area,choices:t?.catalog?.areas,emptyOptionLabel:e.t("dev_presence.fallback_area_auto"),onChange:k=>e.entity.stageDeviceSetting("default_area",k,"cfg-default_area")})}
                  ${$?ie(e,$,void 0,e.t("dev_presence.ble_beacon_mode_desc")):s}`:ee({id:"cfg-default_area",label:e.t("dev_presence.assigned_area_label"),description:e.t("dev_presence.assigned_area_desc"),value:n.default_area,choices:t?.catalog?.areas,emptyOptionLabel:e.t("dev_overview.unassigned_option"),onChange:k=>e.entity.stageDeviceSetting("default_area",k,"cfg-default_area")})}`})}
      </div>

      <div class="column">
        ${r?N({id:"card-ble-identity",handoffActive:e.isHandoffTarget("card-ble-identity"),title:e.t("dev_presence.card_ble_identity"),contentClass:"stack",body:a`${l?R():s}
                ${h?a`<div id="ble-companion-power-tip" class="alert">
                      <div class="alert-body">
                        <strong>${e.t("dev_presence.companion_low_title")}</strong>
                        <span>
                          ${e.t("dev_presence.companion_low_body",{txPower:p||e.t("dev_presence.companion_default_power"),modeSuffix:f?e.t("dev_presence.companion_mode_suffix",{mode:f}):"",refSuffix:b?e.t("dev_presence.companion_ref_suffix",{dbm:I(Number(g),e.hass,0)}):""})}
                        </span>
                      </div>
                    </div>`:s}
                ${(()=>{let k=Number(o?.ble_attenuation??2.2),D=Number(o?.ble_max_radius_m??12),M=u?`${I(Math.round(D*xt*10)/10,e.hass,1)} ft`:`${I(D,e.hass,1)} m`,c=Number(o?.ble_away_timeout_s??180),S=n.ble_device_attenuation!==null&&n.ble_device_attenuation!==void 0?String(n.ble_device_attenuation):"",A=n.ble_device_max_radius_m!==null&&n.ble_device_max_radius_m!==void 0?String(u?Math.round(Number(n.ble_device_max_radius_m)*xt*10)/10:n.ble_device_max_radius_m):"",V=n.ble_device_away_timeout_s!==null&&n.ble_device_away_timeout_s!==void 0?String(n.ble_device_away_timeout_s):"";return a`<details class="sub-collapsible">
                    <summary>${e.t("dev_presence.advanced_overrides")}</summary>
                    <div class="stack">
                      ${l?s:a`${R()}
                            <div class="stacked-field">
                              <label for="cfg-ble_beacon_uuid">
                                ${e.t("dev_presence.ibeacon_uuid_label")}
                              </label>
                              <input
                                type="text"
                                id="cfg-ble_beacon_uuid"
                                spellcheck="false"
                                autocorrect="off"
                                autocapitalize="none"
                                placeholder=${e.t("dev_presence.ibeacon_uuid_placeholder")}
                                .value=${K(String(n.ble_beacon_uuid||""))}
                                @change=${T=>e.entity.stageDeviceSetting("ble_beacon_uuid",T.currentTarget.value.trim(),"cfg-ble_beacon_uuid")}
                              />
                            </div>`}
                      <div class="stacked-field">
                        <label for="cfg-ble_device_attenuation">
                          ${e.t("dev_presence.override_attenuation_label")}
                        </label>
                        <input
                          type="number"
                          id="cfg-ble_device_attenuation"
                          min=${String(W.ble_attenuation_min)}
                          max=${String(W.ble_attenuation_max)}
                          step="0.1"
                          aria-describedby="ble-dev-atten-help"
                          placeholder=${e.t("dev_presence.system_default_placeholder",{val:I(k,e.hass,1)})}
                          .value=${K(S)}
                          @change=${T=>{let x=T.currentTarget,L=x.value.trim();if(L===""){e.entity.stageDeviceSetting("ble_device_attenuation",null,"cfg-ble_device_attenuation");return}let G=Number(L);if(!Number.isFinite(G)){x.value=S;return}let j=Math.max(W.ble_attenuation_min,Math.min(W.ble_attenuation_max,Math.round(G*100)/100));x.value=String(j),e.entity.stageDeviceSetting("ble_device_attenuation",j,"cfg-ble_device_attenuation")}}
                        />
                        <span id="ble-dev-atten-help" class="help-text">
                          ${e.t("dev_presence.override_attenuation_help",{val:I(k,e.hass,1)})}
                        </span>
                      </div>
                      <div class="stacked-field">
                        <label for="cfg-ble_device_max_radius_m">
                          ${u?e.t("dev_presence.override_max_radius_ft_label"):e.t("dev_presence.override_max_radius_label")}
                        </label>
                        <input
                          type="number"
                          id="cfg-ble_device_max_radius_m"
                          min=${String(u?Math.round(W.ble_max_radius_min_m*xt*10)/10:W.ble_max_radius_min_m)}
                          max=${String(u?Math.round(W.ble_max_radius_max_m*xt):W.ble_max_radius_max_m)}
                          step=${u?"1":"0.5"}
                          aria-describedby="ble-dev-radius-help"
                          placeholder=${e.t("dev_presence.system_default_placeholder",{val:M})}
                          .value=${K(A)}
                          @change=${T=>{let x=T.currentTarget,L=x.value.trim();if(L===""){e.entity.stageDeviceSetting("ble_device_max_radius_m",null,"cfg-ble_device_max_radius_m");return}let G=Number(L);if(!Number.isFinite(G)){x.value=A;return}let j=u?Math.max(W.ble_max_radius_min_m,Math.min(W.ble_max_radius_max_m,Math.round(G/xt*10)/10)):Math.max(W.ble_max_radius_min_m,Math.min(W.ble_max_radius_max_m,Math.round(G*10)/10)),Y=u?Math.round(j*xt*10)/10:j;x.value=String(Y),e.entity.stageDeviceSetting("ble_device_max_radius_m",j,"cfg-ble_device_max_radius_m")}}
                        />
                        <span id="ble-dev-radius-help" class="help-text">
                          ${e.t("dev_presence.override_max_radius_help",{val:M})}
                        </span>
                      </div>
                      <div class="stacked-field">
                        <label for="cfg-ble_device_away_timeout_s">
                          ${e.t("dev_presence.override_away_timeout_label")}
                        </label>
                        <input
                          type="number"
                          id="cfg-ble_device_away_timeout_s"
                          min=${String(W.ble_away_timeout_min_s)}
                          max=${String(W.ble_away_timeout_max_s)}
                          step="15"
                          aria-describedby="ble-dev-away-help"
                          placeholder=${e.t("dev_presence.system_default_placeholder",{val:`${I(c,e.hass,0)} s`})}
                          .value=${K(V)}
                          @change=${T=>{let x=T.currentTarget,L=x.value.trim();if(L===""){e.entity.stageDeviceSetting("ble_device_away_timeout_s",null,"cfg-ble_device_away_timeout_s");return}let G=Number(L);if(!Number.isFinite(G)){x.value=V;return}let j=Math.max(W.ble_away_timeout_min_s,Math.min(W.ble_away_timeout_max_s,Math.round(G)));x.value=String(j),e.entity.stageDeviceSetting("ble_device_away_timeout_s",j,"cfg-ble_device_away_timeout_s")}}
                        />
                        <span id="ble-dev-away-help" class="help-text">
                          ${e.t("dev_presence.override_away_timeout_help",{val:I(c,e.hass,0)})}
                        </span>
                      </div>
                    </div>
                  </details>`})()}`}):s}
      </div>
    </div>
  </section>`}var Ra=new Set(["update","button","switch","select","number"]);function is(e){let t=String(e??"").trim();return t!==""&&t!=="unknown"&&t!=="unavailable"}function os(e){return e.key==="rpc_outbox"||e.entity_id.endsWith("_system_rpc_outbox")}var Xi=new Set(["wifi_signal","wi_fi_signal","ip_address","mac_address","firmware_version","latter_core","core_rev"]);function ss(e){return e.domain==="sensor"&&e.device_class==="signal_strength"||e.key&&Xi.has(e.key)?!0:Array.from(Xi).some(t=>e.entity_id.endsWith(`_${t}`))}function Ji(e){if(!Number.isFinite(e)||e<0)return"\u2014";let t=Math.round(e);if(t<60)return`${t}s`;let n=Math.floor(t/60);if(n<60){let l=t%60;return l>0?`${n}m ${l}s`:`${n}m`}let o=Math.floor(n/60);if(o<24){let l=n%60;return l>0?`${o}h ${l}m`:`${o}h`}let i=Math.floor(o/24),u=o%24;return u>0?`${i}d ${u}h`:`${i}d`}function ls(e,t,n){if(!e||typeof e!="object")return[];let o=[],i=e.int_ram_free_kb,u=e.int_ram_min_kb,l=e.int_ram_largest_kb;if(i!=null&&Number.isFinite(Number(i))||u!=null&&Number.isFinite(Number(u))||l!=null&&Number.isFinite(Number(l))){let b=_=>_!=null&&Number.isFinite(Number(_))?I(Number(_),t,0):"\u2014";o.push({label:Ce("dev_tools.telem_int_ram",void 0,n),value:`${b(i)} / ${b(u)} / ${b(l)} KB`})}let r=e.psram_min_kb;r!=null&&Number.isFinite(Number(r))&&Number(r)>0&&o.push({label:Ce("dev_tools.telem_psram_min",void 0,n),value:`${I(Number(r),t,0)} KB`}),typeof e.ble_active=="boolean"&&o.push({label:Ce("dev_tools.telem_ble_beacon",void 0,n),value:e.ble_active?Ce("common.active",void 0,n):Ce("common.disabled",void 0,n)});let g=e.link;if(g&&typeof g=="object"&&!Array.isArray(g)){let b=g.up_s;b!=null&&Number.isFinite(Number(b))&&o.push({label:Ce("dev_tools.telem_uptime",void 0,n),value:Ji(Number(b))});let _=typeof g.rst=="string"?g.rst.trim():"";_&&o.push({label:Ce("dev_tools.telem_last_reset",void 0,n),value:_,code:!0});let v=g.disc;if(v!=null&&Number.isFinite(Number(v))){let $=Number(g.bto??0),P=Number.isFinite($)&&$>0?Ce("dev_tools.telem_beacon_timeouts",{count:I($,t,0)},n):"";o.push({label:Ce("dev_tools.telem_wifi_disc",void 0,n),value:`${I(Number(v),t,0)}${P}`})}let m=g.rssi_avg,p=g.rssi_min;m!=null&&p!==void 0&&p!==null&&Number.isFinite(Number(m))&&Number.isFinite(Number(p))&&o.push({label:Ce("dev_tools.telem_wifi_avg_min",void 0,n),value:`${I(Number(m),t,0)} / ${I(Number(p),t,0)} dBm`});let f=g.ha;if(f!=null&&Number.isFinite(Number(f))){let $=Number(g.gap_s??0),P=Number.isFinite($)&&$>0?Ce("dev_tools.telem_max_gap",{duration:Ji($)},n):"";o.push({label:Ce("dev_tools.telem_ha_sessions",void 0,n),value:`${I(Number(f),t,0)}${P}`})}let w=g.nvs_w,d=g.nvs_e,h=g.nvs_max_ms;w!=null&&Number.isFinite(Number(w))&&Number.isFinite(Number(d??0))&&Number.isFinite(Number(h??0))&&o.push({label:Ce("dev_tools.telem_nvs_writes",void 0,n),value:Ce("dev_tools.telem_nvs_value",{writes:I(Number(w),t,0),erases:I(Number(d??0),t,0),maxMs:I(Number(h??0),t,0)},n)})}return o}var cs=1e4,eo=new WeakMap;function rs(e,t,n,o=Date.now()){if(!t||n)return!1;let i=String(e.activeSubentryId||"").trim();if(!i)return!1;let u=eo.get(e);u||(u=new Map,eo.set(e,u));let l=u.get(i);return l!==void 0&&o>=l&&o-l<cs?!1:(u.set(i,o),e.entity.runDeviceAction("request_telemetry"),!0)}function to(e){let t=e.state,n=t?.config||{},o=t?.live||{},i=t?.links||{},u=t?.esphome,l=n.kind==="ble_tag",r=(t?.system_devices||[]).find(F=>F.subentry_id===e.activeSubentryId)||(t?.system_devices||[]).find(F=>F.is_current),g=!l&&r?.is_online===!1,b=e.entity.getSectionItems("network"),_=e.entity.getSectionItems("battery"),v=b.filter(F=>Ra.has(F.domain)),m=b.filter(F=>!Ra.has(F.domain)&&!os(F)&&!ss(F)),p=_.filter(F=>Ra.has(F.domain)),f=_.filter(F=>!Ra.has(F.domain)),w=(F,je)=>{let ze=F.find(we=>we.key===je||we.entity_id.endsWith(`_${je}`));return is(ze?.state)?String(ze?.state).trim():""},d=F=>w(b,F),h=F=>w(_,F),$=(r?.ble_survey_rows||[]).find(F=>F.is_winner),P=r?.ble_winning_rssi!==null&&r?.ble_winning_rssi!==void 0?Number(r.ble_winning_rssi):$&&$.effective_rssi!==null&&$.effective_rssi!==void 0?Number($.effective_rssi):null,R=e.t("common.unknown");if(l)P!==null&&Number.isFinite(P)&&(R=`${I(P,e.hass,0)} dBm`);else if(r?.wifi_rssi!==null&&r?.wifi_rssi!==void 0)R=`${I(r.wifi_rssi,e.hass,0)} dBm`;else{let F=d("wi_fi_signal")||d("wifi_signal");F&&(R=Number.isFinite(Number(F))?`${I(Number(F),e.hass,0)} dBm`:F)}let k=!!(t?.capabilities?.has_battery||r?.has_battery||f.length),D=h("battery_level"),M=r?.battery_level!==null&&r?.battery_level!==void 0&&Number.isFinite(Number(r.battery_level))?Number(r.battery_level):D!==""&&Number.isFinite(Number(D))?Number(D):null,c=[];M!==null&&c.push(Pt(M,e.hass));let S=h("battery_voltage");S!==""&&Number.isFinite(Number(S))&&c.push(`${I(Number(S),e.hass,2)} V`);let A=h("battery_charge_state");A?c.push(A):r?.is_charging?c.push(e.t("status.charging")):r?.is_usb_connected?c.push(e.t("status.plugged_in")):M!==null&&c.push(e.t("status.on_battery"));let V=c.length>0?c.join(" \u2022 "):e.t("common.unknown"),T=String(o.device_sw_version||u?.device?.sw_version||d("firmware_version")||"").replace(/^v/i,""),x=T?`v${T}`:e.t("common.unknown"),L=r?.model_label||u?.device?.model||e.t("common.unknown"),G=r?.ip_address||d("ip_address")||"",j=u?.device?.mac||d("mac_address")||"",Y=String(o.resolved_ma_player||"").trim(),B=String(o.ma_link_source||"").trim(),Z=o.ma_link_matched===!1,Q=!l&&(!!Y||Z),J=B==="sendspin"?e.t("dev_audio.ma_source_sendspin"):B==="device_registry"?e.t("dev_audio.ma_source_device_registry"):B==="mac"?e.t("dev_audio.ma_source_mac"):B==="model"?e.t("dev_audio.ma_source_model"):B==="direct"?e.t("dev_audio.ma_source_direct"):B==="manual"?e.t("dev_audio.ma_source_manual"):e.t("dev_audio.ma_source_auto"),ye=e.entity.getPref("weather_sim_condition"),de=ls(o.telemetry,e.hass,e.localeOverlay),De=!!o.telemetry?.profiler_on,oe=!l,be=String(n.security_pin_policy||"auto"),X=o.effective_security_pin_policy||be,Re=e.tPrefOption("security_pin_policy",X),ge=ha((F,je)=>e.t(F,je)).map(F=>({value:F.value,label:e.tPrefOption("security_pin_policy",F.value)||F.label})),ke=e.can("security.admin"),Be=e.can("devices.write"),re=e.entity.getPref("settings_access_policy"),pe=e.entity.getPrefSpec("settings_access_policy"),Oe=re?.options&&re.options.length>0?re.options:pe?.options&&pe.options.length>0?pe.options:[],E=String(re?.value??n.settings_access_policy??pe?.default??Oe[0]??""),q=!l,se=e.hasDeviceSecurityPin,ae=e.hasSystemSecurityPin,Me=e.hasConfiguredSecurityPin,ce=e.fieldErrors["dev-security-pin-input"]||"",ue=!Me&&(be==="require_pin"||X==="require_pin"||q&&E==="Require PIN"),tt=!!(i.esphome_device_id||i.latter_device_id);return a`<section id="view-system">
    ${Ie(e)}
    ${Pa(e)}

    <div class="columns">
      <div class="column">
        ${N({id:"card-device-diagnostics",handoffActive:e.isHandoffTarget("card-device-diagnostics"),heading:a`<h2 class="card-title">${e.t("card.diagnostics")}</h2>`,contentClass:"stack",body:a`${v.length?a`<div class="settings-list">
                  ${v.map(F=>Pe(e,F))}
                </div>`:s}
            <div class="kv-list">
              ${l?a`<div class="kv-row">
                      <span>${e.t("dev_tools.ble_signal")}</span>
                      <strong>${R}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${e.t("dev_tools.ble_target")}</span>
                      <strong>
                        ${n.ble_target_address?a`<code>${n.ble_target_address}</code>`:e.t("common.unknown")}
                      </strong>
                    </div>`:a`<div class="kv-row">
                      <span>${e.t("dev_tools.model")}</span>
                      <strong>${L}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${e.t("dev_tools.esphome_node")}</span>
                      <strong>
                        <code id="diag-node-name">
                          ${t?.esphome?.device?.node_name||n.device_slug||e.t("common.unknown")}
                        </code>
                      </strong>
                    </div>
                    <div class="kv-row">
                      <span>${e.t("dev_tools.firmware_version")}</span>
                      <strong>${x}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${e.t("dev_tools.firmware_core")}</span>
                      <strong id="diag-core-rev">
                        ${o.core_rev||e.t("common.unknown")}
                      </strong>
                    </div>
                    ${o.firmware_outdated?a`<div class="kv-row">
                          <span>${e.t("dev_tools.firmware_status")}</span>
                          <span id="diag-firmware-outdated-badge" class="chip chip-warning">
                            ${e.t("status.firmware_update_required")}
                          </span>
                        </div>`:s}
                    <div class="kv-row">
                      <span>${e.t("dev_tools.wifi_signal")}</span>
                      <strong>${R}</strong>
                    </div>
                    <div class="kv-row">
                      <span>${e.t("dev_tools.ip_address")}</span>
                      <strong>
                        ${G?a`<code>${G}</code>`:e.t("common.unknown")}
                      </strong>
                    </div>
                    ${j?a`<div class="kv-row">
                          <span>${e.t("dev_tools.mac_address")}</span>
                          <strong><code>${j}</code></strong>
                        </div>`:s}
                    ${k?a`<div id="diag-battery-row" class="kv-row">
                          <span>${e.t("dev_tools.battery")}</span>
                          <strong>${V}</strong>
                        </div>`:s}
                    ${Q?a`<div id="diag-ma-player-row" class="kv-row">
                          <span>${e.t("dev_tools.ma_builtin_link")}</span>
                          ${Y?a`<strong>
                                <code>${Y}</code> (${J})
                              </strong>`:a`<span class="chip chip-warning">
                                ${e.t("dev_tools.ma_unmatched")}
                              </span>`}
                        </div>`:s}
                    ${m.map(F=>Pe(e,F))}`}
            </div>
            <div class="settings-list">
              ${i.latter_device_id||i.entry_id?H({id:"row-diagnostics",label:e.t("dev_tools.diagnostics_file_label"),description:e.t("dev_tools.diagnostics_file_desc"),control:a`<button
                      type="button"
                      @click=${()=>{e.tools.downloadDeviceDiagnostics()}}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("action.download_diagnostics")}
                    </button>`}):s}
              ${l?H({label:e.t("dev_tools.backup_row_label"),description:e.t("dev_tools.backup_row_desc"),control:a`<button
                      type="button"
                      @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("action.download_backup")}
                    </button>`}):s}
            </div>
            ${oe?a`<details
                  class="sub-collapsible"
                  @toggle=${F=>{rs(e,F.currentTarget.open,g)}}
                >
                  <summary>${e.t("card.developer_telemetry")}</summary>
                  <div class="card-content">
                    <div class="settings-list">
                      ${ye?ie(e,ye):s}
                      ${z({id:"dev-telemetry-profiler",label:e.t("dev_tools.profiler_label"),description:e.t("dev_tools.profiler_desc"),disabled:g||!e.can("devices.operate")||e.entity.isDeviceActionPending("set_profiler_on")||e.entity.isDeviceActionPending("set_profiler_off"),checked:De,onChange:F=>{e.entity.runDeviceAction(F?"set_profiler_on":"set_profiler_off")}})}
                      ${H({id:"row-refresh-telemetry",label:e.t("dev_tools.refresh_telemetry_label"),description:e.t("dev_tools.refresh_telemetry_desc"),control:a`<button
                          type="button"
                          id="btn-refresh-telemetry"
                          ?disabled=${g||!e.can("devices.operate")}
                          @click=${()=>{e.entity.runDeviceAction("request_telemetry",e.t("dev_tools.refresh_telemetry_toast"))}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${e.t("action.refresh")}
                        </button>`})}
                      ${p.map(F=>Pe(e,F))}
                    </div>
                    ${f.length||de.length?a`<div class="kv-list">
                          ${f.map(F=>Pe(e,F))}
                          ${de.map(F=>a`<div class="kv-row">
                              <span>${F.label}</span>
                              <strong>
                                ${F.code?a`<code>${F.value}</code>`:F.value}
                              </strong>
                            </div>`)}
                        </div>`:s}
                  </div>
                </details>`:s}`,footerActions:tt?a`<button
                type="button"
                id="btn-tools-open-in-ha"
                @click=${()=>e.openDeviceInHa(l)}
                class="btn btn-text"
              >
                ${!l&&i.esphome_device_id?e.t("action.open_esphome_device"):e.t("action.open_device_page")}
              </button>`:s})}
      </div>

      <div class="column">
        ${l?s:a`${N({id:"card-device-security",title:e.t("card.perimeter_security"),subtitle:e.t("dev_tools.perimeter_subtitle"),contentClass:"settings-list",body:a`${ee({id:"cfg-security_pin_policy",label:e.tPrefLabel("security_pin_policy"),description:a`${e.t("dev_tools.pin_policy_desc_prefix")}
                      <strong>${Re}</strong>.`,disabled:!Be,value:be,rawOptions:ge,onChange:F=>e.entity.stageDeviceSetting("security_pin_policy",F,"cfg-security_pin_policy")})}
                  ${q?ee({id:"cfg-settings_access_policy",label:e.tPrefLabel("settings_access_policy",pe?.label),description:e.t("dev_system.settings_access_policy_desc"),disabled:!Be,value:Oe.includes(E)?E:Oe[0]||"Open",rawOptions:Oe.map(F=>({value:F,label:e.tPrefOption("settings_access_policy",F)})),onChange:F=>e.entity.stageDeviceSetting("settings_access_policy",F,"cfg-settings_access_policy")}):s}
                  ${ue?a`<div id="dev-pin-missing-alert" class="alert alert-warning">
                        <div class="alert-body">
                          <span>${e.t("dev_system.pin_required_warning")}</span>
                        </div>
                      </div>`:s}
                  ${H({forId:"dev-security-pin-input",label:e.t("dev_tools.security_pin_label"),description:e.t("dev_tools.security_pin_desc"),stacked:!0,control:a`<div class="input-action-row">
                      <span
                        id="dev-security-pin-status"
                        class="chip ${se?"chip-success":""}"
                      >
                        ${se?e.t("status.device_pin_configured"):ae?e.t("status.using_system_pin"):e.t("status.pin_not_set")}
                      </span>
                      <input
                        type=${e.showDevicePin?"text":"password"}
                        id="dev-security-pin-input"
                        inputmode="numeric"
                        pattern="[0-9]*"
                        maxlength=${String(te.pin_max_digits)}
                        autocomplete="new-password"
                        aria-invalid=${ce?"true":s}
                        aria-describedby=${ce?"dev-security-pin-error":s}
                        placeholder=${se?e.t("dev_tools.pin_placeholder_replace"):e.t("dev_tools.pin_placeholder_new")}
                        .value=${K(e.devicePinDraft)}
                        @input=${F=>{e.fieldErrors["dev-security-pin-input"]&&e.clearFieldError("dev-security-pin-input"),e.devicePinDraft=F.currentTarget.value,e.host.requestUpdate()}}
                      />
                      <button
                        type="button"
                        id="btn-toggle-dev-pin"
                        aria-pressed=${String(e.showDevicePin)}
                        aria-label=${e.showDevicePin?e.t("action.hide_pin"):e.t("action.show_pin")}
                        @click=${()=>{e.showDevicePin=!e.showDevicePin,e.host.requestUpdate()}}
                        class="btn btn-secondary btn-compact pin-toggle-btn"
                      >
                        ${e.showDevicePin?e.t("action.hide_pin"):e.t("action.show_pin")}
                      </button>
                      <button
                        type="button"
                        ?disabled=${!ke||e.pinBusy||!e.devicePinDraft.trim()}
                        @click=${()=>{e.tools.saveSecurityPin("device")}}
                        class="btn btn-primary btn-compact"
                      >
                        ${e.t("dev_tools.save_pin")}
                      </button>
                      ${se?a`<button
                            type="button"
                            ?disabled=${!ke||e.pinBusy}
                            @click=${()=>e.tools.requestClearSecurityPin("device")}
                            class="btn btn-danger btn-compact"
                          >
                            ${e.t("dev_tools.clear_pin")}
                          </button>`:a`<button
                            type="button"
                            id=${ae?"btn-manage-system-pin":"btn-set-system-pin"}
                            @click=${()=>e.openSystemSection("system_tools","card-perimeter-security")}
                            class="btn btn-secondary btn-compact"
                          >
                            ${ae?e.t("dev_tools.manage_system_pin"):e.t("dev_tools.set_system_pin")}
                          </button>`}
                    </div>
                    ${ce?a`<span id="dev-security-pin-error" class="field-error-text">
                          ${ce}
                        </span>`:s}`})}`})}
              ${N({id:"card-replace-hardware",heading:a`<h2 class="card-title">${e.t("card.replace_hardware")}</h2>`,contentClass:"stack",body:a`<p class="row-description">
                    ${e.t("card.replace_hardware_body")}
                  </p>
                  <div class="input-action-row">
                    <button
                      type="button"
                      id="btn-reconfigure-hardware"
                      @click=${()=>e.openDeviceInHa(!0)}
                      class="btn btn-secondary"
                    >
                      ${e.t("dev_tools.reconfigure_in_ha")}
                    </button>
                    <button
                      type="button"
                      id="btn-download-device-backup"
                      ?disabled=${!e.can("backup.manage")}
                      @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}}
                      class="btn btn-text"
                    >
                      ${e.t("action.download_backup")}
                    </button>
                  </div>`})}`}

        ${N({heading:a`<h2 class="card-title">${e.t("card.danger_zone")}</h2>`,danger:!0,contentClass:"settings-list",body:a`${H({label:e.t("dev_tools.reset_defaults_label"),description:l?e.t("confirm.reset_ble_tag.body"):e.t("dev_tools.reset_defaults_desc"),control:a`<button
                type="button"
                ?disabled=${!ke}
                @click=${()=>e.tools.openResetDeviceModal()}
                class="btn btn-danger"
              >
                ${e.t("dev_tools.reset_defaults_label")}
              </button>`})}
            ${H({label:e.t("dev_tools.remove_device_label"),description:l?e.t("dev_tools.remove_ble_tag_desc"):e.t("dev_tools.remove_device_desc"),control:a`<button
                type="button"
                ?disabled=${!ke}
                @click=${()=>e.tools.requestRemoveDevice(e.activeSubentryId,t?.title||n.device_slug||e.t("devices.col_device"))}
                class="btn btn-danger"
              >
                ${e.t("dev_tools.remove_device_label")}
              </button>`})}`})}
      </div>
    </div>
  </section>`}var ds="https://slampton.github.io/esphome-latter-core/",ps="https://github.com/slampton/ha-latter/blob/main/docs/getting-started.md",Oa=30,us=120,Dt=new WeakMap,Ba=new WeakMap;function _s(e){let t=Ba.get(e);t&&(t.timer!==null&&(clearTimeout(t.timer),t.timer=null),t.committedQuery=e.discoveredBleSearch),e.cancelTransientTimer("discovered_ble_search")}function ms(e,t){let n=Ba.get(e);n||(n={timer:null,committedQuery:e.discoveredBleSearch},Ba.set(e,n)),e.discoveredBleSearch=t,Dt.delete(e),e.cancelTransientTimer("discovered_ble_search"),n.timer!==null&&(clearTimeout(n.timer),n.timer=null),n.timer=setTimeout(()=>{n.timer=null,n.committedQuery=e.discoveredBleSearch,e.cancelTransientTimer("discovered_ble_search"),e.host.isConnected!==!1&&e.host.requestUpdate()},us),e.registerTransientTimer("discovered_ble_search",()=>{_s(e)})}function vs(e,t){return(t.target_address||Ha(e,t)).toLowerCase()}function ao(e){return e.esphome_device_id||e.node_name||e.title}function Ha(e,t){return t.title||t.target_address||e.t("status.ble_tag")}function bs(e,t,n,o){let i=Ha(e,t),u=Ha(e,n),l=t.target_address||"",r=n.target_address||"";if(o==="rssi"){let b=t.rssi!==null&&t.rssi!==void 0,_=n.rssi!==null&&n.rssi!==void 0;if(b!==_)return b?-1:1;if(b&&_&&t.rssi!==n.rssi)return Number(n.rssi)-Number(t.rssi)}else if(o==="area"){let b=String(t.area_name||"").trim(),_=String(n.area_name||"").trim();if(!!b!=!!_)return b?-1:1;if(b&&_){let v=he(b,_,e.hass);if(v!==0)return v}}let g=he(i,u,e.hass);return g!==0?g:he(l,r,e.hass)}function no(e){let t=e.state,n=t?.discovered_latter_devices||[],o=t?.ignored_latter_devices||[],i=!!e.discoveredBlePaused,u=i&&Array.isArray(e.discoveredBleFrozenSnapshot)?e.discoveredBleFrozenSnapshot:t?.discovered_ble_devices||[],l=t?.device_groups||[],r=t?.catalog?.persons||[],g=new Map;for(let k of l)k&&k.id&&g.set(k.id,k.name||We(k.id.replace(/_/g," ")));let b=e.discoveredBleKindFilter||"all",_=e.discoveredBleSort||"name",v=Ba.get(e),m=v&&v.timer!==null?v.committedQuery:e.discoveredBleSearch;v&&v.timer===null&&(v.committedQuery=e.discoveredBleSearch);let p=(m||"").trim().toLowerCase(),f=u.filter(k=>b==="tracker"&&!k.is_tracker||b==="named"&&k.is_tracker?!1:p?[k.title,k.target_address,k.kind,k.area_name].filter(Boolean).join(" ").toLowerCase().includes(p):!0).toSorted((k,D)=>bs(e,k,D,_)),w=Dt.get(e)??Oa,d=f.slice(0,w),h=Math.max(0,f.length-d.length),$=e.discoveredLatterGroupDrafts,P=e.discoveredLatterPersonDrafts,R=e.discoveredBlePersonDrafts;return a`<section id="view-discovered_devices">
    ${N({id:"card-discovered-latter",handoffActive:e.isHandoffTarget("card-discovered-latter"),title:e.t("discovered.latter_devices"),headerActions:a`<button
        type="button"
        @click=${()=>e.openHaPage("/config/integrations/integration/latter")}
        class="btn btn-secondary"
      >
        ${e.t("action.open_integration")}
      </button>`,contentClass:"stack",body:a`<div id="latter-adopt-table-box" class="settings-list">
          ${n.length?Se(n,k=>ao(k),k=>{let D=k.title||k.node_name||e.t("discovered.default_latter_title"),c=!!(k.default_group&&k.default_group!=="custom")?e.t("discovered.auto_group_option",{group:g.get(k.default_group)||We(k.default_group.replace(/_/g," "))}):e.t("discovered.auto_group_pending"),S=[k.model_label||e.t("discovered.default_latter_model")];k.node_name&&S.push(e.t("discovered.meta_node",{node:k.node_name})),k.area_name&&S.push(e.t("discovered.meta_area",{area:k.area_name}));let A=$.get(k.esphome_device_id)||"auto",V=P.get(k.esphome_device_id)||"",T=e.isCommandPending(`adopt_latter:${k.esphome_device_id}`)||e.isCommandPending(`ignore_latter:${k.esphome_device_id}`);return H({descId:`disc-latter-desc-${k.esphome_device_id}`,label:D,description:S.join(" \u2022 "),control:a`<select
                        aria-label=${e.t("discovered.group_select_aria",{title:D})}
                        .value=${C(A)}
                        @change=${x=>{$.set(k.esphome_device_id,x.currentTarget.value||"auto"),e.host.requestUpdate()}}
                      >
                        <option value="auto" .selected=${C(A==="auto")}>
                          ${e.t("discovered.group_prefix",{name:c})}
                        </option>
                        <option value="custom" .selected=${C(A==="custom")}>
                          ${e.t("discovered.group_prefix",{name:e.t("common.custom")})}
                        </option>
                        ${l.map(x=>a`<option value=${x.id} .selected=${C(A===x.id)}>
                              ${e.t("discovered.group_prefix",{name:x.name})}
                            </option>`)}
                      </select>
                      <select
                        aria-label=${e.t("discovered.person_select_aria",{title:D})}
                        .value=${C(V)}
                        @change=${x=>{P.set(k.esphome_device_id,x.currentTarget.value||""),e.host.requestUpdate()}}
                      >
                        <option value="" .selected=${C(!V)}>
                          ${e.t("common.no_person")}
                        </option>
                        ${r.map(x=>a`<option value=${x.id} .selected=${C(V===x.id)}>
                              ${e.t("discovered.person_prefix",{name:x.name})}
                            </option>`)}
                      </select>
                      <button
                        type="button"
                        ?disabled=${T}
                        aria-label=${e.t("discovered.adopt_aria",{title:D})}
                        @click=${()=>{e.tools.adoptLatterDevice(k.esphome_device_id,D,$.get(k.esphome_device_id)||"auto",P.get(k.esphome_device_id)||"")}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("action.adopt")}
                      </button>
                      <button
                        type="button"
                        ?disabled=${T}
                        aria-label=${e.t("discovered.ignore_aria",{title:D})}
                        @click=${()=>{e.tools.ignoreDiscoveredDevice(k.esphome_device_id,D)}}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("action.ignore")}
                      </button>`})}):a`<div class="stack">
                <p class="empty-state">${e.t("discovered.empty_latter")}</p>
                <div class="input-action-row">
                  <a
                    href=${ds}
                    target="_blank"
                    rel="noopener noreferrer"
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("discovered.web_installer")}${Lt(e.t("shell.opens_new_tab"))}
                  </a>
                  <a
                    href=${ps}
                    target="_blank"
                    rel="noopener noreferrer"
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("discovered.getting_started")}${Lt(e.t("shell.opens_new_tab"))}
                  </a>
                </div>
              </div>`}
        </div>
        ${o.length>0?a`<details
              id="discovered-ignored-drawer"
              class="sub-collapsible summary-row"
              ?open=${e.discoveredIgnoredOpen}
              @toggle=${k=>{let D=k.currentTarget.open;e.discoveredIgnoredOpen!==D&&(e.discoveredIgnoredOpen=D,e.host.requestUpdate())}}
            >
              <summary>
                <span class="row-label">
                  ${e.t("discovered.ignored_count",{count:I(o.length,e.hass,0)})}
                </span>
                <span class="summary-row-end">
                  <span class="summary-chevron" aria-hidden="true">▾</span>
                </span>
              </summary>
              ${e.discoveredIgnoredOpen?a`<div class="card-content settings-list">
                    ${Se(o,k=>`ignored::${ao(k)}`,k=>{let D=k.title||k.node_name||e.t("discovered.default_latter_title"),M=[k.model_label||e.t("discovered.default_latter_model")];return k.node_name&&M.push(e.t("discovered.meta_node",{node:k.node_name})),k.area_name&&M.push(e.t("discovered.meta_area",{area:k.area_name})),H({descId:`disc-ignored-desc-${k.esphome_device_id}`,label:D,description:M.join(" \u2022 "),control:a`<button
                            type="button"
                            ?disabled=${e.isCommandPending(`unignore_latter:${k.esphome_device_id}`)}
                            aria-label=${e.t("discovered.restore_aria",{title:D})}
                            @click=${()=>{e.tools.unignoreDiscoveredDevice(k.esphome_device_id,D)}}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("action.unignore")}
                          </button>`})})}
                  </div>`:s}
            </details>`:s}`})}

    ${N({id:"card-discovered-ble",handoffActive:e.isHandoffTarget("card-discovered-ble"),title:e.t("discovered.bluetooth_devices"),subtitle:e.t("discovered.bt_subtitle"),headerActions:a`<search>
          <input
            type="search"
            id="discovered-ble-search"
            aria-label=${e.t("discovered.search_ble_aria")}
            placeholder=${e.t("discovered.search_ble_placeholder")}
            .value=${K(e.discoveredBleSearch)}
            @input=${k=>{ms(e,k.currentTarget.value)}}
          />
        </search>
        <select
          id="discovered-ble-filter"
          aria-label=${e.t("discovered.filter_ble_aria")}
          .value=${C(b)}
          @change=${k=>{let D=k.currentTarget.value;e.discoveredBleKindFilter=D==="tracker"||D==="named"?D:"all",Dt.delete(e),e.host.requestUpdate()}}
        >
          <option value="all" .selected=${C(b==="all")}>
            ${e.t("discovered.all_ble")}
          </option>
          <option value="tracker" .selected=${C(b==="tracker")}>
            ${e.t("discovered.phones_trackers")}
          </option>
          <option value="named" .selected=${C(b==="named")}>
            ${e.t("discovered.named_ble")}
          </option>
        </select>
        <select
          id="discovered-ble-sort"
          aria-label=${e.t("discovered.sort_ble_aria")}
          .value=${C(_)}
          @change=${k=>{let D=k.currentTarget.value;e.discoveredBleSort=D==="rssi"||D==="area"?D:"name",Dt.delete(e),e.host.requestUpdate()}}
        >
          <option value="name" .selected=${C(_==="name")}>
            ${e.t("discovered.sort_name")}
          </option>
          <option value="rssi" .selected=${C(_==="rssi")}>
            ${e.t("discovered.sort_rssi")}
          </option>
          <option value="area" .selected=${C(_==="area")}>
            ${e.t("discovered.sort_area")}
          </option>
        </select>
        <button
          type="button"
          id="btn-pause-discovered-ble"
          aria-pressed=${String(i)}
          @click=${()=>e.toggleDiscoveredBlePause()}
          class="btn btn-secondary"
        >
          ${i?e.t("discovered.resume_list"):e.t("discovered.pause_list")}
        </button>
        <button
          type="button"
          @click=${()=>e.tools.openAddBleModal()}
          class="btn btn-primary"
        >
          ${e.t("action.add_ble_tag")}
        </button>`,contentClass:"settings-list",body:a`<div id="ble-adopt-table-box" class="settings-list">
        ${i?a`<p class="help-text">
              ${e.t("discovered.paused_hint",{count:I(f.length,e.hass,0)})}
            </p>`:s}
        ${d.length?a`${Se(d,k=>vs(e,k),(k,D)=>{let M=Ha(e,k),c=k.target_address||"",S=(c||M).toLowerCase(),A=R.get(S)||"",V=k.kind||e.t("discovered.default_ble_kind"),T=!!c&&!V.toLowerCase().includes(c.toLowerCase()),x=[V,...T?[c]:[]];return k.rssi!==null&&k.rssi!==void 0&&x.push(`${I(k.rssi,e.hass,0)} dBm`),k.area_name&&x.push(e.t("discovered.meta_nearest_area",{area:k.area_name})),H({descId:`disc-ble-desc-${D}-${S.replace(/[^a-z0-9]+/g,"-").slice(0,24)}`,label:M,description:x.join(" \u2022 "),control:a`<select
                        aria-label=${e.t("discovered.person_select_aria",{title:M})}
                        .value=${C(A)}
                        @change=${L=>{R.set(S,L.currentTarget.value||""),e.host.requestUpdate()}}
                      >
                        <option value="" .selected=${C(!A)}>
                          ${e.t("common.no_person")}
                        </option>
                        ${r.map(L=>a`<option value=${L.id} .selected=${C(A===L.id)}>
                              ${e.t("discovered.person_prefix",{name:L.name})}
                            </option>`)}
                      </select>
                      <button
                        type="button"
                        ?disabled=${e.isCommandPending(`adopt_ble:${c.trim().toLowerCase()}`)}
                        aria-label=${e.t("discovered.adopt_aria",{title:M})}
                        @click=${()=>{e.tools.quickAdoptBleCandidate(M,c,R.get(S)||"")}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("action.adopt")}
                      </button>`})})}
              ${f.length>Oa?a`<div class="input-action-row">
                    <span class="row-description">
                      ${e.t("photos.page_status",{start:I(1,e.hass,0),end:I(d.length,e.hass,0),total:I(f.length,e.hass,0)})}
                    </span>
                    ${h>0?a`<button
                          type="button"
                          id="btn-discovered-ble-show-more"
                          @click=${()=>{Dt.set(e,w+Oa),e.host.requestUpdate()}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${e.t("discovered.show_more",{more:I(h,e.hass,0)})}
                        </button>`:s}
                    ${w>Oa?a`<button
                          type="button"
                          id="btn-discovered-ble-show-fewer"
                          @click=${()=>{Dt.delete(e),e.host.requestUpdate()}}
                          class="btn btn-text btn-compact"
                        >
                          ${e.t("discovered.show_fewer")}
                        </button>`:s}
                  </div>`:s}`:a`<p class="empty-state">
              ${u.length?e.t("discovered.empty_ble_filtered"):e.t("discovered.empty_ble_none")}
            </p>`}
      </div>`})}
  </section>`}function ea(e){return e.status_code||"offline"}function io(e){return e==="update"?1:e==="offline"||e==="away"||e==="scanning"?2:3}function gs(e,t,n){switch(n){case"online":return e.t("status.online");case"update":return e.t("status.update");case"away":return e.t("status.away");case"scanning":return e.t("status.scanning");case"offline":return t.status_label&&t.status_label.toLowerCase()==="sleeping"?e.t("status.sleeping"):e.t("status.offline");default:return t.status_label||e.t("common.unknown")}}function oo(e){let t=e.state?.system_devices||[],n=e.state?.device_groups||[],o=e.deviceCategoryFilter||"all",i=t.some(d=>d.kind==="ble_tag"&&d.ble_category==="phone"),u=t.some(d=>d.kind==="ble_tag"&&d.ble_category!=="phone"),l=t.some(d=>!!d.assigned_person),r=t.some(d=>ea(d)==="update"),g=t.some(d=>d.kind!=="ble_tag"&&(!d.device_group||d.device_group==="custom")),b={id:"all",label:e.t("devices.all")},_=[b,{id:"online",label:e.t("devices.online")},{id:"roaming",label:e.t("devices.roaming")},{id:"stationary",label:e.t("devices.stationary")}];o==="native"&&_.push({id:"native",label:e.t("devices.latter_displays")}),o==="ble_tracked"&&_.push({id:"ble_tracked",label:e.t("devices.ble_tracked")}),(i||o==="phone")&&_.push({id:"phone",label:e.t("devices.phones")}),(u||o==="ble_tag")&&_.push({id:"ble_tag",label:e.t("devices.ble_tags")}),(l||o==="assigned_person")&&_.push({id:"assigned_person",label:e.t("devices.assigned_person")}),(r||o==="updates")&&_.push({id:"updates",label:e.t("devices.updates_available")});for(let d of n){if(!d||!d.id||d.id==="custom")continue;let h=`group:${d.id}`;(t.some(P=>P.kind!=="ble_tag"&&P.device_group===d.id)||o===h)&&_.push({id:h,label:e.t("devices.group_prefix",{name:We(d.name)})})}(g||o==="group:custom")&&_.push({id:"group:custom",label:e.t("devices.group_prefix",{name:e.t("common.custom")})});let v=_.find(d=>d.id===o)??b,m=v.id,p=v.label,w=t.filter(d=>{let h=d.kind==="ble_tag",$=h||!!d.is_roaming;return m==="online"?!!d.is_online:m==="native"?!!d.is_latter_native:m==="ble_tracked"?!!d.ble_tracked:m==="assigned_person"?!!d.assigned_person:m==="roaming"?$:m==="stationary"?!$:m==="phone"?h&&d.ble_category==="phone":m==="ble_tag"?h&&d.ble_category!=="phone":m==="updates"?ea(d)==="update":m==="group:custom"?!h&&(!d.device_group||d.device_group==="custom"):m.startsWith("group:")?!h&&d.device_group===m.slice(6):!0}).toSorted((d,h)=>{let $=0;return e.deviceSortField==="status"?($=io(ea(d))-io(ea(h)),$===0&&($=he(d.title||"",h.title||"",e.hass))):e.deviceSortField==="model"?$=he(d.model_label||"",h.model_label||"",e.hass):e.deviceSortField==="area"?$=he(d.area_label||"",h.area_label||"",e.hass):e.deviceSortField==="group"?$=he(d.device_group_name||"",h.device_group_name||"",e.hass):$=he(d.title||"",h.title||"",e.hass),e.deviceSortAsc?$:-$});return a`<section id="view-select_device_prompt">
    ${N({title:p,headerActions:t.length?a`<select
            id="device-category-filter"
            aria-label=${e.t("devices.filter_aria")}
            .value=${C(m)}
            @change=${d=>{e.deviceCategoryFilter=d.currentTarget.value||"all",e.host.requestUpdate()}}
          >
            ${_.map(d=>a`<option value=${d.id} .selected=${C(d.id===m)}>${d.label}</option>`)}
          </select>`:s,footerActions:t.length?s:a`<button
              type="button"
              @click=${()=>e.openDiscoveredDevices()}
              class="btn btn-primary"
            >
              ${e.t("devices.open_discovered")}
            </button>
            <button
              type="button"
              @click=${()=>e.tools.openAddBleModal()}
              class="btn btn-secondary"
            >
              ${e.t("action.add_ble_tag")}
            </button>
            <button
              type="button"
              @click=${()=>e.openSystemSection("area_tracking")}
              class="btn btn-text"
            >
              ${e.t("devices.open_area_presence")}
            </button>`,body:w.length?a`<div
            class="table-wrap"
            tabindex="0"
            role="region"
            aria-labelledby="devices-table-caption"
          >
            <table class="data-table">
              <caption id="devices-table-caption" class="sr-only">
                ${p}
              </caption>
              <thead>
                <tr>
                  ${At(e,"title",e.t("devices.col_device"))}
                  ${At(e,"model",e.t("devices.col_model"))}
                  ${At(e,"area",e.t("devices.col_area"))}
                  ${At(e,"group",e.t("devices.col_group"))}
                  ${At(e,"status",e.t("devices.col_status"))}
                  <th scope="col">
                    <span class="sr-only">${e.t("devices.col_actions")}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                ${Se(w,d=>d.subentry_id,d=>{let h=ea(d),$=gs(e,d,h),P=h==="update"?"update":h==="online"?"online":"",R=d.kind==="ble_tag"?d.ble_category==="phone"?e.t("devices.group_phone"):e.t("devices.group_ble_tag"):d.device_group==="custom"?e.t("common.custom"):d.device_group_name||e.t("common.unknown"),k=`/latter/devices/${encodeURIComponent(d.subentry_id)}`;return a`<tr @click=${c=>{if(!(c.defaultPrevented||c.button!==0||c.shiftKey||c.altKey||c.target?.closest?.("a, button, input, select"))&&!(typeof globalThis.getSelection=="function"&&String(globalThis.getSelection()?.toString()||"").trim()!=="")){if(c.metaKey||c.ctrlKey){globalThis.open?.(k,"_blank","noopener,noreferrer");return}e.switchSystemDevice(d.subentry_id)}}}>
                      <th scope="row" class="col-name">
                        <a href=${k} @click=${c=>{c.defaultPrevented||c.button!==0||c.metaKey||c.ctrlKey||c.shiftKey||c.altKey||(c.preventDefault(),c.stopPropagation(),e.switchSystemDevice(d.subentry_id))}}>${d.title}</a>
                      </th>
                      <td>${d.model_label||e.t("common.unknown")}</td>
                      <td>${d.area_label||e.t("common.unknown")}</td>
                      <td>${R}</td>
                      <td><span class="status-dot ${P}" aria-hidden="true"></span>${$}</td>
                      <td class="col-open"><span aria-hidden="true" class="col-open-chevron">›</span></td>
                    </tr>`})}
              </tbody>
            </table>
          </div>`:t.length?a`<p class="empty-state">${e.t("devices.empty_filtered")}</p>`:a`<div class="stack">
              <strong>${e.t("devices.empty_zero_title")}</strong>
              <p class="empty-state">${e.t("devices.empty_zero_body")}</p>
            </div>`})}
  </section>`}var so=[{id:"display",labelKey:"batch.cat_display"},{id:"interface",labelKey:"batch.cat_interface"},{id:"audio",labelKey:"batch.cat_audio"},{id:"power",labelKey:"batch.cat_power"},{id:"presence",labelKey:"batch.cat_presence"},{id:"system",labelKey:"batch.cat_system"}],hs={brightness:"batch.sub_brightness",screensaver:"batch.sub_screensaver",colors_wallpapers:"batch.sub_colors_wallpapers",voice_visuals:"batch.sub_voice_visuals",home_screen:"batch.sub_home_screen",clock_time:"batch.sub_clock_time",calendar:"batch.sub_calendar",music:"batch.sub_music",cameras:"batch.sub_cameras",weather_sky:"batch.sub_weather_sky",apps_launchers:"batch.sub_apps_launchers",voice_assistant:"batch.sub_voice_assistant",wake_word_sensitivity:"batch.sub_wake_word_sensitivity",sound_playback:"batch.sub_sound_playback",sleep_wake:"batch.sub_sleep_wake",dnd_notifications:"batch.sub_dnd_notifications",bedtime:"batch.sub_bedtime",area_tracking:"batch.sub_area_tracking",security:"batch.sub_security"};function ro(e,t,n){let o=t.pref_key||"",i=fa[o];if(!i||e.batchDraft.has(o))return!0;let u=n.find(r=>r.pref_key===i.sensKey);if(!u)return!1;let l=e.groups.getEffectiveBatchValue(u);return l.staged||!l.mixed?l.value==="Custom":e.groups.filteredControlTargets(u).some(r=>String(r.state)==="Custom")}function lo(e,t,n,o){if(t==="wallpaper_cycle_minutes"||t==="screensaver_cycle_minutes"){let l=Number(n);if(Number.isFinite(l))return Cn(r=>e.t(r),l,o[n]||e.t("dev_display.rot_custom_minutes",{minutes:I(l,e.hass,0)}))}if(t==="device_remote_group"){if(n==="area_auto"||n==="")return e.t("groups.remote_match_area");if(n==="all")return e.t("groups.remote_all_system");if(n.startsWith("group:")){let l=n.slice(6),r=(e.state?.system_config?.remote_groups||[]).find(g=>g.id===l);return r?e.t("groups.remote_group_prefix",{name:r.name}):o[n]||e.t("dialogs.remote_missing_group",{id:l})}}let i=t?e.tPrefOption(t,n):n,u=i!==n?i:o[n]||i;return t?Sa(t,n,u):u}function fs(e,t,n){let o=e.groups.filteredControlTargets(t);if(!o.length)return s;let i=t.pref_key||"";if(i in fa&&!ro(e,t,n))return s;let u=e.groups.getEffectiveBatchValue(t),{value:l,mixed:r,staged:g}=u,b=i==="day_brightness"||i==="night_brightness"?n.find(R=>R.pref_key==="auto_brightness_mode"):void 0,_=b?e.groups.getEffectiveBatchValue(b):null,v=!!(_&&(_.staged||!_.mixed)&&_.value==="Ambient Light"),m=v&&i==="day_brightness"?e.t("dev_display.bright_brightness_label"):v&&i==="night_brightness"?e.t("dev_display.dark_brightness_label"):i?e.tPrefLabel(i,We(t.name)):We(t.name),p=We(t.section_title||t.section),f=o.length===1?e.t("batch.row_meta_one",{section:p}):e.t("batch.row_meta_many",{section:p,count:I(o.length,e.hass,0)}),w=i==="screensaver_brightness"?` \u2022 ${e.t("batch.screensaver_auto_brightness_hint")}`:"",d=r?`${f}${w} \u2022 ${e.t("batch.mixed_hint")}`:`${f}${w}`,h=t.option_labels||{},$=g?a`<span class="chip chip-primary">${e.t("batch.staged_badge")}</span>`:r?a`<span class="chip chip-warning">${e.t("batch.mixed_badge")}</span>`:s,P;if(t.domain==="select"&&(i==="wallpaper_source"||i==="screensaver_photo_source")){let R=i==="screensaver_photo_source",k=new Set,D=[{id:"__off__",name:h[""]||e.t("groups.pool_off")}];for(let S of t.options||[])!S||k.has(S)||(k.add(S),D.push({id:S,name:lo(e,i,S,h)}));if(l&&!k.has(l)){k.add(l);let S=e.photoKnownMetaCache.get(l);D.push({id:l,name:S?.name||l})}let M=r&&!g?"":l||"__off__",c=e.can("groups.write");P=a`<div class="input-action-row">
      ${$}
      ${qt({id:`batch-ctrl-${i}`,value:M,options:D,ariaLabel:m,placeholder:r&&!g?e.t("batch.mixed_badge"):h[""]||e.t("groups.pool_off"),allowClear:!1,disabled:!c,maxResults:80,host:e.host,overlay:e.localeOverlay,onChange:S=>{e.groups.stageBatchSetting(i,S==="__off__"?"":S)}})}
      <button
        type="button"
        ?disabled=${!c}
        @click=${()=>e.entity.openPhotoPickerModal(R?"batch_screensaver":"batch_wallpaper",{singleOnly:!0,batchKey:i,initialSelectedIds:l?[l]:[]})}
        class="btn btn-secondary btn-compact"
      >
        ${e.t("photo_picker.choose_photo_btn")}
      </button>
    </div>`}else if(t.domain==="select"||t.domain==="switch"||t.domain==="number"){let R=pi({store:e,fc:t,prefKey:i,label:m,curState:l,mixed:r,staged:g,statusBadge:$,formatOptionLabel:k=>lo(e,i,k,h)});if(!R)return s;P=R}else if(t.domain==="color"){let R=e.can("groups.write"),k=$e(l)?l.toUpperCase():"#3898FF";P=a`${$}
      <div class="color-inline-group">
        <input
          type="color"
          aria-label=${m}
          ?disabled=${!R}
          .value=${C(k)}
          @change=${D=>e.groups.stageBatchColor(t,D.currentTarget.value)}
        />
        <input
          type="text"
          maxlength="7"
          placeholder=${r&&!g?e.t("batch.mixed_badge"):"#RRGGBB"}
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          aria-label=${e.t("dialogs.cw_hex_aria")}
          ?disabled=${!R}
          .value=${K(r&&!g?"":k)}
          @change=${D=>{let M=D.currentTarget,c=M.value.trim().toUpperCase();$e(c)?(M.value=c,e.groups.stageBatchColor(t,c)):M.value=r&&!g?"":k}}
        />
      </div>`}else if(t.domain==="pills"&&t.options&&t.options.length){let R=e.groups.getEffectiveBatchPillStates(t),k=R.some(c=>c.staged),D=R.some(c=>c.state==="mixed"),M=k?a`<span class="chip chip-primary">${e.t("batch.staged_badge")}</span>`:D?a`<span class="chip chip-warning">${e.t("batch.mixed_badge")}</span>`:s;P=a`<div role="group" aria-label=${m} class="pill-list">
      ${M}
      ${R.map(c=>{let S=c.state==="on",A=c.state==="mixed",V=A?e.t("batch.mixed_pill_suffix",{label:c.label}):c.label;return a`<span class="pill ${S?"enabled":""}">
          <button
            type="button"
            aria-pressed=${A?"mixed":S?"true":"false"}
            ?disabled=${!e.can("groups.write")}
            @click=${()=>e.groups.stageBatchPillToggle(t,c.token)}
            class="pill-toggle"
          >
            ${V}
          </button>
        </span>`})}
    </div>`}else P=a`${$}
      <span class="chip">${r?e.t("batch.mixed_badge"):l}</span>`;return H({label:m,description:d,stacked:t.domain==="pills",control:P})}function co(e,t,n){let o=[],i=new Map;for(let u of t){let l=fs(e,u,n);if(l===s)continue;let r=String(u.subgroup||"").trim(),g=i.get(r);g||(g={subgroup:r,rows:[]},i.set(r,g),o.push(g)),g.rows.push(l)}return o.map(u=>{let l=u.subgroup?hs[u.subgroup]:void 0;return a`<div class="settings-list">
      ${l?a`<h3 class="subsection-title">${e.t(l)}</h3>`:s}
      ${u.rows}
    </div>`})}function pn(e,t,n,o,i,u,l){if(o<=1){e.groups.applyBatchCopyFromDevice(t,u);return}let g=n.find(b=>b.subentry_id===t)?.title||t;e.openConfirm({kind:"batch_copy_list",title:e.t("batch.confirm_push_list_title",{listLabel:l,target:i}),consequence:e.t("batch.confirm_push_list_body",{listLabel:l,device:g}),confirmLabel:e.t("batch.confirm_push_list_confirm"),danger:!1,blastRadiusCount:o,onConfirm:async()=>{await e.groups.applyBatchCopyFromDevice(t,u)}})}function po(e,t,n,o){let u=new Set(["all","online","roaming","stationary","group:custom",...t.map(d=>`group:${d.id}`)]).has(e.batchTargetFilter||"all")&&e.batchTargetFilter||"all",l=e.batchCategoryFilter||"all",r=u==="all"?e.t("batch.all_latter_devices"):u==="online"?e.t("batch.online_devices"):u==="roaming"?e.t("batch.roaming_devices"):u==="stationary"?e.t("batch.stationary_devices"):u==="group:custom"?e.t("common.custom"):t.find(d=>`group:${d.id}`===u)?.name||u.replace(/^group:/,""),g=e.groups.matchingBatchDevices(),b=new Set(n.map(d=>d.subentry_id)),_=b.has(e.batchCopySourceSubentryId)?e.batchCopySourceSubentryId:b.has(e.activeSubentryId)?e.activeSubentryId:n[0]?.subentry_id||"",v=e.groups.batchDraftCount,m=e.groups.hasBatchDraft,p=e.groups.previewBatchDetachmentCount(),f=g.length===1?e.t("batch.apply_to_one"):e.t("batch.apply_to_n",{count:I(g.length,e.hass,0)}),w=()=>!n.length||!g.length?s:a`<div class="settings-list">
      <h3 class="subsection-title">${e.t("batch.copy_lists_title")}</h3>
      ${H({forId:"batch-copy-source",label:e.t("batch.template_device"),description:e.t("batch.template_device_desc",{target:r}),control:a`<select
          id="batch-copy-source"
          .value=${C(_)}
          @change=${d=>{e.batchCopySourceSubentryId=d.currentTarget.value,e.host.requestUpdate()}}
        >
          ${n.map(d=>a`<option value=${d.subentry_id} .selected=${C(d.subentry_id===_)}>
                ${d.title}
              </option>`)}
        </select>`})}
      <div class="input-action-row">
        <button
          type="button"
          ?disabled=${!e.can("groups.write")}
          @click=${()=>pn(e,_,n,g.length,r,["dock_items"],e.t("card.app_dock"))}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("batch.push_dock")}
        </button>
        <button
          type="button"
          ?disabled=${!e.can("groups.write")}
          @click=${()=>pn(e,_,n,g.length,r,["pinned_items","pinned_page_titles"],e.t("dialogs.pinned_label"))}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("batch.push_pinned")}
        </button>
        <button
          type="button"
          ?disabled=${!e.can("groups.write")}
          @click=${()=>pn(e,_,n,g.length,r,["world_clocks"],e.t("dialogs.world_clocks_label"))}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("batch.push_clocks")}
        </button>
      </div>
    </div>`;return N({id:"card-batch-controls",title:e.t("batch.title"),subtitle:e.t("batch.subtitle"),headerActions:a`${m?a`<span class="chip chip-primary">
            ${e.t("batch.staged_count",{count:I(v,e.hass,0)})}
          </span>`:s}
      <select
        id="batch-target-filter"
        aria-label=${e.t("batch.target_filter_aria")}
        .value=${C(u)}
        @change=${d=>e.groups.setBatchTargetFilter(d.currentTarget.value||"all")}
      >
        <option value="all" .selected=${C(u==="all")}>
          ${e.t("batch.all_latter_devices")}
        </option>
        <option value="online" .selected=${C(u==="online")}>
          ${e.t("batch.online_devices")}
        </option>
        <option value="roaming" .selected=${C(u==="roaming")}>
          ${e.t("batch.roaming_devices")}
        </option>
        <option value="stationary" .selected=${C(u==="stationary")}>
          ${e.t("batch.stationary_devices")}
        </option>
        ${t.map(d=>a`<option
              value=${`group:${d.id}`}
              .selected=${C(u===`group:${d.id}`)}
            >
              ${d.name}
            </option>`)}
        <option value="group:custom" .selected=${C(u==="group:custom")}>
          ${e.t("common.custom")}
        </option>
      </select>
      <select
        id="batch-cat-filter"
        aria-label=${e.t("batch.category_filter_aria")}
        .value=${C(l)}
        @change=${d=>{e.batchCategoryFilter=d.currentTarget.value||"all",e.host.requestUpdate()}}
      >
        <option value="all" .selected=${C(l==="all")}>
          ${e.t("batch.all_categories")}
        </option>
        ${so.map(d=>a`<option value=${d.id} .selected=${C(l===d.id)}>
              ${e.t(d.labelKey)}
            </option>`)}
      </select>`,contentClass:"stack",body:g.length?a`<div class="help-text">
            ${e.t("batch.target_summary",{count:I(g.length,e.hass,0),names:g.map(d=>d.title).join(", ")})}
          </div>

          ${m&&p>0?a`<div role="status" class="alert alert-warning">
                <div class="alert-body">
                  <span>
                    ${p===1?e.t("batch.detachment_note_one"):e.t("batch.detachment_note_many",{count:I(p,e.hass,0)})}
                  </span>
                </div>
              </div>`:s}

          <div id="system-controls-list" class="stack">
            ${l==="all"?so.map(d=>{let h=o.filter(k=>k.section===d.id),$=h.some(k=>e.groups.filteredControlTargets(k).length>0&&(!(k.pref_key&&k.pref_key in fa)||ro(e,k,o))),P=d.id==="interface"&&n.length>0&&g.length>0;if(!$&&!P)return s;let R=e.openBatchCategories.has(d.id);return a`<details
                    ?open=${R}
                    @toggle=${k=>{if(k.target!==k.currentTarget)return;let D=k.currentTarget.open;e.openBatchCategories.has(d.id)!==D&&(D?e.openBatchCategories.add(d.id):e.openBatchCategories.delete(d.id),e.host.requestUpdate())}}
                    class="sub-collapsible"
                  >
                    <summary>${e.t(d.labelKey)}</summary>
                    ${R?(()=>{let k=co(e,h,o),D=d.id==="interface"?w():s;return a`<div class="card-content stack">
                            ${k}
                            ${D}
                          </div>`})():s}
                  </details>`}):(()=>{let d=o.filter(P=>P.section===l),h=co(e,d,o),$=l==="interface"?w():s;return!h.length&&$===s?a`<p class="empty-state">${e.t("batch.empty_category")}</p>`:a`${h}
                  ${$}`})()}
          </div>`:a`<p class="empty-state">
          ${u==="all"?e.t("batch.empty_all"):e.t("batch.empty_target",{target:r})}
        </p>`,footerActions:g.length?a`<button
            type="button"
            id="btn-batch-reset"
            ?disabled=${!m||e.groups.batchBusy}
            @click=${()=>e.groups.resetBatchDraft()}
            class="btn btn-secondary"
          >
            ${e.t("batch.reset_staged")}
          </button>
          <button
            type="button"
            id="btn-batch-apply"
            ?disabled=${!m||e.groups.batchBusy||!e.can("groups.write")}
            @click=${()=>e.groups.requestApplyBatchDraft()}
            class="btn btn-primary"
          >
            ${f}
          </button>`:s})}var ys=ci,$s=ri,ws=di;function Ss(e,t,n,o,i,u,l,r){let g=i.filter(w=>Fe(w,r)),b=new Set(g.map(w=>w.token)),_=typeof o=="string"?o:u,v=new Set(_.split(",").map(w=>w.trim()).filter(Boolean)),m=e.tPrefLabel(n),p=w=>{let d=new Set(v);if(d.has(w)){let $=Array.from(v).filter(P=>b.has(P)).length;if(d.size<=l||b.has(w)&&$<=l){let P=n==="tools_items"?"common.keep_one_tool_enabled":n==="games_items"?"common.keep_one_game_enabled":"common.keep_one_category_enabled";e.showToast(e.t(P),!0);return}d.delete(w)}else d.add(w);let h=i.map($=>$.token).filter($=>d.has($));e.groups.updateGroupBaseline(t.id,{[n]:h.join(",")})},f=e.can("groups.write");return H({label:m,stacked:!0,control:a`<div
      role="group"
      aria-label=${e.t("groups.for_group_aria",{label:m,group:t.name})}
      class="pill-list"
    >
      ${g.map(w=>{let d=v.has(w.token);return a`<span class="pill ${d?"enabled":""}">
          <button
            type="button"
            aria-pressed=${d?"true":"false"}
            ?disabled=${!f}
            @click=${()=>p(w.token)}
            class="pill-toggle"
          >
            ${w.label}
          </button>
        </span>`})}
    </div>`})}function uo(e,t,n,o,i,u,l){let g=i.find(b=>b.subentry_id===o)?.title||o;e.openConfirm({kind:"copy_group_baseline",title:e.t("groups.confirm_copy_title",{group:t.name}),consequence:l?e.t("groups.confirm_copy_list_body",{listLabel:l,device:g,group:t.name}):e.t("groups.confirm_copy_body",{group:t.name,device:g}),confirmLabel:e.t("groups.confirm_copy_confirm"),danger:!1,blastRadiusCount:n>0?n:null,onConfirm:async()=>{await e.groups.copyDeviceToGroupBaseline(t.id,o,u)}})}function _o(e,t,n){let o=String(e||""),i=String(t||""),u=String(n||"");return o==="custom"?"custom":o==="collection"&&u?`collection:${u}`:o==="single"&&i?`single:${i}`:!o&&i?`single:${i}`:"off"}function ks(e,t,n){let o=t.device_config||{};return a`<details class="sub-collapsible" open>
    <summary>${e.t("groups.section_power_wake")}</summary>
    <div class="card-content settings-list">
      ${n.renderSpecSelect("tap_to_wake",o.tap_to_wake)}
      ${n.renderSpecSelect("pickup_to_wake",o.pickup_to_wake)}
      ${n.renderSpecSelect("battery_screen_timeout",o.battery_screen_timeout)}
      ${n.renderSpecSelect("docked_idle_timeout",o.docked_idle_timeout)}
      ${n.renderSpecSelect("battery_hibernate_timeout",o.battery_hibernate_timeout)}
      ${n.renderSpecSelect("screensaver_mode",o.screensaver_mode)}
      ${n.renderSpecSelect("wake_word_mode",o.wake_word_mode)}
      ${n.renderSpecSelect("ble_beacon_mode",o.ble_beacon_mode)}
    </div>
  </details>`}function Cs(e,t,n){if(!t.include_display)return s;let o=t.id,i=t.device_config||{},u=String(i.accent_color||"Steel Blue"),l=typeof i.device_custom_color=="string"?i.device_custom_color:null,r=$e(l)?String(l).toUpperCase():"#3898FF",g=String(i.screensaver_style??"Clock Face"),b=String(i.screensaver_camera_layout??"Grid")==="Single"?"Single":"Grid",_=e.state?.system_config?.camera_entities||[],v=e.state?.system_config?.camera_configs||{},m=new Map((e.state?.catalog?.cameras||[]).map(T=>[T.id,T])),p=T=>String(v[T]?.label||"").trim()||le(m.get(T)?.name,T),f=String(i.screensaver_camera_entity||"").trim(),w=_.includes(f)?f:"",d=Array.isArray(i.screensaver_camera_grid_entities)?i.screensaver_camera_grid_entities.map(T=>String(T||"").trim()).filter((T,x,L)=>T&&_.includes(T)&&L.indexOf(T)===x).slice(0,te.screensaver_camera_grid_max):[],h=d.length>0,$=e.state?.photo_collections||[],P=[String(i.wallpaper_source||"").trim(),String(i.screensaver_photo_source||"").trim()].filter(T=>!!T&&!e.photoKnownMetaCache.has(T));P.length>0&&e.ws.hass&&queueMicrotask(()=>{e.entity.resolvePhotoMetaByIds(P)});let R=T=>{let x=[];if(T==="custom")x.push({id:"custom",name:e.t("groups.pool_custom")});else if(T.startsWith("single:")){let L=T.slice(7),G=e.photoKnownMetaCache.get(L);x.push({id:T,name:e.t("groups.pool_photo_prefix",{name:G?.name||L})})}return x.push({id:"off",name:e.t("groups.pool_off")},{id:`collection:${Ve}`,name:e.t("groups.pool_all")},{id:`collection:${rt}`,name:e.t("groups.pool_defaults")},{id:`collection:${dt}`,name:e.t("groups.pool_uploads")},...$.map(L=>({id:`collection:${L.id}`,name:e.t("groups.pool_collection_prefix",{name:L.name})}))),x},k=_o(i.wallpaper_mode,i.wallpaper_source,i.wallpaper_collection),D=R(k),M=_o(i.screensaver_photo_mode,i.screensaver_photo_source,i.screensaver_photo_collection),c=R(M),S=Za((T,x)=>e.t(T,x),ba).map(T=>({value:String(T.value),label:T.label})),A=Za((T,x)=>e.t(T,x),ga).map(T=>({value:String(T.value),label:T.label})),V=T=>{let x=T==="group_screensaver",L=String(x?i.screensaver_photo_mode||"off":i.wallpaper_mode||"off"),G=String(x?i.screensaver_photo_source||"":i.wallpaper_source||""),j=String(x?i.screensaver_photo_collection||Ve:i.wallpaper_collection||Ve),Y=Array.isArray(x?i.screensaver_photo_ids:i.wallpaper_favorites)?x?i.screensaver_photo_ids:i.wallpaper_favorites:[];e.entity.openPhotoPickerModal(T,{groupId:o,initialMode:L==="collection"?"collection":"photos",initialCollectionId:j||Ve,initialSelectedIds:L==="single"?G?[G]:[]:L==="custom"?Y:G?[G]:[]})};return a`<details class="sub-collapsible">
    <summary>${e.t("groups.section_display")}</summary>
    <div class="card-content settings-list">
      ${H({label:e.t("groups.wallpaper_pool_label"),control:a`<div class="input-action-row">
          ${qt({id:`grp-${o}-wallpaper-pool`,value:k,options:D,ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.wallpaper_pool_label"),group:t.name}),allowClear:!1,disabled:!e.can("groups.write"),maxResults:80,host:e.host,overlay:e.localeOverlay,onChange:T=>{T!=="custom"&&(T.startsWith("collection:")?e.groups.updateGroupBaseline(o,{wallpaper_mode:"collection",wallpaper_collection:T.slice(11),wallpaper_source:""}):T.startsWith("single:")?e.groups.updateGroupBaseline(o,{wallpaper_mode:"single",wallpaper_source:T.slice(7),wallpaper_collection:""}):e.groups.updateGroupBaseline(o,{wallpaper_mode:"off",wallpaper_source:"",wallpaper_collection:""}))}})}
          <button
            type="button"
            ?disabled=${!e.can("groups.write")}
            @click=${()=>V("group_wallpaper")}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("photo_picker.choose_photo_btn")}
          </button>
        </div>`})}
      ${n.renderLabeledSelect("wallpaper_cycle_minutes",i.wallpaper_cycle_minutes,S,"0",!0)}
      ${n.renderSpecSelect("wallpaper_scrim",i.wallpaper_scrim)}
      ${n.renderSpecSelect("screensaver_style",i.screensaver_style)}
      ${g==="Clock Face"?n.renderSpecSelect("screensaver_clock_face",i.screensaver_clock_face):s}
      ${(()=>{let T=Number(i.screensaver_brightness??0),x=Number.isFinite(T)&&T>=1?Math.min(100,Math.max(1,Math.round(T))):0,L=x===0;return a`${z({label:e.t("dev_display.screensaver_auto_brightness_label"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("dev_display.screensaver_auto_brightness_label"),group:t.name}),checked:L,onChange:G=>{e.groups.updateGroupBaseline(o,{screensaver_brightness:G?0:20})}})}
          ${L?s:bt({label:e.tPrefLabel("screensaver_brightness"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("screensaver_brightness"),group:t.name}),value:x,min:1,max:100,step:1,unit:"%",is24h:et(e.hass).startsWith("24"),hass:e.hass,onCommit:G=>{e.groups.updateGroupBaseline(o,{screensaver_brightness:G})}})}`})()}
      ${g==="Photo Frame"?a`${H({label:e.t("groups.screensaver_pool_label"),control:a`<div class="input-action-row">
                ${qt({id:`grp-${o}-screensaver-pool`,value:M,options:c,ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.screensaver_pool_label"),group:t.name}),allowClear:!1,disabled:!e.can("groups.write"),maxResults:80,host:e.host,overlay:e.localeOverlay,onChange:T=>{T!=="custom"&&(T.startsWith("collection:")?e.groups.updateGroupBaseline(o,{screensaver_photo_mode:"collection",screensaver_photo_collection:T.slice(11),screensaver_photo_source:""}):T.startsWith("single:")?e.groups.updateGroupBaseline(o,{screensaver_photo_mode:"single",screensaver_photo_source:T.slice(7),screensaver_photo_collection:""}):e.groups.updateGroupBaseline(o,{screensaver_photo_mode:"off",screensaver_photo_source:"",screensaver_photo_collection:""}))}})}
                <button
                  type="button"
                  @click=${()=>V("group_screensaver")}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("photo_picker.choose_photo_btn")}
                </button>
              </div>`})}
            ${n.renderLabeledSelect("screensaver_cycle_minutes",i.screensaver_cycle_minutes,A,"5",!0)}
            ${z({label:e.tPrefLabel("screensaver_shuffle"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("screensaver_shuffle"),group:t.name}),checked:!!i.screensaver_shuffle,onChange:T=>{e.groups.updateGroupBaseline(o,{screensaver_shuffle:T})}})}
            ${n.renderSpecSwitch("screensaver_photo_clock",i.screensaver_photo_clock)}`:s}
      ${g==="Camera View"?a`${n.renderSpecSelect("screensaver_camera_layout",i.screensaver_camera_layout)}
            ${b==="Single"&&_.length>0?H({label:e.t("groups.screensaver_camera_entity_label"),control:a`<select
                    aria-label=${e.t("groups.for_group_aria",{label:e.t("groups.screensaver_camera_entity_label"),group:t.name})}
                    .value=${C(w)}
                    @change=${T=>{e.groups.updateGroupBaseline(o,{screensaver_camera_entity:T.currentTarget.value})}}
                  >
                    <option value="" .selected=${C(w==="")}>
                      ${e.t("dev_display.screensaver_camera_single_auto")}
                    </option>
                    ${_.map(T=>a`<option
                        value=${T}
                        .selected=${C(w===T)}
                      >
                        ${p(T)}
                      </option>`)}
                  </select>`}):s}
            ${b==="Grid"&&_.length>1?a`${H({label:e.t("groups.screensaver_camera_grid_label"),control:a`<select
                      aria-label=${e.t("groups.for_group_aria",{label:e.t("groups.screensaver_camera_grid_label"),group:t.name})}
                      .value=${C(h?"custom":"auto")}
                      @change=${T=>{let x=T.currentTarget.value;e.groups.updateGroupBaseline(o,{screensaver_camera_grid_entities:x==="custom"?_.slice(0,te.screensaver_camera_grid_max):[]})}}
                    >
                      <option value="auto" .selected=${C(!h)}>
                        ${e.t("dev_display.screensaver_camera_grid_auto")}
                      </option>
                      <option value="custom" .selected=${C(h)}>
                        ${e.t("dev_display.screensaver_camera_grid_custom")}
                      </option>
                    </select>`})}
                  ${h?["dev_display.screensaver_camera_slot_0","dev_display.screensaver_camera_slot_1","dev_display.screensaver_camera_slot_2","dev_display.screensaver_camera_slot_3"].slice(0,Math.min(te.screensaver_camera_grid_max,_.length)).map((T,x)=>{let L=d[x]||"",G=new Set(d.filter((j,Y)=>Y!==x));return H({label:e.t(T),control:a`<select
                              aria-label=${e.t("groups.for_group_aria",{label:e.t(T),group:t.name})}
                              .value=${C(L)}
                              @change=${j=>{let Y=j.currentTarget.value,B=[...d];for(;B.length<=x;)B.push("");B[x]=Y;let Z=[];for(let Q of B)Q&&_.includes(Q)&&!Z.includes(Q)&&Z.push(Q);e.groups.updateGroupBaseline(o,{screensaver_camera_grid_entities:Z.slice(0,te.screensaver_camera_grid_max)})}}
                            >
                              ${x>0?a`<option value="" .selected=${C(L==="")}>
                                    ${e.t("dev_display.screensaver_camera_slot_empty")}
                                  </option>`:s}
                              ${_.map(j=>a`<option
                                  value=${j}
                                  .selected=${C(L===j)}
                                  ?disabled=${G.has(j)}
                                >
                                  ${p(j)}
                                </option>`)}
                            </select>`})}):s}`:s}
            ${n.renderSpecSwitch("screensaver_camera_clock",i.screensaver_camera_clock)}`:s}
      ${n.renderSpecSelect("accent_color",i.accent_color)}
      ${u==="Custom"?H({label:e.tPrefLabel("device_custom_color"),control:a`<div class="color-inline-group">
              <input
                type="color"
                aria-label=${e.t("groups.for_group_aria",{label:e.tPrefLabel("device_custom_color"),group:t.name})}
                .value=${C(r)}
                @change=${T=>{let x=T.currentTarget.value.toUpperCase();$e(x)&&e.groups.updateGroupBaseline(o,{device_custom_color:x})}}
              />
              <input
                type="text"
                maxlength="7"
                placeholder="#RRGGBB"
                spellcheck="false"
                autocorrect="off"
                autocapitalize="none"
                aria-label=${e.t("dialogs.cw_hex_aria")}
                .value=${K(r)}
                @change=${T=>{let x=T.currentTarget,L=x.value.trim().toUpperCase();$e(L)?(x.value=L,e.groups.updateGroupBaseline(o,{device_custom_color:L})):x.value=r}}
              />
            </div>`}):s}
      ${n.renderSpecSelect("glass_style",i.glass_style)}
      ${n.renderSpecSelect("va_visual_profile",i.va_visual_profile)}
    </div>
  </details>`}function Ts(e,t,n){if(!t.include_interface)return s;let o=t.id,i=t.device_config||{},u=va.map(T=>({value:String(T),label:e.t("dev_display.cal_days",{days:I(T,e.hass,0)})})),l=e.state?.system_config?.remote_groups||[],r=[{value:"area_auto",label:e.t("groups.remote_match_area")},...l.map(T=>({value:`group:${T.id}`,label:e.t("groups.remote_group_prefix",{name:T.name})})),{value:"all",label:e.t("groups.remote_all_system")}],g=Array.isArray(i.dock_items)?i.dock_items.length:fn.length,b=Array.isArray(i.pinned_items)?i.pinned_items.length:0,_=typeof i.world_clocks=="string"?i.world_clocks.trim():"",v=_?_.split(";").filter(Boolean).length:0,m=Array.isArray(i.broadcast_speaker_entities)?i.broadcast_speaker_entities.length:0,p=Array.isArray(i.camera_visible_entities)?i.camera_visible_entities.length:0,f=i.home_screen_enabled!==!1,w=i.weather_background!==!1,d=i.activity_card!==!1,h=e.state?.system_config?.camera_entities||[],$=e.state?.system_config?.camera_configs||{},P=new Map((e.state?.catalog?.cameras||[]).map(T=>[T.id,T])),R=T=>String($[T]?.label||"").trim()||le(P.get(T)?.name,T),k=String(i.camera_pinned_entity||"").trim(),D=h.includes(k)?k:"",M=D?R(D):"",c=e.entity.getPrefSpec("camera_default_view"),S=c?.options||[],A=typeof i.camera_default_view=="string"&&S.includes(i.camera_default_view)?i.camera_default_view:String(c?.default??S[0]??"Grid"),V=A==="Pinned"&&!D?"Grid":A;return a`<details class="sub-collapsible">
    <summary>${e.t("groups.section_interface")}</summary>
    <div class="card-content settings-list">
      <h4 class="subsection-title">${e.t("batch.sub_home_screen")}</h4>
      ${n.renderSpecSwitch("home_screen_enabled",i.home_screen_enabled)}
      ${n.renderSpecSelect("start_screen",i.start_screen,f?void 0:["Home"])}
      ${f?n.renderSpecSelect("return_to_home_timeout",i.return_to_home_timeout):s}
      ${f?a`${n.renderSpecSwitch("home_show_time",i.home_show_time)}
            ${i.home_show_time!==!1?n.renderSpecSelect("home_clock_tap_action",i.home_clock_tap_action):s}
            ${n.renderSpecSwitch("home_show_date",i.home_show_date)}
            ${i.home_show_date!==!1?n.renderSpecSelect("home_date_tap_action",i.home_date_tap_action):s}
            ${n.renderSpecSwitch("home_show_weather",i.home_show_weather)}
            ${i.home_show_weather!==!1?n.renderSpecSelect("home_weather_tap_action",i.home_weather_tap_action):s}
            ${n.renderSpecSwitch("home_show_battery",i.home_show_battery)}
            ${n.renderSpecSwitch("wake_greeting",i.wake_greeting)}
            ${n.renderSpecSwitch("weather_background",i.weather_background)}`:s}
      ${n.renderSpecSwitch("weather_app_background",i.weather_app_background)}
      ${f&&w?a`${n.renderSpecSwitch("home_sun",i.home_sun)}
            ${n.renderSpecSwitch("home_moon",i.home_moon)}`:s}
      ${f?a`${z({label:e.tPrefLabel("activity_card"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("activity_card"),group:t.name}),checked:d,onChange:T=>{e.groups.updateGroupBaseline(o,{activity_card:T})}})}
            ${d?n.renderPills("activity_sources",i.activity_sources,Ut,yn,0):s}`:s}

      <h4 class="subsection-title">${e.t("batch.sub_clock_time")}</h4>
      ${n.renderSpecSelect("time_format",i.time_format)}
      ${n.renderSpecSelect("clock_face",i.clock_face)}
      ${n.renderSpecSwitch("show_clock_seconds",i.show_clock_seconds)}
      ${n.renderSpecSwitch("clock_show_weather",i.clock_show_weather)}
      ${n.renderSpecSwitch("clock_show_alarm",i.clock_show_alarm)}
      ${n.renderSpecSwitch("show_utc_clock",i.show_utc_clock)}

      <h4 class="subsection-title">${e.t("batch.sub_apps_launchers")}</h4>
      ${n.renderPills("home_categories",i.home_categories,ma,wn,1)}
      ${n.renderPills("area_categories",i.area_categories,_a,$n,1)}
      ${n.renderSpecSelect("nav_bar_overflow",i.nav_bar_overflow)}
      ${n.renderPills("tools_items",i.tools_items,St,Sn,1)}
      ${n.renderPills("games_items",i.games_items,kt,kn,1)}
      ${n.renderLabeledSelect("device_remote_group",i.device_remote_group,r,"area_auto")}

      <h4 class="subsection-title">${e.t("batch.sub_calendar")}</h4>
      ${n.renderSpecSelect("calendar_default_tab",i.calendar_default_tab)}
      ${n.renderLabeledSelect("calendar_lookahead_days",Mt(i.calendar_lookahead_days??30),u,"30",!0)}
      ${n.renderSpecSelect("calendar_week_start",i.calendar_week_start)}

      <h4 class="subsection-title">${e.t("batch.sub_music")}</h4>
      ${n.renderSpecSelect("music_default_tab",i.music_default_tab)}
      ${n.renderSpecSelect("album_art_style",i.album_art_style)}
      ${n.renderSpecSelect("music_overlay_style",i.music_overlay_style)}
      ${n.renderSpecSelect("music_auto_open",i.music_auto_open)}
      ${n.renderSpecSelect("album_sort_order",i.album_sort_order)}
      ${n.renderSpecSelect("artist_album_sort_order",i.artist_album_sort_order)}
      ${n.renderSpecSelect("podcast_sort_order",i.podcast_sort_order)}

      <h4 class="subsection-title">${e.t("batch.sub_cameras")}</h4>
      ${h.length>0?ee({label:e.tPrefLabel("camera_pinned_entity"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("camera_pinned_entity"),group:t.name}),value:D,rawOptions:[{value:"",label:e.t("dialogs.camera_pinned_none")},...h.map(T=>({value:T,label:R(T)}))],onChange:T=>{e.groups.updateGroupBaseline(o,T?{camera_pinned_entity:T}:i.camera_default_view==="Pinned"?{camera_pinned_entity:"",camera_default_view:"Grid"}:{camera_pinned_entity:""})}}):s}
      ${ee({label:e.tPrefLabel("camera_default_view",c?.label),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("camera_default_view",c?.label),group:t.name}),value:V,rawOptions:S.map(T=>({value:T,disabled:T==="Pinned"&&!D,label:T==="Pinned"&&D?e.t("dialogs.camera_default_pinned_option",{camera:M}):e.tPrefOption("camera_default_view",T)})),onChange:T=>{e.groups.updateGroupBaseline(o,{camera_default_view:T})}})}
      ${n.renderSpecSelect("camera_framing",i.camera_framing)}
      ${n.renderSpecSelect("camera_carousel_interval",i.camera_carousel_interval)}
      ${n.renderSpecSelect("camera_stream_mode",i.camera_stream_mode)}
      ${n.renderSpecSelect("camera_hud_timeout",i.camera_hud_timeout)}
      ${n.renderSpecSelect("camera_doorbell_popup",i.camera_doorbell_popup)}

      <h4 class="subsection-title">${e.t("batch.sub_security")}</h4>
      ${n.renderLabeledSelect("security_pin_policy",String(i.security_pin_policy||"auto"),ha((T,x)=>e.t(T,x)).map(T=>({value:T.value,label:e.tPrefOption("security_pin_policy",T.value)||T.label})),"auto")}
      ${n.renderSpecSelect("settings_access_policy",i.settings_access_policy)}
      ${n.hasLatterDevices?a`<h4 class="subsection-title">${e.t("batch.copy_lists_title")}</h4>
            ${H({descId:`grp-${o}-dock-desc`,label:e.t("card.app_dock"),description:g===1?e.t("groups.dock_baseline_desc_one"):e.t("groups.dock_baseline_desc_many",{count:I(g,e.hass,0)}),control:a`<button
                type="button"
                @click=${()=>n.requestCopyKeys(["dock_items"],e.t("card.app_dock"))}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("groups.copy_dock")}
              </button>`})}
            ${H({descId:`grp-${o}-pinned-desc`,label:e.t("dialogs.pinned_label"),description:b===1?e.t("groups.pinned_baseline_desc_one"):e.t("groups.pinned_baseline_desc_many",{count:I(b,e.hass,0)}),control:a`<button
                type="button"
                @click=${()=>n.requestCopyKeys(["pinned_items","pinned_page_titles"],e.t("dialogs.pinned_label"))}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("groups.copy_pinned")}
              </button>`})}
            ${H({descId:`grp-${o}-clocks-desc`,label:e.t("dialogs.world_clocks_label"),description:v===1?e.t("groups.clocks_baseline_desc_one"):e.t("groups.clocks_baseline_desc_many",{count:I(v,e.hass,0)}),control:a`<button
                type="button"
                @click=${()=>n.requestCopyKeys(["world_clocks"],e.t("dialogs.world_clocks_label"))}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("groups.copy_clocks")}
              </button>`})}
            ${H({descId:`grp-${o}-speakers-desc`,label:e.t("dialogs.broadcast_speakers_label"),description:m===0?e.t("groups.speakers_baseline_desc_all"):m===1?e.t("groups.speakers_baseline_desc_one"):e.t("groups.speakers_baseline_desc_many",{count:I(m,e.hass,0)}),control:a`<button
                type="button"
                @click=${()=>n.requestCopyKeys(["broadcast_speaker_entities"],e.t("dialogs.broadcast_speakers_label"))}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("groups.copy_speakers")}
              </button>`})}
            ${H({descId:`grp-${o}-cameras-desc`,label:e.t("dialogs.app_cameras"),description:p===0?e.t("groups.cameras_baseline_desc_all"):p===1?e.t("groups.cameras_baseline_desc_one"):e.t("groups.cameras_baseline_desc_many",{count:I(p,e.hass,0)}),control:a`<button
                type="button"
                @click=${()=>n.requestCopyKeys(["camera_visible_entities","camera_carousel_entities","camera_pinned_entity"],e.t("dialogs.app_cameras"))}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("groups.copy_cameras")}
              </button>`})}`:s}
    </div>
  </details>`}function mo(e,t,n,o){let i=t.id,u=e.openGroupIds.has(i);return a`<details
    ?open=${u}
    @toggle=${l=>{if(l.target!==l.currentTarget)return;let r=l.currentTarget.open;e.openGroupIds.has(i)!==r&&(r?e.openGroupIds.add(i):e.openGroupIds.delete(i),e.host.requestUpdate())}}
    class="sub-collapsible"
  >
    <summary>${e.t("groups.baseline_settings")}</summary>
    ${u?(()=>{let l=li(t,n),r=!!t.include_display,g=!!t.include_interface,b=e.groupCopySourceDrafts.get(i)||e.activeSubentryId||o[0]?.subentry_id||"",_={caps:l,hasLatterDevices:o.length>0,renderSpecSelect:(m,p,f)=>ys(e,t,m,p,l,f),renderSpecSwitch:(m,p,f=!0)=>$s(e,t,m,p,l,f),renderLabeledSelect:(m,p,f,w,d=!1)=>ws(e,t,m,p,f,w,d),renderPills:(m,p,f,w,d)=>Ss(e,t,m,p,f,w,d,l),requestCopyKeys:(m,p)=>uo(e,t,n.length,b,o,m,p)},v=e.can("groups.write");return a`<div class="card-content stack">
            <div class="settings-list">
              ${z({descId:`grp-${i}-include-display-desc`,label:e.t("groups.include_display"),description:e.t("groups.include_display_desc"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.include_display"),group:t.name}),disabled:!v,checked:r,onChange:m=>{e.groups.updateGroupScope(i,{include_display:m})}})}
              ${z({descId:`grp-${i}-include-interface-desc`,label:e.t("groups.include_interface"),description:e.t("groups.include_interface_desc"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.include_interface"),group:t.name}),disabled:!v,checked:g,onChange:m=>{e.groups.updateGroupScope(i,{include_interface:m})}})}
            </div>

            ${o.length?a`<div class="settings-list">
                  <h4 class="subsection-title">${e.t("groups.copy_from_device")}</h4>
                  ${H({descId:`grp-${i}-copy-source-desc`,label:e.t("groups.source_device"),description:e.t("groups.source_device_desc"),control:a`<select
                        aria-label=${e.t("groups.copy_into_aria",{name:t.name})}
                        .value=${C(b)}
                        @change=${m=>{e.groupCopySourceDrafts.set(i,m.currentTarget.value),e.host.requestUpdate()}}
                      >
                        ${o.map(m=>a`<option value=${m.subentry_id} .selected=${C(m.subentry_id===b)}>
                              ${m.title}
                            </option>`)}
                      </select>
                      <button
                        type="button"
                        @click=${()=>uo(e,t,n.length,b,o)}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("groups.copy_settings")}
                      </button>`})}
                </div>`:s}

            ${ks(e,t,_)}
            ${Cs(e,t,_)}
            ${Ts(e,t,_)}
          </div>`})():s}
  </details>`}function vo(e){let t=e.state,o=(t?.system_devices||[]).filter(b=>b.kind!=="ble_tag"),i=t?.device_groups||[],u=t?.system_controls||[],l=new Map,r=[];for(let b of o){let _=b.device_group;if(!_||_==="custom")r.push(b);else{let v=l.get(_);v||(v=[],l.set(_,v)),v.push(b)}}let g=e.fieldErrors["new-group-name"]||"";return a`<section id="view-system_sync">
    <div class="columns">
      <div class="column">
        ${N({id:"card-device-groups",title:e.t("groups.card_title"),subtitle:e.t("groups.card_subtitle"),headerActions:e.newGroupFormOpen?s:a`<button
                type="button"
                id="btn-open-create-group"
                @click=${()=>e.groups.toggleNewGroupForm(!0)}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("groups.create_group")}
              </button>`,contentClass:"stack",body:a`${e.newGroupFormOpen?a`<div id="create-group-form" class="list-block">
                  <div class="list-row-main">
                    <div class="stacked-field">
                      <label for="new-group-name">${e.t("groups.group_name")}</label>
                      <input
                        type="text"
                        id="new-group-name"
                        maxlength=${String(W.device_group_name_max_len)}
                        required
                        aria-invalid=${g?"true":s}
                        aria-describedby=${g?"new-group-name-error":s}
                        placeholder=${e.t("groups.group_name_placeholder")}
                        .value=${K(e.newGroupName)}
                        @input=${b=>{e.fieldErrors["new-group-name"]&&e.clearFieldError("new-group-name"),e.newGroupName=b.currentTarget.value}}
                      />
                      ${g?a`<span id="new-group-name-error" class="field-error-text">
                            ${g}
                          </span>`:s}
                    </div>
                    <div class="stacked-field">
                      <label for="new-group-desc">
                        ${e.t("groups.description_optional")}
                      </label>
                      <input
                        type="text"
                        id="new-group-desc"
                        maxlength=${String(W.device_group_desc_max_len)}
                        placeholder=${e.t("groups.description_placeholder")}
                        .value=${K(e.newGroupDesc)}
                        @input=${b=>{e.newGroupDesc=b.currentTarget.value}}
                      />
                    </div>
                  </div>
                  <div role="group" aria-label=${e.t("groups.card_title")} class="pill-list">
                    <span class="pill ${e.newGroupIncludeDisplay?"enabled":""}">
                      <button
                        type="button"
                        aria-pressed=${e.newGroupIncludeDisplay?"true":"false"}
                        @click=${()=>{e.newGroupIncludeDisplay=!e.newGroupIncludeDisplay,e.host.requestUpdate()}}
                        class="pill-toggle"
                      >
                        ${e.t("groups.include_display")}
                      </button>
                    </span>
                    <span class="pill ${e.newGroupIncludeInterface?"enabled":""}">
                      <button
                        type="button"
                        aria-pressed=${e.newGroupIncludeInterface?"true":"false"}
                        @click=${()=>{e.newGroupIncludeInterface=!e.newGroupIncludeInterface,e.host.requestUpdate()}}
                        class="pill-toggle"
                      >
                        ${e.t("groups.include_interface")}
                      </button>
                    </span>
                  </div>
                  <div class="input-action-row">
                    <select
                      id="new-group-source"
                      aria-label=${e.t("groups.copy_from_aria")}
                      .value=${C(e.newGroupSourceSubentryId)}
                      @change=${b=>{e.newGroupSourceSubentryId=b.currentTarget.value}}
                    >
                      <option value="" .selected=${C(!e.newGroupSourceSubentryId)}>
                        ${e.t("groups.start_from_defaults")}
                      </option>
                      ${o.map(b=>a`<option
                            value=${b.subentry_id}
                            .selected=${C(b.subentry_id===e.newGroupSourceSubentryId)}
                          >
                            ${e.t("groups.copy_from_prefix",{title:b.title})}
                          </option>`)}
                    </select>
                    <button
                      type="button"
                      id="btn-cancel-create-group"
                      @click=${()=>e.groups.toggleNewGroupForm(!1)}
                      class="btn btn-secondary"
                    >
                      ${e.t("action.cancel")}
                    </button>
                    <button
                      type="button"
                      id="btn-create-device-group"
                      ?disabled=${e.isCommandPending("create_device_group")}
                      @click=${()=>{e.groups.createDeviceGroup()}}
                      class="btn btn-primary"
                    >
                      ${e.t("groups.create_group")}
                    </button>
                  </div>
                </div>`:s}

            <div id="device-groups-list" class="stack">
              ${i.length?Se(i,b=>b.id,b=>{let _=l.get(b.id)||[],v=Vn.has(b.id)||!!b.builtin,m=[b.description||"",_.length?e.t("groups.devices_list_meta",{names:_.map(w=>w.title).join(", ")}):e.t("groups.no_devices_assigned")].filter(Boolean),p=`group-box-${b.id}`,f=e.isHandoffTarget(p);return a`<div
                        id=${p}
                        class="area-presence-box${f?" handoff-active":""}"
                      >
                        <div class="area-box-head">
                          <div class="area-box-heading">
                            <h3 class="area-box-title">${b.name}</h3>
                            <span class="chip ${_.length?"chip-primary":""}">
                              ${_.length===1?e.t("groups.members_one"):e.t("groups.members_many",{count:I(_.length,e.hass,0)})}
                            </span>
                            ${b.include_display?a`<span class="chip">
                                  ${e.t("groups.scope_display_chip")}
                                </span>`:s}
                            ${b.include_interface?a`<span class="chip">
                                  ${e.t("groups.scope_interface_chip")}
                                </span>`:s}
                          </div>
                          <div class="area-box-actions">
                            ${_.length?a`<button
                                  type="button"
                                  aria-label=${e.t("groups.view_devices_aria",{name:b.name})}
                                  @click=${()=>e.openDevicesWithCategory(`group:${b.id}`)}
                                  class="btn btn-text btn-compact"
                                >
                                  ${e.t("groups.view_devices")}
                                </button>`:s}
                            ${v?a`<button
                                  type="button"
                                  id="btn-reset-group-${b.id}"
                                  aria-label=${e.t("groups.reset_preset_aria",{name:b.name})}
                                  @click=${()=>e.groups.requestResetDeviceGroup(b.id,b.name,_.length)}
                                  class="btn btn-text btn-compact"
                                >
                                  ${e.t("groups.reset_preset")}
                                </button>`:Ee(e.t("groups.delete_group_aria",{name:b.name}),()=>e.groups.requestDeleteDeviceGroup(b.id,b.name,_.length))}
                          </div>
                        </div>

                        <div class="area-box-meta">${m.join(" \u2022 ")}</div>

                        ${mo(e,b,_,o)}
                      </div>`}):a`<p class="empty-state">${e.t("groups.empty_groups")}</p>`}

              <div
                id="group-box-custom"
                class="area-presence-box${e.isHandoffTarget("group-box-custom")?" handoff-active":""}"
              >
                <div class="area-box-head">
                  <div class="area-box-heading">
                    <h3 class="area-box-title">${e.t("groups.custom_summary_title")}</h3>
                    <span class="chip ${r.length?"chip-primary":""}">
                      ${r.length===1?e.t("groups.members_one"):e.t("groups.members_many",{count:I(r.length,e.hass,0)})}
                    </span>
                  </div>
                  <div class="area-box-actions">
                    ${r.length>0?a`<button
                          type="button"
                          id="btn-view-custom-devices"
                          aria-label=${e.t("groups.view_devices_aria",{name:e.t("common.custom")})}
                          @click=${()=>e.openDevicesWithCategory("group:custom")}
                          class="btn btn-text btn-compact"
                        >
                          ${e.t("groups.view_devices")}
                        </button>`:s}
                  </div>
                </div>
                <div class="area-box-meta">${e.t("groups.custom_summary_desc")}</div>
              </div>
            </div>`})}
      </div>

      <div class="column">
        ${po(e,i,o,u)}
      </div>
    </div>
  </section>`}var Es="M4,6H20V16H4M20,18A2,2 0 0,0 22,16V6C22,4.89 21.1,4 20,4H4C2.89,4 2,4.89 2,6V16A2,2 0 0,0 4,18H0V20H24V18H20Z",Ps="M12,6.5A2.5,2.5 0 0,1 14.5,9A2.5,2.5 0 0,1 12,11.5A2.5,2.5 0 0,1 9.5,9A2.5,2.5 0 0,1 12,6.5M12,2A7,7 0 0,1 19,9C19,14.25 12,22 12,22C12,22 5,14.25 5,9A7,7 0 0,1 12,2M12,4A5,5 0 0,0 7,9C7,10 7,12 12,18.71C17,12 17,10 17,9A5,5 0 0,0 12,4Z",Ms="M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12C22,10.84 21.79,9.69 21.39,8.61L19.79,10.21C19.93,10.8 20,11.4 20,12A8,8 0 0,1 12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4C12.6,4 13.2,4.07 13.79,4.21L15.4,2.6C14.31,2.21 13.16,2 12,2M19,2A2,2 0 0,0 17,4A2,2 0 0,0 19,6A2,2 0 0,0 21,4A2,2 0 0,0 19,2M12,6A6,6 0 0,0 6,12A6,6 0 0,0 12,18A6,6 0 0,0 18,12H16A4,4 0 0,1 12,16A4,4 0 0,1 8,12A4,4 0 0,1 12,8V6M12,10A2,2 0 0,0 10,12A2,2 0 0,0 12,14A2,2 0 0,0 14,12A2,2 0 0,0 12,10Z",Ls="M17,17H7V7H17M21,11V9H19V7C19,5.89 18.1,5 17,5H15V3H13V5H11V3H9V5H7C5.89,5 5,5.89 5,7V9H3V11H5V13H3V15H5V17A2,2 0 0,0 7,19H9V21H11V19H13V21H15V19H17A2,2 0 0,0 19,17V15H21V13H19V11M15,15H9V9H15V15Z";function Va(e){return!e.is_online&&e.kind!=="ble_tag"&&String(e.status_label||"").trim().toLowerCase()==="sleeping"}function go(e){return!e.is_online&&e.kind==="ble_tag"&&(e.status_code==="away"||String(e.status_label||"").trim().toLowerCase()==="away")}function ho(e){return!e.is_online&&e.kind==="ble_tag"&&(e.status_code==="scanning"||String(e.status_label||"").trim().toLowerCase()==="scanning")}function un(e){return e.kind!=="ble_tag"&&!!e.has_battery&&!e.is_charging&&e.battery_level!==null&&e.battery_level!==void 0&&Number.isFinite(Number(e.battery_level))&&Number(e.battery_level)<=20}function Na(e){return e.is_online||Va(e)}function bo(e){return e.is_online?0:Va(e)?1:ho(e)?2:go(e)?3:4}function As(e){return un(e)?"status-dot update":e.is_online?"status-dot online":"status-dot"}function fo(e){let t=e.state,n=t?.system_devices||[],o=t?.issues||[],i=t?.discovered_latter_devices||[],u=t?.live?.area_presence_grid||[],l=t?.ble_area_signatures||[],r=n.length,g=n.filter(E=>E.is_online).length,b=n.filter(E=>Va(E)).length,_=n.filter(E=>go(E)).length,v=n.filter(E=>ho(E)).length,m=Math.max(0,r-g-b-_-v),p=n.filter(E=>un(E)).length,f=n.filter(E=>E.kind!=="ble_tag").length,w=n.filter(E=>E.kind==="ble_tag"&&E.ble_category==="phone").length,d=n.filter(E=>E.kind==="ble_tag"&&E.ble_category!=="phone").length,h=n.filter(E=>E.ble_tracked||E.kind==="ble_tag").length,$=n.filter(E=>!!E.assigned_person).length,P=Math.max(n.filter(E=>E.status_code==="update"||E.status_label==="Update available").length,Number(t?.update_check?.available||0)),R=!!(t?.update_check&&t.update_check.checked>0),k=t?.version?`v${String(t.version).replace(/^v/i,"")}`:e.t("common.unknown"),D=Number(t?.ble_proxy_count??0),M=o.some(E=>E.severity==="error"||E.severity==="critical"),c="chip",S="status-dot",A=e.t("sys_overview.no_devices");o.length>0?(c=M?"chip chip-error":"chip chip-warning",S="status-dot update",A=o.length===1?e.t("sys_overview.issues_one"):e.t("sys_overview.issues_many",{count:I(o.length,e.hass,0)})):r>0&&P>0?(c="chip chip-warning",S="status-dot update",A=P===1?e.t("sys_overview.updates_one"):e.t("sys_overview.updates_many",{count:I(P,e.hass,0)})):r>0&&m===r?A=e.t("status.offline"):r>0&&m>0?(c="chip chip-warning",S="status-dot update",A=e.t("sys_overview.offline_count",{count:I(m,e.hass,0)})):r>0&&p>0?(c="chip chip-warning",S="status-dot update",A=e.t("sys_overview.low_battery_count",{count:I(p,e.hass,0)})):r>0&&g===r?(c="chip chip-success",S="status-dot online",A=e.t("sys_overview.all_online")):r>0&&(c="chip chip-success",S="status-dot online",A=e.t("sys_overview.healthy"));let T=`--signal-pct:${r>0?Math.round(g/r*100):0}%`,x=[];if(r===0)x.push(e.t("sys_overview.ready_to_onboard"));else{let E=m>0||b>0||_>0||v>0;m>0&&x.push(e.t("sys_overview.offline_count",{count:I(m,e.hass,0)})),p>0&&x.push(e.t("sys_overview.low_battery_count",{count:I(p,e.hass,0)})),b>0&&x.push(e.t("sys_overview.sleeping_count",{count:I(b,e.hass,0)})),_>0&&x.push(e.t("sys_overview.away_count",{count:I(_,e.hass,0)})),v>0&&x.push(e.t("sys_overview.scanning_count",{count:I(v,e.hass,0)})),E||(x.push(f===1?e.t("sys_overview.displays_one"):e.t("sys_overview.displays_many",{count:I(f,e.hass,0)})),w>0&&x.push(w===1?e.t("sys_overview.phones_one"):e.t("sys_overview.phones_many",{count:I(w,e.hass,0)})),d>0&&x.push(d===1?e.t("sys_overview.ble_tags_one"):e.t("sys_overview.ble_tags_many",{count:I(d,e.hass,0)})))}let L=new Map;for(let E of l)E.area_id&&L.set(E.area_id,E);let G=new Map;for(let E of u)E.area_id&&G.set(E.area_id,E);let j=new Map;for(let E of t?.catalog?.persons||[])E.id&&j.set(E.id,E.name||E.id);let Y=new Map,B=new Map,Z=new Map;for(let E of n)if(E.area_id){if(E.has_assigned_area){let q=B.get(E.area_id);q||(q=[],B.set(E.area_id,q)),q.push(E)}else if(Na(E)){let q=Z.get(E.area_id);q||(q=[],Z.set(E.area_id,q)),q.push(E)}}let Q=[],J=new Set;for(let E of u)E.area_id&&!J.has(E.area_id)&&(J.add(E.area_id),Q.push(E.area_id));for(let E of l)E.area_id&&!J.has(E.area_id)&&(J.add(E.area_id),Q.push(E.area_id));for(let E of t?.catalog?.areas||[])E.id&&(Y.set(E.id,E.name),J.has(E.id)||(J.add(E.id),Q.push(E.id)));let ye=Q.map(E=>{let q=G.get(E),se=L.get(E),ae=q?.area_name||se?.area_name||Y.get(E)||E;return{areaId:E,areaName:ae,isOccupied:!!q?.is_occupied,occupants:q?.occupant_names||[],stationedDevices:B.get(E)||[],roamingDevicesHere:Z.get(E)||[],activeSensorCount:(q?.active_sensors||[]).length}}),de=ye.length,De=ye.filter(E=>E.isOccupied).toSorted((E,q)=>he(E.areaName,q.areaName,e.hass)),oe=ye.filter(E=>!E.isOccupied).toSorted((E,q)=>{let se=E.stationedDevices.length>0,ae=q.stationedDevices.length>0;return se!==ae?se?-1:1:he(E.areaName,q.areaName,e.hass)}),be=De.length,X=n.filter(E=>!E.has_assigned_area&&(E.is_roaming||E.kind==="ble_tag")).toSorted((E,q)=>{let se=bo(E)-bo(q);return se!==0?se:he(E.title||"",q.title||"",e.hass)}),Re=X.filter(Na).length,ge=X.length>6,ke=ge?X.filter(Na):X,Be=ge?X.filter(E=>!Na(E)):[],re=i.slice(0,3).map(E=>E.title||E.node_name).join(", ")+(i.length>3?"\u2026":""),pe=E=>{let q=[],se=new Set,ae=ce=>{let ue=ce.trim();if(!ue)return;let tt=ue.toLowerCase();se.has(tt)||(se.add(tt),q.push(ue))};for(let ce of E.occupants)ae(ce);for(let ce of E.roamingDevicesHere)ae(ce.title);q.length===0&&E.activeSensorCount>0&&q.push(E.activeSensorCount===1?e.t("sys_overview.active_sensors_one"):e.t("sys_overview.active_sensors_many",{count:I(E.activeSensorCount,e.hass,0)})),q.length===0&&q.push(e.t("sys_overview.occupied"));let Me=[...E.roamingDevicesHere,...E.stationedDevices];return a`<details id=${`overview-area-${E.areaId}`} class="overview-box">
      <summary>
        <span class="overview-box-head">
          <span class="overview-box-title">
            <span class="status-dot online" aria-hidden="true"></span>
            <span>${E.areaName}</span>
          </span>
          <span class="overview-box-end">
            <span class="overview-box-summary">${q.join(" \u2022 ")}</span>
            <span class="overview-box-chevron" aria-hidden="true">▾</span>
          </span>
        </span>
      </summary>
      <div class="overview-box-body">
        <div class="kv-list">
          ${E.occupants.length>0?a`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.people_label")}</span>
                <span class="kv-value">${E.occupants.join(", ")}</span>
              </div>`:s}
          ${Me.length>0?a`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.devices_here_label")}</span>
                <span class="overview-box-links">
                  ${Me.map(ce=>a`<button
                      type="button"
                      @click=${()=>{e.switchSystemDevice(ce.subentry_id)}}
                      class="btn btn-text btn-compact"
                    >
                      ${ce.title}
                    </button>`)}
                </span>
              </div>`:s}
          ${E.activeSensorCount>0?a`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.sensors_label")}</span>
                <span class="kv-value">
                  ${E.activeSensorCount===1?e.t("sys_overview.active_sensors_one"):e.t("sys_overview.active_sensors_many",{count:I(E.activeSensorCount,e.hass,0)})}
                </span>
              </div>`:s}
        </div>
        <div class="overview-box-actions">
          <button
            type="button"
            @click=${()=>e.openSystemSection("area_tracking",`area-box-${E.areaId}`)}
            class="btn btn-text btn-compact"
          >
            ${e.t("sys_overview.open_in_areas")}
          </button>
        </div>
      </div>
    </details>`},Oe=E=>{let q=E.active_area_name||(E.area_id?E.area_label:""),se=E.status_label||(E.is_online?e.t("status.online"):e.t("status.offline")),ae=se;E.is_online&&q?ae=q:Va(E)&&q&&(ae=`${q} \u2022 ${e.t("status.sleeping")}`);let Me=E.assigned_person?j.get(E.assigned_person)||E.assigned_person:"",ce=E.has_battery&&E.battery_level!==null&&E.battery_level!==void 0&&Number.isFinite(Number(E.battery_level)),ue=[];return ce&&(ue.push(Pt(Number(E.battery_level),e.hass)),E.is_charging?ue.push(e.t("status.charging")):un(E)&&ue.push(e.t("sys_overview.low_battery_tag"))),a`<details id=${`overview-roaming-${E.subentry_id}`} class="overview-box">
      <summary>
        <span class="overview-box-head">
          <span class="overview-box-title">
            <span class=${As(E)} aria-hidden="true"></span>
            <span>${E.title}</span>
          </span>
          <span class="overview-box-end">
            <span class="overview-box-summary">${ae}</span>
            <span class="overview-box-chevron" aria-hidden="true">▾</span>
          </span>
        </span>
      </summary>
      <div class="overview-box-body">
        <div class="kv-list">
          <div class="kv-row">
            <span class="kv-label">${e.t("devices.col_status")}</span>
            <span class="kv-value">${se}</span>
          </div>
          <div class="kv-row">
            <span class="kv-label">${e.t("devices.col_area")}</span>
            <span class="kv-value">${q||e.t("common.unknown")}</span>
          </div>
          ${Me?a`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.person_label")}</span>
                <span class="kv-value">${Me}</span>
              </div>`:s}
          ${ue.length>0?a`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.battery_label")}</span>
                <span class="kv-value">${ue.join(" \u2022 ")}</span>
              </div>`:s}
          ${E.model_label?a`<div class="kv-row">
                <span class="kv-label">${e.t("devices.col_model")}</span>
                <span class="kv-value">${E.model_label}</span>
              </div>`:s}
        </div>
        <div class="overview-box-actions">
          <button
            type="button"
            @click=${()=>{e.switchSystemDevice(E.subentry_id)}}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("sys_overview.open_device")}
          </button>
        </div>
      </div>
    </details>`};return a`<section id="view-system_overview" class="stack">
    ${o.length?a`<div
          id="sys-issues-banner"
          role="region"
          aria-labelledby="sys-issues-heading"
          class="alert ${M?"alert-error":"alert-warning"}"
        >
          <div class="alert-body">
            <h2 id="sys-issues-heading" class="row-label">
              ${e.t("status.needs_attention")}
            </h2>
            <ul class="alert-list">
              ${o.map(E=>a`<li>
                  <strong>${E.device_title||e.t("shell.title")}:</strong>
                  ${$a(E,e.hass)}
                  ${E.subentry_id?a`<button
                        type="button"
                        @click=${()=>{e.switchSystemDevice(String(E.subentry_id))}}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("sys_overview.open_device")}
                      </button>`:s}
                </li>`)}
            </ul>
          </div>
          <button
            type="button"
            @click=${()=>e.openHaPage("/config/repairs")}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("action.open_repairs")}
          </button>
        </div>`:s}

    ${i.length?a`<div id="sys-discovered-banner" class="alert">
          <div class="alert-body">
            <strong>${e.t("sys_overview.discovered_banner_title")}</strong>
            <p class="row-description">
              ${i.length===1?e.t("sys_overview.discovered_banner_one",{names:re}):e.t("sys_overview.discovered_banner_many",{count:I(i.length,e.hass,0),names:re})}
            </p>
          </div>
          <button
            type="button"
            @click=${()=>e.openDiscoveredDevices("card-discovered-latter")}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("sys_overview.open_discovered")}
          </button>
        </div>`:s}

    ${N({id:"card-system-status",title:e.t("card.status"),headerActions:a`<button
          type="button"
          @click=${()=>e.openHaPage("/config/repairs")}
          class="btn btn-text btn-compact"
        >
          ${e.t("action.open_repairs")}
        </button>
        <button
          type="button"
          ?disabled=${e.isCommandPending("check_system_updates")}
          @click=${()=>{e.tools.checkSystemUpdates()}}
          class="btn btn-text btn-compact"
        >
          ${e.t("sys_overview.check_fw_updates")}
        </button>
        <span id="sys-status-chip" class=${c}>
          <span class=${S} aria-hidden="true"></span>${A}
        </span>`,contentClass:"stack",body:a`<div class="status-tiles">
        <button
          type="button"
          id="sys-tile-devices"
          @click=${()=>e.openDevicesWithCategory("all")}
          class="status-tile"
        >
          <span class="status-tile-head">
            ${ve(Es)}
            <span>${e.t("sys_overview.tile_devices")}</span>
          </span>
          <strong class="status-tile-value">
            ${r>0?e.t("sys_overview.online_ratio",{online:I(g,e.hass,0),total:I(r,e.hass,0)}):e.t("sys_overview.zero_devices")}
          </strong>
          <span class="status-tile-meta">${x.join(" \u2022 ")}</span>
          ${r>0?a`<span class="signal-track" aria-hidden="true">
                <span
                  class="signal-fill${m>0&&g===0?" low":""}"
                  style=${T}
                ></span>
              </span>`:s}
        </button>

        <button
          type="button"
          id="sys-tile-areas"
          @click=${()=>e.openSystemSection("area_tracking")}
          class="status-tile"
        >
          <span class="status-tile-head">
            ${ve(Ps)}
            <span>${e.t("sys_overview.tile_areas")}</span>
          </span>
          <strong class="status-tile-value">
            ${de>0?e.t("sys_overview.occupied_count",{count:I(be,e.hass,0)}):e.t("common.unknown")}
          </strong>
          <span class="status-tile-meta">
            ${de>0?e.t("sys_overview.areas_proxies_meta",{areas:de===1?e.t("sys_overview.areas_one"):e.t("sys_overview.areas_many",{count:I(de,e.hass,0)}),proxies:D===1?e.t("sys_overview.proxies_one"):e.t("sys_overview.proxies_many",{count:I(D,e.hass,0)})}):e.t("sys_overview.no_areas")}
          </span>
        </button>

        <button
          type="button"
          id="sys-tile-roaming"
          @click=${()=>e.openDevicesWithCategory($>0?"assigned_person":h>0?"ble_tracked":"roaming")}
          class="status-tile"
        >
          <span class="status-tile-head">
            ${ve(Ms)}
            <span>${e.t("sys_overview.tile_people_roaming")}</span>
          </span>
          <strong class="status-tile-value">
            ${$===1?e.t("sys_overview.people_assigned_one"):e.t("sys_overview.people_assigned_many",{count:I($,e.hass,0)})}
          </strong>
          <span class="status-tile-meta">
            ${e.t("sys_overview.ble_tracked_meta",{count:I(h,e.hass,0)})}
          </span>
        </button>

        <button
          type="button"
          id="sys-tile-release"
          @click=${()=>P>0?e.openDevicesWithCategory("updates"):e.openSystemSection("system_tools","card-support-diagnostics")}
          class="status-tile"
        >
          <span class="status-tile-head">
            ${ve(Ls)}
            <span>${e.t("sys_overview.tile_release")}</span>
          </span>
          <strong class="status-tile-value">${k}</strong>
          <span class="status-tile-meta">
            ${P>0?P===1?e.t("sys_overview.fw_updates_one"):e.t("sys_overview.fw_updates_many",{count:I(P,e.hass,0)}):R?e.t("status.up_to_date"):e.t("sys_overview.release_not_checked")}
          </span>
        </button>
      </div>`})}

    <div class="columns">
      <div class="column">
        ${N({id:"card-occupied-areas",title:e.t("card.occupied_areas"),contentClass:"stack",body:a`${De.length>0?De.map(pe):de>0?a`<p class="empty-state">${e.t("sys_overview.all_areas_clear")}</p>`:a`<div class="stack">
                    <p class="empty-state">${e.t("sys_overview.empty_deployment")}</p>
                    <div class="input-action-row">
                      <button
                        type="button"
                        @click=${()=>e.openDiscoveredDevices()}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("devices.open_discovered")}
                      </button>
                      <button
                        type="button"
                        @click=${()=>e.openSystemSection("area_tracking")}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("view.area_tracking")}
                      </button>
                    </div>
                  </div>`}
            ${oe.length>0?a`<details id="overview-clear-areas-drawer" class="sub-collapsible">
                  <summary>
                    ${e.t("sys_overview.clear_areas_drawer",{count:I(oe.length,e.hass,0)})}
                  </summary>
                  <div class="card-content kv-list">
                    ${oe.map(E=>a`<div class="kv-row">
                        <span class="kv-label">${E.areaName}</span>
                        ${E.stationedDevices.length>0?a`<span class="overview-box-links">
                              ${E.stationedDevices.map(q=>a`<button
                                  type="button"
                                  @click=${()=>{e.switchSystemDevice(q.subentry_id)}}
                                  class="btn btn-text btn-compact"
                                >
                                  ${q.title}
                                </button>`)}
                            </span>`:a`<span class="kv-value">
                              ${e.t("sys_overview.area_clear")}
                            </span>`}
                      </div>`)}
                  </div>
                </details>`:s}`})}
      </div>

      <div class="column">
        ${N({id:"card-roaming-devices",title:e.t("card.roaming_devices"),headerActions:X.length>0?a`<span class="chip ${Re>0?"chip-primary":""}">
                  ${e.t("sys_overview.roaming_home_ratio",{home:I(Re,e.hass,0),total:I(X.length,e.hass,0)})}
                </span>`:s,contentClass:"stack",body:a`${X.length>0?a`${ke.map(Oe)}
                  ${Be.length>0?a`<details id="overview-roaming-away-drawer" class="sub-collapsible">
                        <summary>
                          ${e.t("sys_overview.roaming_away_drawer",{count:I(Be.length,e.hass,0)})}
                        </summary>
                        <div class="card-content stack">
                          ${Be.map(Oe)}
                        </div>
                      </details>`:s}`:a`<div class="stack">
                  <p class="empty-state">${e.t("sys_overview.no_roaming_devices")}</p>
                  <div class="input-action-row">
                    <button
                      type="button"
                      @click=${()=>e.tools.openAddBleModal()}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("action.add_ble_tag")}
                    </button>
                    <button
                      type="button"
                      @click=${()=>e.openDiscoveredDevices()}
                      class="btn btn-text btn-compact"
                    >
                      ${e.t("devices.open_discovered")}
                    </button>
                  </div>
                </div>`}`})}
      </div>
    </div>
  </section>`}var Is="M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z",xs="M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",Ds=120,Fa=new WeakMap;function Rs(e){let t=Fa.get(e);t&&(t.timer!==null&&(clearTimeout(t.timer),t.timer=null),t.committedQuery=e.photosSearch),e.cancelTransientTimer("photos_search")}function Os(e,t){let n=Fa.get(e);n||(n={timer:null,committedQuery:e.photosSearch},Fa.set(e,n)),e.photosSearch=t,e.photosPage=1,e.cancelTransientTimer("photos_search"),n.timer!==null&&(clearTimeout(n.timer),n.timer=null),n.timer=setTimeout(()=>{n.timer=null,n.committedQuery=e.photosSearch,e.cancelTransientTimer("photos_search"),e.host.isConnected!==!1&&e.entity.loadPhotosPage(!0)},Ds),e.registerTransientTimer("photos_search",()=>{Rs(e)})}function yo(e){let t=e.state,n=t?.photo_collections||[],o=new Map(n.map(c=>[c.id,c.name])),i=e.photosFilterCollection===Ve||e.photosFilterCollection===rt||e.photosFilterCollection===dt||e.photosFilterCollection===Ct||n.some(c=>c.id===e.photosFilterCollection)?e.photosFilterCollection:Ve,u=Fa.get(e),l=u&&u.timer!==null?u.committedQuery:e.photosSearch;u&&u.timer===null&&(u.committedQuery=e.photosSearch);let r=`${i}|${l.trim()}|${Math.max(1,e.photosPage||1)}|${t?.wallpaper_token??0}`;e.ws.hass&&!e.photosPageLoading&&!e.photosPageError&&e.photosPageQueryKey!==r&&(!u||u.timer===null)&&queueMicrotask(()=>{e.currentScope==="system"&&e.currentViewId==="photos"&&e.entity.loadPhotosPage()});let g=e.photosPageData,b=g?.counts||t?.photo_library_counts||{},_=Number(b[Ve]??0),v=Number(b[rt]??0),m=Number(b[dt]??0),p=Number(b[Ct]??0),f=g?.items||[],w=g?.total??f.length,d=Math.max(1,g?.total_pages??Math.ceil(w/ct)),h=Math.min(Math.max(1,g?.page??(e.photosPage||1)),d),$=(h-1)*ct,P=e.photosSelectedIds.size,R=0;for(let c of e.photosSelectedIds){let S=e.photoKnownMetaCache.get(c);(S?Ja(S):c.startsWith("photo:"))&&(R+=1)}let k=c=>{e.photosFilterCollection=c,e.photosPage=1,e.entity.loadPhotosPage(!0)},D=c=>{e.photosSelectedIds.has(c)?e.photosSelectedIds.delete(c):e.photosSelectedIds.add(c),e.host.requestUpdate()},M=[{id:Ve,label:e.t("photos.filter_all"),count:_},{id:rt,label:e.t("photos.filter_defaults"),count:v},{id:dt,label:e.t("photos.filter_my_photos"),count:m},{id:Ct,label:e.t("photos.filter_uncategorized"),count:p}];return a`<section id="view-photos" class="stack">
    ${N({id:"card-photo-library",handoffActive:e.isHandoffTarget("card-photo-library"),title:e.t("card.photo_library"),subtitle:e.t("photos.subtitle"),headerActions:a`<button
          type="button"
          id="btn-photos-upload"
          @click=${()=>e.entity.openPhotoUploadModal()}
          class="btn ${e.photosNewCollectionOpen?"btn-secondary":"btn-primary"} btn-compact"
        >
          ${e.t("photos.upload_btn")}
        </button>
        <button
          type="button"
          id="btn-photos-import-media"
          @click=${()=>e.entity.openMediaImportModal()}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("photos.import_media_btn")}
        </button>
        <button
          type="button"
          id="btn-photos-new-collection"
          aria-expanded=${String(e.photosNewCollectionOpen)}
          aria-controls="photos-new-collection-bar"
          @click=${()=>{e.photosNewCollectionOpen=!e.photosNewCollectionOpen,e.photosNewCollectionOpen||(e.photosNewCollectionName=""),e.host.requestUpdate()}}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("photos.new_collection_btn")}
        </button>`,contentClass:"stack",body:a`${e.photosNewCollectionOpen?a`<div id="photos-new-collection-bar" class="input-action-row">
              <input
                type="text"
                id="input-new-collection-name"
                maxlength=${String(W.photo_collection_name_max_len)}
                aria-label=${e.t("photos.new_collection_btn")}
                placeholder=${e.t("photos.new_collection_placeholder")}
                .value=${K(e.photosNewCollectionName)}
                @input=${c=>{e.photosNewCollectionName=c.currentTarget.value}}
                @keydown=${c=>{vt(c)?(c.preventDefault(),e.entity.createPhotoCollection(e.photosNewCollectionName)):c.key==="Escape"&&(e.photosNewCollectionOpen=!1,e.photosNewCollectionName="",e.host.requestUpdate())}}
              />
              <button
                type="button"
                id="btn-create-collection-submit"
                ?disabled=${e.isCommandPending("create_photo_collection")}
                @click=${()=>{e.entity.createPhotoCollection(e.photosNewCollectionName)}}
                class="btn btn-primary btn-compact"
              >
                ${e.t("photos.create_collection")}
              </button>
              <button
                type="button"
                @click=${()=>{e.photosNewCollectionOpen=!1,e.photosNewCollectionName="",e.host.requestUpdate()}}
                class="btn btn-text btn-compact"
              >
                ${e.t("action.cancel")}
              </button>
            </div>`:s}

        <div id="photos-collection-strip" class="collection-strip" role="group" aria-label=${e.t("photo_edit.collections_label")}>
          ${M.map(c=>{let S=i===c.id;return a`<div class="collection-chip-wrap ${S?"active":""}">
              <button
                type="button"
                data-collection-filter=${c.id}
                aria-pressed=${S?"true":"false"}
                @click=${()=>k(c.id)}
                class="collection-chip-btn"
              >
                <span>${c.label}</span>
                <span>(${I(c.count,e.hass,0)})</span>
              </button>
            </div>`})}

          ${n.map(c=>{let S=i===c.id;return e.photosRenamingCollectionId===c.id?a`<div class="input-action-row">
                <input
                  type="text"
                  id="input-rename-collection"
                  maxlength=${String(W.photo_collection_name_max_len)}
                  aria-label=${e.t("photos.rename_collection_aria",{name:c.name})}
                  placeholder=${e.t("photos.rename_collection_placeholder")}
                  .value=${K(e.photosRenamingCollectionName)}
                  @input=${V=>{e.photosRenamingCollectionName=V.currentTarget.value}}
                  @keydown=${V=>{vt(V)?(V.preventDefault(),e.entity.renamePhotoCollection(c.id,e.photosRenamingCollectionName)):V.key==="Escape"&&(e.photosRenamingCollectionId="",e.photosRenamingCollectionName="",e.host.requestUpdate())}}
                />
                <button
                  type="button"
                  ?disabled=${e.isCommandPending(`rename_photo_collection:${c.id}`)}
                  @click=${()=>{e.entity.renamePhotoCollection(c.id,e.photosRenamingCollectionName)}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("action.save")}
                </button>
                <button
                  type="button"
                  @click=${()=>{e.photosRenamingCollectionId="",e.photosRenamingCollectionName="",e.host.requestUpdate()}}
                  class="btn btn-text btn-compact"
                >
                  ${e.t("action.cancel")}
                </button>
              </div>`:a`<div class="collection-chip-wrap ${S?"active":""}">
              <button
                type="button"
                data-collection-filter=${c.id}
                aria-pressed=${S?"true":"false"}
                @click=${()=>k(c.id)}
                class="collection-chip-btn"
              >
                <span>${c.name}</span>
                <span>(${I(c.count,e.hass,0)})</span>
              </button>
              <button
                type="button"
                aria-label=${e.t("photos.rename_collection_aria",{name:c.name})}
                @click=${()=>{e.photosRenamingCollectionId=c.id,e.photosRenamingCollectionName=c.name,e.host.requestUpdate()}}
                class="collection-chip-action"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d=${Is} /></svg>
              </button>
              <button
                type="button"
                aria-label=${e.t("photos.delete_collection_aria",{name:c.name})}
                ?disabled=${e.isCommandPending(`delete_photo_collection:${c.id}`)}
                @click=${()=>e.entity.requestDeletePhotoCollection(c.id,c.name)}
                class="collection-chip-action"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d=${xs} /></svg>
              </button>
            </div>`})}
        </div>

        <div class="photo-toolbar">
          <search class="photo-toolbar-start">
            <input
              type="search"
              id="input-photos-search"
              aria-label=${e.t("photos.search_aria")}
              placeholder=${e.t("photos.search_placeholder")}
              .value=${K(e.photosSearch)}
              @input=${c=>{Os(e,c.currentTarget.value)}}
              class="photo-search-input"
            />
          </search>
          <div class="photo-toolbar-end">
            <button
              type="button"
              id="btn-photos-toggle-select"
              aria-pressed=${String(e.photosSelectMode)}
              @click=${()=>{e.photosSelectMode=!e.photosSelectMode,e.photosSelectMode||e.photosSelectedIds.clear(),e.host.requestUpdate()}}
              class="btn btn-secondary btn-compact"
            >
              ${e.photosSelectMode?e.t("photos.done_selecting_btn"):e.t("photos.select_mode_btn")}
            </button>
          </div>
        </div>

        ${e.photosSelectMode?a`<div id="photos-bulk-bar" class="photo-bulk-bar">
              <div class="photo-toolbar-start">
                <span class="chip chip-primary">
                  ${P===1?e.t("photos.selected_count_one"):e.t("photos.selected_count_many",{count:I(P,e.hass,0)})}
                </span>
                <button
                  type="button"
                  id="btn-photos-select-page"
                  @click=${()=>{for(let c of f)e.photosSelectedIds.add(c.id);e.host.requestUpdate()}}
                  class="btn btn-text btn-compact"
                >
                  ${e.t("photos.select_all_page")}
                </button>
                ${P>0?a`<button
                      type="button"
                      id="btn-photos-clear-selection"
                      @click=${()=>{e.photosSelectedIds.clear(),e.host.requestUpdate()}}
                      class="btn btn-text btn-compact"
                    >
                      ${e.t("photos.clear_selection")}
                    </button>`:s}
              </div>

              <div class="photo-toolbar-end">
                ${n.length>0?a`<select
                        id="select-bulk-collection"
                        aria-label=${e.t("photos.bulk_collection_aria")}
                        .value=${C(e.photosBulkTargetCollectionId)}
                        @change=${c=>{e.photosBulkTargetCollectionId=c.currentTarget.value,e.host.requestUpdate()}}
                      >
                        <option value="" .selected=${C(!e.photosBulkTargetCollectionId)}>
                          ${e.t("photos.bulk_choose_collection")}
                        </option>
                        ${n.map(c=>a`<option
                            value=${c.id}
                            .selected=${C(e.photosBulkTargetCollectionId===c.id)}
                          >
                            ${c.name}
                          </option>`)}
                      </select>
                      <button
                        type="button"
                        id="btn-bulk-add-collection"
                        ?disabled=${P===0||!e.photosBulkTargetCollectionId||e.isCommandPending("bulk_update_photos")}
                        @click=${()=>{e.entity.bulkUpdatePhotos({addCollection:e.photosBulkTargetCollectionId})}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("photos.bulk_add_to_collection")}
                      </button>
                      <button
                        type="button"
                        id="btn-bulk-remove-collection"
                        ?disabled=${P===0||!e.photosBulkTargetCollectionId||e.isCommandPending("bulk_update_photos")}
                        @click=${()=>{e.entity.bulkUpdatePhotos({removeCollection:e.photosBulkTargetCollectionId})}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("photos.bulk_remove_from_collection")}
                      </button>`:s}
                <button
                  type="button"
                  id="btn-bulk-delete-photos"
                  ?disabled=${R===0}
                  aria-describedby=${P>0&&R===0?"photos-delete-defaults-hint":s}
                  @click=${()=>e.entity.requestBulkDeletePhotos()}
                  class="btn btn-danger btn-compact"
                >
                  ${e.t("photos.bulk_delete_btn")}
                </button>
              </div>
              ${P>0&&R===0?a`<span id="photos-delete-defaults-hint" class="row-description">
                    ${e.t("photos.delete_defaults_hint")}
                  </span>`:s}
            </div>`:s}

        ${e.photosPageError?a`<div role="alert" class="alert alert-error">
              <div class="alert-body"><span>${e.photosPageError}</span></div>
              <button
                type="button"
                @click=${()=>{e.entity.loadPhotosPage(!0)}}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("shell.retry")}
              </button>
            </div>`:s}

        <div id="photos-grid" class="photo-grid">
          ${e.photosPageLoading&&f.length===0?a`<p class="loading-state">${e.t("shell.loading")}</p>`:f.length===0?a`<p class="empty-state">${e.t("photos.empty_library")}</p>`:Se(f,c=>c.id,c=>{let S=e.photosSelectedIds.has(c.id),A=Ca(c),V=Ja(c),T=c.thumb_url||"",x=(c.collections||[]).map(Y=>o.get(Y)).filter(Y=>!!Y),L=()=>{e.photosSelectMode?D(c.id):e.entity.openPhotoEditModal(c)},G=A?e.t("photos.badge_dynamic"):V?c.source_kind==="media_import"?e.t("photos.badge_media"):"":e.t("photos.badge_default"),j=e.photosSelectMode?e.t("photos.select_photo_aria",{name:c.name||c.id}):e.t("photos.edit_photo_aria",{name:c.name||c.id});return a`<div
                    data-photo-id=${c.id}
                    class="photo-tile ${S?"selected":""}"
                  >
                    <button
                      type="button"
                      aria-label=${G?`${j}, ${G}`:j}
                      aria-pressed=${e.photosSelectMode?S?"true":"false":s}
                      @click=${L}
                      class="photo-tile-thumb-btn"
                    >
                      ${e.photosSelectMode?a`<span class="photo-tile-check-badge" aria-hidden="true">
                            ${S?"\u2713":""}
                          </span>`:s}
                      ${T?a`<img
                            src=${T}
                            alt=""
                            loading="lazy"
                            decoding="async"
                            width="180"
                            height="180"
                            class="photo-tile-img"
                          />`:s}
                      ${G?a`<span class="photo-tile-badge">${G}</span>`:s}
                    </button>
                    <div class="photo-tile-meta">
                      <span class="photo-tile-name">${c.name||c.id}</span>
                      ${x.length>0?a`<div class="photo-tile-sub">
                            ${x.slice(0,2).map(Y=>a`<span class="chip">${Y}</span>`)}
                            ${x.length>2?a`<span class="chip">+${x.length-2}</span>`:s}
                          </div>`:s}
                    </div>
                  </div>`})}
        </div>

        ${w>ct?a`<nav
              aria-label=${e.t("common.pagination_nav_aria")}
              class="photo-pagination"
            >
              <span class="row-description">
                ${e.t("photos.page_status",{start:I($+1,e.hass,0),end:I(Math.min($+f.length,w),e.hass,0),total:I(w,e.hass,0)})}
              </span>
              <div class="photo-toolbar-end">
                <button
                  type="button"
                  id="btn-photos-prev-page"
                  ?disabled=${h<=1||e.photosPageLoading}
                  @click=${()=>{e.photosPage=Math.max(1,h-1),e.entity.loadPhotosPage(!0)}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("photos.prev_page")}
                </button>
                <button
                  type="button"
                  id="btn-photos-next-page"
                  ?disabled=${h>=d||e.photosPageLoading}
                  @click=${()=>{e.photosPage=Math.min(d,h+1),e.entity.loadPhotosPage(!0)}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("photos.next_page")}
                </button>
              </div>
            </nav>`:s}`})}
  </section>`}function $o(e){let t=e.state,n=t?.system_config,o=t?.catalog||{},i=n?.remotes_list||[],u=n?.volume_overrides||[],l=n?.remote_groups||[],r=o.areas||[],g=ai(o),b=o.volume_targets||o.remotes||[],_=i.filter(Boolean),v=m=>{let p=(o.remotes||[]).find(f=>f.id===m);return le(p?.name,m)};return a`<section id="view-remotes">
    <div class="columns">
      <div class="column">
        ${N({title:e.t("card.remote_controls"),subtitle:e.t("remotes.controls_subtitle"),headerActions:a`<button
            type="button"
            ?disabled=${i.length>=fe.remotes_list}
            @click=${()=>e.entity.addStringListRow("remotes_list","",fe.remotes_list)}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("remotes.add_remote")}
          </button>`,body:jt({id:"remotes-list",items:i,choices:o.remotes,emptyOptionLabel:e.t("remotes.choose_remote"),emptyStateText:e.t("remotes.empty_remotes"),selectAriaLabel:e.t("remotes.remote_aria"),removeAriaLabel:e.t("remotes.remove_remote"),slotLabel:m=>m===0?e.t("remotes.slot_primary"):e.t("remotes.slot_n",{index:m+1}),onReorder:(m,p)=>e.entity.reorderStringListRows("remotes_list",m,p),onChange:(m,p)=>e.entity.updateStringListRow("remotes_list",m,p),onRemove:m=>e.entity.removeStringListRow("remotes_list",m)})})}

        ${N({id:"card-volume-overrides",title:e.t("card.volume_overrides"),subtitle:e.t("remotes.overrides_subtitle"),headerActions:a`<button
            type="button"
            ?disabled=${u.length>=W.volume_overrides_max}
            @click=${()=>e.entity.addVolumeOverrideRow()}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("remotes.add_override")}
          </button>`,body:a`<div id="volume-overrides-list" class="stack">
            ${u.length?u.map((m,p)=>a`<div class="list-row">
                    <div class="list-row-main">
                      <div class="stacked-field">
                        <span class="field-label">${e.t("remotes.when_playing_on")}</span>
                        <select
                          aria-label=${e.t("remotes.speaker_aria")}
                          .value=${C(m.speaker)}
                          @change=${f=>e.entity.updateVolumeOverrideRow(p,"speaker",f.currentTarget.value)}
                        >
                          ${it(g,m.speaker,e.t("remotes.choose_speaker"))}
                        </select>
                      </div>
                      <div class="stacked-field">
                        <span class="field-label">${e.t("remotes.change_volume_on")}</span>
                        <select
                          aria-label=${e.t("remotes.volume_target_aria")}
                          .value=${C(m.target)}
                          @change=${f=>e.entity.updateVolumeOverrideRow(p,"target",f.currentTarget.value)}
                        >
                          ${it(b,m.target,e.t("remotes.choose_volume_target"))}
                        </select>
                      </div>
                    </div>
                    ${Ee(e.t("remotes.remove_override_aria"),()=>e.entity.removeVolumeOverrideRow(p))}
                  </div>`):a`<p class="empty-state">${e.t("remotes.empty_overrides")}</p>`}
          </div>`})}
      </div>

      <div class="column">
        ${N({id:"card-remote-groups",handoffActive:e.isHandoffTarget("card-remote-groups"),title:e.t("card.remote_groups"),subtitle:e.t("remotes.groups_subtitle"),headerActions:a`<button
            type="button"
            ?disabled=${l.length>=W.remote_groups_max}
            @click=${()=>e.entity.addRemoteGroupRow()}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("remotes.add_group")}
          </button>`,body:a`<div id="remote-groups-list" class="stack">
            ${l.length?Se(l,m=>m.id,(m,p)=>{let f=Array.isArray(m.remotes)?m.remotes:[],w=f.filter(P=>_.includes(P)).concat(_.filter(P=>!f.includes(P))),d=`rg-name-${m.id}`,h=`rg-area-${m.id}`,$=!m.area_id||r.some(P=>P.id===m.area_id);return a`<div class="list-block">
                      <div class="list-row-head">
                        <div class="list-row-main">
                          <div class="stacked-field">
                            <label for=${d}>${e.t("remotes.group_name")}</label>
                            <input
                              type="text"
                              id=${d}
                              maxlength=${String(W.remote_group_name_max_len)}
                              placeholder=${e.t("remotes.group_name_placeholder")}
                              .value=${K(m.name||"")}
                              @change=${P=>e.entity.updateRemoteGroupField(m.id,"name",P.currentTarget.value)}
                            />
                          </div>
                          <div class="stacked-field">
                            <label for=${h}>${e.t("remotes.loads_in_area")}</label>
                            <select
                              id=${h}
                              aria-label=${e.t("remotes.area_aria")}
                              .value=${C(m.area_id||"")}
                              @change=${P=>e.entity.updateRemoteGroupField(m.id,"area_id",P.currentTarget.value)}
                            >
                              <option value="" .selected=${C(!m.area_id)}>
                                ${e.t("remotes.no_area_option")}
                              </option>
                              ${!$&&m.area_id?a`<option value=${m.area_id} .selected=${C(!0)} disabled>
                                    ${e.t("common.missing_suffix",{id:m.area_id})}
                                  </option>`:s}
                              ${r.map(P=>a`<option value=${P.id} .selected=${C(P.id===m.area_id)}>
                                    ${P.name}
                                  </option>`)}
                            </select>
                          </div>
                        </div>
                        ${Ee(e.t("remotes.delete_group_aria",{name:m.name||m.id}),()=>e.entity.removeRemoteGroupRow(m.id))}
                      </div>
                      <div class="stacked-field">
                        <span id=${`rg-remotes-${p}`} class="field-label">
                          ${e.t("remotes.group_remotes_label")}
                        </span>
                        <div role="group" aria-labelledby=${`rg-remotes-${p}`} class="pill-list">
                          ${w.length?w.map(P=>{let R=f.indexOf(P),k=R>=0,D=v(P),M=k?R===0?e.t("remotes.primary_badge",{name:D}):e.t("remotes.numbered_badge",{index:R+1,name:D}):e.t("remotes.add_badge",{name:D});return a`<span class="pill ${k?"enabled":""}">
                                  <button
                                    type="button"
                                    aria-pressed=${k?"true":"false"}
                                    @click=${()=>e.entity.toggleRemoteInGroup(m.id,P)}
                                    class="pill-toggle"
                                  >
                                    ${M}
                                  </button>
                                </span>`}):a`<span class="help-text">
                                ${e.t("remotes.add_remotes_first")}
                              </span>`}
                        </div>
                      </div>
                    </div>`}):a`<p class="empty-state">${e.t("remotes.empty_groups")}</p>`}
          </div>`})}
      </div>
    </div>
  </section>`}var Bs="M12,1L3,5V11C3,16.55 6.84,21.74 12,23C17.16,21.74 21,16.55 21,11V5L12,1M12,7C13.4,7 14.8,8.1 14.8,9.5V11C15.4,11 16,11.6 16,12.3V15.8C16,16.4 15.4,17 14.7,17H9.2C8.6,17 8,16.4 8,15.7V12.2C8,11.6 8.6,11 9.2,11V9.5C9.2,8.1 10.6,7 12,7M12,8.2C11.2,8.2 10.5,8.7 10.5,9.5V11H13.5V9.5C13.5,8.7 12.8,8.2 12,8.2Z",Hs="M15,13V5A3,3 0 0,0 9,5V13A5,5 0 1,0 15,13M12,4A1,1 0 0,1 13,5V8H11V5A1,1 0 0,1 12,4Z",Ns="M12,17A2,2 0 0,0 14,15C14,13.89 13.1,13 12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V10C4,8.89 4.9,8 6,8H7V6A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,3A3,3 0 0,0 9,6V8H15V6A3,3 0 0,0 12,3Z",Vs="M19,20H17V11H7V20H5V9L12,5L19,9V20M8,12H16V14H8V12M8,15H16V17H8V15M16,18V20H8V18H16Z",Fs="M12,2A10,10 0 0,1 22,12A10,10 0 0,1 12,22A10,10 0 0,1 2,12A10,10 0 0,1 12,2M12,4A8,8 0 0,0 4,12C4,13.38 4.35,14.68 4.97,15.81L18.81,7.82C17.34,5.53 14.84,4 12,4M19.56,9.5L5.72,17.5C7.19,19.62 9.45,21 12,21A8,8 0 0,0 20,13C20,11.75 19.84,10.58 19.56,9.5M12,11A2,2 0 0,1 14,13A2,2 0 0,1 12,15A2,2 0 0,1 10,13A2,2 0 0,1 12,11Z",Gs="M12,8H4A2,2 0 0,0 2,10V14A2,2 0 0,0 4,16H5V20A1,1 0 0,0 6,21H8A1,1 0 0,0 9,20V16H12L17,20V4L12,8M21.5,12C21.5,13.71 20.54,15.26 19,16V8C20.53,8.75 21.5,10.3 21.5,12Z",wo="M20,2H4A2,2 0 0,0 2,4V22L6,18H20A2,2 0 0,0 22,16V4A2,2 0 0,0 20,2M6,9H18V11H6M14,14H6V12H14M18,8H6V6H18";function _n(e,t){let n=new Map;return e.map(o=>{let i=o?`${t}:${o}`:`${t}:__empty__`,u=(n.get(i)||0)+1;return n.set(i,u),u===1?i:`${i}#${u}`})}function Rt(e,t){let n=String(t||"").trim();if(!(!n||!e))return e.find(o=>o.id===n)}function So(e,t){switch(t){case"scene":return e.t("shared.area_domain_scene");case"light":return e.t("shared.area_domain_light");case"cover":return e.t("shared.area_domain_cover");case"fan":return e.t("shared.area_domain_fan");case"switch":case"input_boolean":return e.t("shared.area_domain_switch");case"climate":return e.t("shared.area_domain_climate");case"media_player":return e.t("shared.area_domain_media_player");default:return t}}function ko(e){let t=e.state,n=t?.system_config,o=t?.catalog||{},i=n?.camera_entities||[],u=n?.calendar_entities||[],l=(n?.custom_colors||[]).filter(p=>$e(p.hex)),r=n?.doorbell_noise_reduction||"strong",g=[{value:"strong",label:e.t("shared.filter_strong")},{value:"light",label:e.t("shared.filter_light")},{value:"off",label:e.t("shared.filter_off")}],b=[{key:"weather_entity",label:e.t("shared.weather_label"),choices:o.weathers}],_={key:"broadcast_speakers",title:e.t("shared.broadcast_speakers"),addLabel:e.t("shared.add_speaker"),emptyPlaceholder:e.t("shared.choose_speaker"),selectAriaLabel:e.t("shared.speaker_aria"),removeAriaLabel:e.t("shared.remove_speaker"),icon:Gs,maxItems:fe.broadcast_speakers,items:n?.broadcast_speakers||[],choices:o.ma_speakers},v=[{key:"alarm_entities",title:e.t("shared.security_alarms"),addLabel:e.t("shared.add_alarm"),emptyPlaceholder:e.t("shared.choose_alarm"),selectAriaLabel:e.t("shared.alarm_aria"),removeAriaLabel:e.t("shared.remove_alarm"),icon:Bs,maxItems:fe.alarm_entities,items:n?.alarm_entities||[],choices:o.alarms},{key:"thermostat_entities",title:e.t("shared.thermostat_zones"),addLabel:e.t("shared.add_zone"),emptyPlaceholder:e.t("shared.choose_thermostat"),selectAriaLabel:e.t("shared.thermostat_aria"),removeAriaLabel:e.t("shared.remove_thermostat"),icon:Hs,maxItems:fe.thermostat_entities,items:n?.thermostat_entities||[],choices:o.climates},{key:"lock_entities",title:e.t("shared.door_locks"),addLabel:e.t("shared.add_lock"),emptyPlaceholder:e.t("shared.choose_lock"),selectAriaLabel:e.t("shared.lock_aria"),removeAriaLabel:e.t("shared.remove_lock"),icon:Ns,maxItems:fe.lock_entities,items:n?.lock_entities||[],choices:o.locks},{key:"garage_entities",title:e.t("shared.garage_doors"),addLabel:e.t("shared.add_garage"),emptyPlaceholder:e.t("shared.choose_garage"),selectAriaLabel:e.t("shared.garage_aria"),removeAriaLabel:e.t("shared.remove_garage"),icon:Vs,maxItems:fe.garage_entities,items:n?.garage_entities||[],choices:o.garages},{key:"vacuum_entities",title:e.t("shared.robot_vacuums"),addLabel:e.t("shared.add_vacuum"),emptyPlaceholder:e.t("shared.choose_vacuum"),selectAriaLabel:e.t("shared.vacuum_aria"),removeAriaLabel:e.t("shared.remove_vacuum"),icon:Fs,maxItems:fe.vacuum_entities,items:n?.vacuum_entities||[],choices:o.vacuums}],m=p=>{let f=p.items.filter(w=>!!String(w||"").trim()).length;return a`<div id="hub-domain-${p.key}" class="hub-domain-box">
      <div class="hub-domain-head">
        <span class="hub-domain-title">
          ${ve(p.icon)}
          <span>${p.title}</span>
          ${f>0?a`<span class="chip chip-primary">
                ${I(f,e.hass,0)}
              </span>`:a`<span class="hub-domain-empty">
                ${e.t("common.none_configured")}
              </span>`}
        </span>
        <button
          type="button"
          ?disabled=${p.items.length>=p.maxItems}
          @click=${()=>e.entity.addStringListRow(p.key,"",p.maxItems)}
          class="btn btn-secondary btn-compact"
        >
          ${p.addLabel}
        </button>
      </div>
      ${p.items.length?(()=>{let w=_n(p.items,"ent");return ot({id:`hub-list-${p.key}`,ariaLabel:p.title,items:p.items,overlay:e.localeOverlay,getKey:(d,h)=>w[h]??`ent:${h}`,getLabel:(d,h)=>Rt(p.choices,d)?.name||d||`${p.selectAriaLabel} ${h+1}`,onReorder:(d,h)=>e.entity.reorderStringListRows(p.key,d,h),renderContent:(d,h)=>{let $=Rt(p.choices,d);return a`<div class="hub-slot-row">
                  <select
                    aria-label=${p.selectAriaLabel}
                    .value=${C(d)}
                    @change=${P=>e.entity.updateStringListRow(p.key,h,P.currentTarget.value)}
                  >
                    ${it(p.choices,d,p.emptyPlaceholder)}
                  </select>
                  ${$?.area_name?a`<span class="hub-slot-meta">
                        <span class="chip">${$.area_name}</span>
                      </span>`:s}
                </div>`},renderActions:(d,h)=>Ee(p.removeAriaLabel,()=>e.entity.removeStringListRow(p.key,h))})})():s}
    </div>`};return a`<section id="view-shared_entities">
    <div class="columns">
      <div class="column">
        ${N({id:"card-whole-home",handoffActive:e.isHandoffTarget("card-whole-home"),title:e.t("card.home_hub_weather"),subtitle:e.t("shared.home_hub_subtitle"),contentClass:"stack",body:a`<div class="settings-list">
              ${b.map(p=>{let f=String(n?.[p.key]||""),w=`cfg-${p.key}`;return H({label:p.label,forId:w,control:a`<select
                    id=${w}
                    .value=${C(f)}
                    @change=${d=>e.entity.stageSystemSetting(p.key,d.currentTarget.value,w)}
                  >
                    ${it(p.choices,f,e.t("common.none_option"))}
                  </select>`})})}
            </div>

            ${v.map(m)}`})}

        ${N({id:"card-voice-broadcasts",handoffActive:e.isHandoffTarget("card-voice-broadcasts"),title:e.t("card.voice_broadcasts"),subtitle:e.t("shared.voice_broadcasts_subtitle"),contentClass:"stack",body:a`<div class="settings-list">
              ${(()=>{let p=String(n?.tts_entity||"");return H({label:e.t("shared.tts_engine_label"),description:e.t("shared.tts_engine_desc"),forId:"cfg-tts_entity",control:a`<select
                    id="cfg-tts_entity"
                    .value=${C(p)}
                    @change=${f=>e.entity.stageSystemSetting("tts_entity",f.currentTarget.value,"cfg-tts_entity")}
                  >
                    ${it(o.tts_engines,p,e.t("shared.tts_engine_auto"))}
                  </select>`})})()}
            </div>

            ${m(_)}

            ${(()=>{let p=n?.broadcast_phrases||[],f=p.filter(w=>!!String(w||"").trim()).length;return a`<div id="hub-domain-broadcast_phrases" class="hub-domain-box">
                <div class="hub-domain-head">
                  <span class="hub-domain-title">
                    ${ve(wo)}
                    <span>${e.t("shared.broadcast_phrases")}</span>
                    ${f>0?a`<span class="chip chip-primary">
                          ${I(f,e.hass,0)}
                        </span>`:a`<span class="hub-domain-empty">
                          ${e.t("common.none_configured")}
                        </span>`}
                  </span>
                  <button
                    type="button"
                    ?disabled=${p.length>=fe.broadcast_phrases}
                    @click=${()=>e.entity.addStringListRow("broadcast_phrases","",fe.broadcast_phrases)}
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("shared.add_phrase")}
                  </button>
                </div>
                ${p.length?(()=>{let w=_n(p,"phrase");return ot({id:"hub-list-broadcast_phrases",ariaLabel:e.t("shared.broadcast_phrases"),items:p,overlay:e.localeOverlay,getKey:(d,h)=>w[h]??`phrase:${h}`,getLabel:(d,h)=>d||`${e.t("shared.phrase_aria")} ${h+1}`,onReorder:(d,h)=>e.entity.reorderStringListRows("broadcast_phrases",d,h),renderContent:(d,h)=>a`<div class="hub-slot-row">
                          <input
                            type="text"
                            maxlength=${String(te.broadcast_phrase_max_bytes)}
                            aria-label=${`${e.t("shared.phrase_aria")} ${h+1}`}
                            placeholder=${e.t("shared.phrase_placeholder")}
                            .value=${K(d)}
                            @change=${$=>e.entity.updateStringListRow("broadcast_phrases",h,$.currentTarget.value)}
                          />
                        </div>`,renderActions:(d,h)=>Ee(e.t("shared.remove_phrase"),()=>e.entity.removeStringListRow("broadcast_phrases",h))})})():s}
              </div>`})()}`})}

        ${N({id:"card-calendars",handoffActive:e.isHandoffTarget("card-calendars"),title:e.t("card.calendars"),subtitle:e.t("shared.calendars_subtitle"),headerActions:a`<button
            type="button"
            ?disabled=${u.length>=fe.calendar_entities}
            @click=${()=>e.entity.addStringListRow("calendar_entities","",fe.calendar_entities)}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("shared.add_calendar")}
          </button>`,body:jt({id:"calendars-list",items:u,choices:o.calendars,emptyOptionLabel:e.t("shared.choose_calendar"),emptyStateText:e.t("shared.empty_calendars"),selectAriaLabel:e.t("shared.calendar_aria"),removeAriaLabel:e.t("shared.remove_calendar"),onReorder:(p,f)=>e.entity.reorderStringListRows("calendar_entities",p,f),onChange:(p,f)=>e.entity.updateStringListRow("calendar_entities",p,f),onRemove:p=>e.entity.removeStringListRow("calendar_entities",p)})})}
      </div>

      <div class="column">
        ${N({id:"card-cameras-doorbell",handoffActive:e.isHandoffTarget("card-cameras-doorbell"),title:e.t("card.cameras_doorbell"),subtitle:e.t("shared.cameras_subtitle"),headerActions:a`<button
            type="button"
            ?disabled=${i.length>=fe.camera_entities}
            @click=${()=>e.entity.addStringListRow("camera_entities","",fe.camera_entities)}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("shared.add_camera")}
          </button>`,contentClass:"stack",body:a`<div class="settings-list">
              ${ee({id:"cfg-doorbell_noise_reduction",label:e.t("shared.doorbell_filter_label"),description:e.t("shared.doorbell_filter_desc"),value:r,rawOptions:g,onChange:p=>e.entity.stageSystemSetting("doorbell_noise_reduction",p,"cfg-doorbell_noise_reduction")})}
            </div>

            ${jt({id:"cameras-list",items:i,choices:o.cameras,emptyOptionLabel:e.t("shared.choose_camera"),emptyStateText:e.t("shared.empty_cameras"),selectAriaLabel:e.t("shared.camera_aria"),removeAriaLabel:e.t("shared.remove_camera"),stacked:!0,slotLabel:p=>p===0?e.t("shared.camera_slot_primary"):e.t("shared.camera_slot_n",{index:p+1}),slotMeta:(p,f)=>{let w=Qt(e,p),d=w.meta,h=[];w.label&&h.push(a`<span class="chip chip-primary">
                      ${e.t("shared.cam_cap_label",{label:w.label})}
                    </span>`);let $=String(d?.stream_kind||"").trim().toLowerCase();if($==="rtsp"?h.push(a`<span class="chip">${e.t("shared.cam_cap_rtsp")}</span>`):$==="mjpeg"?h.push(a`<span class="chip">${e.t("shared.cam_cap_mjpeg")}</span>`):$==="snapshot"&&h.push(a`<span class="chip">${e.t("shared.cam_cap_snapshot")}</span>`),d?.is_doorbell&&h.push(a`<span class="chip chip-primary">${e.t("shared.cam_cap_doorbell")}</span>`),w.showListen&&h.push(a`<span class="chip">${e.t("shared.cam_cap_listen")}</span>`),w.showTalk&&h.push(a`<span class="chip">${e.t("shared.cam_cap_talk")}</span>`),w.showReply&&h.push(a`<span class="chip">${e.t("shared.cam_cap_reply")}</span>`),w.unlockEntity){let R=Rt(o.locks,w.unlockEntity)||Rt(o.garages,w.unlockEntity),k=le(R?.name,w.unlockEntity);h.push(a`<span class="chip">
                      ${e.t("shared.cam_cap_unlock",{entity:k})}
                    </span>`)}let P=f===0?a`<span class="help-text">${e.t("shared.camera_primary_hint")}</span>`:s;return h.length===0&&P===s?s:a`${h.length>0?a`<span class="hub-slot-meta">${h}</span>`:s}${P}`},extraActions:p=>{let f=p?Qt(e,p):null,w=p?Rt(o.cameras,p):void 0,d=f?.label||le(w?.name,p);return a`<button
                    type="button"
                    ?disabled=${!p}
                    aria-label=${d?e.t("action.configure_item",{item:d}):s}
                    @click=${()=>fi(e,p)}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("action.configure")}
                  </button>
                  <button
                    type="button"
                    ?disabled=${!p}
                    aria-label=${d?e.t("shared.preview_camera_aria",{camera:d}):s}
                    @click=${()=>{e.entity.previewCamera(p)}}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("shared.preview")}
                  </button>`},onReorder:(p,f)=>e.entity.reorderStringListRows("camera_entities",p,f),onChange:(p,f)=>e.entity.updateStringListRow("camera_entities",p,f),onRemove:p=>e.entity.removeStringListRow("camera_entities",p)})}

            ${(()=>{let p=n?.doorbell_reply_phrases||[],f=p.filter(w=>!!String(w||"").trim()).length;return a`<div id="hub-domain-doorbell_reply_phrases" class="hub-domain-box">
                <div class="hub-domain-head">
                  <span class="hub-domain-title">
                    ${ve(wo)}
                    <span>${e.t("shared.doorbell_reply_phrases")}</span>
                    ${f>0?a`<span class="chip chip-primary">
                          ${I(f,e.hass,0)}
                        </span>`:a`<span class="hub-domain-empty">
                          ${e.t("common.none_configured")}
                        </span>`}
                  </span>
                  <button
                    type="button"
                    ?disabled=${p.length>=fe.doorbell_reply_phrases}
                    @click=${()=>e.entity.addStringListRow("doorbell_reply_phrases","",fe.doorbell_reply_phrases)}
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("shared.add_phrase")}
                  </button>
                </div>
                ${p.length?(()=>{let w=_n(p,"reply");return ot({id:"hub-list-doorbell_reply_phrases",ariaLabel:e.t("shared.doorbell_reply_phrases"),items:p,overlay:e.localeOverlay,getKey:(d,h)=>w[h]??`reply:${h}`,getLabel:(d,h)=>d||`${e.t("shared.doorbell_reply_aria")} ${h+1}`,onReorder:(d,h)=>e.entity.reorderStringListRows("doorbell_reply_phrases",d,h),renderContent:(d,h)=>a`<div class="hub-slot-row">
                          <input
                            type="text"
                            maxlength=${String(te.doorbell_reply_phrase_max_bytes)}
                            aria-label=${`${e.t("shared.doorbell_reply_aria")} ${h+1}`}
                            placeholder=${e.t("shared.doorbell_reply_placeholder")}
                            .value=${K(d)}
                            @change=${$=>e.entity.updateStringListRow("doorbell_reply_phrases",h,$.currentTarget.value)}
                          />
                        </div>`,renderActions:(d,h)=>Ee(e.t("shared.remove_doorbell_phrase"),()=>e.entity.removeStringListRow("doorbell_reply_phrases",h))})})():s}
              </div>`})()}

            ${e.cameraPreviewUrl?(()=>{let p=e.activeCameraPreviewEntity,f=p?Qt(e,p):null,w=p?Rt(o.cameras,p):void 0,d=f?.label||le(w?.name,p);return a`<div id="cam-preview-box" class="cam-preview">
                    <div class="input-action-row">
                      <span class="field-label">
                        ${e.t("shared.preview_heading",{entity:d})}
                      </span>
                      <button
                        type="button"
                        @click=${()=>{e.entity.previewCamera(p,!0)}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("action.refresh")}
                      </button>
                      <button
                        type="button"
                        @click=${()=>e.entity.closeCameraPreview()}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("action.close")}
                      </button>
                    </div>
                    <img
                      id="cam-preview-img"
                      src=${e.cameraPreviewUrl}
                      alt=${e.t("shared.camera_preview_alt")}
                    />
                  </div>`})():s}`,footerActions:a`<button
            type="button"
            id="btn-shared-test-door-speaker"
            @click=${()=>e.openSystemSection("system_tools","card-doorbell-intercom-audio")}
            class="btn btn-text"
          >
            ${e.t("shared.test_door_speaker_link")}
          </button>`})}

        ${(()=>{let p=n?.area_pinned_entities||{},f=o.area_entities||{},w=(o.areas||[]).filter(M=>{let c=f[M.id],S=p[M.id];return c&&c.length>0||S&&S.length>0}),d=w.some(M=>M.id===e.selectedPinnedAreaId)?e.selectedPinnedAreaId:w[0]?.id||"",h=d?f[d]||[]:[],$=new Map(h.map(M=>[M.id,M])),P=d?p[d]||[]:[],R=new Set(P),k=h.filter(M=>!R.has(M.id)),D=k.some(M=>M.id===e.pendingPinnedAreaEntityId)?e.pendingPinnedAreaEntityId:"";return N({id:"card-area-pinned",handoffActive:e.isHandoffTarget("card-area-pinned"),title:e.t("card.area_pinned"),subtitle:e.t("shared.area_pinned_subtitle"),contentClass:"stack",body:w.length?a`<div class="settings-list">
                    ${H({label:e.t("shared.area_pinned_area_label"),forId:"sys-area-pinned-select",control:a`<select
                        id="sys-area-pinned-select"
                        aria-label=${e.t("shared.area_pinned_select_aria")}
                        .value=${C(d)}
                        @change=${M=>{e.selectedPinnedAreaId=M.currentTarget.value,e.pendingPinnedAreaEntityId="",e.host.requestUpdate()}}
                      >
                        ${w.map(M=>{let c=(p[M.id]||[]).length,S=c>0?e.t("shared.area_pinned_count",{name:M.name,count:I(c,e.hass,0)}):M.name;return a`<option
                            value=${M.id}
                            .selected=${C(M.id===d)}
                          >
                            ${S}
                          </option>`})}
                      </select>`})}
                  </div>
                  ${P.length?ot({id:"sys-area-pinned-list",ariaLabel:e.t("card.area_pinned"),items:P,overlay:e.localeOverlay,getKey:M=>`area-pin:${d}:${M}`,getLabel:M=>$.get(M)?.name||M,onReorder:(M,c)=>e.entity.reorderAreaPinnedEntities(d,M,c),renderContent:M=>{let c=$.get(M),S=c?.domain||M.split(".",1)[0]||"";return a`<div class="hub-slot-row">
                            <span>${c?.name||M}</span>
                            ${S?a`<span class="hub-slot-meta">
                                  <span class="chip">${So(e,S)}</span>
                                </span>`:s}
                          </div>`},renderActions:(M,c)=>Ee(e.t("shared.area_pinned_remove_aria",{name:$.get(M)?.name||M}),()=>e.entity.removeAreaPinnedEntity(d,c))}):a`<p class="empty-state">${e.t("shared.area_pinned_empty")}</p>`}
                  ${k.length>0&&P.length<W.area_pinned_entities_max?a`<div class="input-action-row">
                        <select
                          id="sys-area-pinned-add"
                          aria-label=${e.t("shared.area_pinned_add_aria")}
                          .value=${C(D)}
                          @change=${M=>{e.pendingPinnedAreaEntityId=M.currentTarget.value,e.host.requestUpdate()}}
                        >
                          <option value="" .selected=${C(D==="")}>
                            ${e.t("shared.area_pinned_add_placeholder")}
                          </option>
                          ${k.map(M=>a`<option
                              value=${M.id}
                              .selected=${C(M.id===D)}
                            >
                              ${`${M.name} (${So(e,M.domain)})`}
                            </option>`)}
                        </select>
                        <button
                          type="button"
                          id="btn-area-pinned-add"
                          class="btn btn-secondary btn-compact"
                          ?disabled=${!D}
                          @click=${()=>{d&&D&&e.entity.addAreaPinnedEntity(d,D)}}
                        >
                          ${e.t("shared.area_pinned_add_btn")}
                        </button>
                      </div>`:s}`:a`<p class="empty-state">${e.t("shared.area_pinned_no_areas")}</p>`})})()}

        ${N({id:"card-custom-colors",handoffActive:e.isHandoffTarget("card-custom-colors"),title:e.t("card.custom_colors"),subtitle:e.t("shared.colors_subtitle"),headerActions:a`<button
            type="button"
            ?disabled=${l.length>=W.custom_colors_max}
            @click=${()=>e.tools.openColorWheelModal("system")}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("shared.add_color")}
          </button>`,contentClass:"settings-list",body:a`<div id="sys-custom-colors-list" class="settings-list">
            ${l.length?l.map(p=>{let f=p.hex.toUpperCase(),w=`--swatch-color:${f}`;return H({descId:`custom-color-desc-${f}`,labelHtml:a`<span class="row-label">
                      <span class="swatch" style=${w} aria-hidden="true"></span>
                      ${p.name||f}
                    </span>`,description:a`<code>${f}</code>`,control:Ee(e.t("shared.delete_color_aria",{name:p.name||f}),()=>e.entity.deleteCustomColor(f))})}):a`<p class="empty-state">${e.t("shared.empty_colors")}</p>`}
          </div>`})}
      </div>
    </div>
  </section>`}var Ws="https://github.com/slampton/ha-latter",Ks="https://github.com/slampton/ha-latter/issues";function Co(e){let t=e.state,n=t?.system_devices||[],o=n.filter(L=>L.kind!=="ble_tag"),i=n.length-o.length,l=(t?.system_config?.camera_entities||[]).map(L=>String(L||"").trim()).filter(Boolean)[0]||"",r=t?.system_config?.camera_configs||{},g=l?(t?.catalog?.cameras||[]).find(L=>L.id===l):void 0,b=l?String(r[l]?.label||"").trim()||le(g?.name,l):"",_=e.can("intercom.test"),v=e.can("logs.read"),m=e.can("backup.manage"),p=e.can("security.admin"),f=!!(_&&l&&o.length>0),w=l?o.length?e.t("tools_sys.doorbell_desc_ready",{camera:b}):e.t("tools_sys.doorbell_desc_no_dev"):e.t("tools_sys.doorbell_desc_no_cam"),d=e.fieldErrors["ann-title"]||"",h=e.fieldErrors["ann-message"]||"",$=e.fieldErrors["sys-security-pin-input"]||"",P=e.hasSystemSecurityPin,R=e.announceMode==="broadcast",k=o,D=R&&e.announceTarget!=="all"&&e.announceTarget!=="occupied_areas"?"all":e.announceTarget,M=L=>{e.announceMode=L,L==="broadcast"&&e.announceTarget!=="all"&&e.announceTarget!=="occupied_areas"&&(e.announceTarget="all"),e.host.requestUpdate()},c=t?.system_info,S=c?.ha_version||e.hass?.config?.version||e.t("common.unknown"),A=c?.integration_version||t?.version||"",V=A?`v${A}`:e.t("common.unknown"),T=c?.supported_protocol_rev?c.min_protocol_rev&&c.min_protocol_rev!==c.supported_protocol_rev?`v${c.min_protocol_rev}\u2013v${c.supported_protocol_rev}`:`v${c.supported_protocol_rev}`:e.t("common.unknown"),x=`rev ${String(c?.studio_rev??92)}`;return a`<section id="view-system_tools">
    <div class="columns">
      <div class="column">
        ${N({id:"card-notifications-announcements",title:e.t("card.notifications_announcements"),subtitle:e.t("tools_sys.announce_subtitle"),contentClass:"stack",body:a`<div
              role="radiogroup"
              aria-label=${e.t("tools_sys.announce_mode_aria")}
              @keydown=${L=>ka(L,["notify","broadcast"],e.announceMode,M,G=>`[data-mode="${G}"]`)}
              class="segmented"
            >
              <button
                type="button"
                data-mode="notify"
                tabindex=${R?"-1":"0"}
                aria-checked=${String(!R)}
                @click=${()=>M("notify")}
                role="radio"
              >
                ${e.t("tools_sys.screen_notification")}
              </button>
              <button
                type="button"
                data-mode="broadcast"
                tabindex=${R?"0":"-1"}
                aria-checked=${String(R)}
                @click=${()=>M("broadcast")}
                role="radio"
              >
                ${e.t("tools_sys.voice_broadcast")}
              </button>
            </div>

            <div class="stacked-field">
              <label for="ann-target">${e.t("tools_sys.target_label")}</label>
              <select
                id="ann-target"
                .value=${C(D)}
                @change=${L=>{e.announceTarget=L.currentTarget.value||"all",e.host.requestUpdate()}}
              >
                <option value="all" .selected=${C(D==="all")}>
                  ${R?e.t("tools_sys.all_broadcast_speakers"):e.t("tools_sys.all_displays")}
                </option>
                <option
                  value="occupied_areas"
                  .selected=${C(D==="occupied_areas")}
                >
                  ${e.t("tools_sys.occupied_areas_only")}
                </option>
                ${R?s:k.map(L=>a`<option
                          value=${L.device_slug}
                          .selected=${C(D===L.device_slug)}
                        >
                          ${e.t("tools_sys.device_prefix",{title:L.title})}
                        </option>`)}
              </select>
            </div>

            ${R?s:a`<div class="stacked-field">
                    <label for="ann-title">${e.t("tools_sys.notification_title")}</label>
                    <input
                      type="text"
                      id="ann-title"
                      maxlength=${String(W.announce_title_max_len)}
                      aria-invalid=${d?"true":s}
                      aria-describedby=${d?"ann-title-error":s}
                      placeholder=${e.t("tools_sys.notification_title_placeholder")}
                      .value=${K(e.announceTitle)}
                      @input=${L=>{e.fieldErrors["ann-title"]&&e.clearFieldError("ann-title"),e.announceTitle=L.currentTarget.value}}
                    />
                    ${d?a`<span id="ann-title-error" class="field-error-text">${d}</span>`:s}
                  </div>
                  <div class="list-row-main">
                    <div class="stacked-field">
                      <label for="ann-priority">${e.t("tools_sys.priority")}</label>
                      <select
                        id="ann-priority"
                        .value=${C(e.announcePriority)}
                        @change=${L=>{e.announcePriority=L.currentTarget.value}}
                      >
                        <option value="normal" .selected=${C(e.announcePriority==="normal")}>
                          ${e.t("tools_sys.priority_normal")}
                        </option>
                        <option value="warning" .selected=${C(e.announcePriority==="warning")}>
                          ${e.t("tools_sys.priority_warning")}
                        </option>
                        <option value="critical" .selected=${C(e.announcePriority==="critical")}>
                          ${e.t("tools_sys.priority_critical")}
                        </option>
                      </select>
                    </div>
                    <label class="inline-switch">
                      <input
                        type="checkbox"
                        role="switch"
                        .checked=${C(e.announceIncludeCamera)}
                        @change=${L=>{e.announceIncludeCamera=L.currentTarget.checked}}
                        class="switch"
                      />
                      <span>${e.t("tools_sys.include_camera")}</span>
                    </label>
                  </div>`}

            <div class="stacked-field">
              <label for="ann-message">${e.t("tools_sys.message")}</label>
              <textarea
                id="ann-message"
                rows="3"
                maxlength=${String(W.announce_message_max_len)}
                aria-invalid=${h?"true":s}
                aria-describedby=${h?"ann-message-error":s}
                placeholder=${e.t("tools_sys.message_placeholder")}
                .value=${K(e.announceMessage)}
                @input=${L=>{e.fieldErrors["ann-message"]&&e.clearFieldError("ann-message"),e.announceMessage=L.currentTarget.value}}
              ></textarea>
              ${h?a`<span id="ann-message-error" class="field-error-text">${h}</span>`:s}
            </div>

            <div class="input-action-row">
              <button
                type="button"
                id="btn-send-announcement"
                ?disabled=${!_||e.isCommandPending("send_announcement")}
                @click=${()=>{e.tools.sendAnnouncement()}}
                class="btn btn-primary"
              >
                ${e.t("tools_sys.send_now")}
              </button>
              ${R?a`<button
                    type="button"
                    id="btn-configure-broadcast-speakers"
                    @click=${()=>e.openSystemSection("shared_entities","card-voice-broadcasts")}
                    class="btn btn-text"
                  >
                    ${e.t("tools_sys.configure_broadcast_speakers")}
                  </button>`:s}
            </div>`})}

        ${N({id:"card-doorbell-intercom-audio",handoffActive:e.isHandoffTarget("card-doorbell-intercom-audio"),title:e.t("card.doorbell_intercom_audio"),subtitle:e.t("tools_sys.doorbell_subtitle"),contentClass:"settings-list",body:a`${H({label:e.t("tools_sys.source_device"),forId:"doorbell-test-device",description:e.t("tools_sys.source_device_desc"),control:a`<select
                id="doorbell-test-device"
                ?disabled=${!f}
                .value=${C(e.doorbellTestSubentryId)}
                @change=${L=>{e.doorbellTestSubentryId=L.currentTarget.value,e.host.requestUpdate()}}
              >
                ${o.length?o.map(L=>a`<option
                          value=${L.subentry_id}
                          .selected=${C(L.subentry_id===e.doorbellTestSubentryId)}
                        >
                          ${L.title}
                        </option>`):a`<option value="" .selected=${C(!e.doorbellTestSubentryId)}>
                      ${e.t("tools_sys.no_latter_devices")}
                    </option>`}
              </select>`})}
            ${H({id:"row-doorbell-test-reply",label:e.t("tools_sys.test_door_reply"),forId:"doorbell-test-reply",description:w,stacked:!0,control:a`<div class="input-action-row">
                <input
                  type="text"
                  id="doorbell-test-reply"
                  maxlength=${String(W.doorbell_test_reply_max_len)}
                  placeholder=${e.t("tools_sys.doorbell_reply_placeholder")}
                  ?disabled=${!f}
                  .value=${K(e.doorbellTestReply)}
                  @input=${L=>{e.doorbellTestReply=L.currentTarget.value}}
                />
                <button
                  type="button"
                  id="btn-play-door-speaker"
                  ?disabled=${!f||e.isCommandPending("test_doorbell_speaker")}
                  @click=${()=>{e.entity.testDoorbellSpeaker()}}
                  class="btn btn-primary btn-compact"
                >
                  ${e.t("tools_sys.play_door_speaker")}
                </button>
                ${l?s:a`<button
                      type="button"
                      @click=${()=>e.openSystemSection("shared_entities","card-cameras-doorbell")}
                      class="btn btn-text btn-compact"
                    >
                      ${e.t("action.open_shared_entities")}
                    </button>`}
              </div>`})}`})}

        ${v?a`<details
          id="card-system-logs"
          ?open=${e.logsOpen}
          @toggle=${L=>{e.tools.onToggleLogsDetails(L.currentTarget.open),e.host.requestUpdate()}}
          class="card"
        >
          <summary class="card-header">
            <span class="card-heading">
              <span class="card-title">${e.t("card.system_device_logs")}</span>
            </span>
          </summary>
          ${e.logsOpen?a`<div class="card-content stack">
                <div class="input-action-row">
                  <select
                    aria-label=${e.t("tools_sys.logs_filter_aria")}
                    .value=${C(e.logFilter)}
                    @change=${L=>{e.logFilter=L.currentTarget.value||"all",e.host.requestUpdate()}}
                  >
                    <option value="all" .selected=${C(e.logFilter==="all")}>
                      ${e.t("tools_sys.logs_all")}
                    </option>
                    <option value="latter" .selected=${C(e.logFilter==="latter")}>
                      ${e.t("tools_sys.logs_studio")}
                    </option>
                    <option value="errors" .selected=${C(e.logFilter==="errors")}>
                      ${e.t("tools_sys.logs_errors")}
                    </option>
                    ${n.map(L=>a`<option
                          value=${`device:${L.device_slug}`}
                          .selected=${C(e.logFilter===`device:${L.device_slug}`)}
                        >
                          ${e.t("tools_sys.device_prefix",{title:L.title})}
                        </option>`)}
                  </select>
                  <button
                    type="button"
                    @click=${()=>{e.refreshLogsOnly()}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("tools_sys.refresh_logs")}
                  </button>
                  <button
                    type="button"
                    @click=${()=>{e.tools.copyLogsToClipboard()}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("tools_sys.copy_logs")}
                  </button>
                  <button
                    type="button"
                    id="btn-clear-internal-logs"
                    ?disabled=${!p}
                    @click=${()=>{e.tools.clearInternalLogs()}}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("tools_sys.clear_logs")}
                  </button>
                  <button
                    type="button"
                    @click=${()=>e.openHaPage("/config/logs")}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("action.open_ha_logs")}
                  </button>
                </div>
                <pre
                  tabindex="0"
                  role="region"
                  aria-label=${e.t("tools_sys.logs_output_aria")}
                  class="log-output"
                >${e.tools.formatVisibleLogs()}</pre>
              </div>`:s}
        </details>`:s}
      </div>

      <div class="column">
        ${N({id:"card-backup-restore",handoffActive:e.isHandoffTarget("card-backup-restore"),title:e.t("card.backup_restore"),subtitle:e.t("tools_sys.backup_subtitle"),contentClass:"stack",body:a`<div class="stacked-field">
              <label for="bkp-scope-select">${e.t("tools_sys.export_scope")}</label>
              <div class="input-action-row">
                <select
                  id="bkp-scope-select"
                  .value=${C(e.backupExportScope)}
                  @change=${L=>{e.backupExportScope=L.currentTarget.value,e.host.requestUpdate()}}
                >
                  <option value="system" .selected=${C(e.backupExportScope==="system")}>
                    ${e.t("tools_sys.entire_system")}
                  </option>
                  ${n.map(L=>a`<option
                        value=${`device:${L.subentry_id}`}
                        .selected=${C(e.backupExportScope===`device:${L.subentry_id}`)}
                      >
                        ${e.t("tools_sys.device_prefix",{title:L.title})}
                      </option>`)}
                </select>
                <button
                  type="button"
                  id="btn-download-backup"
                  ?disabled=${!m}
                  @click=${()=>{e.tools.exportBackup()}}
                  class="btn btn-secondary"
                >
                  ${e.t("action.download_backup")}
                </button>
              </div>
            </div>

            <div class="stacked-field">
              <label for="input-restore-backup">${e.t("tools_sys.restore_from_backup")}</label>
              <input
                type="file"
                id="input-restore-backup"
                accept=".json,application/json"
                @change=${L=>{let G=L.currentTarget;e.selectedBackupFile=G.files&&G.files[0]?G.files[0]:null,e.host.requestUpdate()}}
              />
            </div>

            <div class="stacked-field">
              <label for="bkp-restore-device">${e.t("tools_sys.target_device_restore")}</label>
              <select
                id="bkp-restore-device"
                .value=${C(e.backupRestoreSubentryId)}
                @change=${L=>{e.backupRestoreSubentryId=L.currentTarget.value,e.host.requestUpdate()}}
              >
                <option value="" .selected=${C(!e.backupRestoreSubentryId)}>
                  ${e.t("tools_sys.auto_system_backup")}
                </option>
                ${n.map(L=>a`<option
                      value=${L.subentry_id}
                      .selected=${C(L.subentry_id===e.backupRestoreSubentryId)}
                    >
                      ${L.title}
                    </option>`)}
              </select>
            </div>

            <div class="input-action-row">
              <button
                type="button"
                id="btn-restore-backup"
                ?disabled=${!m||!e.selectedBackupFile}
                @click=${()=>{e.tools.requestRestoreFromUploadedFile()}}
                class="btn btn-primary"
              >
                ${e.t("action.restore_backup")}
              </button>
            </div>`})}

        ${N({id:"card-perimeter-security",handoffActive:e.isHandoffTarget("card-perimeter-security"),title:e.t("card.perimeter_security_signing"),subtitle:e.t("tools_sys.security_signing_subtitle"),contentClass:"settings-list",body:a`${H({forId:"sys-security-pin-input",label:e.t("tools_sys.system_pin_label"),description:e.t("tools_sys.system_pin_desc"),stacked:!0,control:a`<div class="input-action-row">
                <span
                  id="sys-security-pin-status"
                  class="chip ${P?"chip-success":""}"
                >
                  ${P?e.t("status.pin_configured"):e.t("status.pin_not_set")}
                </span>
                <input
                  type=${e.showSystemPin?"text":"password"}
                  id="sys-security-pin-input"
                  inputmode="numeric"
                  pattern="[0-9]*"
                  maxlength=${String(te.pin_max_digits)}
                  autocomplete="new-password"
                  aria-invalid=${$?"true":s}
                  aria-describedby=${$?"sys-security-pin-error":s}
                  placeholder=${P?e.t("tools_sys.pin_replace_placeholder"):e.t("tools_sys.pin_digits_placeholder")}
                  .value=${K(e.systemPinDraft)}
                  @input=${L=>{e.fieldErrors["sys-security-pin-input"]&&e.clearFieldError("sys-security-pin-input"),e.systemPinDraft=L.currentTarget.value,e.host.requestUpdate()}}
                />
                <button
                  type="button"
                  id="btn-toggle-sys-pin"
                  aria-pressed=${String(e.showSystemPin)}
                  aria-label=${e.showSystemPin?e.t("action.hide_pin"):e.t("action.show_pin")}
                  @click=${()=>{e.showSystemPin=!e.showSystemPin,e.host.requestUpdate()}}
                  class="btn btn-secondary btn-compact pin-toggle-btn"
                >
                  ${e.showSystemPin?e.t("action.hide_pin"):e.t("action.show_pin")}
                </button>
                <button
                  type="button"
                  id="btn-save-security-pin"
                  ?disabled=${!p||e.pinBusy||!e.systemPinDraft.trim()}
                  @click=${()=>{e.tools.saveSecurityPin("system")}}
                  class="btn btn-primary btn-compact"
                >
                  ${e.t("tools_sys.save_pin")}
                </button>
                ${P?a`<button
                      type="button"
                      id="btn-clear-security-pin"
                      ?disabled=${!p||e.pinBusy}
                      @click=${()=>e.tools.requestClearSecurityPin("system")}
                      class="btn btn-danger btn-compact"
                    >
                      ${e.t("tools_sys.clear_pin")}
                    </button>`:s}
              </div>
              ${$?a`<span id="sys-security-pin-error" class="field-error-text">${$}</span>`:s}`})}
            ${H({label:e.t("tools_sys.signing_key_label"),description:e.t("tools_sys.signing_key_desc"),control:a`<button
                type="button"
                id="btn-rotate-signing-key"
                ?disabled=${!p}
                @click=${()=>e.tools.requestRotateSigningKey()}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("tools_sys.rotate_signing_key")}
              </button>`})}`})}

        ${N({id:"card-support-diagnostics",handoffActive:e.isHandoffTarget("card-support-diagnostics"),title:e.t("card.support_diagnostics"),subtitle:e.t("card.support_subtitle"),contentClass:"stack",footerActions:a`<a
              href=${Ws}
              target="_blank"
              rel="noopener noreferrer"
              class="btn btn-text"
            >
              ${e.t("support.documentation")}${Lt(e.t("shell.opens_new_tab"))}
            </a>
            <a
              href=${Ks}
              target="_blank"
              rel="noopener noreferrer"
              class="btn btn-text"
            >
              ${e.t("support.report_issue")}${Lt(e.t("shell.opens_new_tab"))}
            </a>`,body:a`<div class="kv-list">
              <div class="kv-row">
                <span>${e.t("support.ha_version")}</span>
                <strong>${S}</strong>
              </div>
              <div class="kv-row">
                <span>${e.t("support.integration_version")}</span>
                <strong>${V}</strong>
              </div>
              <div class="kv-row">
                <span>${e.t("support.protocol_rev")}</span>
                <strong>${T}</strong>
              </div>
              <div class="kv-row">
                <span>${e.t("support.studio_rev")}</span>
                <strong>${x}</strong>
              </div>
              <div class="kv-row">
                <span>${e.t("support.managed_devices")}</span>
                <strong>${e.t("support.managed_devices_value",{total:n.length,displays:k.length,trackers:i})}</strong>
              </div>
            </div>
            <div class="input-action-row">
              <button
                type="button"
                id="btn-download-system-diagnostics"
                @click=${()=>{e.tools.downloadSystemDiagnostics()}}
                class="btn btn-primary"
              >
                ${e.t("support.download_system_diagnostics")}
              </button>
              <button
                type="button"
                id="btn-copy-system-info"
                @click=${()=>{e.tools.copySystemInfoSummary()}}
                class="btn btn-secondary"
              >
                ${e.t("support.copy_summary")}
              </button>
            </div>`})}
      </div>
    </div>
  </section>`}var mn=!1;function qs(){mn||(mn=!0,import("./latter-studio-chunk-system-presence-view-ONNV4PTL.js").catch(()=>{mn=!1}))}function To(e){if(e.currentScope==="system")switch(e.currentViewId){case"shared_entities":return ko(e);case"photos":return yo(e);case"remotes":return $o(e);case"system_sync":return vo(e);case"area_tracking":return qs(),a`<latter-system-presence-view .store=${e}></latter-system-presence-view>`;case"system_tools":return Co(e);default:return fo(e)}let t=e.currentViewId;if(t==="discovered_devices")return no(e);if(!e.deviceSelected||t==="select_device_prompt")return oo(e);switch(t){case"display":return e.deviceHasView("display")?Bi(e):pt(e);case"interface":return e.deviceHasView("interface")?Vi(e):pt(e);case"audio_voice":return e.deviceHasView("audio_voice")?Ri(e):pt(e);case"power":return e.deviceHasView("power")?Qi(e):pt(e);case"presence":return e.deviceHasView("presence")?Yi(e):pt(e);case"system":return e.deviceHasView("system")?to(e):pt(e);default:return pt(e)}}var js=[{viewId:"system_overview",labelKey:"view.system_overview"},{viewId:"shared_entities",labelKey:"view.shared_entities"},{viewId:"photos",labelKey:"view.photos"},{viewId:"remotes",labelKey:"view.remotes"},{viewId:"system_sync",labelKey:"view.system_sync"},{viewId:"area_tracking",labelKey:"view.area_tracking"},{viewId:"system_tools",labelKey:"view.system_tools"}],zs=[{viewId:"dashboard",labelKey:"view.dashboard"},{viewId:"display",labelKey:"view.display",id:"nav-btn-display"},{viewId:"interface",labelKey:"view.interface",id:"nav-btn-interface"},{viewId:"audio_voice",labelKey:"view.audio_voice",id:"nav-btn-audio_voice"},{viewId:"power",labelKey:"view.power",id:"nav-btn-power"},{viewId:"presence",labelKey:"view.presence"},{viewId:"system",labelKey:"view.device_system"}],vn=class extends Tn{static styles=Zn;store;_narrow=!1;_dark=null;_showMenu=null;_route=null;_panel=null;_routeInitialized=!1;_lastRouteHeadingKey="";_lastLocaleSig="";_lastModalOpenSig="";_lastToastSeq=0;constructor(){super(),this.store=new si(this),new Yn(this,Xn,this.store),this.addController(this.store)}requestUpdate(t,n,o){super.requestUpdate(t,n,o),this.store?.notifySubscribers()}_upgradeProperty(t){if(Object.prototype.hasOwnProperty.call(this,t)){let n=this[t];delete this[t],this[t]=n}}connectedCallback(){this._upgradeProperty("hass"),this._upgradeProperty("narrow"),this._upgradeProperty("route"),this._upgradeProperty("panel"),this._routeInitialized?typeof globalThis.location?.pathname=="string"&&globalThis.location.pathname.startsWith("/latter")&&this._applyRoute({subscribe:!1}):(this._routeInitialized=!0,this._applyRoute({subscribe:!1})),super.connectedCallback()}disconnectedCallback(){this._lastModalOpenSig="",this._lastToastSeq=0,super.disconnectedCallback()}_syncShowMenu(t){let n=this._narrow||t?.dockedSidebar==="always_hidden";this._showMenu!==n&&(this._showMenu=n,this.toggleAttribute("show-menu",n))}set hass(t){let n=!!t?.themes?.darkMode;this._dark!==n&&(this._dark=n,this.toggleAttribute("dark",n)),this._syncShowMenu(t);let o=t?.locale,i=`${o?.language??t?.language??""}|${o?.time_format??""}|${o?.number_format??""}|${o?.date_format??""}|${o?.first_weekday??""}|${o?.time_zone??""}|${t?.config?.time_zone??""}|${t?.config?.unit_system?.length??""}`,u=!!(this._lastLocaleSig&&this._lastLocaleSig!==i);this._lastLocaleSig=i,this.store.setHass(t),u&&this.requestUpdate()}get hass(){return this.store.hass}set narrow(t){let n=!!t;this._narrow!==n&&(this._narrow=n,this.toggleAttribute("narrow",n),this._syncShowMenu(this.store.hass))}get narrow(){return this._narrow}set panel(t){this._panel=t}get panel(){return this._panel}set route(t){let n=this._route?.path??null;this._route=t,this._routeInitialized&&t&&t.path!==n&&this._applyRoute()}get route(){return this._route}_applyRoute(t){this.store.applyRoute(this._route,t)}_computeModalOpenSig(){let t=this.store;return[t.confirmModal.open,t.resetModal.open,t.addBleModal.open,t.colorWheelModal.open,t.saveGroupModal.open,t.appConfigModal.open,t.cameraConfigModal.open,t.shortcutModal.open,t.photoUploadModal.open,t.photoEditModal.open,t.mediaImportModal.open,t.photoPickerModal.open].map(n=>n?"1":"0").join("")}_onNavLinkClick(t,n){t.defaultPrevented||t.button!==0||t.metaKey||t.ctrlKey||t.shiftKey||t.altKey||(t.preventDefault(),n())}_onRootKeyDown(t){if(t.ctrlKey||t.metaKey||t.altKey||t.key==="Escape"||t.key==="Tab")return;let o=(typeof t.composedPath=="function"?t.composedPath():[])[0]??t.target;if(!o||typeof o.tagName!="string")return;let i=o.tagName.toUpperCase();(i==="INPUT"||i==="TEXTAREA"||i==="SELECT")&&t.stopPropagation()}_onMainFocusOut(t){let o=(typeof t.composedPath=="function"?t.composedPath():[])[0]??t.target;if(!o||typeof o.tagName!="string"||o.getAttribute("role")==="combobox")return;let i=o.tagName.toUpperCase();if(i==="TEXTAREA"){this.store.entity.flushAllPendingSettings();return}if(i==="INPUT"){let u=String(o.type||"text").toLowerCase();(u==="text"||u==="number"||u==="search"||u==="password"||u==="tel"||u==="url"||u==="email")&&this.store.entity.flushAllPendingSettings()}}updated(t){let n=this.renderRoot,o=this._computeModalOpenSig(),i=o!==this._lastModalOpenSig;this._lastModalOpenSig=o,(i||this.store.colorWheelModal.open)&&xi(n,this.store,{syncOpenStates:i});let u=n.getElementById("studio-toast"),l=this.store.toastSeq!==this._lastToastSeq;if(this._lastToastSeq=this.store.toastSeq,u&&typeof u.showPopover=="function")try{(l||i)&&u.matches(":popover-open")&&typeof u.hidePopover=="function"&&u.hidePopover(),u.matches(":popover-open")||u.showPopover()}catch{}let r=this.store.pageSubtitle?`${this.store.pageTitle} \u2014 ${this.store.pageSubtitle}`:this.store.pageTitle,g=r?`${r} \u2014 Latter Studio`:"Latter Studio";document.title!==g&&(document.title=g);let b=`${this.store.currentScope}|${this.store.currentViewId}|${this.store.activeSubentryId}`;if(this._lastRouteHeadingKey&&this._lastRouteHeadingKey!==b){this.store.recordPoliteAnnouncementSilent(r);let p=n.activeElement,f=document.activeElement;(p&&(p.classList?.contains("nav-btn")||p.classList?.contains("nav-back-btn")||p.classList?.contains("scope-tab"))||!p&&(!f||f===document.body||f===this))&&!this.store.hasOpenModal&&n.getElementById("unified-page-title")?.focus?.({preventScroll:!0})}this._lastRouteHeadingKey=b;let _=null,v=null;if(this.store.hasOpenModal){let p=n.querySelectorAll("dialog.studio-dialog[open]"),f=p.length>0?p[p.length-1]:null;f&&(_=f.querySelector("[data-dialog-live-polite]"),v=f.querySelector("[data-dialog-live-assertive]"))}let m=_??n.getElementById("studio-live-polite");m&&m.textContent!==this.store.politeAnnouncement&&(m.textContent=this.store.politeAnnouncement),v&&v.textContent!==this.store.assertiveAnnouncement&&(v.textContent=this.store.assertiveAnnouncement)}_renderDeviceNav(){let t=this.store.activeSubentryId,n=encodeURIComponent(t),o=this.store.pageSubtitle||this.store.t("common.unknown"),i=this.store.state?.system_devices||[],u=zs.filter(l=>this.store.deviceHasView(l.viewId));return a`<nav
      id="nav-scope-device"
      aria-label=${this.store.t("nav.device_pages_label")}
      class="nav-list"
    >
      <div class="nav-device-context">
        <a
          href="/latter/devices"
          aria-label=${this.store.t("nav.back_managed")}
          title=${this.store.t("nav.back_managed")}
          @click=${l=>this._onNavLinkClick(l,()=>this.store.openDevicesLanding())}
          class="nav-back-btn"
        >
          <ha-icon icon="mdi:arrow-left" aria-hidden="true" class="nav-back-icon"></ha-icon>
        </a>
        ${i.length>1?a`<select
              id="nav-device-switcher"
              class="nav-device-switcher"
              aria-label=${this.store.t("nav.switch_device_aria")}
              .value=${C(t)}
              @change=${l=>{let r=l.currentTarget.value;r&&r!==this.store.activeSubentryId&&this.store.switchToSiblingDevice(r)}}
            >
              ${i.map(l=>a`<option value=${l.subentry_id} .selected=${C(l.subentry_id===t)}>
                    ${l.title||l.device_slug||l.subentry_id}
                  </option>`)}
            </select>`:a`<div id="nav-selected-device-label" class="nav-device-title">
              ${o}
            </div>`}
      </div>
      ${u.map(l=>{let r=this.store.currentViewId===l.viewId,g=Ln[l.viewId];return a`<a
          href="/latter/devices/${n}/${g}"
          id=${l.id||s}
          data-view=${l.viewId}
          aria-current=${r?"page":s}
          @click=${b=>this._onNavLinkClick(b,()=>this.store.switchView(l.viewId))}
          class="nav-btn ${r?"active":""}"
        >
          <span>${this.store.t(l.labelKey)}</span>
        </a>`})}
    </nav>`}_renderSidebar(){let t=this.store.currentScope==="device",n=this.store.currentScope==="system",o=(this.store.state?.system_devices||[]).length,i=(this.store.state?.discovered_latter_devices||[]).length,u=!this.store.deviceSelected||this.store.currentViewId==="select_device_prompt"||this.store.currentViewId==="discovered_devices",l=t&&u&&this.store.currentViewId!=="discovered_devices",r=t&&this.store.currentViewId==="discovered_devices";return a`<aside class="sidebar">
      <nav aria-label=${this.store.t("nav.scope_label")} class="scope-tabs">
        <a
          id="tab-scope-device"
          href="/latter/devices"
          aria-current=${t?"page":s}
          @click=${g=>this._onNavLinkClick(g,()=>this.store.openDevicesLanding())}
          class="scope-tab ${t?"active":""}"
        >
          ${this.store.t("nav.devices")}
        </a>
        <a
          id="tab-scope-system"
          href="/latter/system/overview"
          aria-current=${n?"page":s}
          @click=${g=>this._onNavLinkClick(g,()=>this.store.setScope("system"))}
          class="scope-tab ${n?"active":""}"
        >
          ${this.store.t("nav.system")}
        </a>
      </nav>

      ${n?a`<nav
            id="nav-scope-system"
            aria-label=${this.store.t("nav.system_pages_label")}
            class="nav-list"
          >
            ${js.map(g=>{let b=this.store.currentViewId===g.viewId,_=An[g.viewId];return a`<a
                href="/latter/system/${_}"
                data-view=${g.viewId}
                aria-current=${b?"page":s}
                @click=${v=>this._onNavLinkClick(v,()=>this.store.switchView(g.viewId))}
                class="nav-btn ${b?"active":""}"
              >
                <span>${this.store.t(g.labelKey)}</span>
              </a>`})}
          </nav>`:u?a`<nav
              id="nav-scope-devices-list"
              aria-label=${this.store.t("nav.devices_list_label")}
              class="nav-list"
            >
              <a
                href="/latter/devices"
                data-view="select_device_prompt"
                aria-current=${l?"page":s}
                @click=${g=>this._onNavLinkClick(g,()=>this.store.openDevicesLanding())}
                class="nav-btn ${l?"active":""}"
              >
                <span>${this.store.t("nav.managed")}</span>
                <span id="nav-system-count" class="nav-badge">
                  ${this.store.state?String(o):this.store.t("common.unknown")}
                </span>
              </a>
              <a
                href="/latter/devices/discovered"
                data-view="discovered_devices"
                aria-current=${r?"page":s}
                @click=${g=>this._onNavLinkClick(g,()=>this.store.openDiscoveredDevices())}
                class="nav-btn ${r?"active":""}"
              >
                <span>${this.store.t("nav.discovered")}</span>
                ${i>0?a`<span id="nav-discovered-count" class="nav-badge">
                      ${String(i)}
                    </span>`:s}
              </a>
            </nav>`:this._renderDeviceNav()}
    </aside>`}render(){let t=this.store.state,n=this.store.loading&&!t&&!this.store.loadError&&!this.store.studioRevMismatch,o=!n&&this.store.currentScope==="device"&&this.store.deviceSelected&&this.store.deviceLoading,i=this.store.currentScope==="device"&&this.store.deviceSelected&&this.store.currentViewId!=="select_device_prompt"&&this.store.currentViewId!=="discovered_devices"&&t?.subentry_id!==this.store.activeSubentryId,u=(t?.system_devices||[]).find(m=>m.subentry_id===this.store.activeSubentryId),l=this.store.can("devices.operate")&&this.store.currentScope==="device"&&this.store.deviceSelected&&!this.store.deviceLoading&&!i&&this.store.currentViewId!=="select_device_prompt"&&this.store.currentViewId!=="discovered_devices"&&u?.is_online!==!1&&!!(t?.live?.fw_update_available&&t?.live?.fw_update_entity),r=t?.session?.sites||[],g=!!t?.session&&!this.store.can("system.write")&&!this.store.can("devices.write"),b=this.store.pageSubtitle,_=this.store.confirmModal,v=this.store.hasOpenModal;return a`<div
      id="studio-root"
      @keydown=${m=>this._onRootKeyDown(m)}
      class="studio-root ${n?"is-loading":""}"
    >
      <a
        href="#main-content"
        ?inert=${v}
        class="skip-link"
        @click=${m=>{m.preventDefault();let p=this.renderRoot;(p.getElementById("unified-page-title")??p.getElementById("main-content"))?.focus()}}
      >
        ${this.store.t("shell.skip_to_main")}
      </a>
      <div
        id="studio-live-polite"
        role="status"
        aria-live="polite"
        aria-atomic="true"
        class="sr-only"
      ></div>
      <div
        id="studio-live-assertive"
        role="alert"
        aria-live="assertive"
        aria-atomic="true"
        class="sr-only"
      >
        ${this.store.assertiveAnnouncement}
      </div>

      ${this.store.studioRevMismatch?a`<div role="status" class="studio-rev-banner">
            <span>${this.store.t("shell.rev_updated_banner")}</span>
            <button
              type="button"
              @click=${()=>this.store.reloadPage()}
              class="btn btn-primary btn-compact"
            >
              ${this.store.t("shell.reload_page")}
            </button>
          </div>`:s}

      <header ?inert=${v} class="latter-top-titlebar">
        <div class="titlebar-brand">
          <button
            type="button"
            aria-label=${this.store.t("shell.toggle_ha_sidebar")}
            @click=${()=>this.store.toggleParentHaSidebar()}
            class="btn-icon ha-menu-btn"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M3 6h18v2H3V6m0 5h18v2H3v-2m0 5h18v2H3v-2Z" />
            </svg>
          </button>
          <span class="titlebar-title">${this.store.t("shell.title")}</span>
        </div>
        <div class="titlebar-actions">
          ${r.length>1?a`<select
                id="hdr-site-select"
                aria-label=${this.store.t("shell.site_selector")}
                .value=${C(this.store.scopeContext.site_id)}
                @change=${m=>this.store.setSiteScope(m.currentTarget.value)}
              >
                ${r.map(m=>a`<option
                    value=${m.id}
                    .selected=${C(m.id===this.store.scopeContext.site_id)}
                  >
                    ${m.name}
                  </option>`)}
              </select>`:s}
          ${l?a`<button
                type="button"
                id="hdr-update-pill"
                @click=${()=>{this.store.entity.triggerHeaderFirmwareUpdate()}}
                class="btn btn-secondary btn-compact"
              >
                ${this.store.t("shell.install_update")}
              </button>`:s}
        </div>
      </header>

      ${g?a`<div id="studio-readonly-banner" role="status" class="alert alert-info">
            ${this.store.t("session.read_only_hint")}
          </div>`:s}

      <div ?inert=${v} class="app-shell">
        ${this._renderSidebar()}

        <main
          id="main-content"
          tabindex="-1"
          aria-busy=${n||o||i&&!this.store.loadError?"true":s}
          class="main-area"
          @focusin=${m=>this.store.onMainFocusIn(m)}
          @focusout=${m=>this._onMainFocusOut(m)}
        >
          <div class="content-wrap">
            <h1 id="unified-page-title" tabindex="-1" class="page-title">
              <span>${this.store.pageTitle}</span>
              ${b?a`<span class="page-subtitle">${b}</span>`:s}
            </h1>

            ${n?a`<div id="studio-loading" class="loading-state">
                  ${this.store.t("shell.loading")}
                </div>`:s}

            ${(!t||i)&&this.store.loadError?a`<div id="studio-load-error" role="alert" class="alert alert-error">
                  <span id="studio-load-error-text">${this.store.loadError}</span>
                  <button
                    type="button"
                    @click=${()=>{this.store.refreshState()}}
                    class="btn btn-secondary btn-compact"
                  >
                    ${this.store.t("shell.retry")}
                  </button>
                </div>`:s}

            ${o||i&&!this.store.loadError?a`<div id="studio-device-loading" class="loading-state">
                  ${this.store.t("shell.loading_device")}
                </div>`:t&&!i?To(this.store):s}
          </div>
        </main>
      </div>

      ${Di(this.store)}
      ${Qn({id:"latter-confirm-modal",open:_.open,title:_.title,consequence:_.consequence,blastRadiusCount:_.blastRadiusCount,blastRadiusLabel:_.blastRadiusLabel||void 0,confirmLabel:_.confirmLabel||this.store.t("action.confirm"),cancelLabel:_.cancelLabel||this.store.t("action.cancel"),danger:_.danger,busy:_.busy,errorMessage:this.store.modalError||void 0,confirmButtonId:"btn-confirm-modal-accept",onConfirm:()=>{this.store.runConfirmedAction()},onCancel:()=>this.store.closeConfirm(),onDownloadBackupFirst:_.onDownloadBackupFirst?()=>{_.onDownloadBackupFirst?.()}:null,overlay:this.store.localeOverlay})}

      ${this.store.toastMessage&&(!this.store.hasOpenModal||!this.store.toastIsError||this.store.toastBypassModal)?a`<div
            id="studio-toast"
            popover="manual"
            @focusin=${()=>this.store.pauseToastTimer()}
            @focusout=${()=>this.store.resumeToastTimer()}
            class="toast ${this.store.toastIsError?"error":""}"
          >
            <span>${this.store.toastMessage}</span>
            ${this.store.toastIsError?a`<button
                  type="button"
                  aria-label=${this.store.t("shell.dismiss_toast")}
                  @click=${()=>this.store.dismissToast()}
                  class="btn btn-text btn-compact"
                >
                  ${this.store.t("action.dismiss")}
                </button>`:s}
          </div>`:s}
    </div>`}};customElements.get("latter-studio")||customElements.define("latter-studio",vn);export{vn as LatterStudio};
