// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{c as Sn}from"./latter-studio-chunk-chunk-UONYS64C.js";import{A as tt,B as bn,E as gn,F as pt,K as fn,M as yn,N as hn,Q as _e,R as bt,S as ie,T as wn,U as Et,W as $n,Y as M,c as _n,da as Lt,e as un,h as mn,u as pn,v as mt,w as vn}from"./latter-studio-chunk-chunk-JPOVOVMJ.js";import{Aa as nn,Ba as an,Ca as D,Da as dt,E as jt,Ea as Ze,Eb as x,F as zt,Fa as sn,Fb as H,Gb as ae,H as Yt,Ha as Xe,Hb as ue,Ia as _t,J as de,Ja as cn,Jb as vt,Ka as ut,La as Je,O as a,Oa as xt,Q as c,Ta as rn,U as L,V as he,Va as et,W as Te,X as Dt,Xa as Rt,Ya as on,_a as ln,a as Re,ab as De,b as j,bb as dn,ca as Qt,da as Zt,ea as Xt,eb as Bt,f as At,i as Ut,j as qt,kb as Be,oa as Jt,qa as en,ra as We,sa as tn,ya as Ae,za as lt}from"./latter-studio-chunk-chunk-UHY5UTC7.js";var kn={alert_volume:"dev_audio.alert_volume_desc",volume_step_size:"dev_audio.local_volume_step_desc",game_sound_effects:"dev_audio.game_sfx_desc"};function Cn(e){let n=e.state,t=n?.config||{},i=n?.capabilities||{},r=n?.live||{},l=e.can("devices.write"),o=e.entity.getPref("wake_word_mode"),m=o?String(o.value)==="disabled":!1,$=e.entity.getPref("wake_screen_on_assist"),d=e.entity.getSectionItems("voice"),b=v=>{let K=v.key||v.entity_id&&v.entity_id.split(".").pop()||"";return v.key==="wake_word"||v.key==="wake_word_n"||K.endsWith("_wake_word")||K.endsWith("_wake_word_n")},k=d.filter(v=>v.domain!=="assist_satellite"&&v.domain!=="timer_list"&&!(m&&b(v))),T=v=>v.trim().toLowerCase().replace(/[\s_-]+/g,"_"),g=new Set;for(let v of d){if(!b(v))continue;let K=String(v.state??"").trim(),F=K.toLowerCase();K&&F!=="no wake word"&&F!=="none"&&F!=="unknown"&&F!=="unavailable"&&g.add(T(K))}let P=m?[]:tn.flatMap(v=>{let K=e.entity.getPref(v.sensKey);if(!K)return[];let F=e.entity.getPref(v.cutoffKey),ce=String(K.value??"slightly_sensitive"),re=e.tPrefLabel(v.sensKey,K.label),ee=g.has(T(v.wakeWordName)),te=`cfg-${v.sensKey}`,X=[ee?H({forId:te,label:re,labelHtml:a`<label for=${te} class="row-label row-label-inline">
                <span>${re}</span>
                <span class="chip chip-primary">${e.t("dev_audio.ww_active_chip")}</span>
              </label>`,control:a`<select
                id=${te}
                ?disabled=${!l}
                .value=${L(ce)}
                @change=${G=>e.entity.stageDeviceSetting(v.sensKey,G.currentTarget.value,te)}
              >
                ${(K.options||[]).map(G=>a`<option value=${G} .selected=${L(G===ce)}>
                    ${rn(v.sensKey,G,e.tPrefOption(v.sensKey,G))}
                  </option>`)}
              </select>`}):M(e,v.sensKey,{binding:{kind:"device",pref:K}})];return ce==="custom"&&F&&X.push(M(e,v.cutoffKey,{description:e.t("dev_audio.ww_cutoff_desc"),binding:{kind:"device",pref:F}})),X.filter(G=>G!==c)}),E=e.entity.getPrefs(["alert_volume","volume_step_size","game_sound_effects"]),S=e.entity.isDevicePrefManagedByGroup("wake_word_mode"),W=!!(t.ble_beacon_enabled??e.entity.getPref("ble_beacon_enabled")?.value)&&i.is_roaming_device!==!1,_=String(t.ma_player_entity||"").trim(),w=String(r.resolved_ma_player||"").trim(),y=r.ma_link_matched===!1,O=String(r.ma_link_source||"").trim()==="manual",B=n?.catalog?.ma_players,I=!!((y||O)&&(B?.length||w||_||y)),p=String(r.local_speaker||n?.speaker_volume?.entity_id||"").trim(),h=n?.catalog?.ma_speakers||[],N=p?[h.find(v=>v.id===p)||{id:p,name:p},...h.filter(v=>v.id!==p)]:h,q=String(t.default_speaker||"").trim()||p,A=((n?.system_devices||[]).find(v=>v.subentry_id===e.activeSubentryId)||(n?.system_devices||[]).find(v=>v.is_current))?.is_online===!1,V=n?.speaker_volume?A?{...n.speaker_volume,state:"unavailable"}:n.speaker_volume:null;return a`<section id="view-audio_voice">
    ${_e(e)}
    <div class="columns">
      <div class="column">
        ${x({heading:a`<h2 class="card-title">${e.t("dev_audio.card_voice_wake")}</h2>`,headerActions:S?a`<span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:S})}</span>`:c,contentClass:"settings-list",body:a`${o?M(e,"wake_word_mode",{description:e.t("dev_audio.wake_word_mode_desc"),binding:{kind:"device",pref:o}}):c}
            ${k.map(v=>ie(e,v))}
            ${$?M(e,"wake_screen_on_assist",{description:e.t("dev_audio.wake_screen_on_assist_desc"),binding:{kind:"device",pref:$}}):c}
            ${W?a`${ue({rowId:"row-sync-device-area",id:"cfg-sync_device_area",label:e.tPrefLabel("sync_device_area"),description:e.t("dev_audio.vfm_desc"),disabled:!l,checked:!!t.sync_device_area,onChange:v=>e.entity.stageDeviceSetting("sync_device_area",v,"cfg-sync_device_area")})}
                  ${t.sync_device_area?vt({rowId:"row-area-follow-dwell",id:"cfg-area_follow_dwell_s",label:e.t("dev_audio.vfm_delay_label"),ariaLabel:e.t("dev_audio.vfm_delay_label"),description:e.t("dev_audio.vfm_delay_desc"),disabled:!l,value:Number(t.area_follow_dwell_s??10),min:j.area_follow_dwell_min_s,max:j.area_follow_dwell_max_s,step:1,unit:"s",hass:e.hass,onCommit:v=>e.entity.stageDeviceSetting("area_follow_dwell_s",v||10,"cfg-area_follow_dwell_s")}):c}`:c}
            ${P.length?a`<details class="sub-collapsible">
                  <summary>${e.t("dev_audio.ww_sensitivity_summary")}</summary>
                  <div class="card-content settings-list">
                    <p class="help-text">${e.t("dev_audio.ww_sensitivity_hint")}</p>
                    ${P}
                  </div>
                </details>`:c}`})}
      </div>

      <div class="column">
        ${x({id:"card-music-playback",handoffActive:e.isHandoffTarget("card-music-playback"),heading:a`<h2 class="card-title">${e.t("dev_audio.card_music_playback")}</h2>`,contentClass:"settings-list",body:a`${ae({id:"cfg-default_speaker",label:e.t("dev_audio.default_speaker_label"),description:e.t("dev_audio.default_speaker_desc"),disabled:!l,value:q,choices:N,includeEmptyOption:!p,emptyOptionLabel:e.t("dev_audio.default_speaker_area_auto"),onChange:v=>e.entity.stageDeviceSetting("default_speaker",v,"cfg-default_speaker")})}
            ${I?ae({rowId:"row-ma-player-entity",id:"cfg-ma_player_entity",label:e.t("dev_audio.ma_player_label"),description:y?e.t("dev_audio.ma_player_unmatched_desc"):e.t("dev_audio.ma_player_manual_desc",{entity:w||_}),descId:"desc-ma-player-entity",disabled:!l,value:_,choices:B,emptyOptionLabel:e.t("dev_audio.ma_player_auto"),onChange:v=>e.entity.stageDeviceSetting("ma_player_entity",v,"cfg-ma_player_entity")}):c}
            ${ue({id:"cfg-area_handoff",label:e.tPrefLabel("area_handoff"),description:e.t("dev_audio.area_handoff_desc"),disabled:!l,checked:!!t.area_handoff,onChange:v=>e.entity.stageDeviceSetting("area_handoff",v,"cfg-area_handoff")})}`})}
        ${V||E.length>0?x({id:"card-device-sound",heading:a`<h2 class="card-title">${e.t("dev_audio.card_device_sound")}</h2>`,contentClass:"settings-list",body:a`${V?ie(e,V,e.t("dev_audio.speaker_volume_desc")):c}
                ${E.map(v=>M(e,v.key,{description:kn[v.key]?e.t(kn[v.key]):void 0,binding:{kind:"device",pref:v}}))}`}):c}
      </div>
    </div>
  </section>`}function Pn(e,n,t,i,r){let l=r?.previews||[],o=r?.total_count??l.length;if(n==="off"||n==="single"&&!t)return{title:e.t("common.disabled"),meta:e.t("dev_display.pool_off_meta")};if(n==="single"){let $=(l[0]||e.photoKnownMetaCache.get(t)||null)?.name||t;return{title:$,meta:e.t("dev_display.pool_single_meta",{name:$})}}if(n==="collection"){let m=r?.collection_name||pn(e,i);return{title:m,meta:o===1?e.t("dev_display.pool_collection_one_meta",{collection:m}):e.t("dev_display.pool_collection_meta",{collection:m,count:D(o,e.hass,0)})}}return{title:o===1?e.t("dev_display.pool_custom_one_meta"):e.t("dev_display.pool_custom_meta",{count:D(o,e.hass,0)}),meta:o>0?l.slice(0,3).map(m=>m.name||m.id).join(", ")+(o>3?"\u2026":""):e.t("dev_display.pool_off_meta")}}function Tn(e,n){let t=[];e&&t.push(e);for(let i of n?.previews||[])i.thumb_url&&!t.includes(i.thumb_url)&&t.length<3&&t.push(i.thumb_url);return t}function An(e){return a`<div id=${e.id||c} class="photo-pool-preview">
    ${e.thumbs.length>0?a`<div class="photo-pool-thumbs">
          ${e.thumbs.map(n=>a`<img src=${n} alt="" loading="lazy" decoding="async" width="48" height="48" class="photo-pool-thumb ${e.shapeClass}" />`)}
        </div>`:c}
    <div class="photo-pool-info">
      <span class="photo-pool-title">${e.title}</span>
      <span class="photo-pool-meta">${e.meta}</span>
    </div>
    <div class="photo-pool-actions">${e.actions}</div>
  </div>`}function Dn(e){let n=String(e||"").trim();if(n.endsWith("s")){let t=Number.parseInt(n.slice(0,-1),10);return Number.isFinite(t)&&t>0?t:0}if(n.endsWith("_min")){let t=Number.parseInt(n.slice(0,-4),10);return Number.isFinite(t)&&t>0?t*60:0}return 0}function xn(e){let n=e.state,t=n?.config||{},i=n?.live||{},r=n?.capabilities||{},l=(n?.system_config?.custom_colors||[]).filter(u=>Je(u.hex)),m=((n?.system_devices||[]).find(u=>u.subentry_id===e.activeSubentryId)||(n?.system_devices||[]).find(u=>u.is_current))?.is_online===!1,$=String(t.display_shape||"square")==="circle"?"circle":"",d=n?.device_photo_previews||null,b=e.can("devices.write"),k=e.can("devices.operate"),T=e.can("privacy.shielded"),g=r.has_battery===!1,P=e.entity.getPref("screensaver_mode"),E=e.entity.getPref("screensaver_timeout"),S=e.entity.getPref("screensaver_style"),R=e.entity.getPref("screensaver_clock_face"),W=e.entity.getPref("screensaver_brightness"),_=e.entity.getPref("screensaver_photo_clock"),w=e.entity.getPref("screensaver_camera_layout"),y=String(P?.value??t.screensaver_mode??"docked_only"),O=g&&P&&P.value==="docked_only"?{...P,value:"always"}:P,B=y==="never",I=String(e.entity.getPref("battery_screen_timeout")?.value??t.battery_screen_timeout??"30s"),p=String(E?.value??t.screensaver_timeout??"1_min"),h=Dn(I),N=Dn(p),q=!g&&y==="always"&&h>0&&N>0&&h<=N?e.tPrefOption("battery_screen_timeout",I):"",z=String(S?.value??t.screensaver_style??"clock_face"),A=!B&&z==="clock_face",V=!B&&z==="photo_frame",v=!B&&z==="camera_view",K=String(w?.value??t.screensaver_camera_layout??"grid")==="single"?"single":"grid",F=e.entity.getVisibleCameras(),ce=n?.system_config?.camera_configs||{},re=new Map((n?.catalog?.cameras||[]).map(u=>[u.id,u])),ee=u=>String(ce[u]?.label||"").trim()||_t(re.get(u)?.name,u),te=String(t.screensaver_camera_entity||"").trim(),me=F.includes(te)?te:"",X=Array.isArray(t.screensaver_camera_grid_entities)?t.screensaver_camera_grid_entities.map(u=>String(u||"").trim()).filter((u,U,Qe)=>u&&F.includes(u)&&Qe.indexOf(u)===U).slice(0,Re.screensaver_camera_grid_max):[],G=X.length>0,Y=Number(W?.value??t.screensaver_brightness??0),pe=Number.isFinite(Y)&&Y>=1?Math.min(100,Math.max(1,Math.round(Y))):0,ve=pe===0,Ce=Number(t.screensaver_cycle_minutes??5),be=d?.screensaver,we=Pn(e,String(t.screensaver_photo_mode||"off"),String(t.screensaver_photo_source||""),String(t.screensaver_photo_collection||""),be),$e=Tn(i.active_screensaver_photo_thumb_url,be),Se=!!i.screensaver_active,Pe=!!(P||E||S||W),ne=e.entity.getPref("va_visual_profile"),f=!!(e.entity.getPref("bedtime_active")?.value??t.bedtime_active),oe=f||!!(e.entity.getPref("bedtime_schedule")?.value??t.bedtime_schedule),le=e.entity.isDevicePrefManagedByGroup("screensaver_mode"),Ee=e.entity.isDevicePrefManagedByGroup("va_visual_profile"),it=e.entity.isDevicePrefManagedByGroup("accent_color"),Ue=e.entity.getPref("auto_brightness_mode"),Le=String(Ue?.value??"").trim(),Me=Le==="disabled",qe=Le==="time_schedule",Q=Le==="ambient_light",st=Number(e.entity.getPref("day_brightness")?.value??t.day_brightness??80),kt=Number(e.entity.getPref("night_brightness")?.value??t.night_brightness??20),ge=String(i.active_area_id||"").trim(),ye=String(i.active_area_name||"").trim(),je=String(i.active_area_lux_display||"").trim(),Ie=String(i.active_area_illuminance_unit||"lx").trim()||"lx",ke=ge?(i.area_presence_grid||[]).find(u=>u.area_id===ge):void 0,Oe=String(i.active_area_illuminance_name||ke?.illuminance_resolved_name||"").trim(),Z=i.active_area_ambient_pct!==null&&i.active_area_ambient_pct!==void 0?Number(i.active_area_ambient_pct):null,xe;if(Q)if(je&&Z!==null&&Number.isFinite(Z)){let u=on(Z,kt,st),U={area:ye||e.t("common.unknown"),lux:je,unit:Ie,level:D(Z,e.hass,0),screen:D(u,e.hass,0)};xe=Oe?e.t("dev_display.ambient_live_status_sensor",{...U,sensor:Oe}):e.t("dev_display.ambient_live_status",U)}else ye&&ye!=="Unassigned"?xe=e.t("dev_display.ambient_fallback_status",{area:ye}):xe=e.t("dev_display.ambient_unassigned_status");let ze=!!(ye&&ye!=="Unassigned"&&ke&&ke.illuminance_entity!=="disabled"&&((ke.illuminance_sensor_choices?.length||0)>0||ke.illuminance_resolved_entity)),s=e.entity.getPrefs(["auto_brightness_mode","manual_brightness","day_brightness","night_brightness","day_start_hour","night_start_hour"]).filter(u=>Ue?!(Me&&(u.key==="day_brightness"||u.key==="night_brightness")||!Me&&u.key==="manual_brightness"||!qe&&(u.key==="day_start_hour"||u.key==="night_start_hour")):!0),C=e.entity.getPref("accent_color"),J=e.entity.getPrefSpec("glass_style"),fe=!J||Be(J,r),Ye=xt(e.host),Ct=Je(Ye)?Ye.toUpperCase():xt(null),Pt=t.theme_color_hex??e.entity.getPref("theme_color_hex")?.value,Ne=Je(typeof Pt=="string"?Pt:null)?String(Pt).toUpperCase():Ct,Jn=`--swatch-color:${Ne}`,ea=(e.entity.getPref("home_screen_enabled")?.value??t.home_screen_enabled)!==!1,ta=et(e.entity.getPref("weather_background")?.value??t.weather_background,!0),It=et(e.entity.getPref("weather_app_background")?.value??t.weather_app_background,!0),Ot=String(t.wallpaper_source||""),Nt=Number(t.wallpaper_cycle_minutes||0),ct=String(t.wallpaper_mode||"off"),rt=d?.wallpaper,na=rt?.total_count??0,Vt=rt?.previews?.[0]||null,Ht=ct!=="off"&&(na>0||!!Ot),Wt=Pn(e,ct,Ot||Vt?.id||i.active_wallpaper_id||"",String(t.wallpaper_collection||""),rt),aa=Tn(i.active_wallpaper_thumb_url||Vt?.thumb_url,rt),Ft=ea&&ta,Kt=Ht?Ft&&It?e.t("dev_display.wp_override_home_and_weather"):Ft?e.t("dev_display.wp_override_home_only"):It?e.t("dev_display.wp_override_weather_only"):"":"",ot=u=>u?a`<span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:u})}</span>`:c;return a`<section id="view-display">
    ${_e(e)}
    <div class="columns">
      <div class="column">
        ${Pe?x({id:"card-screensaver",heading:a`<h2 class="card-title">${e.t("card.screensaver")}</h2>`,subtitle:f?e.t("dev_display.bedtime_screensaver_override_note"):void 0,headerActions:le||oe?a`${ot(le)}
                      ${oe?a`<button type="button" id="btn-open-bedtime-mode" class="btn btn-secondary btn-compact" @click=${()=>e.openDeviceSection("power","card-bedtime-mode")}>${e.t("dev_display.configure_bedtime_mode")}</button>`:c}`:c,footerActions:a`<button type="button" id="btn-screensaver-sleep-wake" class="btn btn-text" @click=${()=>e.openDeviceSection("power","card-sleep-wake")}>${e.t("dev_display.configure_sleep_wake")}</button>`,contentClass:"stack",body:a`<div class="settings-list">
                  ${O?M(e,"screensaver_mode",{binding:{kind:"device",pref:O,excludeOptions:g?["docked_only"]:void 0,optionLabel:g?u=>u==="always"?e.t("dev_display.screensaver_mode_enabled"):e.tPrefOption("screensaver_mode",u):void 0}}):c}
                  ${!B&&E?M(e,"screensaver_timeout",{description:q?e.t("dev_display.screensaver_timeout_battery_preempt_desc",{batteryTimeout:q}):e.t("dev_display.screensaver_timeout_desc"),binding:{kind:"device",pref:E}}):c}
                  ${!B&&S?M(e,"screensaver_style",{binding:{kind:"device",pref:S}}):c}
                  ${A&&R?M(e,"screensaver_clock_face",{binding:{kind:"device",pref:R}}):c}
                  ${A?a`${M(e,"clock_show_weather",{description:e.t("dev_display.ss_clock_show_weather_desc"),binding:{kind:"device",domId:"cfg-ss-clock_show_weather"}})}
                        ${M(e,"clock_show_alarm",{description:e.t("dev_display.ss_clock_show_alarm_desc"),binding:{kind:"device",domId:"cfg-ss-clock_show_alarm"}})}`:c}
                  ${B?c:a`${ue({id:"cfg-screensaver_auto_brightness",label:e.t("dev_display.screensaver_auto_brightness_label"),description:e.t("dev_display.screensaver_auto_brightness_desc"),disabled:!b,checked:ve,onChange:u=>e.entity.stageDeviceSetting("screensaver_brightness",u?0:20,"cfg-screensaver_auto_brightness")})}
                        ${ve?c:vt({id:"cfg-screensaver_brightness",label:e.tPrefLabel("screensaver_brightness"),disabled:!b,value:pe,min:1,max:100,step:1,unit:"%",is24h:lt(e.hass).startsWith("24"),hass:e.hass,onCommit:u=>e.entity.stageDeviceSetting("screensaver_brightness",u,"cfg-screensaver_brightness")})}`}
                </div>

                ${V?a`<div id="screensaver-photo-frame-section" class="stack">
                      ${An({thumbs:$e,shapeClass:$,title:e.t("dev_display.screensaver_pool_label"),meta:(be?.total_count??0)>0?we.meta:e.t("dev_display.screensaver_pool_empty"),actions:a`<button type="button" id="btn-choose-ss-photos" ?disabled=${!b} @click=${()=>e.entity.openPhotoPickerModal("screensaver")} class="btn btn-secondary btn-compact">${e.t("dev_display.screensaver_choose_photos")}</button>`})}
                      <div class="settings-list">
                        ${Lt({store:e,controlId:"cfg-screensaver_cycle_minutes",label:e.tPrefLabel("screensaver_cycle_minutes"),value:Ce,values:zt,disabled:!b,onChange:u=>{e.entity.setScreensaverRotation(u)}})}
                        ${ue({id:"cfg-screensaver_shuffle",label:e.tPrefLabel("screensaver_shuffle"),description:e.t("dev_display.screensaver_shuffle_desc"),disabled:!b,checked:!!t.screensaver_shuffle,onChange:u=>{e.entity.setScreensaverRotation(Ce,u)}})}
                        ${M(e,"screensaver_photo_clock",{description:_?void 0:e.t("dev_display.screensaver_photo_clock_desc"),binding:{kind:"device",pref:_}})}
                      </div>
                    </div>`:c}

                ${v?a`<div id="screensaver-camera-view-section" class="stack">
                      ${F.length===0?a`<div id="screensaver-camera-empty-hint" class="alert">
                            <div class="alert-body"><span>${e.t("dev_display.screensaver_camera_empty")}</span></div>
                            <button type="button" id="btn-ss-configure-cameras" @click=${()=>e.openSystemSection("shared_entities","card-cameras-doorbell")} class="btn btn-secondary btn-compact">${e.t("dev_display.screensaver_camera_configure")}</button>
                          </div>`:c}
                      <div class="settings-list">
                        ${M(e,"screensaver_camera_layout",{binding:{kind:"device",optionLabel:u=>e.t(u==="single"?"dev_display.screensaver_camera_layout_single":"dev_display.screensaver_camera_layout_grid")}})}
                        ${K==="single"&&F.length>0?ae({id:"cfg-screensaver_camera_entity",label:e.t("dev_display.screensaver_camera_single_label"),description:e.t("dev_display.screensaver_camera_single_desc"),disabled:!b,value:me,rawOptions:[{value:"",label:e.t("dev_display.screensaver_camera_single_auto")},...F.map(u=>({value:u,label:ee(u)}))],onChange:u=>e.entity.stageDeviceSetting("screensaver_camera_entity",u,"cfg-screensaver_camera_entity")}):c}
                        ${K==="grid"&&F.length>1?a`${ae({id:"cfg-screensaver_camera_grid_mode",label:e.t("dev_display.screensaver_camera_grid_label"),disabled:!b,value:G?"custom":"auto",rawOptions:[{value:"auto",label:e.t("dev_display.screensaver_camera_grid_auto")},{value:"custom",label:e.t("dev_display.screensaver_camera_grid_custom")}],onChange:u=>e.entity.stageDeviceSetting("screensaver_camera_grid_entities",u==="custom"?F.slice(0,Re.screensaver_camera_grid_max):[],"cfg-screensaver_camera_grid_mode")})}
                              ${G?["dev_display.screensaver_camera_slot_0","dev_display.screensaver_camera_slot_1","dev_display.screensaver_camera_slot_2","dev_display.screensaver_camera_slot_3"].slice(0,Math.min(Re.screensaver_camera_grid_max,F.length)).map((u,U)=>{let Qe=X[U]||"",ia=new Set(X.filter((Ve,He)=>He!==U)),Gt=`cfg-screensaver_camera_grid_${U}`;return ae({id:Gt,label:e.t(u),disabled:!b,value:Qe,rawOptions:[...U>0?[{value:"",label:e.t("dev_display.screensaver_camera_slot_empty")}]:[],...F.map(Ve=>({value:Ve,label:ee(Ve),disabled:ia.has(Ve)}))],onChange:Ve=>{let He=[...X];for(;He.length<=U;)He.push("");He[U]=Ve;let sa=He.filter((Tt,ca,ra)=>Tt&&F.includes(Tt)&&ra.indexOf(Tt)===ca);e.entity.stageDeviceSetting("screensaver_camera_grid_entities",sa.slice(0,Re.screensaver_camera_grid_max),Gt)}})}):c}`:c}
                        ${M(e,"screensaver_camera_clock",{description:e.t("dev_display.screensaver_camera_clock_desc"),binding:{kind:"device"}})}
                      </div>
                      ${T?c:a`<div role="status" class="alert alert-info">
                            <div class="alert-body">
                              <strong>${e.t("privacy.shield_title")}</strong>
                              <span>${e.t("privacy.shield_camera_desc")}</span>
                            </div>
                          </div>`}
                    </div>`:c}

                ${!B&&(!v||T)?a`<div class="settings-list">
                      ${H({id:"row-screensaver-preview",label:Se?e.t("dev_overview.qa_exit_screensaver"):e.t("dev_display.screensaver_preview_label"),description:Se?e.t("dev_display.screensaver_exit_desc"):void 0,control:a`<button
                          type="button"
                          id="btn-screensaver-preview"
                          ?disabled=${m||!k}
                          @click=${()=>{let u=Se?"deactivate_screensaver":"activate_screensaver",U=Se?e.t("dev_overview.qa_exit_screensaver"):e.t("dev_overview.qa_activate_screensaver");e.entity.runDeviceAction(u,e.t("sync.triggered_action",{label:U}))}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${Se?e.t("dev_display.exit_screensaver_btn"):e.t("dev_display.preview_btn")}
                        </button>`})}
                    </div>`:c}`}):c}

        ${ne?x({heading:a`<h2 class="card-title">${e.t("dev_display.card_voice_assistant")}</h2>`,headerActions:ot(Ee),contentClass:"settings-list",body:M(e,"va_visual_profile",{description:e.t("dev_display.voice_visual_profile_desc"),binding:{kind:"device",pref:ne}})}):c}

        ${s.length?x({id:"card-brightness",heading:a`<h2 class="card-title">${e.t("card.brightness")}</h2>`,subtitle:f?e.t("dev_display.bedtime_brightness_override_note"):xe,headerActions:Q||oe?a`${oe?a`<button type="button" id="btn-brightness-bedtime-mode" class="btn btn-secondary btn-compact" @click=${()=>e.openDeviceSection("power","card-bedtime-mode")}>${e.t("dev_display.configure_bedtime_mode")}</button>`:c}
                    ${Q?a`<button
                          type="button"
                          id="btn-configure-ambient-light"
                          class="btn btn-secondary btn-compact"
                          @click=${()=>{ge&&e.openFusionAreas.add(ge),e.openSystemSection("area_tracking",ge?`area-box-${ge}`:"card-area-presence")}}
                        >
                          ${e.t("dev_display.configure_ambient_light")}
                        </button>`:c}`:c,contentClass:"settings-list",body:s.map(u=>{let U=Q&&u.key==="day_brightness"?e.t("dev_display.bright_brightness_label"):Q&&u.key==="night_brightness"?e.t("dev_display.dark_brightness_label"):void 0,Qe=u.key==="auto_brightness_mode"?e.t(Q?"dev_display.auto_brightness_ambient_desc":qe?"dev_display.auto_brightness_schedule_desc":Me?"dev_display.auto_brightness_disabled_desc":"dev_display.auto_brightness_sun_desc"):Q&&u.key==="day_brightness"?ze?e.t("dev_display.bright_brightness_area_desc",{lux:Rt(Number(ke.illuminance_bright_lux??40),e.hass),unit:Ie,area:ye}):e.t("dev_display.bright_brightness_desc"):Q&&u.key==="night_brightness"?ze?e.t("dev_display.dark_brightness_area_desc",{lux:Rt(Number(ke.illuminance_dark_lux??.5),e.hass),unit:Ie,area:ye}):e.t("dev_display.dark_brightness_desc"):void 0;return M(e,u.key,{label:U,description:Qe,binding:{kind:"device",pref:u}})})}):c}
      </div>

      <div class="column">
        ${x({heading:a`<h2 class="card-title">${e.t("card.colors")}</h2>`,headerActions:ot(it),contentClass:"settings-list",body:a`${C?M(e,"accent_color",{binding:{kind:"device",pref:C}}):c}
            ${H({label:e.t("dev_display.custom_color_label"),forId:"dev-custom-color-select",description:e.t("dev_display.custom_color_desc"),control:a`<span class="swatch" style=${Jn} aria-hidden="true"></span>
                <select
                  id="dev-custom-color-select"
                  ?disabled=${!b}
                  .value=${L(Ne)}
                  @change=${u=>{let U=u.currentTarget.value;Je(U)&&e.entity.applyDeviceCustomColor(U,!0)}}
                >
                  ${l.some(u=>u.hex.toUpperCase()===Ne)?c:a`<option value=${Ne} .selected=${L(!0)}>${e.t("dev_display.current_color_option",{hex:Ne})}</option>`}
                  ${l.map(u=>{let U=u.hex.toUpperCase();return a`<option value=${U} .selected=${L(U===Ne)}>${u.name||U} (${U})</option>`})}
                </select>
                <button type="button" ?disabled=${!b} @click=${()=>e.tools.openColorWheelModal("device")} class="btn btn-secondary btn-compact">${e.t("dev_display.add_color_btn")}</button>`})}
            ${fe?M(e,"glass_style",{description:e.t("dev_display.glass_style_desc"),binding:{kind:"device",caps:r}}):c}`})}

        ${x({id:"card-device-wallpapers",heading:a`<h2 class="card-title">${e.t("card.wallpapers")}</h2>`,subtitle:e.t("dev_display.wallpapers_subtitle"),headerActions:a`${ot(it)}
            <button type="button" id="btn-manage-photo-library" @click=${()=>e.openSystemSection("photos")} class="btn btn-text btn-compact">${e.t("dev_display.manage_photo_library")}</button>`,contentClass:"stack",body:a`${An({id:"wp-status-row",thumbs:aa,shapeClass:$,title:Wt.title,meta:Wt.meta,actions:a`<button type="button" id="btn-choose-wallpaper" ?disabled=${!b} @click=${()=>e.entity.openPhotoPickerModal("wallpaper")} class="btn btn-primary btn-compact">${e.t("dev_display.choose_wallpaper")}</button>
                ${Ht?a`<button type="button" id="btn-turn-off-wp" ?disabled=${!b} @click=${()=>{e.entity.setDevicePhotoPool({target:"wallpaper",mode:"off",cycleMinutes:0},e.t("dev_display.turn_off_wallpaper"))}} class="btn btn-secondary btn-compact">${e.t("dev_display.turn_off_wallpaper")}</button>`:c}`})}
            ${ct==="collection"||ct==="custom"||Nt>0?a`<div class="settings-list">
                  ${Lt({store:e,rowId:"wp-rotation-row",controlId:"cfg-wallpaper_cycle_minutes",label:e.t("dev_display.rotation_interval_label"),value:Nt,values:jt,disabled:!b,onChange:u=>{e.entity.setWallpaperRotation(u)}})}
                </div>`:c}
            <div class="settings-list">
              ${M(e,"wallpaper_scrim",{rowId:"wp-scrim-row",description:e.t("dev_display.wallpaper_scrim_desc"),binding:{kind:"device"}})}
            </div>
            ${Kt?a`<div id="wp-weather-override-note" class="alert">
                  <div class="alert-body"><span>${Kt}</span></div>
                  <button type="button" id="btn-wp-open-interface" @click=${()=>e.openDeviceSection("interface","card-home-screen")} class="btn btn-text btn-compact">${e.t("dev_display.open_interface")}</button>
                </div>`:c}`})}
      </div>
    </div>
  </section>`}function Rn(e,n,t){let i=`dev_interface.activity_src_${n}`,r=e.t(i);return r===i?t:r}function Bn(e){let n=e.state,t=n?.config||{},i=n?.capabilities||{},r=n?.system_config?.remote_groups||[],l=e.can("devices.write"),o=(s,C=!0)=>et(e.entity.getPref(s)?.value??t[s],C),m=(s,C)=>String(e.entity.getPref(s)?.value??t[s]??C),$=e.entity.getPref("home_screen_enabled"),d=$?!!$.value:t.home_screen_enabled!==!1,b=e.entity.getPref("start_screen"),k=b?.options?.length?b.options:Jt,T=m("start_screen",d?"home":"time_app"),g=!d&&T==="home"?"time_app":T,P=d?null:Xt[g]||null,E=m("home_clock_tap_action","time_app"),S=o("home_show_time",!0),R=o("home_show_date",!0),W=o("home_show_weather",!0),_=o("weather_background",!0),w=t.activity_card!==!1,y=e.entity.getEnabledActivitySources(),O=new Set(y),B=new Map(At.map(s=>[s.token,s])),I=[...y.map(s=>B.get(s)).filter(s=>!!(s&&Be(s,i))).map(s=>({token:s.token,label:Rn(e,s.token,s.label),enabled:!0})),...At.filter(s=>!O.has(s.token)&&Be(s,i)).map(s=>({token:s.token,label:Rn(e,s.token,s.label),enabled:!1}))],p=["home_sun","home_moon"].map(s=>({token:s,label:e.tPrefLabel(s,e.entity.getPref(s)?.label),enabled:o(s,!0)})),h=e.entity.getDockItems(),N=e.entity.getPinnedItems(),q=e.entity.getEnabledHomeCategories(),z=e.entity.getEnabledAreaCategories(),A=new Map(Ut.map(s=>[s.token,s])),V=e.entity.getEnabledToolsItems().filter(s=>{let C=A.get(s);return C?Be(C,i):!0}).length,v=new Map(qt.map(s=>[s.token,s])),K=e.entity.getEnabledGamesItems().filter(s=>{let C=v.get(s);return C?Be(C,i):!0}).length,F=(n?.system_devices||[]).find(s=>s.subentry_id===e.activeSubentryId),ce=String(t.device_remote_group||F?.device_remote_group||"area_auto").trim()||"area_auto",re=o("show_utc_clock",!1),ee=Sn(e.entity.getPref("world_clocks")?.value??t.world_clocks??"").length,te=e.entity.getPref("clock_face")?.options||e.entity.getPrefSpec("clock_face")?.options||[],me=m("clock_face","minimal_digital"),X=e.tPrefOption("clock_face",(te.length>0&&!te.includes(me)?te[0]:void 0)??me),G=e.entity.getPref("time_format")?.value??t.time_format,Y=G!=null&&String(G).trim()!==""?String(G):lt(e.hass),pe=e.entity.getPref("time_format")?.options||e.entity.getPrefSpec("time_format")?.options||[],Ce=((pe.length>0&&!pe.includes(Y)?pe[0]:void 0)??Y).startsWith("24")?e.t("dev_interface.clock_24h"):e.t("dev_interface.clock_12h"),be=e.entity.getPrefSpec("calendar_lookahead_days"),we=e.entity.getPref("calendar_lookahead_days")?.options||be?.options||[],$e=m("calendar_lookahead_days",String(be?.default??"14")),Se=we.length>0&&!we.includes($e)?we[0]??"14":$e,Pe=e.entity.getPref("calendar_week_start")?.value??t.calendar_week_start,ne=Pe!=null&&String(Pe).trim()!==""?String(Pe):an(e.hass),f=e.entity.getSystemCameraEntities(),oe=e.entity.getVisibleCameras(),le=e.entity.getPinnedCamera(),Ee=n?.system_config?.camera_configs||{},it=new Map((n?.catalog?.cameras||[]).map(s=>[s.id,s])),Ue=le?String(Ee[le]?.label||"").trim()||_t(it.get(le)?.name,le):"",Le=m("camera_default_view","grid"),Me=Le==="pinned"&&Ue?e.t("dialogs.camera_default_pinned_option",{camera:Ue}):e.tPrefOption("camera_default_view",Le),qe=e.tPrefOption("camera_framing",m("camera_framing","uncropped")),Q=s=>D(s,e.hass,0),st=s=>{switch(s){case"app:pinned":{if(!N.length)return e.t("dev_interface.pinned_empty_meta");let C=un(i),J=mn(N,C.cols,C.rows).pageCount;return e.t("dev_interface.pinned_count_meta",{count:Q(N.length),shortcutWord:N.length===1?e.t("dev_interface.word_shortcut_one"):e.t("dev_interface.word_shortcut_many"),pages:Q(J),pageWord:J===1?e.t("dev_interface.word_page_one"):e.t("dev_interface.word_page_many")})}case"app:music":return e.t("dev_interface.music_meta",{art:e.tPrefOption("album_art_style",m("album_art_style","full_screen")),albums:e.tPrefOption("album_sort_order",m("album_sort_order","alphabetical"))});case"app:home_hub":return q.length===1?e.t("dev_interface.categories_enabled_one"):e.t("dev_interface.categories_enabled_many",{count:Q(q.length)});case"app:cameras":return f.length?oe.length===1?e.t("dev_interface.cameras_meta_one",{view:Me,framing:qe}):e.t("dev_interface.cameras_meta_many",{view:Me,framing:qe,count:Q(oe.length)}):e.t("dev_interface.cameras_empty_meta");case"app:area":return z.length===1?e.t("dev_interface.categories_enabled_one"):e.t("dev_interface.categories_enabled_many",{count:Q(z.length)});case"app:remote":return ce==="all"?e.t("dev_interface.remote_all"):ce.startsWith("group:")?r.find(C=>C.id===ce.slice(6))?.name||ce.slice(6):e.t("dev_interface.remote_follow_area");case"app:weather":return o("weather_app_background",!0)?e.t("dev_interface.weather_meta_live_sky"):e.t("dev_interface.weather_meta_wallpaper");case"app:time":return re&&ee>0?ee===1?e.t("dev_interface.time_utc_world_one"):e.t("dev_interface.time_utc_world_many",{count:Q(ee)}):ee>0?ee===1?e.t("dev_interface.time_world_one"):e.t("dev_interface.time_world_many",{count:Q(ee)}):re?e.t("dev_interface.time_local_utc"):e.t("dev_interface.time_local");case"app:clock":return`${X} \u2022 ${Ce}`;case"app:calendar":return e.t("dev_interface.calendar_meta",{tab:e.tPrefOption("calendar_default_tab",m("calendar_default_tab","overview")),days:Q(Number(Se)),weekday:e.tPrefOption("calendar_week_start",ne==="monday"?"monday":"sunday")});case"app:tools":return V===1?e.t("dev_interface.tools_enabled_one"):e.t("dev_interface.tools_enabled_many",{count:Q(V)});case"app:games":return K===1?e.t("dev_interface.games_enabled_one"):e.t("dev_interface.games_enabled_many",{count:Q(K)});default:return s}},kt=vn(n?.catalog?.shortcut_entities),ge=e.entity.isDevicePrefManagedByGroup("home_screen_enabled"),ye=new Set(h.filter(s=>tt(s)).map(s=>s.target)),je=Qt.filter(s=>!ye.has(s)),Ie=new Map,ke=h.map(s=>{let C=tt(s)?`native:${s.target}`:`custom:${s.kind}:${s.target}:${s.action}:${s.label}:${s.icon}`,J=(Ie.get(C)||0)+1;return Ie.set(C,J),J===1?C:`${C}#${J}`}),Oe=s=>{if(tt(s))return{title:mt.get(s.target)?.label||s.target,meta:st(s.target),icon:pt[s.target]||"mdi:apps"};if(s.kind==="route"){let fe=mt.get(s.target);return{title:s.label||fe?.label||s.target,meta:e.t("dev_interface.custom_route_meta",{target:fe?`${fe.group} \u2022 ${fe.label}`:s.target}),icon:s.icon||pt[s.target]||"mdi:apps"}}let C=kt.get(s.target),J=gn(s.target.split(".",1)[0]||"",s.action,fe=>e.t(fe));return{title:s.label||C?.name||s.target,meta:e.t(s.confirm?"dev_interface.custom_entity_confirm_meta":"dev_interface.custom_entity_tap_meta",{action:J,target:s.target}),icon:s.icon||C?.icon||"mdi:flash"}},Z=(s,C)=>M(e,s,{description:C,binding:{kind:"device",caps:i}}),xe=()=>Z("clock_face",e.t("dev_interface.clock_face_desc")),ze=(s,C,J,fe)=>{let Ye=Zt[s];return a`${Ye?a`<button type="button" aria-label=${e.t("action.configure_item",{item:C})} @click=${()=>e.entity.openAppConfigModal(Ye)} class="btn btn-secondary btn-compact">${e.t("action.configure")}</button>`:c}
      <input
        type="checkbox"
        role="switch"
        ?disabled=${fe}
        aria-label=${e.t("dev_interface.show_on_dock_aria",{title:C})}
        .checked=${L(J)}
        @change=${Ct=>e.entity.toggleNativeDockApp(s,Ct.currentTarget.checked)}
        class="switch"
      />`};return a`<section id="view-interface">
    ${_e(e)}
    <div class="columns">
      <div class="column">
        ${x({id:"card-home-screen",handoffActive:e.isHandoffTarget("card-home-screen"),heading:a`<h2 class="card-title">${e.t("card.home_screen")}</h2>`,headerActions:ge?a`<span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:ge})}</span>`:c,contentClass:"settings-list",body:a`${Z("home_screen_enabled",e.t("dev_interface.enable_home_desc"))}
            ${P?H({label:e.tPrefLabel("start_screen"),forId:"cfg-start_screen",description:e.t("dev_interface.start_screen_single_desc"),control:a`<select
                      id="cfg-start_screen"
                      ?disabled=${!l}
                      .value=${L(g)}
                      @change=${s=>e.entity.stageDeviceSetting("start_screen",s.currentTarget.value,"cfg-start_screen")}
                    >
                      ${k.filter(s=>s!=="home").map(s=>a`<option value=${s} .selected=${L(s===g)}>${e.tPrefOption("start_screen",s)}</option>`)}
                    </select>
                    <button type="button" id="btn-configure-start-screen" @click=${()=>e.entity.openAppConfigModal(P)} class="btn btn-secondary btn-compact">${e.t("action.configure")}</button>`}):M(e,"start_screen",{description:d?e.t("dev_interface.start_screen_multi_desc"):e.t("dev_interface.start_screen_single_desc"),binding:{kind:"device",excludeOptions:d?void 0:["home"],fallbackValue:d?"home":"time_app"}})}
            ${d?Z("return_to_home_timeout",e.t("dev_interface.return_timeout_desc")):c}
            ${Z("time_format",e.t("dev_interface.time_format_desc"))}
            ${(!d||!S)&&g==="clock_face"?xe():c}
            ${d?a`<h3 class="subsection-title">${e.t("dev_interface.section_home_elements")}</h3>
                  ${Z("home_show_time")}
                  ${S?a`${Z("home_clock_tap_action",e.t("dev_interface.home_clock_tap_desc"))}
                        ${E==="clock_face"||g==="clock_face"?xe():c}`:c}
                  ${Z("home_show_date")}
                  ${R?Z("home_date_tap_action",e.t("dev_interface.home_date_tap_desc")):c}
                  ${Z("home_show_weather")}
                  ${W?Z("home_weather_tap_action",e.t("dev_interface.home_weather_tap_desc")):c}
                  ${Z("home_show_battery")}
                  ${Z("wake_greeting",e.t("dev_interface.wake_greeting_desc"))}
                  ${ue({id:"cfg-activity_card",label:e.tPrefLabel("activity_card"),description:e.t("dev_interface.activity_card_desc"),disabled:!l,checked:w,onChange:s=>e.entity.stageDeviceSetting("activity_card",s,"cfg-activity_card")})}
                  ${w?H({id:"activity-sources",label:e.tPrefLabel("activity_sources"),description:e.t("dev_interface.activity_sources_desc"),stacked:!0,control:Et({id:"activity-sources-pills",ariaLabel:e.tPrefLabel("activity_sources"),items:l?I:I.map(s=>({...s,disabled:!0})),onToggle:(s,C)=>e.entity.toggleActivitySource(s,C),onReorder:l?(s,C)=>e.entity.reorderActivitySources(s,C):void 0,overlay:e.localeOverlay})}):c}
                  <h3 class="subsection-title">${e.t("dev_interface.section_home_background")}</h3>
                  ${Z("weather_background",e.t("dev_interface.weather_bg_desc"))}
                  ${_?H({id:"weather-celestial-bodies",label:e.t("dev_interface.sun_moon_label"),description:e.t("dev_interface.sun_moon_desc"),control:Et({id:"weather-celestial-pills",ariaLabel:e.t("dev_interface.sun_moon_label"),items:l?p:p.map(s=>({...s,disabled:!0})),onToggle:(s,C)=>e.entity.stageDeviceSetting(s,C),overlay:e.localeOverlay})}):c}`:c}`})}
      </div>

      <div class="column">
        ${d?x({id:"card-app-dock",heading:a`<h2 class="card-title">${e.t("card.app_dock")}</h2>`,headerActions:ge?a`<span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:ge})}</span>`:c,contentClass:"stack",body:a`<p class="row-description">${e.t("dev_interface.app_dock_desc")}</p>
                <div id="dock-shortcuts-container" class="stack">
                  ${wn({id:"dock-shortcuts-list",ariaLabel:e.t("dev_interface.active_dock_aria"),items:h,rowClass:"dock-row",getKey:(s,C)=>ke[C]??String(C),getLabel:s=>Oe(s).title,canMoveItem:()=>l,onReorder:(s,C)=>e.entity.reorderShortcutItems("dock_items",s,C),renderContent:s=>{let C=Oe(s);return a`<div class="input-action-row">
                        <span class=${bn(s.badge_style,s.accent)} style=${_n(s.accent)||c} aria-hidden="true">
                          <ha-icon .icon=${C.icon} aria-hidden="true"></ha-icon>
                        </span>
                        <div class="shortcut-item-info">
                          <span class="shortcut-item-title">${C.title}</span>
                          <span class="shortcut-item-meta">${C.meta}</span>
                        </div>
                      </div>`},renderActions:(s,C)=>{let J=Oe(s);return tt(s)?ze(s.target,J.title,!0,!l):a`<button type="button" ?disabled=${!l} aria-label=${e.t("action.edit_item",{item:J.title})} @click=${()=>e.entity.openShortcutModal("dock_items",C)} class="btn btn-secondary btn-compact">${e.t("action.edit")}</button>
                        ${dn(e.t("action.remove_item",{item:J.title}),()=>e.entity.removeShortcutItem("dock_items",C),!l)}`},overlay:e.localeOverlay})}
                  <div class="dock-row shortcut-item-locked">
                    <span class="shortcut-icon-badge" aria-hidden="true">
                      <ha-icon .icon=${"mdi:cog"} aria-hidden="true"></ha-icon>
                    </span>
                    <div class="shortcut-item-info">
                      <span class="shortcut-item-title">${e.t("dev_interface.settings_title")}</span>
                      <span class="shortcut-item-meta">${e.t("dev_interface.settings_locked_meta")}</span>
                    </div>
                  </div>
                </div>
                <div class="shortcut-toolbar">
                  <button type="button" id="btn-add-dock-item" ?disabled=${!l||h.length>=Dt} @click=${()=>e.entity.openShortcutModal("dock_items",null)} class="btn btn-secondary">${e.t("action.add_custom_shortcut")}</button>
                  <button type="button" id="btn-reset-dock-items" ?disabled=${!l} @click=${()=>e.entity.requestResetDockItems()} class="btn btn-text">${e.t("action.reset_default_dock")}</button>
                </div>
                ${je.length>0?a`<div id="dock-hidden-native-apps" class="stack" role="group" aria-label=${e.t("dev_interface.hidden_from_dock")}>
                      <h3 class="subsection-title">${e.t("dev_interface.hidden_from_dock")}</h3>
                      ${Te(je,s=>s,s=>{let C=mt.get(s)?.label||s;return a`<div class="dock-row shortcut-item-hidden">
                            <span class="shortcut-icon-badge" aria-hidden="true">
                              <ha-icon .icon=${pt[s]||"mdi:apps"} aria-hidden="true"></ha-icon>
                            </span>
                            <div class="shortcut-item-info">
                              <span class="shortcut-item-title">${C}</span>
                              <span class="shortcut-item-meta">${st(s)}</span>
                            </div>
                            ${ze(s,C,!1,!l||h.length>=Dt)}
                          </div>`})}
                    </div>`:c}`}):c}
      </div>
    </div>
  </section>`}function Mt(e,n){let{curDevEntry:t,isBleOnly:i}=n,r=e.state,l=r?.config||{},o=String(l.effective_ble_category||t?.ble_category||"ble_tag"),m=String(l.ble_category||"auto").trim().toLowerCase(),$=m==="phone"||m==="ble_tag"?m:"auto",d=r?.device_groups||[],b=String(l.device_group||"custom").trim()||"custom",k=b==="custom"||d.some(R=>R.id===b)?b:"custom",T=r?.system_config?.remote_groups||[],g=String(l.device_remote_group||t?.device_remote_group||"area_auto").trim()||"area_auto",P=g==="all"?e.t("dev_overview.remote_all_system"):g.startsWith("group:")?T.find(R=>R.id===g.slice(6))?.name||g.slice(6):e.t("dev_overview.remote_follow_area"),E=e.can("devices.write"),S=e.can("groups.write");return x({id:"card-device-assignments",title:e.t("card.assignments"),contentClass:"settings-list",body:a`${i?ae({id:"cfg-ble_category",label:e.t("dev_overview.device_category_label"),description:e.t("dev_overview.device_category_desc"),disabled:!E,value:$,rawOptions:[{value:"auto",label:e.t("dev_overview.auto_category_option",{category:e.t(o==="phone"?"status.phone":"status.ble_tag")})},{value:"phone",label:e.t("status.phone")},{value:"ble_tag",label:e.t("status.ble_tag")}],onChange:R=>e.entity.stageDeviceSetting("ble_category",R,"cfg-ble_category")}):H({label:e.t("dev_overview.device_group_label"),forId:"cfg-device_group",description:e.t(k==="custom"?"dev_overview.device_group_custom_desc":"dev_overview.device_group_preset_desc"),control:a`<select
                id="cfg-device_group"
                ?disabled=${!E}
                .value=${L(k)}
                @change=${R=>e.entity.stageDeviceSetting("device_group",R.currentTarget.value,"cfg-device_group")}
              >
                <option value="custom" .selected=${L(k==="custom")}>${e.t("common.custom")}</option>
                ${d.map(R=>a`<option value=${R.id} .selected=${L(R.id===k)}>${R.name}</option>`)}
              </select>
              ${k==="custom"?a`<button type="button" id="btn-save-custom-group" ?disabled=${!S} @click=${()=>e.groups.openSaveGroupModal()} class="btn btn-secondary btn-compact">${e.t("action.save_custom_group")}</button>`:c}
              <button type="button" id="btn-manage-groups" @click=${()=>e.openManageGroups(k)} class="btn btn-text btn-compact">${e.t("action.manage_groups")}</button>`})}
      ${ae({id:"cfg-assigned_person",label:e.t("dev_overview.assigned_person_label"),description:e.t("dev_overview.assigned_person_desc"),disabled:!E,value:l.assigned_person,choices:r?.catalog?.persons,emptyOptionLabel:e.t("dev_overview.unassigned_option"),onChange:R=>e.entity.stageDeviceSetting("assigned_person",R,"cfg-assigned_person")})}
      ${i?c:H({label:e.t("dev_overview.remote_group_label"),description:e.t("dev_overview.remote_group_desc"),control:a`<span class="chip">${P}</span>
              <button type="button" id="btn-configure-remote-group" @click=${()=>e.entity.openAppConfigModal("remote")} class="btn btn-text btn-compact">${e.t("action.configure")}</button>`})}`})}var En=5;function nt(e){return e!=null&&Number.isFinite(Number(e))}function oa(e,n){return[...n].toSorted((t,i)=>{if(!!t.is_winner!=!!i.is_winner)return t.is_winner?-1:1;if(t.is_fresh!==!1!=(i.is_fresh!==!1))return t.is_fresh!==!1?-1:1;let r=nt(t.effective_rssi)?Number(t.effective_rssi):-999,l=nt(i.effective_rssi)?Number(i.effective_rssi):-999;return r!==l?l-r:Ae(t.area_name||t.scanner_name||t.scanner_source||"",i.area_name||i.scanner_name||i.scanner_source||"",e.hass)})}function Ln(e,n){let t=oa(e,n.curDevEntry?.ble_survey_rows||[]),i=t.slice(0,En),r=t.slice(En),l=o=>{let m=o.area_name||o.scanner_name||o.scanner_source||e.t("common.unknown"),$=o.scanner_name||o.scanner_source||"",d=nt(o.effective_rssi),b=d?Number(o.effective_rssi):null,k=d?`${D(b,e.hass,0)} dBm`:e.t("signal.no_reading"),T=nt(o.distance_m)?` \u2022 ~${Ze(Number(o.distance_m),e.hass)}`:"",g=[];$&&$.toLowerCase()!==m.toLowerCase()&&g.push($),nt(o.age_seconds)?g.push(`${sn(Number(o.age_seconds),e.hass)}${o.is_fresh===!1?e.t("presence_sys.stale_suffix"):""}`):o.is_fresh===!1&&g.push(e.t("presence_sys.stale_suffix").trim());let P=`--signal-pct:${d?ut(b):0}%`;return a`<div class="ble-proxy-row">
      <div class="ble-proxy-row-head">
        <span class="ble-proxy-row-title">
          <span class=${o.is_winner?"status-dot online":"status-dot"} aria-hidden="true"></span>
          <span>${m}</span>
          ${o.is_winner?a`<span class="chip chip-primary">${e.t("dev_overview.closest_badge")}</span>`:c}
        </span>
        <span class="ble-proxy-row-metric">${k}${T}</span>
      </div>
      ${g.length>0?a`<span class="ble-proxy-row-meta">${g.join(" \u2022 ")}</span>`:c}
      ${d?a`<span class="signal-track" aria-hidden="true"><span class="signal-fill${b!==null&&b<-80?" low":""}" style=${P}></span></span>`:c}
    </div>`};return x({id:"card-ble-nearby-proxies",title:e.t("card.nearby_proxies"),headerActions:t.length>0?a`<span class="chip ${t.some(o=>o.is_winner)?"chip-primary":""}">
            ${t.length===1?e.t("sys_overview.proxies_one"):e.t("sys_overview.proxies_many",{count:D(t.length,e.hass,0)})}
          </span>`:c,contentClass:"stack",body:t.length>0?a`${i.map(l)}
            ${r.length>0?a`<details id="overview-more-proxies-drawer" class="sub-collapsible">
                  <summary>${e.t("dev_overview.more_proxies_drawer",{count:D(r.length,e.hass,0)})}</summary>
                  <div class="card-content stack">${r.map(l)}</div>
                </details>`:c}`:a`<div class="stack">
            <p class="empty-state">${e.t("dev_overview.no_nearby_proxies")}</p>
            <div class="input-action-row">
              <button type="button" @click=${()=>e.switchView("presence")} class="btn btn-text btn-compact">${e.t("dev_overview.open_in_presence")}</button>
            </div>
          </div>`,footerActions:t.length>0?a`<button type="button" @click=${()=>e.switchView("presence")} class="btn btn-text">${e.t("dev_overview.open_in_presence")}</button>`:c})}var la={find_my:"dev_overview.qa_find_my",trigger_va:"dev_overview.qa_trigger_va",activate_screensaver:"dev_overview.qa_activate_screensaver",deactivate_screensaver:"dev_overview.qa_exit_screensaver",restart:"dev_overview.qa_restart"};function at(e){if(e.device_command)return e.device_command;if(e.device_class==="identify")return"find_my";if(e.device_class==="restart")return"restart";let n=(e.key||e.entity_id.split(".",2)[1]||"").toLowerCase();return n==="find_my"||n.endsWith("_find_my_device")||n.endsWith("_find_my")?"find_my":n==="trigger_va"||n.endsWith("_trigger_voice_assistant")||n.endsWith("_trigger_va")?"trigger_va":n==="activate_screensaver"||n.endsWith("_activate_screensaver")?"activate_screensaver":n==="deactivate_screensaver"||n.endsWith("_deactivate_screensaver")?"deactivate_screensaver":n==="hibernate"||n.endsWith("_hibernate_device")||n.endsWith("_hibernate")?"hibernate":n==="restart"||n.endsWith("_actions_restart_device")?"restart":""}function da(e,n){let t=e.hass?.states?.[n]?.attributes?.friendly_name;if(typeof t=="string"&&t.trim())return t.trim();let i=(e.state?.catalog?.ma_speakers||[]).find(l=>l.id===n)?.name||"",r=` (${n})`;return i.endsWith(r)&&i.slice(0,-r.length).trim()?i.slice(0,-r.length).trim():i.trim()||n}function Mn(e,n){let{isBleOnly:t,isOffline:i}=n;if(t)return c;let r=e.state,l=r?.config||{},o=r?.live||{},m=e.entity.getSectionItems("actions"),$=(r?.quick_actions||[]).map(y=>{let O=y.device_command||y.key,B=la[O],I=y.device_class||(O==="find_my"?"identify":O==="restart"?"restart":void 0);return{entity_id:`cmd:${y.key}`,domain:"button",name:B?e.t(B):Xe(y.label),state:y.state,key:y.key,device_command:y.device_command,...I!==void 0?{device_class:I}:{}}}),d=new Set($.map(y=>at(y)).filter(Boolean)),b=$.concat(m.filter(y=>y.domain==="button"&&(!at(y)||!d.has(at(y))))),k=b.filter(y=>at(y)!=="restart"),T=b.find(y=>at(y)==="restart")||null,g=r?.speaker_volume?.entity_id||"",P=m.filter(y=>y.domain!=="button");r?.speaker_volume&&!P.some(y=>y.entity_id===g)&&P.push(r.speaker_volume);let E=String(o.local_speaker||g).trim(),S=String(l.default_speaker||"").trim(),R=S&&S!==E?e.t("dev_overview.speaker_volume_desc_remote",{speaker:da(e,S)}):e.t("dev_overview.speaker_volume_desc"),W=e.entity.getPref("do_not_disturb"),_=i?P.map(y=>({...y,state:"unavailable"})):P,w=k.length>0||!!W||_.length>0||!!T;return x({id:"card-device-quick-actions",title:e.t("card.quick_actions"),contentClass:"settings-list",body:w?a`${$n(e,k,i)}
          ${W?M(e,"do_not_disturb",{binding:{kind:"device",pref:W}}):c}
          ${_.map(y=>ie(e,y,g&&y.entity_id===g?R:void 0))}
          ${T?H({id:"row-restart-device",label:e.t("dev_overview.restart_device"),description:e.t("dev_overview.restart_device_desc"),control:a`<button
                  type="button"
                  id="btn-restart-device"
                  data-entity-id=${T.entity_id}
                  ?disabled=${i||!e.can("devices.operate")||String(T.state??"")==="unavailable"}
                  @click=${()=>e.entity.requestRestartDevice(T)}
                  class="btn btn-danger btn-compact"
                >
                  ${e.t("dev_overview.restart_btn")}
                </button>`}):c}`:a`<p class="empty-state">${e.t("dev_overview.empty_quick_actions")}</p>`})}var _a="M12,6.5A2.5,2.5 0 0,1 14.5,9A2.5,2.5 0 0,1 12,11.5A2.5,2.5 0 0,1 9.5,9A2.5,2.5 0 0,1 12,6.5M12,2A7,7 0 0,1 19,9C19,14.25 12,22 12,22C12,22 5,14.25 5,9A7,7 0 0,1 12,2M12,4A5,5 0 0,0 7,9C7,10 7,12 12,18.71C17,12 17,10 17,9A5,5 0 0,0 12,4Z",ua="M16,20H8V6H16M16.67,4H15V2H9V4H7.33A1.33,1.33 0 0,0 6,5.33V20.67C6,21.4 6.6,22 7.33,22H16.67A1.33,1.33 0 0,0 18,20.67V5.33C18,4.6 17.4,4 16.67,4Z",ma="M16,7V3H14V7H10V3H8V7H8C7,7 6,8 6,9V14.5L9.5,18V21H14.5V18L18,14.5V9C18,8 17,7 16,7M16,13.67L12.5,17.17V19H11.5V17.17L8,13.67V9H16V13.67Z",pa="M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12C22,10.84 21.79,9.69 21.39,8.61L19.79,10.21C19.93,10.8 20,11.4 20,12A8,8 0 0,1 12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4C12.6,4 13.2,4.07 13.79,4.21L15.4,2.6C14.31,2.21 13.16,2 12,2M19,2A2,2 0 0,0 17,4A2,2 0 0,0 19,6A2,2 0 0,0 21,4A2,2 0 0,0 19,2M12,6A6,6 0 0,0 6,12A6,6 0 0,0 12,18A6,6 0 0,0 18,12H16A4,4 0 0,1 12,16A4,4 0 0,1 8,12A4,4 0 0,1 12,8V6M12,10A2,2 0 0,0 10,12A2,2 0 0,0 12,14A2,2 0 0,0 14,12A2,2 0 0,0 12,10Z",va="M12,21L15.6,16.2C14.6,15.45 13.35,15 12,15C10.65,15 9.4,15.45 8.4,16.2L12,21M12,3C7.95,3 4.21,4.34 1.2,6.6L3,9C5.5,7.12 8.62,6 12,6C15.38,6 18.5,7.12 21,9L22.8,6.6C19.79,4.34 16.05,3 12,3M12,9C9.3,9 6.81,9.89 4.8,11.4L6.6,13.8C8.1,12.67 9.97,12 12,12C14.03,12 15.9,12.67 17.4,13.8L19.2,11.4C17.19,9.89 14.7,9 12,9Z",ba="M14.88,16.29L13,18.17V14.41M13,5.83L14.88,7.71L13,9.58M17.71,7.71L12,2H11V9.58L6.41,5L5,6.41L10.59,12L5,17.58L6.41,19L11,14.41V22H12L17.71,16.29L13.41,12L17.71,7.71Z",ga="M17,17H7V7H17M21,11V9H19V7C19,5.89 18.1,5 17,5H15V3H13V5H11V3H9V5H7C5.89,5 5,5.89 5,7V9H3V11H5V13H3V15H5V17A2,2 0 0,0 7,19H9V21H11V19H13V21H15V19H17A2,2 0 0,0 19,17V15H21V13H19V11M15,15H9V9H15V15Z",fa="M21.41,11.58L12.41,2.58C12.05,2.22 11.55,2 11,2H4C2.9,2 2,2.9 2,4V11C2,11.55 2.22,12.05 2.59,12.42L11.59,21.42C11.95,21.78 12.45,22 13,22C13.55,22 14.05,21.78 14.41,21.41L21.41,14.41C21.78,14.05 22,13.55 22,13C22,12.45 21.77,11.94 21.41,11.58M13,20.01L4,11V4H11V3.99L20,12.99L13,20.01M6.5,5A1.5,1.5 0 0,1 8,6.5A1.5,1.5 0 0,1 6.5,8A1.5,1.5 0 0,1 5,6.5A1.5,1.5 0 0,1 6.5,5Z";function ya(e,n){return n===null||!Number.isFinite(n)?e.t("signal.no_reading"):n>=-60?e.t("signal.excellent"):n>=-70?e.t("signal.good"):n>=-80?e.t("signal.fair"):e.t("signal.weak")}function Fe(e){return e!=null&&Number.isFinite(Number(e))}function In(e,n){let{curDevEntry:t,winRow:i,isBleOnly:r,hasOpenInHa:l}=n,o=e.state,m=o?.config||{},$=o?.live||{},d=o?.links||{},b=o?.capabilities||{},k=o?.esphome,T=!!(b.has_battery||t?.has_battery),g=!r&&T&&Fe(t?.battery_level),P=g?Math.max(0,Math.min(100,Math.round(Number(t?.battery_level)))):0,E=`--signal-pct:${P}%`,S=t?.is_charging?e.t("status.charging"):t?.is_usb_connected?e.t("status.plugged_in"):g?e.t("status.on_battery"):e.t("dev_overview.waiting_for_reading"),R=i||(t?.ble_survey_rows||[]).find(ve=>ve.is_winner),W=Fe(t?.ble_winning_rssi)?Number(t.ble_winning_rssi):Fe(R?.effective_rssi)?Number(R.effective_rssi):null,_=Fe(t?.ble_winning_distance_m)?Number(t.ble_winning_distance_m):Fe(R?.distance_m)?Number(R.distance_m):null,w=!r&&Fe(t?.wifi_rssi)?Number(t.wifi_rssi):r&&W!==null?W:null,y=w!==null&&Number.isFinite(w),O=y?`${D(w,e.hass,0)} dBm`:e.t("common.unknown"),B=`--signal-pct:${y?ut(w):0}%`,I=!!t?.has_assigned_area,p=(I?t?.area_label:void 0)||$.active_area_name||e.t("common.unknown"),h=String(m.effective_ble_category||t?.ble_category||"ble_tag"),N=$.ble_closest_proxy&&_!==null?` (~${Ze(_,e.hass)})`:"",q=m.ble_beacon_enabled??e.entity.getPref("ble_beacon_enabled")?.value,z=e.t(r?h==="phone"?"status.phone":"status.ble_tag":I?"status.stationary":"status.roaming"),A=(r||b.has_ble_beacon&&q)&&$.ble_closest_proxy?`${z} \u2022 ${$.ble_closest_proxy}${N}`:z,V=String($.device_sw_version||k?.device?.sw_version||"").replace(/^v/i,""),v=V?`v${V}`:e.t("common.unknown"),K=(k?.sections||[]).flatMap(ve=>(ve.items||[]).filter(Ce=>Ce.domain==="update")),F=String($.fw_update_entity||K[0]?.entity_id||"").trim(),ce=F?K.find(ve=>ve.entity_id===F):K[0],re=String(ce?.state??(F?e.hass?.states?.[F]?.state:"")??"").trim(),ee=!!(F&&re&&re!=="unavailable"&&re!=="unknown"),te=t?.is_online!==!1,me=$.firmware_outdated?e.t("status.firmware_update_required"):te&&$.fw_update_available?e.t("status.update"):te&&ee?e.t("status.up_to_date"):e.t("common.unknown"),X="chip",G="status-dot",Y=e.t("common.unknown");r?t?.status_code==="online"||t?.is_online||R||W!==null?(X="chip chip-success",G="status-dot online",Y=e.t("status.online")):t?.status_code==="scanning"?Y=e.t("status.scanning"):t?.status_code==="away"?Y=e.t("status.away"):t?.status_label&&(Y=t.status_label):t?.is_online&&($.firmware_outdated||$.fw_update_available)?(X="chip chip-warning",G="status-dot update",Y=e.t($.firmware_outdated?"status.firmware_update_required":"status.update")):t?.is_online?(X="chip chip-success",G="status-dot online",Y=e.t("status.online")):t?.is_online===!1&&(Y=e.t($.is_ble_sleep_expected?"status.sleeping":"status.offline"));let pe=T?a`<span class="status-tile-head">${De(ua)}<span>${e.t("dev_overview.tile_battery")}</span></span>
        <strong class="status-tile-value">${g?dt(t?.battery_level,e.hass):e.t("common.unknown")}</strong>
        <span class="status-tile-meta">${S}</span>
        ${g?a`<span class="signal-track" aria-hidden="true"><span class="signal-fill${P<=20&&!t?.is_charging?" low":""}" style=${E}></span></span>`:c}`:a`<span class="status-tile-head">${De(ma)}<span>${e.t("dev_overview.tile_power")}</span></span>
        <strong class="status-tile-value">${e.t("status.plugged_in")}</strong>
        <span class="status-tile-meta">${e.t("status.sleep_wake_active")}</span>`;return x({id:"card-device-status",heading:a`<h2 class="card-title">${e.t("card.status")}</h2>`,headerActions:a`${l?a`<button type="button" id="btn-open-in-ha" @click=${()=>e.openDeviceInHa(r)} class="btn btn-text btn-compact">
            ${e.t(!r&&d.esphome_device_id?"action.open_esphome_device":"action.open_device_page")}
          </button>`:c}
      ${e.activeSubentryId&&e.can("backup.manage")?a`<button type="button" id="btn-overview-download-backup" @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}} class="btn btn-text btn-compact">${e.t("action.download_backup")}</button>`:c}
      <span id="st-status-chip" class=${X}><span class=${G} aria-hidden="true"></span>${Y}</span>`,contentClass:"stack",body:a`<div class="status-tiles">
      <button type="button" @click=${()=>e.switchView("presence")} class="status-tile">
        <span class="status-tile-head">
          ${De(_a)}
          <span id="st-area-label">${e.t(I?"dev_overview.tile_area":"dev_overview.tile_current_area")}</span>
        </span>
        <strong class="status-tile-value">${p}</strong>
        <span class="status-tile-meta">${A}</span>
      </button>

      ${r?a`<button type="button" @click=${()=>e.switchView("presence")} class="status-tile">
            <span class="status-tile-head">${De(pa)}<span>${e.t("dev_overview.tile_closest_proxy")}</span></span>
            <strong class="status-tile-value">${$.ble_closest_proxy||e.t("common.unknown")}</strong>
            <span class="status-tile-meta">${_!==null?`~${Ze(_,e.hass)}`:e.t("dev_overview.ble_presence_meta")}</span>
          </button>`:e.deviceHasView("power")?a`<button type="button" @click=${()=>e.switchView("power")} class="status-tile">${pe}</button>`:a`<div class="status-tile">${pe}</div>`}

      <button
        type="button"
        @click=${()=>r?e.switchView("presence"):e.openDeviceSection("system","card-device-diagnostics")}
        class="status-tile"
      >
        <span class="status-tile-head">
          ${De(r?ba:va)}
          <span id="st-wifi-label">${e.t(r?"dev_overview.tile_ble_signal":"dev_overview.tile_wifi_signal")}</span>
        </span>
        <strong class="status-tile-value">${O}</strong>
        <span class="status-tile-meta">${ya(e,w)}</span>
        ${y?a`<span class="signal-track" aria-hidden="true"><span class="signal-fill${w!==null&&w<-80?" low":""}" style=${B}></span></span>`:c}
      </button>

      ${r?a`<button type="button" @click=${()=>e.openDeviceSection("presence","card-ble-identity")} class="status-tile">
            <span class="status-tile-head">${De(fa)}<span>${e.t("dev_overview.tile_ble_target")}</span></span>
            <strong class="status-tile-value"><code>${m.ble_target_address||e.t("common.unknown")}</code></strong>
            <span class="status-tile-meta">${e.t("dev_overview.ble_address_meta")}</span>
          </button>`:a`<button type="button" @click=${()=>e.openDeviceSection("system","card-device-diagnostics")} class="status-tile">
            <span class="status-tile-head">${De(ga)}<span>${e.t("dev_overview.tile_firmware")}</span></span>
            <strong class="status-tile-value">${v}</strong>
            <span class="status-tile-meta">${me}</span>
          </button>`}
    </div>`})}var On=[{time:"07:00",enabled:!1,recurrence:1},{time:"08:30",enabled:!1,recurrence:2}];function ha(e){let n=(e||"").trim(),t=/^(\d{1,2}):(\d{2})\|([01])\|([0-3])$/.exec(n);if(!t)return null;let i=Number(t[1]),r=Number(t[2]);return i<0||i>23||r<0||r>59?null:{time:`${String(i).padStart(2,"0")}:${String(r).padStart(2,"0")}`,enabled:t[3]==="1",recurrence:Number(t[4])}}function Nn(e){if(e==null)return On.map(r=>({...r}));let n=String(e).trim();if(!n)return[];let t=n.split(";").map(r=>r.trim()).filter(r=>r.length>0).slice(0,We);if(t.length===0)return[];let i=[];for(let r of t){let l=ha(r);if(!l)return On.map(o=>({...o}));i.push(l)}return i}function gt(e){return e.slice(0,We).map(n=>`${n.time}|${n.enabled?1:0}|${n.recurrence}`).join(";")}function ft(e){let n=Math.max(0,Math.floor(Number(e)||0)),t=Math.floor(n/3600),i=Math.floor(n%3600/60),r=n%60;return t>0?`${String(t).padStart(2,"0")}:${String(i).padStart(2,"0")}:${String(r).padStart(2,"0")}`:`${String(i).padStart(2,"0")}:${String(r).padStart(2,"0")}`}var Vn=new WeakMap;function wa(e,n){let t=e.activeSubentryId||"",i=Vn.get(e);for((!i||i.subentryId!==t)&&(i={subentryId:t,keys:[],seq:0},Vn.set(e,i));i.keys.length<n;)i.keys.push(`alarm-slot-${++i.seq}`);return i.keys.length>n&&(i.keys.length=n),i}function $a(e,n){if(n.running&&n.ends_at){let t=Date.parse(n.ends_at);if(Number.isFinite(t))return Math.max(0,Math.ceil((t-e.liveClockNowMs)/1e3))}return Math.max(0,Math.round(Number(n.remaining_sec??n.duration_sec??0)))}function Hn(e,n){let{isBleOnly:t,isOffline:i}=n;if(t)return c;let r=e.state,l=r?.config||{},o=r?.live||{},$=e.entity.getPref("alarms_summary")?.value??(l.alarms_summary!==void 0?l.alarms_summary:en),d=Nn($),b=wa(e,d.length),k=(p,h,N)=>{let q=d[p];if(!q)return;let z={...q,...h};if(!/^\d{2}:\d{2}$/.test(z.time))return;let A=d.map((V,v)=>v===p?z:{...V});e.entity.stageDeviceSetting("alarms_summary",gt(A),N)},T=()=>{if(d.length>=We)return;b.keys.push(`alarm-slot-${++b.seq}`);let p=[...d.map(h=>({...h})),{time:"08:00",enabled:!1,recurrence:0}];e.entity.stageDeviceSetting("alarms_summary",gt(p),`cfg-alarm_${p.length}_time`)},g=p=>{if(p<0||p>=d.length)return;b.keys.splice(p,1);let h=d.filter((N,q)=>q!==p).map(N=>({...N}));e.entity.stageDeviceSetting("alarms_summary",gt(h))},E=(Array.isArray(o.timer_slots)?o.timer_slots:[]).map((p,h)=>({slot:p,idx:h})).filter(({slot:p})=>!!(p.running||p.paused||p.running===void 0&&p.paused===void 0&&(Number(p.remaining_sec??p.duration_sec??0)>0||p.ends_at))),S=!!(o.timer_running||o.timer_paused),R=!!(o.stopwatch_running||o.stopwatch_paused),W=d.filter(p=>p.enabled).toSorted((p,h)=>Ae(p.time,h.time,e.hass)),_=W[0],w=_?e.t("dev_overview.alarms_enabled_summary",{count:D(W.length,e.hass,0),nextTime:nn(_.time,ln(e),e.hass)}):e.t("common.all_off"),y=[{value:0,label:e.t("dev_overview.alarm_rec_daily")},{value:1,label:e.t("dev_overview.alarm_rec_weekdays")},{value:2,label:e.t("dev_overview.alarm_rec_weekends")},{value:3,label:e.t("dev_overview.alarm_rec_once")}],O=e.can("devices.operate"),B=e.can("devices.write"),I=p=>a`<button
    type="button"
    id=${p?"btn-cancel-timer":c}
    ?disabled=${i||!O}
    @click=${()=>{e.entity.runDeviceAction("cancel_timer",e.t("dev_overview.cancelled_timer_toast"))}}
    class="btn btn-secondary btn-compact"
  >
    ${e.t("dev_overview.cancel_timer")}
  </button>`;return x({id:"card-device-timers-alarms",title:e.t("card.timers_alarms"),body:a`${o.alarm_ringing?a`<div id="overview-ringing-alert" role="alert" class="alert alert-warning">
            <span>${e.t("dev_overview.ringing_alert_text")}</span>
            <button
              type="button"
              id="btn-dismiss-ringing"
              ?disabled=${i||!O}
              @click=${()=>{e.entity.runDeviceAction("dismiss_ringing",e.t("dev_overview.dismissed_ringing_toast"))}}
              class="btn btn-secondary btn-compact"
            >
              ${e.t("action.dismiss")}
            </button>
          </div>`:c}
      <div class="settings-list">
        ${E.length>0?E.map(({slot:p,idx:h},N)=>H({id:N===0?"overview-active-timer":`overview-active-timer-${h+1}`,label:p.label||e.t("timers.slot_fallback",{slot:h+1}),control:a`<span class="chip ${p.running?"chip-primary":""}">
                    ${p.running?e.t("dev_overview.running"):e.t("dev_overview.paused")}
                  </span>
                  <strong class="kv-value">${ft($a(e,p))}</strong>
                  ${I(N===0)}`})):H({id:"overview-active-timer",label:e.t("dev_overview.active_timer_label"),description:S?void 0:e.t("dev_overview.no_active_timer"),control:S?a`<span class="chip ${o.timer_running?"chip-primary":""}">
                      ${o.timer_running?e.t("dev_overview.running"):e.t("dev_overview.paused")}
                    </span>
                    <strong class="kv-value">${ft(e.activeTimerRemainingSec())}</strong>
                    ${I(!0)}`:a`<span class="kv-value">${e.t("common.unknown")}</span>`})}
        ${H({id:"overview-stopwatch",label:e.t("dev_overview.stopwatch_label"),description:R?void 0:e.t("dev_overview.not_running"),control:R?a`<span class="chip ${o.stopwatch_running?"chip-primary":""}">
                  ${o.stopwatch_running?e.t("dev_overview.running"):e.t("dev_overview.paused")}
                </span>
                <strong class="kv-value">${ft(e.activeStopwatchElapsedSec())}</strong>
                <button
                  type="button"
                  id="btn-reset-stopwatch"
                  ?disabled=${i||!O}
                  @click=${()=>{e.entity.runDeviceAction("reset_stopwatch",e.t("dev_overview.reset_stopwatch_toast"))}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("dev_overview.reset_stopwatch")}
                </button>`:a`<span class="kv-value">${e.t("common.unknown")}</span>`})}
        <details
          id="overview-alarms-drawer"
          class="sub-collapsible summary-row"
          ?open=${e.overviewAlarmsOpen}
          @toggle=${p=>{e.overviewAlarmsOpen=p.currentTarget.open}}
        >
          <summary>
            <span class="row-label">${e.t("dev_overview.alarms_label")}</span>
            <span class="summary-row-end">
              <span id="overview-alarms-chip" class=${_?"chip chip-primary":"chip"}>${w}</span>
              <span class="summary-chevron" aria-hidden="true">▾</span>
            </span>
          </summary>
          <div id="overview-alarms" class="card-content stack">
            <p class="row-description">${e.t("dev_overview.alarms_desc")}</p>
            <div class="stack" role="group" aria-label=${e.t("dev_overview.alarms_group_aria")}>
              ${d.length===0?a`<p class="row-description">${e.t("dev_overview.no_alarms_configured")}</p>`:Te(d,(p,h)=>b.keys[h]??`alarm-slot-${h}`,(p,h)=>{let N=`cfg-alarm_${h+1}_time`,q=`cfg-alarm_${h+1}_recurrence`,z=`cfg-alarm_${h+1}_enabled`;return a`<div class="list-row">
                        <div class="list-row-main">
                          <div class="stacked-field">
                            <label for=${N}>${e.t("dev_overview.alarm_time_label",{index:h+1})}</label>
                            <input
                              type="time"
                              id=${N}
                              step="60"
                              ?disabled=${!B}
                              .value=${he(p.time)}
                              @change=${A=>{let V=A.currentTarget.value;V&&k(h,{time:V.slice(0,5)},N)}}
                            />
                          </div>
                          <div class="stacked-field">
                            <label for=${q}>${e.t("dev_overview.alarm_schedule_label",{index:h+1})}</label>
                            <select
                              id=${q}
                              ?disabled=${!B}
                              .value=${L(String(p.recurrence))}
                              @change=${A=>k(h,{recurrence:Number(A.currentTarget.value)},q)}
                            >
                              ${y.map(A=>a`<option value=${String(A.value)} .selected=${L(A.value===p.recurrence)}>${A.label}</option>`)}
                            </select>
                          </div>
                        </div>
                        <label for=${z} class="inline-switch">
                          <span>${e.t("common.enabled")}</span>
                          <input
                            type="checkbox"
                            id=${z}
                            ?disabled=${!B}
                            .checked=${L(p.enabled)}
                            @change=${A=>k(h,{enabled:A.currentTarget.checked},z)}
                            role="switch"
                            class="switch"
                          />
                        </label>
                        <button type="button" ?disabled=${!B} class="btn btn-secondary btn-compact" @click=${()=>g(h)}>${e.t("dev_overview.delete_alarm")}</button>
                      </div>`})}
              ${d.length<We?a`<div><button type="button" id="btn-add-alarm" ?disabled=${!B} class="btn btn-secondary btn-compact" @click=${()=>T()}>${e.t("dev_overview.add_alarm")}</button></div>`:c}
            </div>
          </div>
        </details>
      </div>`})}function Wn(e){let n=e.state,t=n?.config||{},i=n?.live||{},r=n?.links||{},l=t.kind==="ble_tag",o=(n?.system_devices||[]).find(S=>S.subentry_id===e.activeSubentryId)||(n?.system_devices||[]).find(S=>S.is_current),m=!l&&o?.is_online===!1,$=(o?.ble_survey_rows||[]).find(S=>S.is_winner),d=(n?.issues||[]).filter(S=>S.subentry_id&&S.subentry_id===e.activeSubentryId),b=d.some(S=>S.severity==="error"||S.severity==="critical"),k=l?i.ble_transmitter_status:null,T=String(k?.state||"").trim(),g=!!(k&&T&&T.toLowerCase()!=="transmitting"),P=!!(r.esphome_device_id||r.latter_device_id),E=e.entity.getSectionItems("other");return a`<section id="view-dashboard" class="stack">
    ${_e(e)}
    ${bt(e)}

    ${d.length?a`<div role="region" aria-label=${e.t("status.needs_attention")} class="alert ${b?"alert-error":"alert-warning"}">
          <div class="alert-body">
            <strong>${e.t("status.needs_attention")}</strong>
            <ul class="alert-list">${d.map(S=>a`<li>${cn(S,e.hass)}</li>`)}</ul>
          </div>
          <button type="button" @click=${()=>e.openHaPage("/config/repairs")} class="btn btn-secondary btn-compact">${e.t("action.open_repairs")}</button>
        </div>`:c}

    ${g?a`<div id="ble-transmitter-off-banner" role="region" aria-label=${e.t("offline.ble_tx_off_title",{state:T})} class="alert alert-warning">
          <div class="alert-body">
            <strong>${e.t("offline.ble_tx_off_title",{state:T})}</strong>
            <span>${e.t("offline.ble_tx_off_body")}</span>
          </div>
        </div>`:c}

    ${In(e,{curDevEntry:o,winRow:$,isBleOnly:l,hasOpenInHa:P})}

    <div class="columns">
      <div class="column">
        ${l?Mt(e,{curDevEntry:o,isBleOnly:l}):Mn(e,{isBleOnly:l,isOffline:m})}
      </div>
      <div class="column">
        ${l?Ln(e,{curDevEntry:o}):a`${Mt(e,{curDevEntry:o,isBleOnly:l})}
              ${Hn(e,{isBleOnly:l,isOffline:m})}`}
        ${E.length?x({title:e.t("card.sensors_controls"),contentClass:"settings-list",body:E.map(S=>ie(e,S))}):c}
      </div>
    </div>
  </section>`}var Fn=new Set(["button","switch","select","number"]),Sa={tap_to_wake:"dev_power.tap_to_wake_desc",pickup_to_wake:"dev_power.pickup_to_wake_desc",battery_screen_timeout:"dev_power.battery_screen_timeout_desc",battery_hibernate_timeout:"dev_power.battery_hibernate_timeout_desc",do_not_disturb:"dev_power.do_not_disturb_desc",bedtime_active:"dev_power.bedtime_mode_desc",bedtime_schedule:"dev_power.bedtime_schedule_desc",bedtime_display:"dev_power.bedtime_idle_display_desc"};function Kn(e){let n=e.state?.capabilities?.has_battery===!1,t=e.entity.getPrefs(["tap_to_wake","pickup_to_wake","battery_screen_timeout","docked_screen_timeout","battery_hibernate_timeout"]),i=e.entity.getPrefs(["do_not_disturb","notify_wake_policy","dnd_allow_critical"]),r=e.entity.getPrefs(["bedtime_active","bedtime_display","bedtime_brightness","bedtime_mute_wake_word","bedtime_schedule","bedtime_start_hour","bedtime_end_hour"]),l=!!r.find(g=>g.key==="bedtime_schedule")?.value,o=r.filter(g=>l||g.key!=="bedtime_start_hour"&&g.key!=="bedtime_end_hour"),m=e.entity.getSectionItems("battery"),$=m.filter(g=>Fn.has(g.domain)),d=m.filter(g=>!Fn.has(g.domain)),b=!t.length&&!i.length&&!o.length&&!m.length,k=e.entity.isDevicePrefManagedByGroup("docked_screen_timeout")||e.entity.isDevicePrefManagedByGroup("tap_to_wake"),T=g=>{let P=Sa[g.key],E=g.key==="docked_screen_timeout"?e.t(n?"dev_power.screen_off_timeout_desc":"dev_power.docked_screen_timeout_desc"):P?e.t(P):void 0;return M(e,g.key,{label:g.key==="docked_screen_timeout"&&n?e.t("dev_power.screen_off_timeout_label"):void 0,description:E,binding:{kind:"device",pref:g}})};return a`<section id="view-power">
    ${_e(e)}
    <div class="columns">
      <div class="column">
        ${t.length?a`<div id="card-sleep-wake" class="card${e.isHandoffTarget("card-sleep-wake")?" handoff-active":""}" data-entity-card>
              <div class="card-header">
                <div class="card-heading"><h2 class="card-title">${e.t("dev_power.card_sleep_wake")}</h2></div>
                ${k?a`<div class="card-header-actions"><span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:k})}</span></div>`:c}
              </div>
              <div class="card-content settings-list">${t.map(T)}</div>
            </div>`:b?x({title:e.t("view.power"),body:a`<p class="empty-state">${e.t("dev_power.empty")}</p>`}):c}
        ${m.length>0?x({id:"card-power-battery",title:e.t("dev_power.card_power_battery"),contentClass:"stack",body:a`${$.length?a`<div class="settings-list">${$.map(g=>ie(e,g))}</div>`:c}
                ${d.length?a`<div class="kv-list">${d.map(g=>ie(e,g))}</div>`:c}`}):c}
      </div>
      <div class="column">
        ${i.length?x({id:"card-dnd-notifications",title:e.t("dev_power.card_dnd_notifications"),subtitle:e.t("dev_power.card_dnd_notifications_subtitle"),contentClass:"settings-list",body:a`${i.map(T)}`}):c}
        ${o.length?x({id:"card-bedtime-mode",handoffActive:e.isHandoffTarget("card-bedtime-mode"),title:e.t("dev_power.card_bedtime"),subtitle:e.t("dev_power.card_bedtime_subtitle"),contentClass:"settings-list",body:a`${o.map(T)}`}):c}
      </div>
    </div>
  </section>`}var Ke=3.28084;function yt(e,n){return a`<div class="stacked-field">
    <label for=${n.id}>${n.label}</label>
    <input
      type="number"
      id=${n.id}
      ?disabled=${n.disabled}
      min=${String(n.min)}
      max=${String(n.max)}
      step=${n.step}
      aria-describedby=${n.helpId}
      placeholder=${n.placeholder}
      .value=${he(n.valueStr)}
      @change=${t=>{let i=t.currentTarget,r=i.value.trim();if(r===""){e.entity.stageDeviceSetting(n.key,null,n.id);return}let l=Number(r);if(!Number.isFinite(l)){i.value=n.valueStr;return}let{wire:o,display:m}=n.parseAndClamp(l);i.value=String(m),e.entity.stageDeviceSetting(n.key,o,n.id)}}
    />
    <span id=${n.helpId} class="help-text">${n.helpText}</span>
  </div>`}function Gn(e){let n=e.state,t=n?.config||{},i=n?.system_config,r=String(e.hass?.config?.unit_system?.length||"").toLowerCase(),l=r==="mi"||r==="ft",o=t.kind==="ble_tag",m=t.ble_beacon_enabled??e.entity.getPref("ble_beacon_enabled")?.value,$=o||!!m,d=e.can("devices.write"),b=n?.live?.ble_detected_ref_power,k=b!=null&&Number.isFinite(Number(b)),T=k?e.t("dev_presence.ref_power_placeholder_detected",{dbm:D(Number(b),e.hass,0)}):e.t("common.auto"),g=t.ble_ref_power!==null&&t.ble_ref_power!==void 0?String(t.ble_ref_power):"",P=o?n?.live?.ble_transmitter_status:null,E=String(P?.tx_power||"").trim(),S=String(P?.advertise_mode||"").trim(),R=E.toLowerCase().replace(/[^a-z]/g,""),W=S.toLowerCase().replace(/[^a-z]/g,""),_=!!P&&(R==="ultralow"||R==="low"||W==="lowpower"),w=e.entity.getPref("ble_beacon_mode"),y=e.entity.isDevicePrefManagedByGroup("ble_beacon_mode"),O=()=>a`<div class="stacked-field">
      <label for="cfg-ble_target_address">${e.t("dev_presence.target_addr_label")}</label>
      <input
        type="text"
        id="cfg-ble_target_address"
        ?disabled=${!d}
        spellcheck="false"
        autocorrect="off"
        autocapitalize="none"
        aria-describedby="ble-target-addr-help"
        placeholder=${e.t("dev_presence.target_addr_placeholder")}
        .value=${he(String(t.ble_target_address||""))}
        @change=${A=>e.entity.stageDeviceSetting("ble_target_address",A.currentTarget.value.trim(),"cfg-ble_target_address")}
      />
      <span id="ble-target-addr-help" class="help-text">
        ${e.t(o?"dev_presence.target_addr_help_ble_tag":"dev_presence.target_addr_help")}
      </span>
    </div>
    ${yt(e,{id:"cfg-ble_ref_power",key:"ble_ref_power",label:e.t("dev_presence.ref_power_label"),helpId:"ble-ref-power-help",helpText:e.t("dev_presence.ref_power_help"),placeholder:T,valueStr:g,min:j.ble_ref_power_min_dbm,max:j.ble_ref_power_max_dbm,step:"1",disabled:!d,parseAndClamp:A=>{let V=Math.max(j.ble_ref_power_min_dbm,Math.min(j.ble_ref_power_max_dbm,Math.round(A)));return{wire:V,display:V}}})}`,B=Number(i?.ble_attenuation??2.2),I=Number(i?.ble_max_radius_m??12),p=l?`${D(Math.round(I*Ke*10)/10,e.hass,1)} ft`:`${D(I,e.hass,1)} m`,h=Number(i?.ble_away_timeout_s??180),N=t.ble_device_attenuation!==null&&t.ble_device_attenuation!==void 0?String(t.ble_device_attenuation):"",q=t.ble_device_max_radius_m!==null&&t.ble_device_max_radius_m!==void 0?String(l?Math.round(Number(t.ble_device_max_radius_m)*Ke*10)/10:t.ble_device_max_radius_m):"",z=t.ble_device_away_timeout_s!==null&&t.ble_device_away_timeout_s!==void 0?String(t.ble_device_away_timeout_s):"";return a`<section id="view-presence">
    ${_e(e)}
    <div class="columns">
      <div class="column">
        ${x({title:e.t("dev_presence.card_area_tracking"),headerActions:y&&$&&w?a`<span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:y})}</span>`:c,footerActions:a`<button type="button" id="btn-presence-open-areas" @click=${()=>e.openSystemSection("area_tracking","card-area-presence")} class="btn btn-text">${e.t("dev_presence.open_area_presence")}</button>`,contentClass:"settings-list",body:a`${o?c:M(e,"ble_beacon_enabled",{label:e.t("dev_presence.track_ble_label"),description:e.t("dev_presence.track_ble_desc"),binding:{kind:"device",fallbackValue:!!m}})}
            ${$?a`${o?c:ue({id:"cfg-ble_auto_switch",label:e.tPrefLabel("ble_auto_switch"),description:e.t("dev_presence.auto_switch_desc"),disabled:!d,checked:!!t.ble_auto_switch,onChange:A=>e.entity.stageDeviceSetting("ble_auto_switch",A,"cfg-ble_auto_switch")})}
                  ${ae({id:"cfg-default_area",label:e.t("dev_presence.fallback_area_label"),description:e.t("dev_presence.fallback_area_desc"),disabled:!d,value:t.default_area,choices:n?.catalog?.areas,emptyOptionLabel:e.t("dev_presence.fallback_area_auto"),onChange:A=>e.entity.stageDeviceSetting("default_area",A,"cfg-default_area")})}
                  ${w?M(e,"ble_beacon_mode",{description:e.t("dev_presence.ble_beacon_mode_desc"),binding:{kind:"device",pref:w}}):c}`:ae({id:"cfg-default_area",label:e.t("dev_presence.assigned_area_label"),description:e.t("dev_presence.assigned_area_desc"),disabled:!d,value:t.default_area,choices:n?.catalog?.areas,emptyOptionLabel:e.t("dev_overview.unassigned_option"),onChange:A=>e.entity.stageDeviceSetting("default_area",A,"cfg-default_area")})}`})}
      </div>

      <div class="column">
        ${$?x({id:"card-ble-identity",handoffActive:e.isHandoffTarget("card-ble-identity"),title:e.t("dev_presence.card_ble_identity"),contentClass:"stack",body:a`${o?O():c}
                ${_?a`<div id="ble-companion-power-tip" class="alert">
                      <div class="alert-body">
                        <strong>${e.t("dev_presence.companion_low_title")}</strong>
                        <span>
                          ${e.t("dev_presence.companion_low_body",{txPower:E||e.t("dev_presence.companion_default_power"),modeSuffix:S?e.t("dev_presence.companion_mode_suffix",{mode:S}):"",refSuffix:k?e.t("dev_presence.companion_ref_suffix",{dbm:D(Number(b),e.hass,0)}):""})}
                        </span>
                      </div>
                    </div>`:c}
                <details class="sub-collapsible">
                  <summary>${e.t("dev_presence.advanced_overrides")}</summary>
                  <div class="stack">
                    ${o?c:a`${O()}
                          <div class="stacked-field">
                            <label for="cfg-ble_beacon_uuid">${e.t("dev_presence.ibeacon_uuid_label")}</label>
                            <input
                              type="text"
                              id="cfg-ble_beacon_uuid"
                              ?disabled=${!d}
                              spellcheck="false"
                              autocorrect="off"
                              autocapitalize="none"
                              placeholder=${e.t("dev_presence.ibeacon_uuid_placeholder")}
                              .value=${he(String(t.ble_beacon_uuid||""))}
                              @change=${A=>e.entity.stageDeviceSetting("ble_beacon_uuid",A.currentTarget.value.trim(),"cfg-ble_beacon_uuid")}
                            />
                          </div>`}
                    ${yt(e,{id:"cfg-ble_device_attenuation",key:"ble_device_attenuation",label:e.t("dev_presence.override_attenuation_label"),helpId:"ble-dev-atten-help",helpText:e.t("dev_presence.override_attenuation_help",{val:D(B,e.hass,1)}),placeholder:e.t("dev_presence.system_default_placeholder",{val:D(B,e.hass,1)}),valueStr:N,min:j.ble_attenuation_min,max:j.ble_attenuation_max,step:"0.1",disabled:!d,parseAndClamp:A=>{let V=Math.max(j.ble_attenuation_min,Math.min(j.ble_attenuation_max,Math.round(A*100)/100));return{wire:V,display:V}}})}
                    ${yt(e,{id:"cfg-ble_device_max_radius_m",key:"ble_device_max_radius_m",label:e.t(l?"dev_presence.override_max_radius_ft_label":"dev_presence.override_max_radius_label"),helpId:"ble-dev-radius-help",helpText:e.t("dev_presence.override_max_radius_help",{val:p}),placeholder:e.t("dev_presence.system_default_placeholder",{val:p}),valueStr:q,min:l?Math.round(j.ble_max_radius_min_m*Ke*10)/10:j.ble_max_radius_min_m,max:l?Math.round(j.ble_max_radius_max_m*Ke):j.ble_max_radius_max_m,step:l?"1":"0.5",disabled:!d,parseAndClamp:A=>{let V=l?A/Ke:A,v=Math.max(j.ble_max_radius_min_m,Math.min(j.ble_max_radius_max_m,Math.round(V*10)/10));return{wire:v,display:l?Math.round(v*Ke*10)/10:v}}})}
                    ${yt(e,{id:"cfg-ble_device_away_timeout_s",key:"ble_device_away_timeout_s",label:e.t("dev_presence.override_away_timeout_label"),helpId:"ble-dev-away-help",helpText:e.t("dev_presence.override_away_timeout_help",{val:D(h,e.hass,0)}),placeholder:e.t("dev_presence.system_default_placeholder",{val:`${D(h,e.hass,0)} s`}),valueStr:z,min:j.ble_away_timeout_min_s,max:j.ble_away_timeout_max_s,step:"15",disabled:!d,parseAndClamp:A=>{let V=Math.max(j.ble_away_timeout_min_s,Math.min(j.ble_away_timeout_max_s,Math.round(A)));return{wire:V,display:V}}})}
                  </div>
                </details>`}):c}
      </div>
    </div>
  </section>`}var ht=new Set(["update","button","switch","select","number"]),Un=new Set(["wifi_signal","wi_fi_signal","ip_address","mac_address","firmware_version","latter_core","core_rev"]),ka={sendspin:"dev_audio.ma_source_sendspin",device_registry:"dev_audio.ma_source_device_registry",mac:"dev_audio.ma_source_mac",model:"dev_audio.ma_source_model",direct:"dev_audio.ma_source_direct",manual:"dev_audio.ma_source_manual"};function se(e){return e!=null&&Number.isFinite(Number(e))}function Ca(e){return e.domain==="sensor"&&e.device_class==="signal_strength"||e.key&&Un.has(e.key)?!0:Array.from(Un).some(n=>e.entity_id.endsWith(`_${n}`))}function qn(e){if(!Number.isFinite(e)||e<0)return"\u2014";let n=Math.round(e);if(n<60)return`${n}s`;let t=Math.floor(n/60);if(t<60)return n%60>0?`${t}m ${n%60}s`:`${t}m`;let i=Math.floor(t/60);if(i<24)return t%60>0?`${i}h ${t%60}m`:`${i}h`;let r=Math.floor(i/24);return i%24>0?`${r}d ${i%24}h`:`${r}d`}function Pa(e,n,t){if(!e||typeof e!="object")return[];let i=[],r=b=>se(b)?D(Number(b),n,0):"\u2014",{int_ram_free_kb:l,int_ram_min_kb:o,int_ram_largest_kb:m,psram_min_kb:$}=e;(se(l)||se(o)||se(m))&&i.push({label:de("dev_tools.telem_int_ram",void 0,t),value:`${r(l)} / ${r(o)} / ${r(m)} KB`}),se($)&&Number($)>0&&i.push({label:de("dev_tools.telem_psram_min",void 0,t),value:`${r($)} KB`}),typeof e.ble_active=="boolean"&&i.push({label:de("dev_tools.telem_ble_beacon",void 0,t),value:de(e.ble_active?"common.active":"common.disabled",void 0,t)});let d=e.link;if(d&&typeof d=="object"&&!Array.isArray(d)){se(d.up_s)&&i.push({label:de("dev_tools.telem_uptime",void 0,t),value:qn(Number(d.up_s))});let b=typeof d.rst=="string"?d.rst.trim():"";if(b&&i.push({label:de("dev_tools.telem_last_reset",void 0,t),value:b,code:!0}),se(d.disc)){let k=Number(d.bto??0),T=Number.isFinite(k)&&k>0?de("dev_tools.telem_beacon_timeouts",{count:D(k,n,0)},t):"";i.push({label:de("dev_tools.telem_wifi_disc",void 0,t),value:`${r(d.disc)}${T}`})}if(se(d.rssi_avg)&&se(d.rssi_min)&&i.push({label:de("dev_tools.telem_wifi_avg_min",void 0,t),value:`${r(d.rssi_avg)} / ${r(d.rssi_min)} dBm`}),se(d.ha)){let k=Number(d.gap_s??0),T=Number.isFinite(k)&&k>0?de("dev_tools.telem_max_gap",{duration:qn(k)},t):"";i.push({label:de("dev_tools.telem_ha_sessions",void 0,t),value:`${r(d.ha)}${T}`})}se(d.nvs_w)&&Number.isFinite(Number(d.nvs_e??0))&&Number.isFinite(Number(d.nvs_max_ms??0))&&i.push({label:de("dev_tools.telem_nvs_writes",void 0,t),value:de("dev_tools.telem_nvs_value",{writes:r(d.nvs_w),erases:D(Number(d.nvs_e??0),n,0),maxMs:D(Number(d.nvs_max_ms??0),n,0)},t)})}return i}var Ta=1e4,jn=new WeakMap;function Aa(e,n,t,i=Date.now()){if(!n||t)return!1;let r=String(e.activeSubentryId||"").trim();if(!r)return!1;let l=jn.get(e);l||(l=new Map,jn.set(e,l));let o=l.get(r);return o!==void 0&&i>=o&&i-o<Ta?!1:(l.set(r,i),e.entity.runDeviceAction("request_telemetry"),!0)}function zn(e){let n=e.state,t=n?.config||{},i=n?.live||{},r=n?.links||{},l=n?.esphome,o=t.kind==="ble_tag",m=(n?.system_devices||[]).find(f=>f.subentry_id===e.activeSubentryId)||(n?.system_devices||[]).find(f=>f.is_current),$=!o&&m?.is_online===!1,d=e.entity.getSectionItems("network"),b=e.entity.getSectionItems("battery"),k=d.filter(f=>ht.has(f.domain)),T=d.filter(f=>!ht.has(f.domain)&&f.key!=="rpc_outbox"&&!f.entity_id.endsWith("_system_rpc_outbox")&&!Ca(f)),g=b.filter(f=>ht.has(f.domain)),P=b.filter(f=>!ht.has(f.domain)),E=(f,oe)=>{let le=String(f.find(Ee=>Ee.key===oe||Ee.entity_id.endsWith(`_${oe}`))?.state??"").trim();return le&&le!=="unknown"&&le!=="unavailable"?le:""},S=f=>E(d,f),R=f=>E(b,f),W=(m?.ble_survey_rows||[]).find(f=>f.is_winner),_=se(m?.ble_winning_rssi)?Number(m.ble_winning_rssi):se(W?.effective_rssi)?Number(W.effective_rssi):null,w=e.t("common.unknown");if(o)_!==null&&(w=`${D(_,e.hass,0)} dBm`);else if(se(m?.wifi_rssi))w=`${D(m.wifi_rssi,e.hass,0)} dBm`;else{let f=S("wi_fi_signal")||S("wifi_signal");f&&(w=Number.isFinite(Number(f))?`${D(Number(f),e.hass,0)} dBm`:f)}let y=!!(n?.capabilities?.has_battery||m?.has_battery||P.length),O=R("battery_level"),B=se(m?.battery_level)?Number(m.battery_level):O!==""&&Number.isFinite(Number(O))?Number(O):null,I=[];B!==null&&I.push(dt(B,e.hass));let p=R("battery_voltage");p!==""&&Number.isFinite(Number(p))&&I.push(`${D(Number(p),e.hass,2)} V`);let h=R("battery_charge_state");h?I.push(h):m?.is_charging?I.push(e.t("status.charging")):m?.is_usb_connected?I.push(e.t("status.plugged_in")):B!==null&&I.push(e.t("status.on_battery"));let N=String(i.device_sw_version||l?.device?.sw_version||S("firmware_version")||"").replace(/^v/i,""),q=N?`v${N}`:e.t("common.unknown"),z=m?.model_label||l?.device?.model||e.t("common.unknown"),A=m?.ip_address||S("ip_address")||"",V=l?.device?.mac||S("mac_address")||"",v=String(i.resolved_ma_player||"").trim(),K=String(i.ma_link_source||"").trim(),F=!o&&(!!v||i.ma_link_matched===!1),ce=e.t(ka[K]||"dev_audio.ma_source_auto"),re=e.entity.getPref("weather_sim_condition"),ee=Pa(i.telemetry,e.hass,e.localeOverlay),te=!!i.telemetry?.profiler_on,me=String(t.security_pin_policy||"auto"),X=i.effective_security_pin_policy||me,G=Yt((f,oe)=>e.t(f,oe)).map(f=>({value:f.value,label:e.tPrefOption("security_pin_policy",f.value)||f.label})),Y=e.can("security.admin"),pe=e.can("devices.write"),ve=e.entity.getPref("settings_access_policy"),Ce=String(ve?.value??t.settings_access_policy??e.entity.getPrefSpec("settings_access_policy")?.default??"open"),be=e.hasDeviceSecurityPin,we=e.hasSystemSecurityPin,$e=e.fieldErrors["dev-security-pin-input"]||"",Se=!e.hasConfiguredSecurityPin&&(me==="require_pin"||X==="require_pin"||!o&&Ce==="require_pin"),Pe=!!(r.esphome_device_id||r.latter_device_id),ne=(f,oe,le)=>a`<div id=${le||c} class="kv-row"><span>${f}</span><strong>${oe}</strong></div>`;return a`<section id="view-system">
    ${_e(e)}
    ${bt(e)}
    <div class="columns">
      <div class="column">
        ${x({id:"card-device-diagnostics",handoffActive:e.isHandoffTarget("card-device-diagnostics"),heading:a`<h2 class="card-title">${e.t("card.diagnostics")}</h2>`,contentClass:"stack",body:a`${k.length?a`<div class="settings-list">${k.map(f=>ie(e,f))}</div>`:c}
            <div class="kv-list">
              ${o?a`${ne(e.t("dev_tools.ble_signal"),w)}
                    ${ne(e.t("dev_tools.ble_target"),t.ble_target_address?a`<code>${t.ble_target_address}</code>`:e.t("common.unknown"))}`:a`${ne(e.t("dev_tools.model"),z)}
                    ${ne(e.t("dev_tools.esphome_node"),a`<code id="diag-node-name">${l?.device?.node_name||t.device_slug||e.t("common.unknown")}</code>`)}
                    ${ne(e.t("dev_tools.firmware_version"),q)}
                    <div class="kv-row">
                      <span>${e.t("dev_tools.firmware_core")}</span>
                      <strong id="diag-core-rev">${i.core_rev||e.t("common.unknown")}</strong>
                    </div>
                    ${i.firmware_outdated?a`<div class="kv-row">
                          <span>${e.t("dev_tools.firmware_status")}</span>
                          <span id="diag-firmware-outdated-badge" class="chip chip-warning">${e.t("status.firmware_update_required")}</span>
                        </div>`:c}
                    ${ne(e.t("dev_tools.wifi_signal"),w)}
                    ${ne(e.t("dev_tools.ip_address"),A?a`<code>${A}</code>`:e.t("common.unknown"))}
                    ${V?ne(e.t("dev_tools.mac_address"),a`<code>${V}</code>`):c}
                    ${y?ne(e.t("dev_tools.battery"),I.length>0?I.join(" \u2022 "):e.t("common.unknown"),"diag-battery-row"):c}
                    ${F?a`<div id="diag-ma-player-row" class="kv-row">
                          <span>${e.t("dev_tools.ma_builtin_link")}</span>
                          ${v?a`<strong><code>${v}</code> (${ce})</strong>`:a`<span class="chip chip-warning">${e.t("dev_tools.ma_unmatched")}</span>`}
                        </div>`:c}
                    ${T.map(f=>ie(e,f))}`}
            </div>
            <div class="settings-list">
              ${r.latter_device_id||r.entry_id?H({id:"row-diagnostics",label:e.t("dev_tools.diagnostics_file_label"),description:e.t("dev_tools.diagnostics_file_desc"),control:a`<button type="button" @click=${()=>{e.tools.downloadDeviceDiagnostics()}} class="btn btn-secondary btn-compact">${e.t("action.download_diagnostics")}</button>`}):c}
              ${o?H({label:e.t("dev_tools.backup_row_label"),description:e.t("dev_tools.backup_row_desc"),control:a`<button type="button" @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}} class="btn btn-secondary btn-compact">${e.t("action.download_backup")}</button>`}):c}
            </div>
            ${o?c:a`<details
                  class="sub-collapsible"
                  @toggle=${f=>{Aa(e,f.currentTarget.open,$)}}
                >
                  <summary>${e.t("card.developer_telemetry")}</summary>
                  <div class="card-content">
                    <div class="settings-list">
                      ${re?M(e,"weather_sim_condition",{binding:{kind:"device",pref:re}}):c}
                      ${ue({id:"dev-telemetry-profiler",label:e.t("dev_tools.profiler_label"),description:e.t("dev_tools.profiler_desc"),disabled:$||!e.can("devices.operate")||e.entity.isDeviceActionPending("set_profiler_on")||e.entity.isDeviceActionPending("set_profiler_off"),checked:te,onChange:f=>{e.entity.runDeviceAction(f?"set_profiler_on":"set_profiler_off")}})}
                      ${H({id:"row-refresh-telemetry",label:e.t("dev_tools.refresh_telemetry_label"),description:e.t("dev_tools.refresh_telemetry_desc"),control:a`<button type="button" id="btn-refresh-telemetry" ?disabled=${$||!e.can("devices.operate")} @click=${()=>{e.entity.runDeviceAction("request_telemetry",e.t("dev_tools.refresh_telemetry_toast"))}} class="btn btn-secondary btn-compact">${e.t("action.refresh")}</button>`})}
                      ${g.map(f=>ie(e,f))}
                    </div>
                    ${P.length||ee.length?a`<div class="kv-list">
                          ${P.map(f=>ie(e,f))}
                          ${ee.map(f=>ne(f.label,f.code?a`<code>${f.value}</code>`:f.value))}
                        </div>`:c}
                  </div>
                </details>`}`,footerActions:Pe?a`<button type="button" id="btn-tools-open-in-ha" @click=${()=>e.openDeviceInHa(o)} class="btn btn-text">
                ${e.t(!o&&r.esphome_device_id?"action.open_esphome_device":"action.open_device_page")}
              </button>`:c})}
      </div>

      <div class="column">
        ${o?c:a`${x({id:"card-device-security",title:e.t("card.perimeter_security"),subtitle:e.t("dev_tools.perimeter_subtitle"),contentClass:"settings-list",body:a`${ae({id:"cfg-security_pin_policy",label:e.tPrefLabel("security_pin_policy"),description:a`${e.t("dev_tools.pin_policy_desc_prefix")} <strong>${e.tPrefOption("security_pin_policy",X)}</strong>.`,disabled:!pe,value:me,rawOptions:G,onChange:f=>e.entity.stageDeviceSetting("security_pin_policy",f,"cfg-security_pin_policy")})}
                  ${M(e,"settings_access_policy",{description:e.t("dev_system.settings_access_policy_desc"),binding:{kind:"device"}})}
                  ${Se?a`<div id="dev-pin-missing-alert" class="alert alert-warning"><div class="alert-body"><span>${e.t("dev_system.pin_required_warning")}</span></div></div>`:c}
                  ${H({forId:"dev-security-pin-input",label:e.t("dev_tools.security_pin_label"),description:e.t("dev_tools.security_pin_desc"),stacked:!0,control:a`<div class="input-action-row">
                      <span id="dev-security-pin-status" class="chip ${be?"chip-success":""}">
                        ${e.t(be?"status.device_pin_configured":we?"status.using_system_pin":"status.pin_not_set")}
                      </span>
                      <input
                        type=${e.showDevicePin?"text":"password"}
                        id="dev-security-pin-input"
                        inputmode="numeric"
                        pattern="[0-9]*"
                        maxlength=${String(Re.pin_max_digits)}
                        autocomplete="new-password"
                        aria-invalid=${$e?"true":c}
                        aria-describedby=${$e?"dev-security-pin-error":c}
                        placeholder=${e.t(be?"dev_tools.pin_placeholder_replace":"dev_tools.pin_placeholder_new")}
                        .value=${he(e.devicePinDraft)}
                        @input=${f=>{e.fieldErrors["dev-security-pin-input"]&&e.clearFieldError("dev-security-pin-input"),e.devicePinDraft=f.currentTarget.value,e.host.requestUpdate()}}
                      />
                      <button
                        type="button"
                        id="btn-toggle-dev-pin"
                        aria-pressed=${String(e.showDevicePin)}
                        aria-label=${e.t(e.showDevicePin?"action.hide_pin":"action.show_pin")}
                        @click=${()=>{e.showDevicePin=!e.showDevicePin,e.host.requestUpdate()}}
                        class="btn btn-secondary btn-compact pin-toggle-btn"
                      >
                        ${e.t(e.showDevicePin?"action.hide_pin":"action.show_pin")}
                      </button>
                      <button type="button" ?disabled=${!Y||e.pinBusy||!e.devicePinDraft.trim()} @click=${()=>{e.tools.saveSecurityPin("device")}} class="btn btn-primary btn-compact">${e.t("dev_tools.save_pin")}</button>
                      ${be?a`<button type="button" ?disabled=${!Y||e.pinBusy} @click=${()=>e.tools.requestClearSecurityPin("device")} class="btn btn-danger btn-compact">${e.t("dev_tools.clear_pin")}</button>`:a`<button type="button" id=${we?"btn-manage-system-pin":"btn-set-system-pin"} @click=${()=>e.openSystemSection("system_tools","card-perimeter-security")} class="btn btn-secondary btn-compact">${e.t(we?"dev_tools.manage_system_pin":"dev_tools.set_system_pin")}</button>`}
                    </div>
                    ${$e?a`<span id="dev-security-pin-error" class="field-error-text">${$e}</span>`:c}`})}`})}
              ${x({id:"card-replace-hardware",heading:a`<h2 class="card-title">${e.t("card.replace_hardware")}</h2>`,contentClass:"stack",body:a`<p class="row-description">${e.t("card.replace_hardware_body")}</p>
                  <div class="input-action-row">
                    <button type="button" id="btn-reconfigure-hardware" @click=${()=>e.openDeviceInHa(!0)} class="btn btn-secondary">${e.t("dev_tools.reconfigure_in_ha")}</button>
                    <button type="button" id="btn-download-device-backup" ?disabled=${!e.can("backup.manage")} @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}} class="btn btn-text">${e.t("action.download_backup")}</button>
                  </div>`})}`}

        ${x({heading:a`<h2 class="card-title">${e.t("card.danger_zone")}</h2>`,danger:!0,contentClass:"settings-list",body:a`${H({label:e.t("dev_tools.reset_defaults_label"),description:e.t(o?"confirm.reset_ble_tag.body":"dev_tools.reset_defaults_desc"),control:a`<button type="button" ?disabled=${!Y} @click=${()=>e.tools.openResetDeviceModal()} class="btn btn-danger">${e.t("dev_tools.reset_defaults_label")}</button>`})}
            ${H({label:e.t("dev_tools.remove_device_label"),description:e.t(o?"dev_tools.remove_ble_tag_desc":"dev_tools.remove_device_desc"),control:a`<button type="button" ?disabled=${!Y} @click=${()=>e.tools.requestRemoveDevice(e.activeSubentryId,n?.title||t.device_slug||e.t("devices.col_device"))} class="btn btn-danger">${e.t("dev_tools.remove_device_label")}</button>`})}`})}
      </div>
    </div>
  </section>`}var Da="https://slampton.github.io/esphome-latter-core/",xa="https://github.com/slampton/ha-latter/blob/main/docs/getting-started.md",wt=30,Ra=120,Ge=new WeakMap,$t=new WeakMap;function Ba(e){let n=$t.get(e);n&&(n.timer!==null&&clearTimeout(n.timer),n.timer=null,n.committedQuery=e.discoveredBleSearch),e.cancelTransientTimer("discovered_ble_search")}function Ea(e,n){let t=$t.get(e);t||(t={timer:null,committedQuery:e.discoveredBleSearch},$t.set(e,t)),e.discoveredBleSearch=n,Ge.delete(e),e.cancelTransientTimer("discovered_ble_search"),t.timer!==null&&clearTimeout(t.timer),t.timer=setTimeout(()=>{t.timer=null,t.committedQuery=e.discoveredBleSearch,e.cancelTransientTimer("discovered_ble_search"),e.host.isConnected!==!1&&e.host.requestUpdate()},Ra),e.registerTransientTimer("discovered_ble_search",()=>Ba(e))}function St(e,n){return n.title||n.target_address||e.t("status.ble_tag")}function La(e,n){return(n.target_address||St(e,n)).toLowerCase()}function Yn(e){return e.esphome_device_id||e.node_name||e.title}function Ma(e,n,t,i){if(i==="rssi"){let r=n.rssi!==null&&n.rssi!==void 0,l=t.rssi!==null&&t.rssi!==void 0;if(r!==l)return r?-1:1;if(r&&l&&n.rssi!==t.rssi)return Number(t.rssi)-Number(n.rssi)}else if(i==="area"){let r=String(n.area_name||"").trim(),l=String(t.area_name||"").trim();if(!!r!=!!l)return r?-1:1;if(r&&l){let o=Ae(r,l,e.hass);if(o!==0)return o}}return Ae(St(e,n),St(e,t),e.hass)||Ae(n.target_address||"",t.target_address||"",e.hass)}function Qn(e,n){let t=n.title||n.node_name||e.t("discovered.default_latter_title"),i=[n.model_label||e.t("discovered.default_latter_model")];return n.node_name&&i.push(e.t("discovered.meta_node",{node:n.node_name})),n.area_name&&i.push(e.t("discovered.meta_area",{area:n.area_name})),{title:t,meta:i.join(" \u2022 ")}}function Zn(e,n,t,i,r){return a`<select
    aria-label=${e.t("discovered.person_select_aria",{title:t})}
    .value=${L(i)}
    @change=${l=>r(l.currentTarget.value||"")}
  >
    <option value="" .selected=${L(!i)}>${e.t("common.no_person")}</option>
    ${n.map(l=>a`<option value=${l.id} .selected=${L(i===l.id)}>${e.t("discovered.person_prefix",{name:l.name})}</option>`)}
  </select>`}function Xn(e){let n=e.state,t=n?.discovered_latter_devices||[],i=n?.ignored_latter_devices||[],r=!!e.discoveredBlePaused,l=r&&Array.isArray(e.discoveredBleFrozenSnapshot)?e.discoveredBleFrozenSnapshot:n?.discovered_ble_devices||[],o=n?.device_groups||[],m=n?.catalog?.persons||[],$=new Map(o.filter(_=>_?.id).map(_=>[_.id,_.name||Xe(_.id.replace(/_/g," "))])),d=e.discoveredBleKindFilter||"all",b=e.discoveredBleSort||"name",k=$t.get(e),T=k&&k.timer!==null?k.committedQuery:e.discoveredBleSearch;k&&k.timer===null&&(k.committedQuery=e.discoveredBleSearch);let g=(T||"").trim().toLowerCase(),P=l.filter(_=>d==="tracker"&&!_.is_tracker||d==="named"&&_.is_tracker?!1:!g||[_.title,_.target_address,_.kind,_.area_name].filter(Boolean).join(" ").toLowerCase().includes(g)).toSorted((_,w)=>Ma(e,_,w,b)),E=Ge.get(e)??wt,S=P.slice(0,E),R=Math.max(0,P.length-S.length),W=e.can("devices.write");return a`<section id="view-discovered_devices">
    ${x({id:"card-discovered-latter",handoffActive:e.isHandoffTarget("card-discovered-latter"),title:e.t("discovered.latter_devices"),headerActions:a`<button type="button" @click=${()=>e.openHaPage("/config/integrations/integration/latter")} class="btn btn-secondary">${e.t("action.open_integration")}</button>`,contentClass:"stack",body:a`<div id="latter-adopt-table-box" class="settings-list">
          ${t.length?Te(t,_=>Yn(_),_=>{let{title:w,meta:y}=Qn(e,_),O=_.default_group&&_.default_group!=="custom"?e.t("discovered.auto_group_option",{group:$.get(_.default_group)||Xe(_.default_group.replace(/_/g," "))}):e.t("discovered.auto_group_pending"),B=e.discoveredLatterGroupDrafts.get(_.esphome_device_id)||"auto",I=e.discoveredLatterPersonDrafts.get(_.esphome_device_id)||"",p=e.isCommandPending(`adopt_latter:${_.esphome_device_id}`)||e.isCommandPending(`ignore_latter:${_.esphome_device_id}`);return H({descId:`disc-latter-desc-${_.esphome_device_id}`,label:w,description:y,control:a`<select
                        aria-label=${e.t("discovered.group_select_aria",{title:w})}
                        .value=${L(B)}
                        @change=${h=>{e.discoveredLatterGroupDrafts.set(_.esphome_device_id,h.currentTarget.value||"auto"),e.host.requestUpdate()}}
                      >
                        <option value="auto" .selected=${L(B==="auto")}>${e.t("discovered.group_prefix",{name:O})}</option>
                        <option value="custom" .selected=${L(B==="custom")}>${e.t("discovered.group_prefix",{name:e.t("common.custom")})}</option>
                        ${o.map(h=>a`<option value=${h.id} .selected=${L(B===h.id)}>${e.t("discovered.group_prefix",{name:h.name})}</option>`)}
                      </select>
                      ${Zn(e,m,w,I,h=>{e.discoveredLatterPersonDrafts.set(_.esphome_device_id,h),e.host.requestUpdate()})}
                      <button
                        type="button"
                        ?disabled=${p||!W}
                        aria-label=${e.t("discovered.adopt_aria",{title:w})}
                        @click=${()=>{e.tools.adoptLatterDevice(_.esphome_device_id,w,e.discoveredLatterGroupDrafts.get(_.esphome_device_id)||"auto",e.discoveredLatterPersonDrafts.get(_.esphome_device_id)||"")}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("action.adopt")}
                      </button>
                      <button
                        type="button"
                        ?disabled=${p||!W}
                        aria-label=${e.t("discovered.ignore_aria",{title:w})}
                        @click=${()=>{e.tools.ignoreDiscoveredDevice(_.esphome_device_id,w)}}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("action.ignore")}
                      </button>`})}):a`<div class="stack">
                <p class="empty-state">${e.t("discovered.empty_latter")}</p>
                <div class="input-action-row">
                  <a href=${Da} target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-compact">
                    ${e.t("discovered.web_installer")}${Bt(e.t("shell.opens_new_tab"))}
                  </a>
                  <a href=${xa} target="_blank" rel="noopener noreferrer" class="btn btn-text btn-compact">
                    ${e.t("discovered.getting_started")}${Bt(e.t("shell.opens_new_tab"))}
                  </a>
                </div>
              </div>`}
        </div>
        ${i.length>0?a`<details
              id="discovered-ignored-drawer"
              class="sub-collapsible summary-row"
              ?open=${e.discoveredIgnoredOpen}
              @toggle=${_=>{let w=_.currentTarget.open;e.discoveredIgnoredOpen!==w&&(e.discoveredIgnoredOpen=w,e.host.requestUpdate())}}
            >
              <summary>
                <span class="row-label">${e.t("discovered.ignored_count",{count:D(i.length,e.hass,0)})}</span>
                <span class="summary-row-end"><span class="summary-chevron" aria-hidden="true">▾</span></span>
              </summary>
              ${e.discoveredIgnoredOpen?a`<div class="card-content settings-list">
                    ${Te(i,_=>`ignored::${Yn(_)}`,_=>{let{title:w,meta:y}=Qn(e,_);return H({descId:`disc-ignored-desc-${_.esphome_device_id}`,label:w,description:y,control:a`<button
                            type="button"
                            ?disabled=${!W||e.isCommandPending(`unignore_latter:${_.esphome_device_id}`)}
                            aria-label=${e.t("discovered.restore_aria",{title:w})}
                            @click=${()=>{e.tools.unignoreDiscoveredDevice(_.esphome_device_id,w)}}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("action.unignore")}
                          </button>`})})}
                  </div>`:c}
            </details>`:c}`})}

    ${x({id:"card-discovered-ble",handoffActive:e.isHandoffTarget("card-discovered-ble"),title:e.t("discovered.bluetooth_devices"),subtitle:e.t("discovered.bt_subtitle"),headerActions:a`<search>
          <input
            type="search"
            id="discovered-ble-search"
            aria-label=${e.t("discovered.search_ble_aria")}
            placeholder=${e.t("discovered.search_ble_placeholder")}
            .value=${he(e.discoveredBleSearch)}
            @input=${_=>Ea(e,_.currentTarget.value)}
          />
        </search>
        <select
          id="discovered-ble-filter"
          aria-label=${e.t("discovered.filter_ble_aria")}
          .value=${L(d)}
          @change=${_=>{let w=_.currentTarget.value;e.discoveredBleKindFilter=w==="tracker"||w==="named"?w:"all",Ge.delete(e),e.host.requestUpdate()}}
        >
          <option value="all" .selected=${L(d==="all")}>${e.t("discovered.all_ble")}</option>
          <option value="tracker" .selected=${L(d==="tracker")}>${e.t("discovered.phones_trackers")}</option>
          <option value="named" .selected=${L(d==="named")}>${e.t("discovered.named_ble")}</option>
        </select>
        <select
          id="discovered-ble-sort"
          aria-label=${e.t("discovered.sort_ble_aria")}
          .value=${L(b)}
          @change=${_=>{let w=_.currentTarget.value;e.discoveredBleSort=w==="rssi"||w==="area"?w:"name",Ge.delete(e),e.host.requestUpdate()}}
        >
          <option value="name" .selected=${L(b==="name")}>${e.t("discovered.sort_name")}</option>
          <option value="rssi" .selected=${L(b==="rssi")}>${e.t("discovered.sort_rssi")}</option>
          <option value="area" .selected=${L(b==="area")}>${e.t("discovered.sort_area")}</option>
        </select>
        <button type="button" id="btn-pause-discovered-ble" aria-pressed=${String(r)} @click=${()=>e.toggleDiscoveredBlePause()} class="btn btn-secondary">
          ${e.t(r?"discovered.resume_list":"discovered.pause_list")}
        </button>
        <button type="button" ?disabled=${!W} @click=${()=>e.tools.openAddBleModal()} class="btn btn-primary">${e.t("action.add_ble_tag")}</button>`,contentClass:"settings-list",body:a`<div id="ble-adopt-table-box" class="settings-list">
        ${r?a`<p class="help-text">${e.t("discovered.paused_hint",{count:D(P.length,e.hass,0)})}</p>`:c}
        ${S.length?a`${Te(S,_=>La(e,_),(_,w)=>{let y=St(e,_),O=_.target_address||"",B=(O||y).toLowerCase(),I=e.discoveredBlePersonDrafts.get(B)||"",p=_.kind||e.t("discovered.default_ble_kind"),h=[p,...O&&!p.toLowerCase().includes(O.toLowerCase())?[O]:[]];return _.rssi!==null&&_.rssi!==void 0&&h.push(`${D(_.rssi,e.hass,0)} dBm`),_.area_name&&h.push(e.t("discovered.meta_nearest_area",{area:_.area_name})),H({descId:`disc-ble-desc-${w}-${B.replace(/[^a-z0-9]+/g,"-").slice(0,24)}`,label:y,description:h.join(" \u2022 "),control:a`${Zn(e,m,y,I,N=>{e.discoveredBlePersonDrafts.set(B,N),e.host.requestUpdate()})}
                      <button
                        type="button"
                        ?disabled=${!W||e.isCommandPending(`adopt_ble:${O.trim().toLowerCase()}`)}
                        aria-label=${e.t("discovered.adopt_aria",{title:y})}
                        @click=${()=>{e.tools.quickAdoptBleCandidate(y,O,e.discoveredBlePersonDrafts.get(B)||"")}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("action.adopt")}
                      </button>`})})}
              ${P.length>wt?a`<div class="input-action-row">
                    <span class="row-description">
                      ${e.t("photos.page_status",{start:D(1,e.hass,0),end:D(S.length,e.hass,0),total:D(P.length,e.hass,0)})}
                    </span>
                    ${R>0?a`<button
                          type="button"
                          id="btn-discovered-ble-show-more"
                          @click=${()=>{Ge.set(e,E+wt),e.host.requestUpdate()}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${e.t("discovered.show_more",{more:D(R,e.hass,0)})}
                        </button>`:c}
                    ${E>wt?a`<button
                          type="button"
                          id="btn-discovered-ble-show-fewer"
                          @click=${()=>{Ge.delete(e),e.host.requestUpdate()}}
                          class="btn btn-text btn-compact"
                        >
                          ${e.t("discovered.show_fewer")}
                        </button>`:c}
                  </div>`:c}`:a`<p class="empty-state">${e.t(l.length?"discovered.empty_ble_filtered":"discovered.empty_ble_none")}</p>`}
      </div>`})}
  </section>`}function hs(e,n){switch(fn(n),hn(n.host,"data",yn),e){case"devices_discovered":return Xn(n);case"device_display":return xn(n);case"device_interface":return Bn(n);case"device_audio":return Cn(n);case"device_power":return Kn(n);case"device_presence":return Gn(n);case"device_system":return zn(n);default:return Wn(n)}}export{hs as renderDeviceBundleView};
