// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{c as gn}from"./latter-studio-chunk-chunk-EUQ2S3KQ.js";import{$ as bn,A as dn,D as _n,E as pt,J as un,L as mn,M as pn,Q as O,X as xt,Y as vn,Z as Rt,a as mt,aa as le,b as sn,ba as bt,ca as ce,f as Je,g as cn,j as rn,k as on,n as ln}from"./latter-studio-chunk-chunk-CDVJJZIH.js";import{Aa as Qt,Ba as Zt,Ca as D,Da as dt,E as Wt,Ea as Ye,Eb as x,F as Ft,Fa as Xt,Fb as H,Gb as se,H as Kt,Ha as Qe,Hb as pe,Ia as _t,J as oe,Ja as Jt,Jb as vt,Ka as ut,La as Ze,O as a,Oa as At,Q as c,Ta as en,U as E,V as Se,Va as Xe,W as Ae,X as Pt,Xa as Tt,Ya as tn,_a as nn,a as Ee,ab as De,b as q,bb as an,ca as Gt,da as Ut,ea as qt,eb as Dt,f as Ct,i as Vt,j as Ht,kb as Le,oa as jt,qa as zt,ra as Ve,sa as Yt,ya as Te,za as lt}from"./latter-studio-chunk-chunk-2YOGMHZW.js";var fn={alert_volume:"dev_audio.alert_volume_desc",volume_step_size:"dev_audio.local_volume_step_desc",game_sound_effects:"dev_audio.game_sfx_desc"};function yn(e){let n=e.state,t=n?.config||{},i=n?.capabilities||{},r=n?.live||{},l=e.can("devices.write"),o=e.entity.getPref("wake_word_mode"),m=o?String(o.value)==="disabled":!1,$=e.entity.getPref("wake_screen_on_assist"),d=e.entity.getSectionItems("voice"),g=v=>{let F=v.key||v.entity_id&&v.entity_id.split(".").pop()||"";return v.key==="wake_word"||v.key==="wake_word_n"||F.endsWith("_wake_word")||F.endsWith("_wake_word_n")},S=d.filter(v=>v.domain!=="assist_satellite"&&v.domain!=="timer_list"&&!(m&&g(v))),P=v=>v.trim().toLowerCase().replace(/[\s_-]+/g,"_"),f=new Set;for(let v of d){if(!g(v))continue;let F=String(v.state??"").trim(),z=F.toLowerCase();F&&z!=="no wake word"&&z!=="none"&&z!=="unknown"&&z!=="unavailable"&&f.add(P(F))}let A=m?[]:Yt.flatMap(v=>{let F=e.entity.getPref(v.sensKey);if(!F)return[];let z=e.entity.getPref(v.cutoffKey),ee=String(F.value??"slightly_sensitive"),te=e.tPrefLabel(v.sensKey,F.label),Z=f.has(P(v.wakeWordName)),ne=`cfg-${v.sensKey}`,Q=[Z?H({forId:ne,label:te,labelHtml:a`<label for=${ne} class="row-label row-label-inline">
                <span>${te}</span>
                <span class="chip chip-primary">${e.t("dev_audio.ww_active_chip")}</span>
              </label>`,control:a`<select
                id=${ne}
                ?disabled=${!l}
                .value=${E(ee)}
                @change=${U=>e.entity.stageDeviceSetting(v.sensKey,U.currentTarget.value,ne)}
              >
                ${(F.options||[]).map(U=>a`<option value=${U} .selected=${E(U===ee)}>
                    ${en(v.sensKey,U,e.tPrefOption(v.sensKey,U))}
                  </option>`)}
              </select>`}):O(e,v.sensKey,{binding:{kind:"device",pref:F}})];return ee==="custom"&&z&&Q.push(O(e,v.cutoffKey,{description:e.t("dev_audio.ww_cutoff_desc"),binding:{kind:"device",pref:z}})),Q.filter(U=>U!==c)}),L=e.entity.getPrefs(["alert_volume","volume_step_size","game_sound_effects"]),k=e.entity.isDevicePrefManagedByGroup("wake_word_mode"),W=!!(t.ble_beacon_enabled??e.entity.getPref("ble_beacon_enabled")?.value)&&i.is_roaming_device!==!1,_=String(t.ma_player_entity||"").trim(),y=String(r.resolved_ma_player||"").trim(),h=r.ma_link_matched===!1,N=String(r.ma_link_source||"").trim()==="manual",B=n?.catalog?.ma_players,M=!!((h||N)&&(B?.length||y||_||h)),u=String(r.local_speaker||n?.speaker_volume?.entity_id||"").trim(),w=n?.catalog?.ma_speakers||[],V=u?[w.find(v=>v.id===u)||{id:u,name:u},...w.filter(v=>v.id!==u)]:w,G=String(t.default_speaker||"").trim()||u,T=((n?.system_devices||[]).find(v=>v.subentry_id===e.activeSubentryId)||(n?.system_devices||[]).find(v=>v.is_current))?.is_online===!1,I=n?.speaker_volume?T?{...n.speaker_volume,state:"unavailable"}:n.speaker_volume:null;return a`<section id="view-audio_voice">
    ${le(e)}
    <div class="columns">
      <div class="column">
        ${x({heading:a`<h2 class="card-title">${e.t("dev_audio.card_voice_wake")}</h2>`,headerActions:k?a`<span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:k})}</span>`:c,contentClass:"settings-list",body:a`${o?O(e,"wake_word_mode",{description:e.t("dev_audio.wake_word_mode_desc"),binding:{kind:"device",pref:o}}):c}
            ${S.map(v=>ce(e,v))}
            ${$?O(e,"wake_screen_on_assist",{description:e.t("dev_audio.wake_screen_on_assist_desc"),binding:{kind:"device",pref:$}}):c}
            ${W?a`${pe({rowId:"row-sync-device-area",id:"cfg-sync_device_area",label:e.tPrefLabel("sync_device_area"),description:e.t("dev_audio.vfm_desc"),disabled:!l,checked:!!t.sync_device_area,onChange:v=>e.entity.stageDeviceSetting("sync_device_area",v,"cfg-sync_device_area")})}
                  ${t.sync_device_area?vt({rowId:"row-area-follow-dwell",id:"cfg-area_follow_dwell_s",label:e.t("dev_audio.vfm_delay_label"),ariaLabel:e.t("dev_audio.vfm_delay_label"),description:e.t("dev_audio.vfm_delay_desc"),disabled:!l,value:Number(t.area_follow_dwell_s??10),min:q.area_follow_dwell_min_s,max:q.area_follow_dwell_max_s,step:1,unit:"s",hass:e.hass,onCommit:v=>e.entity.stageDeviceSetting("area_follow_dwell_s",v||10,"cfg-area_follow_dwell_s")}):c}`:c}
            ${A.length?a`<details class="sub-collapsible">
                  <summary>${e.t("dev_audio.ww_sensitivity_summary")}</summary>
                  <div class="card-content settings-list">
                    <p class="help-text">${e.t("dev_audio.ww_sensitivity_hint")}</p>
                    ${A}
                  </div>
                </details>`:c}`})}
      </div>

      <div class="column">
        ${x({id:"card-music-playback",handoffActive:e.isHandoffTarget("card-music-playback"),heading:a`<h2 class="card-title">${e.t("dev_audio.card_music_playback")}</h2>`,contentClass:"settings-list",body:a`${se({id:"cfg-default_speaker",label:e.t("dev_audio.default_speaker_label"),description:e.t("dev_audio.default_speaker_desc"),disabled:!l,value:G,choices:V,includeEmptyOption:!u,emptyOptionLabel:e.t("dev_audio.default_speaker_area_auto"),onChange:v=>e.entity.stageDeviceSetting("default_speaker",v,"cfg-default_speaker")})}
            ${M?se({rowId:"row-ma-player-entity",id:"cfg-ma_player_entity",label:e.t("dev_audio.ma_player_label"),description:h?e.t("dev_audio.ma_player_unmatched_desc"):e.t("dev_audio.ma_player_manual_desc",{entity:y||_}),descId:"desc-ma-player-entity",disabled:!l,value:_,choices:B,emptyOptionLabel:e.t("dev_audio.ma_player_auto"),onChange:v=>e.entity.stageDeviceSetting("ma_player_entity",v,"cfg-ma_player_entity")}):c}
            ${pe({id:"cfg-area_handoff",label:e.tPrefLabel("area_handoff"),description:e.t("dev_audio.area_handoff_desc"),disabled:!l,checked:!!t.area_handoff,onChange:v=>e.entity.stageDeviceSetting("area_handoff",v,"cfg-area_handoff")})}`})}
        ${I||L.length>0?x({id:"card-device-sound",heading:a`<h2 class="card-title">${e.t("dev_audio.card_device_sound")}</h2>`,contentClass:"settings-list",body:a`${I?ce(e,I,e.t("dev_audio.speaker_volume_desc")):c}
                ${L.map(v=>O(e,v.key,{description:fn[v.key]?e.t(fn[v.key]):void 0,binding:{kind:"device",pref:v}}))}`}):c}
      </div>
    </div>
  </section>`}function hn(e,n,t,i,r){let l=r?.previews||[],o=r?.total_count??l.length;if(n==="off"||n==="single"&&!t)return{title:e.t("common.disabled"),meta:e.t("dev_display.pool_off_meta")};if(n==="single"){let $=(l[0]||e.photoKnownMetaCache.get(t)||null)?.name||t;return{title:$,meta:e.t("dev_display.pool_single_meta",{name:$})}}if(n==="collection"){let m=r?.collection_name||dn(e,i);return{title:m,meta:o===1?e.t("dev_display.pool_collection_one_meta",{collection:m}):e.t("dev_display.pool_collection_meta",{collection:m,count:D(o,e.hass,0)})}}return{title:o===1?e.t("dev_display.pool_custom_one_meta"):e.t("dev_display.pool_custom_meta",{count:D(o,e.hass,0)}),meta:o>0?l.slice(0,3).map(m=>m.name||m.id).join(", ")+(o>3?"\u2026":""):e.t("dev_display.pool_off_meta")}}function wn(e,n){let t=[];e&&t.push(e);for(let i of n?.previews||[])i.thumb_url&&!t.includes(i.thumb_url)&&t.length<3&&t.push(i.thumb_url);return t}function $n(e){return a`<div id=${e.id||c} class="photo-pool-preview">
    ${e.thumbs.length>0?a`<div class="photo-pool-thumbs">
          ${e.thumbs.map(n=>a`<img src=${n} alt="" loading="lazy" decoding="async" width="48" height="48" class="photo-pool-thumb ${e.shapeClass}" />`)}
        </div>`:c}
    <div class="photo-pool-info">
      <span class="photo-pool-title">${e.title}</span>
      <span class="photo-pool-meta">${e.meta}</span>
    </div>
    <div class="photo-pool-actions">${e.actions}</div>
  </div>`}function Sn(e){let n=e.state,t=n?.config||{},i=n?.live||{},r=n?.capabilities||{},l=(n?.system_config?.custom_colors||[]).filter(p=>Ze(p.hex)),m=((n?.system_devices||[]).find(p=>p.subentry_id===e.activeSubentryId)||(n?.system_devices||[]).find(p=>p.is_current))?.is_online===!1,$=String(t.display_shape||"square")==="circle"?"circle":"",d=n?.device_photo_previews||null,g=e.can("devices.write"),S=e.can("devices.operate"),P=e.can("privacy.shielded"),f=e.entity.getPref("screensaver_mode"),A=e.entity.getPref("screensaver_style"),L=e.entity.getPref("screensaver_clock_face"),k=e.entity.getPref("screensaver_brightness"),R=e.entity.getPref("screensaver_photo_clock"),W=e.entity.getPref("screensaver_camera_layout"),_=String(f?.value??t.screensaver_mode??"docked_only")==="never",y=String(A?.value??t.screensaver_style??"clock_face"),h=!_&&y==="clock_face",N=!_&&y==="photo_frame",B=!_&&y==="camera_view",M=String(W?.value??t.screensaver_camera_layout??"grid")==="single"?"single":"grid",u=e.entity.getVisibleCameras(),w=n?.system_config?.camera_configs||{},V=new Map((n?.catalog?.cameras||[]).map(p=>[p.id,p])),G=p=>String(w[p]?.label||"").trim()||_t(V.get(p)?.name,p),j=String(t.screensaver_camera_entity||"").trim(),T=u.includes(j)?j:"",I=Array.isArray(t.screensaver_camera_grid_entities)?t.screensaver_camera_grid_entities.map(p=>String(p||"").trim()).filter((p,K,ze)=>p&&u.includes(p)&&ze.indexOf(p)===K).slice(0,Ee.screensaver_camera_grid_max):[],v=I.length>0,F=Number(k?.value??t.screensaver_brightness??0),z=Number.isFinite(F)&&F>=1?Math.min(100,Math.max(1,Math.round(F))):0,ee=z===0,te=Number(t.screensaver_cycle_minutes??5),Z=d?.screensaver,ne=hn(e,String(t.screensaver_photo_mode||"off"),String(t.screensaver_photo_source||""),String(t.screensaver_photo_collection||""),Z),ve=wn(i.active_screensaver_photo_thumb_url,Z),Q=!!i.screensaver_active,U=!!(f||A||k),Y=e.entity.getPref("va_visual_profile"),ue=!!(e.entity.getPref("bedtime_active")?.value??t.bedtime_active),de=ue||!!(e.entity.getPref("bedtime_schedule")?.value??t.bedtime_schedule),Pe=e.entity.isDevicePrefManagedByGroup("screensaver_mode"),ke=e.entity.isDevicePrefManagedByGroup("va_visual_profile"),fe=e.entity.isDevicePrefManagedByGroup("accent_color"),ye=e.entity.getPref("auto_brightness_mode"),xe=String(ye?.value??"").trim(),he=xe==="disabled",ae=xe==="time_schedule",b=xe==="ambient_light",be=Number(e.entity.getPref("day_brightness")?.value??t.day_brightness??80),_e=Number(e.entity.getPref("night_brightness")?.value??t.night_brightness??20),ge=String(i.active_area_id||"").trim(),we=String(i.active_area_name||"").trim(),Ke=String(i.active_area_lux_display||"").trim(),Me=String(i.active_area_illuminance_unit||"lx").trim()||"lx",$e=ge?(i.area_presence_grid||[]).find(p=>p.area_id===ge):void 0,Ge=String(i.active_area_illuminance_name||$e?.illuminance_resolved_name||"").trim(),ie=i.active_area_ambient_pct!==null&&i.active_area_ambient_pct!==void 0?Number(i.active_area_ambient_pct):null,Re;if(b)if(Ke&&ie!==null&&Number.isFinite(ie)){let p=tn(ie,_e,be),K={area:we||e.t("common.unknown"),lux:Ke,unit:Me,level:D(ie,e.hass,0),screen:D(p,e.hass,0)};Re=Ge?e.t("dev_display.ambient_live_status_sensor",{...K,sensor:Ge}):e.t("dev_display.ambient_live_status",K)}else we&&we!=="Unassigned"?Re=e.t("dev_display.ambient_fallback_status",{area:we}):Re=e.t("dev_display.ambient_unassigned_status");let nt=!!(we&&we!=="Unassigned"&&$e&&$e.illuminance_entity!=="disabled"&&(($e.illuminance_sensor_choices?.length||0)>0||$e.illuminance_resolved_entity)),Be=e.entity.getPrefs(["auto_brightness_mode","manual_brightness","day_brightness","night_brightness","day_start_hour","night_start_hour"]).filter(p=>ye?!(he&&(p.key==="day_brightness"||p.key==="night_brightness")||!he&&p.key==="manual_brightness"||!ae&&(p.key==="day_start_hour"||p.key==="night_start_hour")):!0),at=e.entity.getPref("accent_color"),Ue=e.entity.getPrefSpec("glass_style"),it=!Ue||Le(Ue,r),st=At(e.host),qe=Ze(st)?st.toUpperCase():At(null),X=t.theme_color_hex??e.entity.getPref("theme_color_hex")?.value,Ce=Ze(typeof X=="string"?X:null)?String(X).toUpperCase():qe,ct=`--swatch-color:${Ce}`,s=(e.entity.getPref("home_screen_enabled")?.value??t.home_screen_enabled)!==!1,C=Xe(e.entity.getPref("weather_background")?.value??t.weather_background,!0),J=Xe(e.entity.getPref("weather_app_background")?.value??t.weather_app_background,!0),me=String(t.wallpaper_source||""),je=Number(t.wallpaper_cycle_minutes||0),Ie=String(t.wallpaper_mode||"off"),rt=d?.wallpaper,qn=rt?.total_count??0,Et=rt?.previews?.[0]||null,Lt=Ie!=="off"&&(qn>0||!!me),Mt=hn(e,Ie,me||Et?.id||i.active_wallpaper_id||"",String(t.wallpaper_collection||""),rt),jn=wn(i.active_wallpaper_thumb_url||Et?.thumb_url,rt),It=s&&C,Ot=Lt?It&&J?e.t("dev_display.wp_override_home_and_weather"):It?e.t("dev_display.wp_override_home_only"):J?e.t("dev_display.wp_override_weather_only"):"":"",ot=p=>p?a`<span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:p})}</span>`:c;return a`<section id="view-display">
    ${le(e)}
    <div class="columns">
      <div class="column">
        ${U?x({id:"card-screensaver",heading:a`<h2 class="card-title">${e.t("card.screensaver")}</h2>`,subtitle:ue?e.t("dev_display.bedtime_screensaver_override_note"):void 0,headerActions:Pe||de?a`${ot(Pe)}
                      ${de?a`<button type="button" id="btn-open-bedtime-mode" class="btn btn-secondary btn-compact" @click=${()=>e.openDeviceSection("power","card-bedtime-mode")}>${e.t("dev_display.configure_bedtime_mode")}</button>`:c}`:c,footerActions:a`<button type="button" id="btn-screensaver-sleep-wake" class="btn btn-text" @click=${()=>e.openDeviceSection("power","card-sleep-wake")}>${e.t("dev_display.configure_sleep_wake")}</button>`,contentClass:"stack",body:a`<div class="settings-list">
                  ${f?O(e,"screensaver_mode",{binding:{kind:"device",pref:f}}):c}
                  ${!_&&A?O(e,"screensaver_style",{binding:{kind:"device",pref:A}}):c}
                  ${h&&L?O(e,"screensaver_clock_face",{binding:{kind:"device",pref:L}}):c}
                  ${h?a`${O(e,"clock_show_weather",{description:e.t("dev_display.ss_clock_show_weather_desc"),binding:{kind:"device",domId:"cfg-ss-clock_show_weather"}})}
                        ${O(e,"clock_show_alarm",{description:e.t("dev_display.ss_clock_show_alarm_desc"),binding:{kind:"device",domId:"cfg-ss-clock_show_alarm"}})}`:c}
                  ${_?c:a`${pe({id:"cfg-screensaver_auto_brightness",label:e.t("dev_display.screensaver_auto_brightness_label"),description:e.t("dev_display.screensaver_auto_brightness_desc"),disabled:!g,checked:ee,onChange:p=>e.entity.stageDeviceSetting("screensaver_brightness",p?0:20,"cfg-screensaver_auto_brightness")})}
                        ${ee?c:vt({id:"cfg-screensaver_brightness",label:e.tPrefLabel("screensaver_brightness"),disabled:!g,value:z,min:1,max:100,step:1,unit:"%",is24h:lt(e.hass).startsWith("24"),hass:e.hass,onCommit:p=>e.entity.stageDeviceSetting("screensaver_brightness",p,"cfg-screensaver_brightness")})}`}
                </div>

                ${N?a`<div id="screensaver-photo-frame-section" class="stack">
                      ${$n({thumbs:ve,shapeClass:$,title:e.t("dev_display.screensaver_pool_label"),meta:(Z?.total_count??0)>0?ne.meta:e.t("dev_display.screensaver_pool_empty"),actions:a`<button type="button" id="btn-choose-ss-photos" ?disabled=${!g} @click=${()=>e.entity.openPhotoPickerModal("screensaver")} class="btn btn-secondary btn-compact">${e.t("dev_display.screensaver_choose_photos")}</button>`})}
                      <div class="settings-list">
                        ${xt({store:e,controlId:"cfg-screensaver_cycle_minutes",label:e.tPrefLabel("screensaver_cycle_minutes"),value:te,values:Ft,disabled:!g,onChange:p=>{e.entity.setScreensaverRotation(p)}})}
                        ${pe({id:"cfg-screensaver_shuffle",label:e.tPrefLabel("screensaver_shuffle"),description:e.t("dev_display.screensaver_shuffle_desc"),disabled:!g,checked:!!t.screensaver_shuffle,onChange:p=>{e.entity.setScreensaverRotation(te,p)}})}
                        ${O(e,"screensaver_photo_clock",{description:R?void 0:e.t("dev_display.screensaver_photo_clock_desc"),binding:{kind:"device",pref:R}})}
                      </div>
                    </div>`:c}

                ${B?a`<div id="screensaver-camera-view-section" class="stack">
                      ${u.length===0?a`<div id="screensaver-camera-empty-hint" class="alert">
                            <div class="alert-body"><span>${e.t("dev_display.screensaver_camera_empty")}</span></div>
                            <button type="button" id="btn-ss-configure-cameras" @click=${()=>e.openSystemSection("shared_entities","card-cameras-doorbell")} class="btn btn-secondary btn-compact">${e.t("dev_display.screensaver_camera_configure")}</button>
                          </div>`:c}
                      <div class="settings-list">
                        ${O(e,"screensaver_camera_layout",{binding:{kind:"device",optionLabel:p=>e.t(p==="single"?"dev_display.screensaver_camera_layout_single":"dev_display.screensaver_camera_layout_grid")}})}
                        ${M==="single"&&u.length>0?se({id:"cfg-screensaver_camera_entity",label:e.t("dev_display.screensaver_camera_single_label"),description:e.t("dev_display.screensaver_camera_single_desc"),disabled:!g,value:T,rawOptions:[{value:"",label:e.t("dev_display.screensaver_camera_single_auto")},...u.map(p=>({value:p,label:G(p)}))],onChange:p=>e.entity.stageDeviceSetting("screensaver_camera_entity",p,"cfg-screensaver_camera_entity")}):c}
                        ${M==="grid"&&u.length>1?a`${se({id:"cfg-screensaver_camera_grid_mode",label:e.t("dev_display.screensaver_camera_grid_label"),disabled:!g,value:v?"custom":"auto",rawOptions:[{value:"auto",label:e.t("dev_display.screensaver_camera_grid_auto")},{value:"custom",label:e.t("dev_display.screensaver_camera_grid_custom")}],onChange:p=>e.entity.stageDeviceSetting("screensaver_camera_grid_entities",p==="custom"?u.slice(0,Ee.screensaver_camera_grid_max):[],"cfg-screensaver_camera_grid_mode")})}
                              ${v?["dev_display.screensaver_camera_slot_0","dev_display.screensaver_camera_slot_1","dev_display.screensaver_camera_slot_2","dev_display.screensaver_camera_slot_3"].slice(0,Math.min(Ee.screensaver_camera_grid_max,u.length)).map((p,K)=>{let ze=I[K]||"",zn=new Set(I.filter((Oe,Ne)=>Ne!==K)),Nt=`cfg-screensaver_camera_grid_${K}`;return se({id:Nt,label:e.t(p),disabled:!g,value:ze,rawOptions:[...K>0?[{value:"",label:e.t("dev_display.screensaver_camera_slot_empty")}]:[],...u.map(Oe=>({value:Oe,label:G(Oe),disabled:zn.has(Oe)}))],onChange:Oe=>{let Ne=[...I];for(;Ne.length<=K;)Ne.push("");Ne[K]=Oe;let Yn=Ne.filter((kt,Qn,Zn)=>kt&&u.includes(kt)&&Zn.indexOf(kt)===Qn);e.entity.stageDeviceSetting("screensaver_camera_grid_entities",Yn.slice(0,Ee.screensaver_camera_grid_max),Nt)}})}):c}`:c}
                        ${O(e,"screensaver_camera_clock",{description:e.t("dev_display.screensaver_camera_clock_desc"),binding:{kind:"device"}})}
                      </div>
                      ${P?c:a`<div role="status" class="alert alert-info">
                            <div class="alert-body">
                              <strong>${e.t("privacy.shield_title")}</strong>
                              <span>${e.t("privacy.shield_camera_desc")}</span>
                            </div>
                          </div>`}
                    </div>`:c}

                ${!_&&(!B||P)?a`<div class="settings-list">
                      ${H({id:"row-screensaver-preview",label:Q?e.t("dev_overview.qa_exit_screensaver"):e.t("dev_display.screensaver_preview_label"),description:Q?e.t("dev_display.screensaver_exit_desc"):void 0,control:a`<button
                          type="button"
                          id="btn-screensaver-preview"
                          ?disabled=${m||!S}
                          @click=${()=>{let p=Q?"deactivate_screensaver":"activate_screensaver",K=Q?e.t("dev_overview.qa_exit_screensaver"):e.t("dev_overview.qa_activate_screensaver");e.entity.runDeviceAction(p,e.t("sync.triggered_action",{label:K}))}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${Q?e.t("dev_display.exit_screensaver_btn"):e.t("dev_display.preview_btn")}
                        </button>`})}
                    </div>`:c}`}):c}

        ${Y?x({heading:a`<h2 class="card-title">${e.t("dev_display.card_voice_assistant")}</h2>`,headerActions:ot(ke),contentClass:"settings-list",body:O(e,"va_visual_profile",{description:e.t("dev_display.voice_visual_profile_desc"),binding:{kind:"device",pref:Y}})}):c}

        ${Be.length?x({id:"card-brightness",heading:a`<h2 class="card-title">${e.t("card.brightness")}</h2>`,subtitle:ue?e.t("dev_display.bedtime_brightness_override_note"):Re,headerActions:b||de?a`${de?a`<button type="button" id="btn-brightness-bedtime-mode" class="btn btn-secondary btn-compact" @click=${()=>e.openDeviceSection("power","card-bedtime-mode")}>${e.t("dev_display.configure_bedtime_mode")}</button>`:c}
                    ${b?a`<button
                          type="button"
                          id="btn-configure-ambient-light"
                          class="btn btn-secondary btn-compact"
                          @click=${()=>{ge&&e.openFusionAreas.add(ge),e.openSystemSection("area_tracking",ge?`area-box-${ge}`:"card-area-presence")}}
                        >
                          ${e.t("dev_display.configure_ambient_light")}
                        </button>`:c}`:c,contentClass:"settings-list",body:Be.map(p=>{let K=b&&p.key==="day_brightness"?e.t("dev_display.bright_brightness_label"):b&&p.key==="night_brightness"?e.t("dev_display.dark_brightness_label"):void 0,ze=p.key==="auto_brightness_mode"?e.t(b?"dev_display.auto_brightness_ambient_desc":ae?"dev_display.auto_brightness_schedule_desc":he?"dev_display.auto_brightness_disabled_desc":"dev_display.auto_brightness_sun_desc"):b&&p.key==="day_brightness"?nt?e.t("dev_display.bright_brightness_area_desc",{lux:Tt(Number($e.illuminance_bright_lux??40),e.hass),unit:Me,area:we}):e.t("dev_display.bright_brightness_desc"):b&&p.key==="night_brightness"?nt?e.t("dev_display.dark_brightness_area_desc",{lux:Tt(Number($e.illuminance_dark_lux??.5),e.hass),unit:Me,area:we}):e.t("dev_display.dark_brightness_desc"):void 0;return O(e,p.key,{label:K,description:ze,binding:{kind:"device",pref:p}})})}):c}
      </div>

      <div class="column">
        ${x({heading:a`<h2 class="card-title">${e.t("card.colors")}</h2>`,headerActions:ot(fe),contentClass:"settings-list",body:a`${at?O(e,"accent_color",{binding:{kind:"device",pref:at}}):c}
            ${H({label:e.t("dev_display.custom_color_label"),forId:"dev-custom-color-select",description:e.t("dev_display.custom_color_desc"),control:a`<span class="swatch" style=${ct} aria-hidden="true"></span>
                <select
                  id="dev-custom-color-select"
                  ?disabled=${!g}
                  .value=${E(Ce)}
                  @change=${p=>{let K=p.currentTarget.value;Ze(K)&&e.entity.applyDeviceCustomColor(K,!0)}}
                >
                  ${l.some(p=>p.hex.toUpperCase()===Ce)?c:a`<option value=${Ce} .selected=${E(!0)}>${e.t("dev_display.current_color_option",{hex:Ce})}</option>`}
                  ${l.map(p=>{let K=p.hex.toUpperCase();return a`<option value=${K} .selected=${E(K===Ce)}>${p.name||K} (${K})</option>`})}
                </select>
                <button type="button" ?disabled=${!g} @click=${()=>e.tools.openColorWheelModal("device")} class="btn btn-secondary btn-compact">${e.t("dev_display.add_color_btn")}</button>`})}
            ${it?O(e,"glass_style",{description:e.t("dev_display.glass_style_desc"),binding:{kind:"device",caps:r}}):c}`})}

        ${x({id:"card-device-wallpapers",heading:a`<h2 class="card-title">${e.t("card.wallpapers")}</h2>`,subtitle:e.t("dev_display.wallpapers_subtitle"),headerActions:a`${ot(fe)}
            <button type="button" id="btn-manage-photo-library" @click=${()=>e.openSystemSection("photos")} class="btn btn-text btn-compact">${e.t("dev_display.manage_photo_library")}</button>`,contentClass:"stack",body:a`${$n({id:"wp-status-row",thumbs:jn,shapeClass:$,title:Mt.title,meta:Mt.meta,actions:a`<button type="button" id="btn-choose-wallpaper" ?disabled=${!g} @click=${()=>e.entity.openPhotoPickerModal("wallpaper")} class="btn btn-primary btn-compact">${e.t("dev_display.choose_wallpaper")}</button>
                ${Lt?a`<button type="button" id="btn-turn-off-wp" ?disabled=${!g} @click=${()=>{e.entity.setDevicePhotoPool({target:"wallpaper",mode:"off",cycleMinutes:0},e.t("dev_display.turn_off_wallpaper"))}} class="btn btn-secondary btn-compact">${e.t("dev_display.turn_off_wallpaper")}</button>`:c}`})}
            ${Ie==="collection"||Ie==="custom"||je>0?a`<div class="settings-list">
                  ${xt({store:e,rowId:"wp-rotation-row",controlId:"cfg-wallpaper_cycle_minutes",label:e.t("dev_display.rotation_interval_label"),value:je,values:Wt,disabled:!g,onChange:p=>{e.entity.setWallpaperRotation(p)}})}
                </div>`:c}
            <div class="settings-list">
              ${O(e,"wallpaper_scrim",{rowId:"wp-scrim-row",description:e.t("dev_display.wallpaper_scrim_desc"),binding:{kind:"device"}})}
            </div>
            ${Ot?a`<div id="wp-weather-override-note" class="alert">
                  <div class="alert-body"><span>${Ot}</span></div>
                  <button type="button" id="btn-wp-open-interface" @click=${()=>e.openDeviceSection("interface","card-home-screen")} class="btn btn-text btn-compact">${e.t("dev_display.open_interface")}</button>
                </div>`:c}`})}
      </div>
    </div>
  </section>`}function kn(e,n,t){let i=`dev_interface.activity_src_${n}`,r=e.t(i);return r===i?t:r}function Cn(e){let n=e.state,t=n?.config||{},i=n?.capabilities||{},r=n?.system_config?.remote_groups||[],l=e.can("devices.write"),o=(s,C=!0)=>Xe(e.entity.getPref(s)?.value??t[s],C),m=(s,C)=>String(e.entity.getPref(s)?.value??t[s]??C),$=e.entity.getPref("home_screen_enabled"),d=$?!!$.value:t.home_screen_enabled!==!1,g=e.entity.getPref("start_screen"),S=g?.options?.length?g.options:jt,P=m("start_screen",d?"home":"time_app"),f=!d&&P==="home"?"time_app":P,A=d?null:qt[f]||null,L=m("home_clock_tap_action","time_app"),k=o("home_show_time",!0),R=o("home_show_date",!0),W=o("home_show_weather",!0),_=o("weather_background",!0),y=t.activity_card!==!1,h=e.entity.getEnabledActivitySources(),N=new Set(h),B=new Map(Ct.map(s=>[s.token,s])),M=[...h.map(s=>B.get(s)).filter(s=>!!(s&&Le(s,i))).map(s=>({token:s.token,label:kn(e,s.token,s.label),enabled:!0})),...Ct.filter(s=>!N.has(s.token)&&Le(s,i)).map(s=>({token:s.token,label:kn(e,s.token,s.label),enabled:!1}))],u=["home_sun","home_moon"].map(s=>({token:s,label:e.tPrefLabel(s,e.entity.getPref(s)?.label),enabled:o(s,!0)})),w=e.entity.getDockItems(),V=e.entity.getPinnedItems(),G=e.entity.getEnabledHomeCategories(),j=e.entity.getEnabledAreaCategories(),T=new Map(Vt.map(s=>[s.token,s])),I=e.entity.getEnabledToolsItems().filter(s=>{let C=T.get(s);return C?Le(C,i):!0}).length,v=new Map(Ht.map(s=>[s.token,s])),F=e.entity.getEnabledGamesItems().filter(s=>{let C=v.get(s);return C?Le(C,i):!0}).length,z=(n?.system_devices||[]).find(s=>s.subentry_id===e.activeSubentryId),ee=String(t.device_remote_group||z?.device_remote_group||"area_auto").trim()||"area_auto",te=o("show_utc_clock",!1),Z=gn(e.entity.getPref("world_clocks")?.value??t.world_clocks??"").length,ne=e.entity.getPref("clock_face")?.options||e.entity.getPrefSpec("clock_face")?.options||[],ve=m("clock_face","minimal_digital"),Q=e.tPrefOption("clock_face",(ne.length>0&&!ne.includes(ve)?ne[0]:void 0)??ve),U=e.entity.getPref("time_format")?.value??t.time_format,Y=U!=null&&String(U).trim()!==""?String(U):lt(e.hass),ue=e.entity.getPref("time_format")?.options||e.entity.getPrefSpec("time_format")?.options||[],Pe=((ue.length>0&&!ue.includes(Y)?ue[0]:void 0)??Y).startsWith("24")?e.t("dev_interface.clock_24h"):e.t("dev_interface.clock_12h"),ke=e.entity.getPrefSpec("calendar_lookahead_days"),fe=e.entity.getPref("calendar_lookahead_days")?.options||ke?.options||[],ye=m("calendar_lookahead_days",String(ke?.default??"14")),xe=fe.length>0&&!fe.includes(ye)?fe[0]??"14":ye,he=e.entity.getPref("calendar_week_start")?.value??t.calendar_week_start,ae=he!=null&&String(he).trim()!==""?String(he):Zt(e.hass),b=e.entity.getSystemCameraEntities(),be=e.entity.getVisibleCameras(),_e=e.entity.getPinnedCamera(),ge=n?.system_config?.camera_configs||{},we=new Map((n?.catalog?.cameras||[]).map(s=>[s.id,s])),Ke=_e?String(ge[_e]?.label||"").trim()||_t(we.get(_e)?.name,_e):"",Me=m("camera_default_view","grid"),$e=Me==="pinned"&&Ke?e.t("dialogs.camera_default_pinned_option",{camera:Ke}):e.tPrefOption("camera_default_view",Me),Ge=e.tPrefOption("camera_framing",m("camera_framing","uncropped")),ie=s=>D(s,e.hass,0),Re=s=>{switch(s){case"app:pinned":{if(!V.length)return e.t("dev_interface.pinned_empty_meta");let C=on(i),J=ln(V,C.cols,C.rows).pageCount;return e.t("dev_interface.pinned_count_meta",{count:ie(V.length),shortcutWord:V.length===1?e.t("dev_interface.word_shortcut_one"):e.t("dev_interface.word_shortcut_many"),pages:ie(J),pageWord:J===1?e.t("dev_interface.word_page_one"):e.t("dev_interface.word_page_many")})}case"app:music":return e.t("dev_interface.music_meta",{art:e.tPrefOption("album_art_style",m("album_art_style","full_screen")),albums:e.tPrefOption("album_sort_order",m("album_sort_order","alphabetical"))});case"app:home_hub":return G.length===1?e.t("dev_interface.categories_enabled_one"):e.t("dev_interface.categories_enabled_many",{count:ie(G.length)});case"app:cameras":return b.length?be.length===1?e.t("dev_interface.cameras_meta_one",{view:$e,framing:Ge}):e.t("dev_interface.cameras_meta_many",{view:$e,framing:Ge,count:ie(be.length)}):e.t("dev_interface.cameras_empty_meta");case"app:area":return j.length===1?e.t("dev_interface.categories_enabled_one"):e.t("dev_interface.categories_enabled_many",{count:ie(j.length)});case"app:remote":return ee==="all"?e.t("dev_interface.remote_all"):ee.startsWith("group:")?r.find(C=>C.id===ee.slice(6))?.name||ee.slice(6):e.t("dev_interface.remote_follow_area");case"app:weather":return o("weather_app_background",!0)?e.t("dev_interface.weather_meta_live_sky"):e.t("dev_interface.weather_meta_wallpaper");case"app:time":return te&&Z>0?Z===1?e.t("dev_interface.time_utc_world_one"):e.t("dev_interface.time_utc_world_many",{count:ie(Z)}):Z>0?Z===1?e.t("dev_interface.time_world_one"):e.t("dev_interface.time_world_many",{count:ie(Z)}):te?e.t("dev_interface.time_local_utc"):e.t("dev_interface.time_local");case"app:clock":return`${Q} \u2022 ${Pe}`;case"app:calendar":return e.t("dev_interface.calendar_meta",{tab:e.tPrefOption("calendar_default_tab",m("calendar_default_tab","overview")),days:ie(Number(xe)),weekday:e.tPrefOption("calendar_week_start",ae==="monday"?"monday":"sunday")});case"app:tools":return I===1?e.t("dev_interface.tools_enabled_one"):e.t("dev_interface.tools_enabled_many",{count:ie(I)});case"app:games":return F===1?e.t("dev_interface.games_enabled_one"):e.t("dev_interface.games_enabled_many",{count:ie(F)});default:return s}},nt=sn(n?.catalog?.shortcut_entities),Be=e.entity.isDevicePrefManagedByGroup("home_screen_enabled"),at=new Set(w.filter(s=>Je(s)).map(s=>s.target)),Ue=Gt.filter(s=>!at.has(s)),it=new Map,st=w.map(s=>{let C=Je(s)?`native:${s.target}`:`custom:${s.kind}:${s.target}:${s.action}:${s.label}:${s.icon}`,J=(it.get(C)||0)+1;return it.set(C,J),J===1?C:`${C}#${J}`}),qe=s=>{if(Je(s))return{title:mt.get(s.target)?.label||s.target,meta:Re(s.target),icon:pt[s.target]||"mdi:apps"};if(s.kind==="route"){let me=mt.get(s.target);return{title:s.label||me?.label||s.target,meta:e.t("dev_interface.custom_route_meta",{target:me?`${me.group} \u2022 ${me.label}`:s.target}),icon:s.icon||pt[s.target]||"mdi:apps"}}let C=nt.get(s.target),J=_n(s.target.split(".",1)[0]||"",s.action,me=>e.t(me));return{title:s.label||C?.name||s.target,meta:e.t(s.confirm?"dev_interface.custom_entity_confirm_meta":"dev_interface.custom_entity_tap_meta",{action:J,target:s.target}),icon:s.icon||C?.icon||"mdi:flash"}},X=(s,C)=>O(e,s,{description:C,binding:{kind:"device",caps:i}}),Ce=()=>X("clock_face",e.t("dev_interface.clock_face_desc")),ct=(s,C,J,me)=>{let je=Ut[s];return a`${je?a`<button type="button" aria-label=${e.t("action.configure_item",{item:C})} @click=${()=>e.entity.openAppConfigModal(je)} class="btn btn-secondary btn-compact">${e.t("action.configure")}</button>`:c}
      <input
        type="checkbox"
        role="switch"
        ?disabled=${me}
        aria-label=${e.t("dev_interface.show_on_dock_aria",{title:C})}
        .checked=${E(J)}
        @change=${Ie=>e.entity.toggleNativeDockApp(s,Ie.currentTarget.checked)}
        class="switch"
      />`};return a`<section id="view-interface">
    ${le(e)}
    <div class="columns">
      <div class="column">
        ${x({id:"card-home-screen",handoffActive:e.isHandoffTarget("card-home-screen"),heading:a`<h2 class="card-title">${e.t("card.home_screen")}</h2>`,headerActions:Be?a`<span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:Be})}</span>`:c,contentClass:"settings-list",body:a`${X("home_screen_enabled",e.t("dev_interface.enable_home_desc"))}
            ${A?H({label:e.tPrefLabel("start_screen"),forId:"cfg-start_screen",description:e.t("dev_interface.start_screen_single_desc"),control:a`<select
                      id="cfg-start_screen"
                      ?disabled=${!l}
                      .value=${E(f)}
                      @change=${s=>e.entity.stageDeviceSetting("start_screen",s.currentTarget.value,"cfg-start_screen")}
                    >
                      ${S.filter(s=>s!=="home").map(s=>a`<option value=${s} .selected=${E(s===f)}>${e.tPrefOption("start_screen",s)}</option>`)}
                    </select>
                    <button type="button" id="btn-configure-start-screen" @click=${()=>e.entity.openAppConfigModal(A)} class="btn btn-secondary btn-compact">${e.t("action.configure")}</button>`}):O(e,"start_screen",{description:d?e.t("dev_interface.start_screen_multi_desc"):e.t("dev_interface.start_screen_single_desc"),binding:{kind:"device",excludeOptions:d?void 0:["home"],fallbackValue:d?"home":"time_app"}})}
            ${d?X("return_to_home_timeout",e.t("dev_interface.return_timeout_desc")):c}
            ${X("time_format",e.t("dev_interface.time_format_desc"))}
            ${(!d||!k)&&f==="clock_face"?Ce():c}
            ${d?a`<h3 class="subsection-title">${e.t("dev_interface.section_home_elements")}</h3>
                  ${X("home_show_time")}
                  ${k?a`${X("home_clock_tap_action",e.t("dev_interface.home_clock_tap_desc"))}
                        ${L==="clock_face"||f==="clock_face"?Ce():c}`:c}
                  ${X("home_show_date")}
                  ${R?X("home_date_tap_action",e.t("dev_interface.home_date_tap_desc")):c}
                  ${X("home_show_weather")}
                  ${W?X("home_weather_tap_action",e.t("dev_interface.home_weather_tap_desc")):c}
                  ${X("home_show_battery")}
                  ${X("wake_greeting",e.t("dev_interface.wake_greeting_desc"))}
                  ${pe({id:"cfg-activity_card",label:e.tPrefLabel("activity_card"),description:e.t("dev_interface.activity_card_desc"),disabled:!l,checked:y,onChange:s=>e.entity.stageDeviceSetting("activity_card",s,"cfg-activity_card")})}
                  ${y?H({id:"activity-sources",label:e.tPrefLabel("activity_sources"),description:e.t("dev_interface.activity_sources_desc"),stacked:!0,control:Rt({id:"activity-sources-pills",ariaLabel:e.tPrefLabel("activity_sources"),items:l?M:M.map(s=>({...s,disabled:!0})),onToggle:(s,C)=>e.entity.toggleActivitySource(s,C),onReorder:l?(s,C)=>e.entity.reorderActivitySources(s,C):void 0,overlay:e.localeOverlay})}):c}
                  <h3 class="subsection-title">${e.t("dev_interface.section_home_background")}</h3>
                  ${X("weather_background",e.t("dev_interface.weather_bg_desc"))}
                  ${_?H({id:"weather-celestial-bodies",label:e.t("dev_interface.sun_moon_label"),description:e.t("dev_interface.sun_moon_desc"),control:Rt({id:"weather-celestial-pills",ariaLabel:e.t("dev_interface.sun_moon_label"),items:l?u:u.map(s=>({...s,disabled:!0})),onToggle:(s,C)=>e.entity.stageDeviceSetting(s,C),overlay:e.localeOverlay})}):c}`:c}`})}
      </div>

      <div class="column">
        ${d?x({id:"card-app-dock",heading:a`<h2 class="card-title">${e.t("card.app_dock")}</h2>`,headerActions:Be?a`<span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:Be})}</span>`:c,contentClass:"stack",body:a`<p class="row-description">${e.t("dev_interface.app_dock_desc")}</p>
                <div id="dock-shortcuts-container" class="stack">
                  ${vn({id:"dock-shortcuts-list",ariaLabel:e.t("dev_interface.active_dock_aria"),items:w,rowClass:"dock-row",getKey:(s,C)=>st[C]??String(C),getLabel:s=>qe(s).title,canMoveItem:()=>l,onReorder:(s,C)=>e.entity.reorderShortcutItems("dock_items",s,C),renderContent:s=>{let C=qe(s);return a`<div class="input-action-row">
                        <span class=${cn(s.badge_style,s.accent)} style=${rn(s.accent)||c} aria-hidden="true">
                          <ha-icon .icon=${C.icon} aria-hidden="true"></ha-icon>
                        </span>
                        <div class="shortcut-item-info">
                          <span class="shortcut-item-title">${C.title}</span>
                          <span class="shortcut-item-meta">${C.meta}</span>
                        </div>
                      </div>`},renderActions:(s,C)=>{let J=qe(s);return Je(s)?ct(s.target,J.title,!0,!l):a`<button type="button" ?disabled=${!l} aria-label=${e.t("action.edit_item",{item:J.title})} @click=${()=>e.entity.openShortcutModal("dock_items",C)} class="btn btn-secondary btn-compact">${e.t("action.edit")}</button>
                        ${an(e.t("action.remove_item",{item:J.title}),()=>e.entity.removeShortcutItem("dock_items",C),!l)}`},overlay:e.localeOverlay})}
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
                  <button type="button" id="btn-add-dock-item" ?disabled=${!l||w.length>=Pt} @click=${()=>e.entity.openShortcutModal("dock_items",null)} class="btn btn-secondary">${e.t("action.add_custom_shortcut")}</button>
                  <button type="button" id="btn-reset-dock-items" ?disabled=${!l} @click=${()=>e.entity.requestResetDockItems()} class="btn btn-text">${e.t("action.reset_default_dock")}</button>
                </div>
                ${Ue.length>0?a`<div id="dock-hidden-native-apps" class="stack" role="group" aria-label=${e.t("dev_interface.hidden_from_dock")}>
                      <h3 class="subsection-title">${e.t("dev_interface.hidden_from_dock")}</h3>
                      ${Ae(Ue,s=>s,s=>{let C=mt.get(s)?.label||s;return a`<div class="dock-row shortcut-item-hidden">
                            <span class="shortcut-icon-badge" aria-hidden="true">
                              <ha-icon .icon=${pt[s]||"mdi:apps"} aria-hidden="true"></ha-icon>
                            </span>
                            <div class="shortcut-item-info">
                              <span class="shortcut-item-title">${C}</span>
                              <span class="shortcut-item-meta">${Re(s)}</span>
                            </div>
                            ${ct(s,C,!1,!l||w.length>=Pt)}
                          </div>`})}
                    </div>`:c}`}):c}
      </div>
    </div>
  </section>`}function Bt(e,n){let{curDevEntry:t,isBleOnly:i}=n,r=e.state,l=r?.config||{},o=String(l.effective_ble_category||t?.ble_category||"ble_tag"),m=String(l.ble_category||"auto").trim().toLowerCase(),$=m==="phone"||m==="ble_tag"?m:"auto",d=r?.device_groups||[],g=String(l.device_group||"custom").trim()||"custom",S=g==="custom"||d.some(R=>R.id===g)?g:"custom",P=r?.system_config?.remote_groups||[],f=String(l.device_remote_group||t?.device_remote_group||"area_auto").trim()||"area_auto",A=f==="all"?e.t("dev_overview.remote_all_system"):f.startsWith("group:")?P.find(R=>R.id===f.slice(6))?.name||f.slice(6):e.t("dev_overview.remote_follow_area"),L=e.can("devices.write"),k=e.can("groups.write");return x({id:"card-device-assignments",title:e.t("card.assignments"),contentClass:"settings-list",body:a`${i?se({id:"cfg-ble_category",label:e.t("dev_overview.device_category_label"),description:e.t("dev_overview.device_category_desc"),disabled:!L,value:$,rawOptions:[{value:"auto",label:e.t("dev_overview.auto_category_option",{category:e.t(o==="phone"?"status.phone":"status.ble_tag")})},{value:"phone",label:e.t("status.phone")},{value:"ble_tag",label:e.t("status.ble_tag")}],onChange:R=>e.entity.stageDeviceSetting("ble_category",R,"cfg-ble_category")}):H({label:e.t("dev_overview.device_group_label"),forId:"cfg-device_group",description:e.t(S==="custom"?"dev_overview.device_group_custom_desc":"dev_overview.device_group_preset_desc"),control:a`<select
                id="cfg-device_group"
                ?disabled=${!L}
                .value=${E(S)}
                @change=${R=>e.entity.stageDeviceSetting("device_group",R.currentTarget.value,"cfg-device_group")}
              >
                <option value="custom" .selected=${E(S==="custom")}>${e.t("common.custom")}</option>
                ${d.map(R=>a`<option value=${R.id} .selected=${E(R.id===S)}>${R.name}</option>`)}
              </select>
              ${S==="custom"?a`<button type="button" id="btn-save-custom-group" ?disabled=${!k} @click=${()=>e.groups.openSaveGroupModal()} class="btn btn-secondary btn-compact">${e.t("action.save_custom_group")}</button>`:c}
              <button type="button" id="btn-manage-groups" @click=${()=>e.openManageGroups(S)} class="btn btn-text btn-compact">${e.t("action.manage_groups")}</button>`})}
      ${se({id:"cfg-assigned_person",label:e.t("dev_overview.assigned_person_label"),description:e.t("dev_overview.assigned_person_desc"),disabled:!L,value:l.assigned_person,choices:r?.catalog?.persons,emptyOptionLabel:e.t("dev_overview.unassigned_option"),onChange:R=>e.entity.stageDeviceSetting("assigned_person",R,"cfg-assigned_person")})}
      ${i?c:H({label:e.t("dev_overview.remote_group_label"),description:e.t("dev_overview.remote_group_desc"),control:a`<span class="chip">${A}</span>
              <button type="button" id="btn-configure-remote-group" @click=${()=>e.entity.openAppConfigModal("remote")} class="btn btn-text btn-compact">${e.t("action.configure")}</button>`})}`})}var Pn=5;function et(e){return e!=null&&Number.isFinite(Number(e))}function Xn(e,n){return[...n].toSorted((t,i)=>{if(!!t.is_winner!=!!i.is_winner)return t.is_winner?-1:1;if(t.is_fresh!==!1!=(i.is_fresh!==!1))return t.is_fresh!==!1?-1:1;let r=et(t.effective_rssi)?Number(t.effective_rssi):-999,l=et(i.effective_rssi)?Number(i.effective_rssi):-999;return r!==l?l-r:Te(t.area_name||t.scanner_name||t.scanner_source||"",i.area_name||i.scanner_name||i.scanner_source||"",e.hass)})}function An(e,n){let t=Xn(e,n.curDevEntry?.ble_survey_rows||[]),i=t.slice(0,Pn),r=t.slice(Pn),l=o=>{let m=o.area_name||o.scanner_name||o.scanner_source||e.t("common.unknown"),$=o.scanner_name||o.scanner_source||"",d=et(o.effective_rssi),g=d?Number(o.effective_rssi):null,S=d?`${D(g,e.hass,0)} dBm`:e.t("signal.no_reading"),P=et(o.distance_m)?` \u2022 ~${Ye(Number(o.distance_m),e.hass)}`:"",f=[];$&&$.toLowerCase()!==m.toLowerCase()&&f.push($),et(o.age_seconds)?f.push(`${Xt(Number(o.age_seconds),e.hass)}${o.is_fresh===!1?e.t("presence_sys.stale_suffix"):""}`):o.is_fresh===!1&&f.push(e.t("presence_sys.stale_suffix").trim());let A=`--signal-pct:${d?ut(g):0}%`;return a`<div class="ble-proxy-row">
      <div class="ble-proxy-row-head">
        <span class="ble-proxy-row-title">
          <span class=${o.is_winner?"status-dot online":"status-dot"} aria-hidden="true"></span>
          <span>${m}</span>
          ${o.is_winner?a`<span class="chip chip-primary">${e.t("dev_overview.closest_badge")}</span>`:c}
        </span>
        <span class="ble-proxy-row-metric">${S}${P}</span>
      </div>
      ${f.length>0?a`<span class="ble-proxy-row-meta">${f.join(" \u2022 ")}</span>`:c}
      ${d?a`<span class="signal-track" aria-hidden="true"><span class="signal-fill${g!==null&&g<-80?" low":""}" style=${A}></span></span>`:c}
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
          </div>`,footerActions:t.length>0?a`<button type="button" @click=${()=>e.switchView("presence")} class="btn btn-text">${e.t("dev_overview.open_in_presence")}</button>`:c})}var Jn={find_my:"dev_overview.qa_find_my",trigger_va:"dev_overview.qa_trigger_va",activate_screensaver:"dev_overview.qa_activate_screensaver",deactivate_screensaver:"dev_overview.qa_exit_screensaver",restart:"dev_overview.qa_restart"};function tt(e){if(e.device_command)return e.device_command;if(e.device_class==="identify")return"find_my";if(e.device_class==="restart")return"restart";let n=(e.key||e.entity_id.split(".",2)[1]||"").toLowerCase();return n==="find_my"||n.endsWith("_find_my_device")||n.endsWith("_find_my")?"find_my":n==="trigger_va"||n.endsWith("_trigger_voice_assistant")||n.endsWith("_trigger_va")?"trigger_va":n==="activate_screensaver"||n.endsWith("_activate_screensaver")?"activate_screensaver":n==="deactivate_screensaver"||n.endsWith("_deactivate_screensaver")?"deactivate_screensaver":n==="hibernate"||n.endsWith("_hibernate_device")||n.endsWith("_hibernate")?"hibernate":n==="restart"||n.endsWith("_actions_restart_device")?"restart":""}function ea(e,n){let t=e.hass?.states?.[n]?.attributes?.friendly_name;if(typeof t=="string"&&t.trim())return t.trim();let i=(e.state?.catalog?.ma_speakers||[]).find(l=>l.id===n)?.name||"",r=` (${n})`;return i.endsWith(r)&&i.slice(0,-r.length).trim()?i.slice(0,-r.length).trim():i.trim()||n}function Tn(e,n){let{isBleOnly:t,isOffline:i}=n;if(t)return c;let r=e.state,l=r?.config||{},o=r?.live||{},m=e.entity.getSectionItems("actions"),$=(r?.quick_actions||[]).map(h=>{let N=h.device_command||h.key,B=Jn[N],M=h.device_class||(N==="find_my"?"identify":N==="restart"?"restart":void 0);return{entity_id:`cmd:${h.key}`,domain:"button",name:B?e.t(B):Qe(h.label),state:h.state,key:h.key,device_command:h.device_command,...M!==void 0?{device_class:M}:{}}}),d=new Set($.map(h=>tt(h)).filter(Boolean)),g=$.concat(m.filter(h=>h.domain==="button"&&(!tt(h)||!d.has(tt(h))))),S=g.filter(h=>tt(h)!=="restart"),P=g.find(h=>tt(h)==="restart")||null,f=r?.speaker_volume?.entity_id||"",A=m.filter(h=>h.domain!=="button");r?.speaker_volume&&!A.some(h=>h.entity_id===f)&&A.push(r.speaker_volume);let L=String(o.local_speaker||f).trim(),k=String(l.default_speaker||"").trim(),R=k&&k!==L?e.t("dev_overview.speaker_volume_desc_remote",{speaker:ea(e,k)}):e.t("dev_overview.speaker_volume_desc"),W=e.entity.getPref("do_not_disturb"),_=i?A.map(h=>({...h,state:"unavailable"})):A,y=S.length>0||!!W||_.length>0||!!P;return x({id:"card-device-quick-actions",title:e.t("card.quick_actions"),contentClass:"settings-list",body:y?a`${bn(e,S,i)}
          ${W?O(e,"do_not_disturb",{binding:{kind:"device",pref:W}}):c}
          ${_.map(h=>ce(e,h,f&&h.entity_id===f?R:void 0))}
          ${P?H({id:"row-restart-device",label:e.t("dev_overview.restart_device"),description:e.t("dev_overview.restart_device_desc"),control:a`<button
                  type="button"
                  id="btn-restart-device"
                  data-entity-id=${P.entity_id}
                  ?disabled=${i||!e.can("devices.operate")||String(P.state??"")==="unavailable"}
                  @click=${()=>e.entity.requestRestartDevice(P)}
                  class="btn btn-danger btn-compact"
                >
                  ${e.t("dev_overview.restart_btn")}
                </button>`}):c}`:a`<p class="empty-state">${e.t("dev_overview.empty_quick_actions")}</p>`})}var ta="M12,6.5A2.5,2.5 0 0,1 14.5,9A2.5,2.5 0 0,1 12,11.5A2.5,2.5 0 0,1 9.5,9A2.5,2.5 0 0,1 12,6.5M12,2A7,7 0 0,1 19,9C19,14.25 12,22 12,22C12,22 5,14.25 5,9A7,7 0 0,1 12,2M12,4A5,5 0 0,0 7,9C7,10 7,12 12,18.71C17,12 17,10 17,9A5,5 0 0,0 12,4Z",na="M16,20H8V6H16M16.67,4H15V2H9V4H7.33A1.33,1.33 0 0,0 6,5.33V20.67C6,21.4 6.6,22 7.33,22H16.67A1.33,1.33 0 0,0 18,20.67V5.33C18,4.6 17.4,4 16.67,4Z",aa="M16,7V3H14V7H10V3H8V7H8C7,7 6,8 6,9V14.5L9.5,18V21H14.5V18L18,14.5V9C18,8 17,7 16,7M16,13.67L12.5,17.17V19H11.5V17.17L8,13.67V9H16V13.67Z",ia="M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12C22,10.84 21.79,9.69 21.39,8.61L19.79,10.21C19.93,10.8 20,11.4 20,12A8,8 0 0,1 12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4C12.6,4 13.2,4.07 13.79,4.21L15.4,2.6C14.31,2.21 13.16,2 12,2M19,2A2,2 0 0,0 17,4A2,2 0 0,0 19,6A2,2 0 0,0 21,4A2,2 0 0,0 19,2M12,6A6,6 0 0,0 6,12A6,6 0 0,0 12,18A6,6 0 0,0 18,12H16A4,4 0 0,1 12,16A4,4 0 0,1 8,12A4,4 0 0,1 12,8V6M12,10A2,2 0 0,0 10,12A2,2 0 0,0 12,14A2,2 0 0,0 14,12A2,2 0 0,0 12,10Z",sa="M12,21L15.6,16.2C14.6,15.45 13.35,15 12,15C10.65,15 9.4,15.45 8.4,16.2L12,21M12,3C7.95,3 4.21,4.34 1.2,6.6L3,9C5.5,7.12 8.62,6 12,6C15.38,6 18.5,7.12 21,9L22.8,6.6C19.79,4.34 16.05,3 12,3M12,9C9.3,9 6.81,9.89 4.8,11.4L6.6,13.8C8.1,12.67 9.97,12 12,12C14.03,12 15.9,12.67 17.4,13.8L19.2,11.4C17.19,9.89 14.7,9 12,9Z",ca="M14.88,16.29L13,18.17V14.41M13,5.83L14.88,7.71L13,9.58M17.71,7.71L12,2H11V9.58L6.41,5L5,6.41L10.59,12L5,17.58L6.41,19L11,14.41V22H12L17.71,16.29L13.41,12L17.71,7.71Z",ra="M17,17H7V7H17M21,11V9H19V7C19,5.89 18.1,5 17,5H15V3H13V5H11V3H9V5H7C5.89,5 5,5.89 5,7V9H3V11H5V13H3V15H5V17A2,2 0 0,0 7,19H9V21H11V19H13V21H15V19H17A2,2 0 0,0 19,17V15H21V13H19V11M15,15H9V9H15V15Z",oa="M21.41,11.58L12.41,2.58C12.05,2.22 11.55,2 11,2H4C2.9,2 2,2.9 2,4V11C2,11.55 2.22,12.05 2.59,12.42L11.59,21.42C11.95,21.78 12.45,22 13,22C13.55,22 14.05,21.78 14.41,21.41L21.41,14.41C21.78,14.05 22,13.55 22,13C22,12.45 21.77,11.94 21.41,11.58M13,20.01L4,11V4H11V3.99L20,12.99L13,20.01M6.5,5A1.5,1.5 0 0,1 8,6.5A1.5,1.5 0 0,1 6.5,8A1.5,1.5 0 0,1 5,6.5A1.5,1.5 0 0,1 6.5,5Z";function la(e,n){return n===null||!Number.isFinite(n)?e.t("signal.no_reading"):n>=-60?e.t("signal.excellent"):n>=-70?e.t("signal.good"):n>=-80?e.t("signal.fair"):e.t("signal.weak")}function He(e){return e!=null&&Number.isFinite(Number(e))}function Dn(e,n){let{curDevEntry:t,winRow:i,isBleOnly:r,hasOpenInHa:l}=n,o=e.state,m=o?.config||{},$=o?.live||{},d=o?.links||{},g=o?.capabilities||{},S=o?.esphome,P=!!(g.has_battery||t?.has_battery),f=!r&&P&&He(t?.battery_level),A=f?Math.max(0,Math.min(100,Math.round(Number(t?.battery_level)))):0,L=`--signal-pct:${A}%`,k=t?.is_charging?e.t("status.charging"):t?.is_usb_connected?e.t("status.plugged_in"):f?e.t("status.on_battery"):e.t("dev_overview.waiting_for_reading"),R=i||(t?.ble_survey_rows||[]).find(de=>de.is_winner),W=He(t?.ble_winning_rssi)?Number(t.ble_winning_rssi):He(R?.effective_rssi)?Number(R.effective_rssi):null,_=He(t?.ble_winning_distance_m)?Number(t.ble_winning_distance_m):He(R?.distance_m)?Number(R.distance_m):null,y=!r&&He(t?.wifi_rssi)?Number(t.wifi_rssi):r&&W!==null?W:null,h=y!==null&&Number.isFinite(y),N=h?`${D(y,e.hass,0)} dBm`:e.t("common.unknown"),B=`--signal-pct:${h?ut(y):0}%`,M=!!t?.has_assigned_area,u=(M?t?.area_label:void 0)||$.active_area_name||e.t("common.unknown"),w=String(m.effective_ble_category||t?.ble_category||"ble_tag"),V=$.ble_closest_proxy&&_!==null?` (~${Ye(_,e.hass)})`:"",G=m.ble_beacon_enabled??e.entity.getPref("ble_beacon_enabled")?.value,j=e.t(r?w==="phone"?"status.phone":"status.ble_tag":M?"status.stationary":"status.roaming"),T=(r||g.has_ble_beacon&&G)&&$.ble_closest_proxy?`${j} \u2022 ${$.ble_closest_proxy}${V}`:j,I=String($.device_sw_version||S?.device?.sw_version||"").replace(/^v/i,""),v=I?`v${I}`:e.t("common.unknown"),F=(S?.sections||[]).flatMap(de=>(de.items||[]).filter(Pe=>Pe.domain==="update")),z=String($.fw_update_entity||F[0]?.entity_id||"").trim(),ee=z?F.find(de=>de.entity_id===z):F[0],te=String(ee?.state??(z?e.hass?.states?.[z]?.state:"")??"").trim(),Z=!!(z&&te&&te!=="unavailable"&&te!=="unknown"),ne=t?.is_online!==!1,ve=$.firmware_outdated?e.t("status.firmware_update_required"):ne&&$.fw_update_available?e.t("status.update"):ne&&Z?e.t("status.up_to_date"):e.t("common.unknown"),Q="chip",U="status-dot",Y=e.t("common.unknown");r?t?.status_code==="online"||t?.is_online||R||W!==null?(Q="chip chip-success",U="status-dot online",Y=e.t("status.online")):t?.status_code==="scanning"?Y=e.t("status.scanning"):t?.status_code==="away"?Y=e.t("status.away"):t?.status_label&&(Y=t.status_label):t?.is_online&&($.firmware_outdated||$.fw_update_available)?(Q="chip chip-warning",U="status-dot update",Y=e.t($.firmware_outdated?"status.firmware_update_required":"status.update")):t?.is_online?(Q="chip chip-success",U="status-dot online",Y=e.t("status.online")):t?.is_online===!1&&(Y=e.t($.is_ble_sleep_expected?"status.sleeping":"status.offline"));let ue=P?a`<span class="status-tile-head">${De(na)}<span>${e.t("dev_overview.tile_battery")}</span></span>
        <strong class="status-tile-value">${f?dt(t?.battery_level,e.hass):e.t("common.unknown")}</strong>
        <span class="status-tile-meta">${k}</span>
        ${f?a`<span class="signal-track" aria-hidden="true"><span class="signal-fill${A<=20&&!t?.is_charging?" low":""}" style=${L}></span></span>`:c}`:a`<span class="status-tile-head">${De(aa)}<span>${e.t("dev_overview.tile_power")}</span></span>
        <strong class="status-tile-value">${e.t("status.plugged_in")}</strong>
        <span class="status-tile-meta">${e.t("status.sleep_wake_active")}</span>`;return x({id:"card-device-status",heading:a`<h2 class="card-title">${e.t("card.status")}</h2>`,headerActions:a`${l?a`<button type="button" id="btn-open-in-ha" @click=${()=>e.openDeviceInHa(r)} class="btn btn-text btn-compact">
            ${e.t(!r&&d.esphome_device_id?"action.open_esphome_device":"action.open_device_page")}
          </button>`:c}
      ${e.activeSubentryId&&e.can("backup.manage")?a`<button type="button" id="btn-overview-download-backup" @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}} class="btn btn-text btn-compact">${e.t("action.download_backup")}</button>`:c}
      <span id="st-status-chip" class=${Q}><span class=${U} aria-hidden="true"></span>${Y}</span>`,contentClass:"stack",body:a`<div class="status-tiles">
      <button type="button" @click=${()=>e.switchView("presence")} class="status-tile">
        <span class="status-tile-head">
          ${De(ta)}
          <span id="st-area-label">${e.t(M?"dev_overview.tile_area":"dev_overview.tile_current_area")}</span>
        </span>
        <strong class="status-tile-value">${u}</strong>
        <span class="status-tile-meta">${T}</span>
      </button>

      ${r?a`<button type="button" @click=${()=>e.switchView("presence")} class="status-tile">
            <span class="status-tile-head">${De(ia)}<span>${e.t("dev_overview.tile_closest_proxy")}</span></span>
            <strong class="status-tile-value">${$.ble_closest_proxy||e.t("common.unknown")}</strong>
            <span class="status-tile-meta">${_!==null?`~${Ye(_,e.hass)}`:e.t("dev_overview.ble_presence_meta")}</span>
          </button>`:e.deviceHasView("power")?a`<button type="button" @click=${()=>e.switchView("power")} class="status-tile">${ue}</button>`:a`<div class="status-tile">${ue}</div>`}

      <button
        type="button"
        @click=${()=>r?e.switchView("presence"):e.openDeviceSection("system","card-device-diagnostics")}
        class="status-tile"
      >
        <span class="status-tile-head">
          ${De(r?ca:sa)}
          <span id="st-wifi-label">${e.t(r?"dev_overview.tile_ble_signal":"dev_overview.tile_wifi_signal")}</span>
        </span>
        <strong class="status-tile-value">${N}</strong>
        <span class="status-tile-meta">${la(e,y)}</span>
        ${h?a`<span class="signal-track" aria-hidden="true"><span class="signal-fill${y!==null&&y<-80?" low":""}" style=${B}></span></span>`:c}
      </button>

      ${r?a`<button type="button" @click=${()=>e.openDeviceSection("presence","card-ble-identity")} class="status-tile">
            <span class="status-tile-head">${De(oa)}<span>${e.t("dev_overview.tile_ble_target")}</span></span>
            <strong class="status-tile-value"><code>${m.ble_target_address||e.t("common.unknown")}</code></strong>
            <span class="status-tile-meta">${e.t("dev_overview.ble_address_meta")}</span>
          </button>`:a`<button type="button" @click=${()=>e.openDeviceSection("system","card-device-diagnostics")} class="status-tile">
            <span class="status-tile-head">${De(ra)}<span>${e.t("dev_overview.tile_firmware")}</span></span>
            <strong class="status-tile-value">${v}</strong>
            <span class="status-tile-meta">${ve}</span>
          </button>`}
    </div>`})}var xn=[{time:"07:00",enabled:!1,recurrence:1},{time:"08:30",enabled:!1,recurrence:2}];function da(e){let n=(e||"").trim(),t=/^(\d{1,2}):(\d{2})\|([01])\|([0-3])$/.exec(n);if(!t)return null;let i=Number(t[1]),r=Number(t[2]);return i<0||i>23||r<0||r>59?null:{time:`${String(i).padStart(2,"0")}:${String(r).padStart(2,"0")}`,enabled:t[3]==="1",recurrence:Number(t[4])}}function Rn(e){if(e==null)return xn.map(r=>({...r}));let n=String(e).trim();if(!n)return[];let t=n.split(";").map(r=>r.trim()).filter(r=>r.length>0).slice(0,Ve);if(t.length===0)return[];let i=[];for(let r of t){let l=da(r);if(!l)return xn.map(o=>({...o}));i.push(l)}return i}function gt(e){return e.slice(0,Ve).map(n=>`${n.time}|${n.enabled?1:0}|${n.recurrence}`).join(";")}function ft(e){let n=Math.max(0,Math.floor(Number(e)||0)),t=Math.floor(n/3600),i=Math.floor(n%3600/60),r=n%60;return t>0?`${String(t).padStart(2,"0")}:${String(i).padStart(2,"0")}:${String(r).padStart(2,"0")}`:`${String(i).padStart(2,"0")}:${String(r).padStart(2,"0")}`}var Bn=new WeakMap;function _a(e,n){let t=e.activeSubentryId||"",i=Bn.get(e);for((!i||i.subentryId!==t)&&(i={subentryId:t,keys:[],seq:0},Bn.set(e,i));i.keys.length<n;)i.keys.push(`alarm-slot-${++i.seq}`);return i.keys.length>n&&(i.keys.length=n),i}function ua(e,n){if(n.running&&n.ends_at){let t=Date.parse(n.ends_at);if(Number.isFinite(t))return Math.max(0,Math.ceil((t-e.liveClockNowMs)/1e3))}return Math.max(0,Math.round(Number(n.remaining_sec??n.duration_sec??0)))}function En(e,n){let{isBleOnly:t,isOffline:i}=n;if(t)return c;let r=e.state,l=r?.config||{},o=r?.live||{},$=e.entity.getPref("alarms_summary")?.value??(l.alarms_summary!==void 0?l.alarms_summary:zt),d=Rn($),g=_a(e,d.length),S=(u,w,V)=>{let G=d[u];if(!G)return;let j={...G,...w};if(!/^\d{2}:\d{2}$/.test(j.time))return;let T=d.map((I,v)=>v===u?j:{...I});e.entity.stageDeviceSetting("alarms_summary",gt(T),V)},P=()=>{if(d.length>=Ve)return;g.keys.push(`alarm-slot-${++g.seq}`);let u=[...d.map(w=>({...w})),{time:"08:00",enabled:!1,recurrence:0}];e.entity.stageDeviceSetting("alarms_summary",gt(u),`cfg-alarm_${u.length}_time`)},f=u=>{if(u<0||u>=d.length)return;g.keys.splice(u,1);let w=d.filter((V,G)=>G!==u).map(V=>({...V}));e.entity.stageDeviceSetting("alarms_summary",gt(w))},L=(Array.isArray(o.timer_slots)?o.timer_slots:[]).map((u,w)=>({slot:u,idx:w})).filter(({slot:u})=>!!(u.running||u.paused||u.running===void 0&&u.paused===void 0&&(Number(u.remaining_sec??u.duration_sec??0)>0||u.ends_at))),k=!!(o.timer_running||o.timer_paused),R=!!(o.stopwatch_running||o.stopwatch_paused),W=d.filter(u=>u.enabled).toSorted((u,w)=>Te(u.time,w.time,e.hass)),_=W[0],y=_?e.t("dev_overview.alarms_enabled_summary",{count:D(W.length,e.hass,0),nextTime:Qt(_.time,nn(e),e.hass)}):e.t("common.all_off"),h=[{value:0,label:e.t("dev_overview.alarm_rec_daily")},{value:1,label:e.t("dev_overview.alarm_rec_weekdays")},{value:2,label:e.t("dev_overview.alarm_rec_weekends")},{value:3,label:e.t("dev_overview.alarm_rec_once")}],N=e.can("devices.operate"),B=e.can("devices.write"),M=u=>a`<button
    type="button"
    id=${u?"btn-cancel-timer":c}
    ?disabled=${i||!N}
    @click=${()=>{e.entity.runDeviceAction("cancel_timer",e.t("dev_overview.cancelled_timer_toast"))}}
    class="btn btn-secondary btn-compact"
  >
    ${e.t("dev_overview.cancel_timer")}
  </button>`;return x({id:"card-device-timers-alarms",title:e.t("card.timers_alarms"),body:a`${o.alarm_ringing?a`<div id="overview-ringing-alert" role="alert" class="alert alert-warning">
            <span>${e.t("dev_overview.ringing_alert_text")}</span>
            <button
              type="button"
              id="btn-dismiss-ringing"
              ?disabled=${i||!N}
              @click=${()=>{e.entity.runDeviceAction("dismiss_ringing",e.t("dev_overview.dismissed_ringing_toast"))}}
              class="btn btn-secondary btn-compact"
            >
              ${e.t("action.dismiss")}
            </button>
          </div>`:c}
      <div class="settings-list">
        ${L.length>0?L.map(({slot:u,idx:w},V)=>H({id:V===0?"overview-active-timer":`overview-active-timer-${w+1}`,label:u.label||e.t("timers.slot_fallback",{slot:w+1}),control:a`<span class="chip ${u.running?"chip-primary":""}">
                    ${u.running?e.t("dev_overview.running"):e.t("dev_overview.paused")}
                  </span>
                  <strong class="kv-value">${ft(ua(e,u))}</strong>
                  ${M(V===0)}`})):H({id:"overview-active-timer",label:e.t("dev_overview.active_timer_label"),description:k?void 0:e.t("dev_overview.no_active_timer"),control:k?a`<span class="chip ${o.timer_running?"chip-primary":""}">
                      ${o.timer_running?e.t("dev_overview.running"):e.t("dev_overview.paused")}
                    </span>
                    <strong class="kv-value">${ft(e.activeTimerRemainingSec())}</strong>
                    ${M(!0)}`:a`<span class="kv-value">${e.t("common.unknown")}</span>`})}
        ${H({id:"overview-stopwatch",label:e.t("dev_overview.stopwatch_label"),description:R?void 0:e.t("dev_overview.not_running"),control:R?a`<span class="chip ${o.stopwatch_running?"chip-primary":""}">
                  ${o.stopwatch_running?e.t("dev_overview.running"):e.t("dev_overview.paused")}
                </span>
                <strong class="kv-value">${ft(e.activeStopwatchElapsedSec())}</strong>
                <button
                  type="button"
                  id="btn-reset-stopwatch"
                  ?disabled=${i||!N}
                  @click=${()=>{e.entity.runDeviceAction("reset_stopwatch",e.t("dev_overview.reset_stopwatch_toast"))}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("dev_overview.reset_stopwatch")}
                </button>`:a`<span class="kv-value">${e.t("common.unknown")}</span>`})}
        <details
          id="overview-alarms-drawer"
          class="sub-collapsible summary-row"
          ?open=${e.overviewAlarmsOpen}
          @toggle=${u=>{e.overviewAlarmsOpen=u.currentTarget.open}}
        >
          <summary>
            <span class="row-label">${e.t("dev_overview.alarms_label")}</span>
            <span class="summary-row-end">
              <span id="overview-alarms-chip" class=${_?"chip chip-primary":"chip"}>${y}</span>
              <span class="summary-chevron" aria-hidden="true">▾</span>
            </span>
          </summary>
          <div id="overview-alarms" class="card-content stack">
            <p class="row-description">${e.t("dev_overview.alarms_desc")}</p>
            <div class="stack" role="group" aria-label=${e.t("dev_overview.alarms_group_aria")}>
              ${d.length===0?a`<p class="row-description">${e.t("dev_overview.no_alarms_configured")}</p>`:Ae(d,(u,w)=>g.keys[w]??`alarm-slot-${w}`,(u,w)=>{let V=`cfg-alarm_${w+1}_time`,G=`cfg-alarm_${w+1}_recurrence`,j=`cfg-alarm_${w+1}_enabled`;return a`<div class="list-row">
                        <div class="list-row-main">
                          <div class="stacked-field">
                            <label for=${V}>${e.t("dev_overview.alarm_time_label",{index:w+1})}</label>
                            <input
                              type="time"
                              id=${V}
                              step="60"
                              ?disabled=${!B}
                              .value=${Se(u.time)}
                              @change=${T=>{let I=T.currentTarget.value;I&&S(w,{time:I.slice(0,5)},V)}}
                            />
                          </div>
                          <div class="stacked-field">
                            <label for=${G}>${e.t("dev_overview.alarm_schedule_label",{index:w+1})}</label>
                            <select
                              id=${G}
                              ?disabled=${!B}
                              .value=${E(String(u.recurrence))}
                              @change=${T=>S(w,{recurrence:Number(T.currentTarget.value)},G)}
                            >
                              ${h.map(T=>a`<option value=${String(T.value)} .selected=${E(T.value===u.recurrence)}>${T.label}</option>`)}
                            </select>
                          </div>
                        </div>
                        <label for=${j} class="inline-switch">
                          <span>${e.t("common.enabled")}</span>
                          <input
                            type="checkbox"
                            id=${j}
                            ?disabled=${!B}
                            .checked=${E(u.enabled)}
                            @change=${T=>S(w,{enabled:T.currentTarget.checked},j)}
                            role="switch"
                            class="switch"
                          />
                        </label>
                        <button type="button" ?disabled=${!B} class="btn btn-secondary btn-compact" @click=${()=>f(w)}>${e.t("dev_overview.delete_alarm")}</button>
                      </div>`})}
              ${d.length<Ve?a`<div><button type="button" id="btn-add-alarm" ?disabled=${!B} class="btn btn-secondary btn-compact" @click=${()=>P()}>${e.t("dev_overview.add_alarm")}</button></div>`:c}
            </div>
          </div>
        </details>
      </div>`})}function Ln(e){let n=e.state,t=n?.config||{},i=n?.live||{},r=n?.links||{},l=t.kind==="ble_tag",o=(n?.system_devices||[]).find(k=>k.subentry_id===e.activeSubentryId)||(n?.system_devices||[]).find(k=>k.is_current),m=!l&&o?.is_online===!1,$=(o?.ble_survey_rows||[]).find(k=>k.is_winner),d=(n?.issues||[]).filter(k=>k.subentry_id&&k.subentry_id===e.activeSubentryId),g=d.some(k=>k.severity==="error"||k.severity==="critical"),S=l?i.ble_transmitter_status:null,P=String(S?.state||"").trim(),f=!!(S&&P&&P.toLowerCase()!=="transmitting"),A=!!(r.esphome_device_id||r.latter_device_id),L=e.entity.getSectionItems("other");return a`<section id="view-dashboard" class="stack">
    ${le(e)}
    ${bt(e)}

    ${d.length?a`<div role="region" aria-label=${e.t("status.needs_attention")} class="alert ${g?"alert-error":"alert-warning"}">
          <div class="alert-body">
            <strong>${e.t("status.needs_attention")}</strong>
            <ul class="alert-list">${d.map(k=>a`<li>${Jt(k,e.hass)}</li>`)}</ul>
          </div>
          <button type="button" @click=${()=>e.openHaPage("/config/repairs")} class="btn btn-secondary btn-compact">${e.t("action.open_repairs")}</button>
        </div>`:c}

    ${f?a`<div id="ble-transmitter-off-banner" role="region" aria-label=${e.t("offline.ble_tx_off_title",{state:P})} class="alert alert-warning">
          <div class="alert-body">
            <strong>${e.t("offline.ble_tx_off_title",{state:P})}</strong>
            <span>${e.t("offline.ble_tx_off_body")}</span>
          </div>
        </div>`:c}

    ${Dn(e,{curDevEntry:o,winRow:$,isBleOnly:l,hasOpenInHa:A})}

    <div class="columns">
      <div class="column">
        ${l?Bt(e,{curDevEntry:o,isBleOnly:l}):Tn(e,{isBleOnly:l,isOffline:m})}
      </div>
      <div class="column">
        ${l?An(e,{curDevEntry:o}):a`${Bt(e,{curDevEntry:o,isBleOnly:l})}
              ${En(e,{isBleOnly:l,isOffline:m})}`}
        ${L.length?x({title:e.t("card.sensors_controls"),contentClass:"settings-list",body:L.map(k=>ce(e,k))}):c}
      </div>
    </div>
  </section>`}var Mn=new Set(["button","switch","select","number"]),ma={tap_to_wake:"dev_power.tap_to_wake_desc",pickup_to_wake:"dev_power.pickup_to_wake_desc",battery_screen_timeout:"dev_power.battery_screen_timeout_desc",battery_hibernate_timeout:"dev_power.battery_hibernate_timeout_desc",do_not_disturb:"dev_power.do_not_disturb_desc",bedtime_active:"dev_power.bedtime_mode_desc",bedtime_schedule:"dev_power.bedtime_schedule_desc",bedtime_display:"dev_power.bedtime_idle_display_desc"};function In(e){let n=e.state?.capabilities?.has_battery===!1,t=e.entity.getPrefs(["tap_to_wake","pickup_to_wake","battery_screen_timeout","docked_idle_timeout","battery_hibernate_timeout"]),i=e.entity.getPrefs(["do_not_disturb","notify_wake_policy","dnd_allow_critical"]),r=e.entity.getPrefs(["bedtime_active","bedtime_display","bedtime_brightness","bedtime_mute_wake_word","bedtime_schedule","bedtime_start_hour","bedtime_end_hour"]),l=!!r.find(f=>f.key==="bedtime_schedule")?.value,o=r.filter(f=>l||f.key!=="bedtime_start_hour"&&f.key!=="bedtime_end_hour"),m=e.entity.getSectionItems("battery"),$=m.filter(f=>Mn.has(f.domain)),d=m.filter(f=>!Mn.has(f.domain)),g=!t.length&&!i.length&&!o.length&&!m.length,S=e.entity.isDevicePrefManagedByGroup("docked_idle_timeout")||e.entity.isDevicePrefManagedByGroup("tap_to_wake"),P=f=>{let A=ma[f.key],L=f.key==="docked_idle_timeout"?e.t(n?"dev_power.idle_screen_timeout_desc":"dev_power.docked_idle_timeout_desc"):A?e.t(A):void 0;return O(e,f.key,{label:f.key==="docked_idle_timeout"&&n?e.t("dev_power.idle_screen_timeout_label"):void 0,description:L,binding:{kind:"device",pref:f}})};return a`<section id="view-power">
    ${le(e)}
    <div class="columns">
      <div class="column">
        ${t.length?a`<div id="card-sleep-wake" class="card${e.isHandoffTarget("card-sleep-wake")?" handoff-active":""}" data-entity-card>
              <div class="card-header">
                <div class="card-heading"><h2 class="card-title">${e.t("dev_power.card_sleep_wake")}</h2></div>
                ${S?a`<div class="card-header-actions"><span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:S})}</span></div>`:c}
              </div>
              <div class="card-content settings-list">${t.map(P)}</div>
            </div>`:g?x({title:e.t("view.power"),body:a`<p class="empty-state">${e.t("dev_power.empty")}</p>`}):c}
        ${m.length>0?x({id:"card-power-battery",title:e.t("dev_power.card_power_battery"),contentClass:"stack",body:a`${$.length?a`<div class="settings-list">${$.map(f=>ce(e,f))}</div>`:c}
                ${d.length?a`<div class="kv-list">${d.map(f=>ce(e,f))}</div>`:c}`}):c}
      </div>
      <div class="column">
        ${i.length?x({id:"card-dnd-notifications",title:e.t("dev_power.card_dnd_notifications"),subtitle:e.t("dev_power.card_dnd_notifications_subtitle"),contentClass:"settings-list",body:a`${i.map(P)}`}):c}
        ${o.length?x({id:"card-bedtime-mode",handoffActive:e.isHandoffTarget("card-bedtime-mode"),title:e.t("dev_power.card_bedtime"),subtitle:e.t("dev_power.card_bedtime_subtitle"),contentClass:"settings-list",body:a`${o.map(P)}`}):c}
      </div>
    </div>
  </section>`}var We=3.28084;function yt(e,n){return a`<div class="stacked-field">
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
      .value=${Se(n.valueStr)}
      @change=${t=>{let i=t.currentTarget,r=i.value.trim();if(r===""){e.entity.stageDeviceSetting(n.key,null,n.id);return}let l=Number(r);if(!Number.isFinite(l)){i.value=n.valueStr;return}let{wire:o,display:m}=n.parseAndClamp(l);i.value=String(m),e.entity.stageDeviceSetting(n.key,o,n.id)}}
    />
    <span id=${n.helpId} class="help-text">${n.helpText}</span>
  </div>`}function On(e){let n=e.state,t=n?.config||{},i=n?.system_config,r=String(e.hass?.config?.unit_system?.length||"").toLowerCase(),l=r==="mi"||r==="ft",o=t.kind==="ble_tag",m=t.ble_beacon_enabled??e.entity.getPref("ble_beacon_enabled")?.value,$=o||!!m,d=e.can("devices.write"),g=n?.live?.ble_detected_ref_power,S=g!=null&&Number.isFinite(Number(g)),P=S?e.t("dev_presence.ref_power_placeholder_detected",{dbm:D(Number(g),e.hass,0)}):e.t("common.auto"),f=t.ble_ref_power!==null&&t.ble_ref_power!==void 0?String(t.ble_ref_power):"",A=o?n?.live?.ble_transmitter_status:null,L=String(A?.tx_power||"").trim(),k=String(A?.advertise_mode||"").trim(),R=L.toLowerCase().replace(/[^a-z]/g,""),W=k.toLowerCase().replace(/[^a-z]/g,""),_=!!A&&(R==="ultralow"||R==="low"||W==="lowpower"),y=e.entity.getPref("ble_beacon_mode"),h=e.entity.isDevicePrefManagedByGroup("ble_beacon_mode"),N=()=>a`<div class="stacked-field">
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
        .value=${Se(String(t.ble_target_address||""))}
        @change=${T=>e.entity.stageDeviceSetting("ble_target_address",T.currentTarget.value.trim(),"cfg-ble_target_address")}
      />
      <span id="ble-target-addr-help" class="help-text">
        ${e.t(o?"dev_presence.target_addr_help_ble_tag":"dev_presence.target_addr_help")}
      </span>
    </div>
    ${yt(e,{id:"cfg-ble_ref_power",key:"ble_ref_power",label:e.t("dev_presence.ref_power_label"),helpId:"ble-ref-power-help",helpText:e.t("dev_presence.ref_power_help"),placeholder:P,valueStr:f,min:q.ble_ref_power_min_dbm,max:q.ble_ref_power_max_dbm,step:"1",disabled:!d,parseAndClamp:T=>{let I=Math.max(q.ble_ref_power_min_dbm,Math.min(q.ble_ref_power_max_dbm,Math.round(T)));return{wire:I,display:I}}})}`,B=Number(i?.ble_attenuation??2.2),M=Number(i?.ble_max_radius_m??12),u=l?`${D(Math.round(M*We*10)/10,e.hass,1)} ft`:`${D(M,e.hass,1)} m`,w=Number(i?.ble_away_timeout_s??180),V=t.ble_device_attenuation!==null&&t.ble_device_attenuation!==void 0?String(t.ble_device_attenuation):"",G=t.ble_device_max_radius_m!==null&&t.ble_device_max_radius_m!==void 0?String(l?Math.round(Number(t.ble_device_max_radius_m)*We*10)/10:t.ble_device_max_radius_m):"",j=t.ble_device_away_timeout_s!==null&&t.ble_device_away_timeout_s!==void 0?String(t.ble_device_away_timeout_s):"";return a`<section id="view-presence">
    ${le(e)}
    <div class="columns">
      <div class="column">
        ${x({title:e.t("dev_presence.card_area_tracking"),headerActions:h&&$&&y?a`<span class="group-managed-hint">${e.t("dev_common.managed_by_group",{group:h})}</span>`:c,footerActions:a`<button type="button" id="btn-presence-open-areas" @click=${()=>e.openSystemSection("area_tracking","card-area-presence")} class="btn btn-text">${e.t("dev_presence.open_area_presence")}</button>`,contentClass:"settings-list",body:a`${o?c:O(e,"ble_beacon_enabled",{label:e.t("dev_presence.track_ble_label"),description:e.t("dev_presence.track_ble_desc"),binding:{kind:"device",fallbackValue:!!m}})}
            ${$?a`${o?c:pe({id:"cfg-ble_auto_switch",label:e.tPrefLabel("ble_auto_switch"),description:e.t("dev_presence.auto_switch_desc"),disabled:!d,checked:!!t.ble_auto_switch,onChange:T=>e.entity.stageDeviceSetting("ble_auto_switch",T,"cfg-ble_auto_switch")})}
                  ${se({id:"cfg-default_area",label:e.t("dev_presence.fallback_area_label"),description:e.t("dev_presence.fallback_area_desc"),disabled:!d,value:t.default_area,choices:n?.catalog?.areas,emptyOptionLabel:e.t("dev_presence.fallback_area_auto"),onChange:T=>e.entity.stageDeviceSetting("default_area",T,"cfg-default_area")})}
                  ${y?O(e,"ble_beacon_mode",{description:e.t("dev_presence.ble_beacon_mode_desc"),binding:{kind:"device",pref:y}}):c}`:se({id:"cfg-default_area",label:e.t("dev_presence.assigned_area_label"),description:e.t("dev_presence.assigned_area_desc"),disabled:!d,value:t.default_area,choices:n?.catalog?.areas,emptyOptionLabel:e.t("dev_overview.unassigned_option"),onChange:T=>e.entity.stageDeviceSetting("default_area",T,"cfg-default_area")})}`})}
      </div>

      <div class="column">
        ${$?x({id:"card-ble-identity",handoffActive:e.isHandoffTarget("card-ble-identity"),title:e.t("dev_presence.card_ble_identity"),contentClass:"stack",body:a`${o?N():c}
                ${_?a`<div id="ble-companion-power-tip" class="alert">
                      <div class="alert-body">
                        <strong>${e.t("dev_presence.companion_low_title")}</strong>
                        <span>
                          ${e.t("dev_presence.companion_low_body",{txPower:L||e.t("dev_presence.companion_default_power"),modeSuffix:k?e.t("dev_presence.companion_mode_suffix",{mode:k}):"",refSuffix:S?e.t("dev_presence.companion_ref_suffix",{dbm:D(Number(g),e.hass,0)}):""})}
                        </span>
                      </div>
                    </div>`:c}
                <details class="sub-collapsible">
                  <summary>${e.t("dev_presence.advanced_overrides")}</summary>
                  <div class="stack">
                    ${o?c:a`${N()}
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
                              .value=${Se(String(t.ble_beacon_uuid||""))}
                              @change=${T=>e.entity.stageDeviceSetting("ble_beacon_uuid",T.currentTarget.value.trim(),"cfg-ble_beacon_uuid")}
                            />
                          </div>`}
                    ${yt(e,{id:"cfg-ble_device_attenuation",key:"ble_device_attenuation",label:e.t("dev_presence.override_attenuation_label"),helpId:"ble-dev-atten-help",helpText:e.t("dev_presence.override_attenuation_help",{val:D(B,e.hass,1)}),placeholder:e.t("dev_presence.system_default_placeholder",{val:D(B,e.hass,1)}),valueStr:V,min:q.ble_attenuation_min,max:q.ble_attenuation_max,step:"0.1",disabled:!d,parseAndClamp:T=>{let I=Math.max(q.ble_attenuation_min,Math.min(q.ble_attenuation_max,Math.round(T*100)/100));return{wire:I,display:I}}})}
                    ${yt(e,{id:"cfg-ble_device_max_radius_m",key:"ble_device_max_radius_m",label:e.t(l?"dev_presence.override_max_radius_ft_label":"dev_presence.override_max_radius_label"),helpId:"ble-dev-radius-help",helpText:e.t("dev_presence.override_max_radius_help",{val:u}),placeholder:e.t("dev_presence.system_default_placeholder",{val:u}),valueStr:G,min:l?Math.round(q.ble_max_radius_min_m*We*10)/10:q.ble_max_radius_min_m,max:l?Math.round(q.ble_max_radius_max_m*We):q.ble_max_radius_max_m,step:l?"1":"0.5",disabled:!d,parseAndClamp:T=>{let I=l?T/We:T,v=Math.max(q.ble_max_radius_min_m,Math.min(q.ble_max_radius_max_m,Math.round(I*10)/10));return{wire:v,display:l?Math.round(v*We*10)/10:v}}})}
                    ${yt(e,{id:"cfg-ble_device_away_timeout_s",key:"ble_device_away_timeout_s",label:e.t("dev_presence.override_away_timeout_label"),helpId:"ble-dev-away-help",helpText:e.t("dev_presence.override_away_timeout_help",{val:D(w,e.hass,0)}),placeholder:e.t("dev_presence.system_default_placeholder",{val:`${D(w,e.hass,0)} s`}),valueStr:j,min:q.ble_away_timeout_min_s,max:q.ble_away_timeout_max_s,step:"15",disabled:!d,parseAndClamp:T=>{let I=Math.max(q.ble_away_timeout_min_s,Math.min(q.ble_away_timeout_max_s,Math.round(T)));return{wire:I,display:I}}})}
                  </div>
                </details>`}):c}
      </div>
    </div>
  </section>`}var ht=new Set(["update","button","switch","select","number"]),Nn=new Set(["wifi_signal","wi_fi_signal","ip_address","mac_address","firmware_version","latter_core","core_rev"]),pa={sendspin:"dev_audio.ma_source_sendspin",device_registry:"dev_audio.ma_source_device_registry",mac:"dev_audio.ma_source_mac",model:"dev_audio.ma_source_model",direct:"dev_audio.ma_source_direct",manual:"dev_audio.ma_source_manual"};function re(e){return e!=null&&Number.isFinite(Number(e))}function va(e){return e.domain==="sensor"&&e.device_class==="signal_strength"||e.key&&Nn.has(e.key)?!0:Array.from(Nn).some(n=>e.entity_id.endsWith(`_${n}`))}function Vn(e){if(!Number.isFinite(e)||e<0)return"\u2014";let n=Math.round(e);if(n<60)return`${n}s`;let t=Math.floor(n/60);if(t<60)return n%60>0?`${t}m ${n%60}s`:`${t}m`;let i=Math.floor(t/60);if(i<24)return t%60>0?`${i}h ${t%60}m`:`${i}h`;let r=Math.floor(i/24);return i%24>0?`${r}d ${i%24}h`:`${r}d`}function ba(e,n,t){if(!e||typeof e!="object")return[];let i=[],r=g=>re(g)?D(Number(g),n,0):"\u2014",{int_ram_free_kb:l,int_ram_min_kb:o,int_ram_largest_kb:m,psram_min_kb:$}=e;(re(l)||re(o)||re(m))&&i.push({label:oe("dev_tools.telem_int_ram",void 0,t),value:`${r(l)} / ${r(o)} / ${r(m)} KB`}),re($)&&Number($)>0&&i.push({label:oe("dev_tools.telem_psram_min",void 0,t),value:`${r($)} KB`}),typeof e.ble_active=="boolean"&&i.push({label:oe("dev_tools.telem_ble_beacon",void 0,t),value:oe(e.ble_active?"common.active":"common.disabled",void 0,t)});let d=e.link;if(d&&typeof d=="object"&&!Array.isArray(d)){re(d.up_s)&&i.push({label:oe("dev_tools.telem_uptime",void 0,t),value:Vn(Number(d.up_s))});let g=typeof d.rst=="string"?d.rst.trim():"";if(g&&i.push({label:oe("dev_tools.telem_last_reset",void 0,t),value:g,code:!0}),re(d.disc)){let S=Number(d.bto??0),P=Number.isFinite(S)&&S>0?oe("dev_tools.telem_beacon_timeouts",{count:D(S,n,0)},t):"";i.push({label:oe("dev_tools.telem_wifi_disc",void 0,t),value:`${r(d.disc)}${P}`})}if(re(d.rssi_avg)&&re(d.rssi_min)&&i.push({label:oe("dev_tools.telem_wifi_avg_min",void 0,t),value:`${r(d.rssi_avg)} / ${r(d.rssi_min)} dBm`}),re(d.ha)){let S=Number(d.gap_s??0),P=Number.isFinite(S)&&S>0?oe("dev_tools.telem_max_gap",{duration:Vn(S)},t):"";i.push({label:oe("dev_tools.telem_ha_sessions",void 0,t),value:`${r(d.ha)}${P}`})}re(d.nvs_w)&&Number.isFinite(Number(d.nvs_e??0))&&Number.isFinite(Number(d.nvs_max_ms??0))&&i.push({label:oe("dev_tools.telem_nvs_writes",void 0,t),value:oe("dev_tools.telem_nvs_value",{writes:r(d.nvs_w),erases:D(Number(d.nvs_e??0),n,0),maxMs:D(Number(d.nvs_max_ms??0),n,0)},t)})}return i}var ga=1e4,Hn=new WeakMap;function fa(e,n,t,i=Date.now()){if(!n||t)return!1;let r=String(e.activeSubentryId||"").trim();if(!r)return!1;let l=Hn.get(e);l||(l=new Map,Hn.set(e,l));let o=l.get(r);return o!==void 0&&i>=o&&i-o<ga?!1:(l.set(r,i),e.entity.runDeviceAction("request_telemetry"),!0)}function Wn(e){let n=e.state,t=n?.config||{},i=n?.live||{},r=n?.links||{},l=n?.esphome,o=t.kind==="ble_tag",m=(n?.system_devices||[]).find(b=>b.subentry_id===e.activeSubentryId)||(n?.system_devices||[]).find(b=>b.is_current),$=!o&&m?.is_online===!1,d=e.entity.getSectionItems("network"),g=e.entity.getSectionItems("battery"),S=d.filter(b=>ht.has(b.domain)),P=d.filter(b=>!ht.has(b.domain)&&b.key!=="rpc_outbox"&&!b.entity_id.endsWith("_system_rpc_outbox")&&!va(b)),f=g.filter(b=>ht.has(b.domain)),A=g.filter(b=>!ht.has(b.domain)),L=(b,be)=>{let _e=String(b.find(ge=>ge.key===be||ge.entity_id.endsWith(`_${be}`))?.state??"").trim();return _e&&_e!=="unknown"&&_e!=="unavailable"?_e:""},k=b=>L(d,b),R=b=>L(g,b),W=(m?.ble_survey_rows||[]).find(b=>b.is_winner),_=re(m?.ble_winning_rssi)?Number(m.ble_winning_rssi):re(W?.effective_rssi)?Number(W.effective_rssi):null,y=e.t("common.unknown");if(o)_!==null&&(y=`${D(_,e.hass,0)} dBm`);else if(re(m?.wifi_rssi))y=`${D(m.wifi_rssi,e.hass,0)} dBm`;else{let b=k("wi_fi_signal")||k("wifi_signal");b&&(y=Number.isFinite(Number(b))?`${D(Number(b),e.hass,0)} dBm`:b)}let h=!!(n?.capabilities?.has_battery||m?.has_battery||A.length),N=R("battery_level"),B=re(m?.battery_level)?Number(m.battery_level):N!==""&&Number.isFinite(Number(N))?Number(N):null,M=[];B!==null&&M.push(dt(B,e.hass));let u=R("battery_voltage");u!==""&&Number.isFinite(Number(u))&&M.push(`${D(Number(u),e.hass,2)} V`);let w=R("battery_charge_state");w?M.push(w):m?.is_charging?M.push(e.t("status.charging")):m?.is_usb_connected?M.push(e.t("status.plugged_in")):B!==null&&M.push(e.t("status.on_battery"));let V=String(i.device_sw_version||l?.device?.sw_version||k("firmware_version")||"").replace(/^v/i,""),G=V?`v${V}`:e.t("common.unknown"),j=m?.model_label||l?.device?.model||e.t("common.unknown"),T=m?.ip_address||k("ip_address")||"",I=l?.device?.mac||k("mac_address")||"",v=String(i.resolved_ma_player||"").trim(),F=String(i.ma_link_source||"").trim(),z=!o&&(!!v||i.ma_link_matched===!1),ee=e.t(pa[F]||"dev_audio.ma_source_auto"),te=e.entity.getPref("weather_sim_condition"),Z=ba(i.telemetry,e.hass,e.localeOverlay),ne=!!i.telemetry?.profiler_on,ve=String(t.security_pin_policy||"auto"),Q=i.effective_security_pin_policy||ve,U=Kt((b,be)=>e.t(b,be)).map(b=>({value:b.value,label:e.tPrefOption("security_pin_policy",b.value)||b.label})),Y=e.can("security.admin"),ue=e.can("devices.write"),de=e.entity.getPref("settings_access_policy"),Pe=String(de?.value??t.settings_access_policy??e.entity.getPrefSpec("settings_access_policy")?.default??"open"),ke=e.hasDeviceSecurityPin,fe=e.hasSystemSecurityPin,ye=e.fieldErrors["dev-security-pin-input"]||"",xe=!e.hasConfiguredSecurityPin&&(ve==="require_pin"||Q==="require_pin"||!o&&Pe==="require_pin"),he=!!(r.esphome_device_id||r.latter_device_id),ae=(b,be,_e)=>a`<div id=${_e||c} class="kv-row"><span>${b}</span><strong>${be}</strong></div>`;return a`<section id="view-system">
    ${le(e)}
    ${bt(e)}
    <div class="columns">
      <div class="column">
        ${x({id:"card-device-diagnostics",handoffActive:e.isHandoffTarget("card-device-diagnostics"),heading:a`<h2 class="card-title">${e.t("card.diagnostics")}</h2>`,contentClass:"stack",body:a`${S.length?a`<div class="settings-list">${S.map(b=>ce(e,b))}</div>`:c}
            <div class="kv-list">
              ${o?a`${ae(e.t("dev_tools.ble_signal"),y)}
                    ${ae(e.t("dev_tools.ble_target"),t.ble_target_address?a`<code>${t.ble_target_address}</code>`:e.t("common.unknown"))}`:a`${ae(e.t("dev_tools.model"),j)}
                    ${ae(e.t("dev_tools.esphome_node"),a`<code id="diag-node-name">${l?.device?.node_name||t.device_slug||e.t("common.unknown")}</code>`)}
                    ${ae(e.t("dev_tools.firmware_version"),G)}
                    <div class="kv-row">
                      <span>${e.t("dev_tools.firmware_core")}</span>
                      <strong id="diag-core-rev">${i.core_rev||e.t("common.unknown")}</strong>
                    </div>
                    ${i.firmware_outdated?a`<div class="kv-row">
                          <span>${e.t("dev_tools.firmware_status")}</span>
                          <span id="diag-firmware-outdated-badge" class="chip chip-warning">${e.t("status.firmware_update_required")}</span>
                        </div>`:c}
                    ${ae(e.t("dev_tools.wifi_signal"),y)}
                    ${ae(e.t("dev_tools.ip_address"),T?a`<code>${T}</code>`:e.t("common.unknown"))}
                    ${I?ae(e.t("dev_tools.mac_address"),a`<code>${I}</code>`):c}
                    ${h?ae(e.t("dev_tools.battery"),M.length>0?M.join(" \u2022 "):e.t("common.unknown"),"diag-battery-row"):c}
                    ${z?a`<div id="diag-ma-player-row" class="kv-row">
                          <span>${e.t("dev_tools.ma_builtin_link")}</span>
                          ${v?a`<strong><code>${v}</code> (${ee})</strong>`:a`<span class="chip chip-warning">${e.t("dev_tools.ma_unmatched")}</span>`}
                        </div>`:c}
                    ${P.map(b=>ce(e,b))}`}
            </div>
            <div class="settings-list">
              ${r.latter_device_id||r.entry_id?H({id:"row-diagnostics",label:e.t("dev_tools.diagnostics_file_label"),description:e.t("dev_tools.diagnostics_file_desc"),control:a`<button type="button" @click=${()=>{e.tools.downloadDeviceDiagnostics()}} class="btn btn-secondary btn-compact">${e.t("action.download_diagnostics")}</button>`}):c}
              ${o?H({label:e.t("dev_tools.backup_row_label"),description:e.t("dev_tools.backup_row_desc"),control:a`<button type="button" @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}} class="btn btn-secondary btn-compact">${e.t("action.download_backup")}</button>`}):c}
            </div>
            ${o?c:a`<details
                  class="sub-collapsible"
                  @toggle=${b=>{fa(e,b.currentTarget.open,$)}}
                >
                  <summary>${e.t("card.developer_telemetry")}</summary>
                  <div class="card-content">
                    <div class="settings-list">
                      ${te?O(e,"weather_sim_condition",{binding:{kind:"device",pref:te}}):c}
                      ${pe({id:"dev-telemetry-profiler",label:e.t("dev_tools.profiler_label"),description:e.t("dev_tools.profiler_desc"),disabled:$||!e.can("devices.operate")||e.entity.isDeviceActionPending("set_profiler_on")||e.entity.isDeviceActionPending("set_profiler_off"),checked:ne,onChange:b=>{e.entity.runDeviceAction(b?"set_profiler_on":"set_profiler_off")}})}
                      ${H({id:"row-refresh-telemetry",label:e.t("dev_tools.refresh_telemetry_label"),description:e.t("dev_tools.refresh_telemetry_desc"),control:a`<button type="button" id="btn-refresh-telemetry" ?disabled=${$||!e.can("devices.operate")} @click=${()=>{e.entity.runDeviceAction("request_telemetry",e.t("dev_tools.refresh_telemetry_toast"))}} class="btn btn-secondary btn-compact">${e.t("action.refresh")}</button>`})}
                      ${f.map(b=>ce(e,b))}
                    </div>
                    ${A.length||Z.length?a`<div class="kv-list">
                          ${A.map(b=>ce(e,b))}
                          ${Z.map(b=>ae(b.label,b.code?a`<code>${b.value}</code>`:b.value))}
                        </div>`:c}
                  </div>
                </details>`}`,footerActions:he?a`<button type="button" id="btn-tools-open-in-ha" @click=${()=>e.openDeviceInHa(o)} class="btn btn-text">
                ${e.t(!o&&r.esphome_device_id?"action.open_esphome_device":"action.open_device_page")}
              </button>`:c})}
      </div>

      <div class="column">
        ${o?c:a`${x({id:"card-device-security",title:e.t("card.perimeter_security"),subtitle:e.t("dev_tools.perimeter_subtitle"),contentClass:"settings-list",body:a`${se({id:"cfg-security_pin_policy",label:e.tPrefLabel("security_pin_policy"),description:a`${e.t("dev_tools.pin_policy_desc_prefix")} <strong>${e.tPrefOption("security_pin_policy",Q)}</strong>.`,disabled:!ue,value:ve,rawOptions:U,onChange:b=>e.entity.stageDeviceSetting("security_pin_policy",b,"cfg-security_pin_policy")})}
                  ${O(e,"settings_access_policy",{description:e.t("dev_system.settings_access_policy_desc"),binding:{kind:"device"}})}
                  ${xe?a`<div id="dev-pin-missing-alert" class="alert alert-warning"><div class="alert-body"><span>${e.t("dev_system.pin_required_warning")}</span></div></div>`:c}
                  ${H({forId:"dev-security-pin-input",label:e.t("dev_tools.security_pin_label"),description:e.t("dev_tools.security_pin_desc"),stacked:!0,control:a`<div class="input-action-row">
                      <span id="dev-security-pin-status" class="chip ${ke?"chip-success":""}">
                        ${e.t(ke?"status.device_pin_configured":fe?"status.using_system_pin":"status.pin_not_set")}
                      </span>
                      <input
                        type=${e.showDevicePin?"text":"password"}
                        id="dev-security-pin-input"
                        inputmode="numeric"
                        pattern="[0-9]*"
                        maxlength=${String(Ee.pin_max_digits)}
                        autocomplete="new-password"
                        aria-invalid=${ye?"true":c}
                        aria-describedby=${ye?"dev-security-pin-error":c}
                        placeholder=${e.t(ke?"dev_tools.pin_placeholder_replace":"dev_tools.pin_placeholder_new")}
                        .value=${Se(e.devicePinDraft)}
                        @input=${b=>{e.fieldErrors["dev-security-pin-input"]&&e.clearFieldError("dev-security-pin-input"),e.devicePinDraft=b.currentTarget.value,e.host.requestUpdate()}}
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
                      ${ke?a`<button type="button" ?disabled=${!Y||e.pinBusy} @click=${()=>e.tools.requestClearSecurityPin("device")} class="btn btn-danger btn-compact">${e.t("dev_tools.clear_pin")}</button>`:a`<button type="button" id=${fe?"btn-manage-system-pin":"btn-set-system-pin"} @click=${()=>e.openSystemSection("system_tools","card-perimeter-security")} class="btn btn-secondary btn-compact">${e.t(fe?"dev_tools.manage_system_pin":"dev_tools.set_system_pin")}</button>`}
                    </div>
                    ${ye?a`<span id="dev-security-pin-error" class="field-error-text">${ye}</span>`:c}`})}`})}
              ${x({id:"card-replace-hardware",heading:a`<h2 class="card-title">${e.t("card.replace_hardware")}</h2>`,contentClass:"stack",body:a`<p class="row-description">${e.t("card.replace_hardware_body")}</p>
                  <div class="input-action-row">
                    <button type="button" id="btn-reconfigure-hardware" @click=${()=>e.openDeviceInHa(!0)} class="btn btn-secondary">${e.t("dev_tools.reconfigure_in_ha")}</button>
                    <button type="button" id="btn-download-device-backup" ?disabled=${!e.can("backup.manage")} @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}} class="btn btn-text">${e.t("action.download_backup")}</button>
                  </div>`})}`}

        ${x({heading:a`<h2 class="card-title">${e.t("card.danger_zone")}</h2>`,danger:!0,contentClass:"settings-list",body:a`${H({label:e.t("dev_tools.reset_defaults_label"),description:e.t(o?"confirm.reset_ble_tag.body":"dev_tools.reset_defaults_desc"),control:a`<button type="button" ?disabled=${!Y} @click=${()=>e.tools.openResetDeviceModal()} class="btn btn-danger">${e.t("dev_tools.reset_defaults_label")}</button>`})}
            ${H({label:e.t("dev_tools.remove_device_label"),description:e.t(o?"dev_tools.remove_ble_tag_desc":"dev_tools.remove_device_desc"),control:a`<button type="button" ?disabled=${!Y} @click=${()=>e.tools.requestRemoveDevice(e.activeSubentryId,n?.title||t.device_slug||e.t("devices.col_device"))} class="btn btn-danger">${e.t("dev_tools.remove_device_label")}</button>`})}`})}
      </div>
    </div>
  </section>`}var ya="https://slampton.github.io/esphome-latter-core/",ha="https://github.com/slampton/ha-latter/blob/main/docs/getting-started.md",wt=30,wa=120,Fe=new WeakMap,$t=new WeakMap;function $a(e){let n=$t.get(e);n&&(n.timer!==null&&clearTimeout(n.timer),n.timer=null,n.committedQuery=e.discoveredBleSearch),e.cancelTransientTimer("discovered_ble_search")}function Sa(e,n){let t=$t.get(e);t||(t={timer:null,committedQuery:e.discoveredBleSearch},$t.set(e,t)),e.discoveredBleSearch=n,Fe.delete(e),e.cancelTransientTimer("discovered_ble_search"),t.timer!==null&&clearTimeout(t.timer),t.timer=setTimeout(()=>{t.timer=null,t.committedQuery=e.discoveredBleSearch,e.cancelTransientTimer("discovered_ble_search"),e.host.isConnected!==!1&&e.host.requestUpdate()},wa),e.registerTransientTimer("discovered_ble_search",()=>$a(e))}function St(e,n){return n.title||n.target_address||e.t("status.ble_tag")}function ka(e,n){return(n.target_address||St(e,n)).toLowerCase()}function Fn(e){return e.esphome_device_id||e.node_name||e.title}function Ca(e,n,t,i){if(i==="rssi"){let r=n.rssi!==null&&n.rssi!==void 0,l=t.rssi!==null&&t.rssi!==void 0;if(r!==l)return r?-1:1;if(r&&l&&n.rssi!==t.rssi)return Number(t.rssi)-Number(n.rssi)}else if(i==="area"){let r=String(n.area_name||"").trim(),l=String(t.area_name||"").trim();if(!!r!=!!l)return r?-1:1;if(r&&l){let o=Te(r,l,e.hass);if(o!==0)return o}}return Te(St(e,n),St(e,t),e.hass)||Te(n.target_address||"",t.target_address||"",e.hass)}function Kn(e,n){let t=n.title||n.node_name||e.t("discovered.default_latter_title"),i=[n.model_label||e.t("discovered.default_latter_model")];return n.node_name&&i.push(e.t("discovered.meta_node",{node:n.node_name})),n.area_name&&i.push(e.t("discovered.meta_area",{area:n.area_name})),{title:t,meta:i.join(" \u2022 ")}}function Gn(e,n,t,i,r){return a`<select
    aria-label=${e.t("discovered.person_select_aria",{title:t})}
    .value=${E(i)}
    @change=${l=>r(l.currentTarget.value||"")}
  >
    <option value="" .selected=${E(!i)}>${e.t("common.no_person")}</option>
    ${n.map(l=>a`<option value=${l.id} .selected=${E(i===l.id)}>${e.t("discovered.person_prefix",{name:l.name})}</option>`)}
  </select>`}function Un(e){let n=e.state,t=n?.discovered_latter_devices||[],i=n?.ignored_latter_devices||[],r=!!e.discoveredBlePaused,l=r&&Array.isArray(e.discoveredBleFrozenSnapshot)?e.discoveredBleFrozenSnapshot:n?.discovered_ble_devices||[],o=n?.device_groups||[],m=n?.catalog?.persons||[],$=new Map(o.filter(_=>_?.id).map(_=>[_.id,_.name||Qe(_.id.replace(/_/g," "))])),d=e.discoveredBleKindFilter||"all",g=e.discoveredBleSort||"name",S=$t.get(e),P=S&&S.timer!==null?S.committedQuery:e.discoveredBleSearch;S&&S.timer===null&&(S.committedQuery=e.discoveredBleSearch);let f=(P||"").trim().toLowerCase(),A=l.filter(_=>d==="tracker"&&!_.is_tracker||d==="named"&&_.is_tracker?!1:!f||[_.title,_.target_address,_.kind,_.area_name].filter(Boolean).join(" ").toLowerCase().includes(f)).toSorted((_,y)=>Ca(e,_,y,g)),L=Fe.get(e)??wt,k=A.slice(0,L),R=Math.max(0,A.length-k.length),W=e.can("devices.write");return a`<section id="view-discovered_devices">
    ${x({id:"card-discovered-latter",handoffActive:e.isHandoffTarget("card-discovered-latter"),title:e.t("discovered.latter_devices"),headerActions:a`<button type="button" @click=${()=>e.openHaPage("/config/integrations/integration/latter")} class="btn btn-secondary">${e.t("action.open_integration")}</button>`,contentClass:"stack",body:a`<div id="latter-adopt-table-box" class="settings-list">
          ${t.length?Ae(t,_=>Fn(_),_=>{let{title:y,meta:h}=Kn(e,_),N=_.default_group&&_.default_group!=="custom"?e.t("discovered.auto_group_option",{group:$.get(_.default_group)||Qe(_.default_group.replace(/_/g," "))}):e.t("discovered.auto_group_pending"),B=e.discoveredLatterGroupDrafts.get(_.esphome_device_id)||"auto",M=e.discoveredLatterPersonDrafts.get(_.esphome_device_id)||"",u=e.isCommandPending(`adopt_latter:${_.esphome_device_id}`)||e.isCommandPending(`ignore_latter:${_.esphome_device_id}`);return H({descId:`disc-latter-desc-${_.esphome_device_id}`,label:y,description:h,control:a`<select
                        aria-label=${e.t("discovered.group_select_aria",{title:y})}
                        .value=${E(B)}
                        @change=${w=>{e.discoveredLatterGroupDrafts.set(_.esphome_device_id,w.currentTarget.value||"auto"),e.host.requestUpdate()}}
                      >
                        <option value="auto" .selected=${E(B==="auto")}>${e.t("discovered.group_prefix",{name:N})}</option>
                        <option value="custom" .selected=${E(B==="custom")}>${e.t("discovered.group_prefix",{name:e.t("common.custom")})}</option>
                        ${o.map(w=>a`<option value=${w.id} .selected=${E(B===w.id)}>${e.t("discovered.group_prefix",{name:w.name})}</option>`)}
                      </select>
                      ${Gn(e,m,y,M,w=>{e.discoveredLatterPersonDrafts.set(_.esphome_device_id,w),e.host.requestUpdate()})}
                      <button
                        type="button"
                        ?disabled=${u||!W}
                        aria-label=${e.t("discovered.adopt_aria",{title:y})}
                        @click=${()=>{e.tools.adoptLatterDevice(_.esphome_device_id,y,e.discoveredLatterGroupDrafts.get(_.esphome_device_id)||"auto",e.discoveredLatterPersonDrafts.get(_.esphome_device_id)||"")}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("action.adopt")}
                      </button>
                      <button
                        type="button"
                        ?disabled=${u||!W}
                        aria-label=${e.t("discovered.ignore_aria",{title:y})}
                        @click=${()=>{e.tools.ignoreDiscoveredDevice(_.esphome_device_id,y)}}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("action.ignore")}
                      </button>`})}):a`<div class="stack">
                <p class="empty-state">${e.t("discovered.empty_latter")}</p>
                <div class="input-action-row">
                  <a href=${ya} target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-compact">
                    ${e.t("discovered.web_installer")}${Dt(e.t("shell.opens_new_tab"))}
                  </a>
                  <a href=${ha} target="_blank" rel="noopener noreferrer" class="btn btn-text btn-compact">
                    ${e.t("discovered.getting_started")}${Dt(e.t("shell.opens_new_tab"))}
                  </a>
                </div>
              </div>`}
        </div>
        ${i.length>0?a`<details
              id="discovered-ignored-drawer"
              class="sub-collapsible summary-row"
              ?open=${e.discoveredIgnoredOpen}
              @toggle=${_=>{let y=_.currentTarget.open;e.discoveredIgnoredOpen!==y&&(e.discoveredIgnoredOpen=y,e.host.requestUpdate())}}
            >
              <summary>
                <span class="row-label">${e.t("discovered.ignored_count",{count:D(i.length,e.hass,0)})}</span>
                <span class="summary-row-end"><span class="summary-chevron" aria-hidden="true">▾</span></span>
              </summary>
              ${e.discoveredIgnoredOpen?a`<div class="card-content settings-list">
                    ${Ae(i,_=>`ignored::${Fn(_)}`,_=>{let{title:y,meta:h}=Kn(e,_);return H({descId:`disc-ignored-desc-${_.esphome_device_id}`,label:y,description:h,control:a`<button
                            type="button"
                            ?disabled=${!W||e.isCommandPending(`unignore_latter:${_.esphome_device_id}`)}
                            aria-label=${e.t("discovered.restore_aria",{title:y})}
                            @click=${()=>{e.tools.unignoreDiscoveredDevice(_.esphome_device_id,y)}}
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
            .value=${Se(e.discoveredBleSearch)}
            @input=${_=>Sa(e,_.currentTarget.value)}
          />
        </search>
        <select
          id="discovered-ble-filter"
          aria-label=${e.t("discovered.filter_ble_aria")}
          .value=${E(d)}
          @change=${_=>{let y=_.currentTarget.value;e.discoveredBleKindFilter=y==="tracker"||y==="named"?y:"all",Fe.delete(e),e.host.requestUpdate()}}
        >
          <option value="all" .selected=${E(d==="all")}>${e.t("discovered.all_ble")}</option>
          <option value="tracker" .selected=${E(d==="tracker")}>${e.t("discovered.phones_trackers")}</option>
          <option value="named" .selected=${E(d==="named")}>${e.t("discovered.named_ble")}</option>
        </select>
        <select
          id="discovered-ble-sort"
          aria-label=${e.t("discovered.sort_ble_aria")}
          .value=${E(g)}
          @change=${_=>{let y=_.currentTarget.value;e.discoveredBleSort=y==="rssi"||y==="area"?y:"name",Fe.delete(e),e.host.requestUpdate()}}
        >
          <option value="name" .selected=${E(g==="name")}>${e.t("discovered.sort_name")}</option>
          <option value="rssi" .selected=${E(g==="rssi")}>${e.t("discovered.sort_rssi")}</option>
          <option value="area" .selected=${E(g==="area")}>${e.t("discovered.sort_area")}</option>
        </select>
        <button type="button" id="btn-pause-discovered-ble" aria-pressed=${String(r)} @click=${()=>e.toggleDiscoveredBlePause()} class="btn btn-secondary">
          ${e.t(r?"discovered.resume_list":"discovered.pause_list")}
        </button>
        <button type="button" ?disabled=${!W} @click=${()=>e.tools.openAddBleModal()} class="btn btn-primary">${e.t("action.add_ble_tag")}</button>`,contentClass:"settings-list",body:a`<div id="ble-adopt-table-box" class="settings-list">
        ${r?a`<p class="help-text">${e.t("discovered.paused_hint",{count:D(A.length,e.hass,0)})}</p>`:c}
        ${k.length?a`${Ae(k,_=>ka(e,_),(_,y)=>{let h=St(e,_),N=_.target_address||"",B=(N||h).toLowerCase(),M=e.discoveredBlePersonDrafts.get(B)||"",u=_.kind||e.t("discovered.default_ble_kind"),w=[u,...N&&!u.toLowerCase().includes(N.toLowerCase())?[N]:[]];return _.rssi!==null&&_.rssi!==void 0&&w.push(`${D(_.rssi,e.hass,0)} dBm`),_.area_name&&w.push(e.t("discovered.meta_nearest_area",{area:_.area_name})),H({descId:`disc-ble-desc-${y}-${B.replace(/[^a-z0-9]+/g,"-").slice(0,24)}`,label:h,description:w.join(" \u2022 "),control:a`${Gn(e,m,h,M,V=>{e.discoveredBlePersonDrafts.set(B,V),e.host.requestUpdate()})}
                      <button
                        type="button"
                        ?disabled=${!W||e.isCommandPending(`adopt_ble:${N.trim().toLowerCase()}`)}
                        aria-label=${e.t("discovered.adopt_aria",{title:h})}
                        @click=${()=>{e.tools.quickAdoptBleCandidate(h,N,e.discoveredBlePersonDrafts.get(B)||"")}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("action.adopt")}
                      </button>`})})}
              ${A.length>wt?a`<div class="input-action-row">
                    <span class="row-description">
                      ${e.t("photos.page_status",{start:D(1,e.hass,0),end:D(k.length,e.hass,0),total:D(A.length,e.hass,0)})}
                    </span>
                    ${R>0?a`<button
                          type="button"
                          id="btn-discovered-ble-show-more"
                          @click=${()=>{Fe.set(e,L+wt),e.host.requestUpdate()}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${e.t("discovered.show_more",{more:D(R,e.hass,0)})}
                        </button>`:c}
                    ${L>wt?a`<button
                          type="button"
                          id="btn-discovered-ble-show-fewer"
                          @click=${()=>{Fe.delete(e),e.host.requestUpdate()}}
                          class="btn btn-text btn-compact"
                        >
                          ${e.t("discovered.show_fewer")}
                        </button>`:c}
                  </div>`:c}`:a`<p class="empty-state">${e.t(l.length?"discovered.empty_ble_filtered":"discovered.empty_ble_none")}</p>`}
      </div>`})}
  </section>`}function ds(e,n){switch(un(n),pn(n.host,"data",mn),e){case"devices_discovered":return Un(n);case"device_display":return Sn(n);case"device_interface":return Cn(n);case"device_audio":return yn(n);case"device_power":return In(n);case"device_presence":return On(n);case"device_system":return Wn(n);default:return Ln(n)}}export{ds as renderDeviceBundleView};
