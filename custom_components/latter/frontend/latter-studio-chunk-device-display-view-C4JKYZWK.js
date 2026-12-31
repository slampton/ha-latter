// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{k as ge,p as u,r as Xe}from"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{b as D,c as P,e as C,g as Qe}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import"./latter-studio-chunk-chunk-QZFC6OT2.js";import{A as Je,m as Ke}from"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as a,d as i,i as o}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ca as E,H as Ue,I as Ie,Ia as je,La as G,Oa as ue,Wa as k,Za as me,_a as ze,b as V,ya as qe}from"./latter-studio-chunk-chunk-PO635SOY.js";function Ye(e,r,s,c,y){let F=y?.previews||[],m=y?.total_count??F.length;if(r==="off"||r==="single"&&!s)return{title:e.t("common.disabled"),meta:e.t("dev_display.pool_off_meta")};if(r==="single"){let M=(F[0]||e.photoKnownMetaCache.get(s)||null)?.name||s;return{title:M,meta:e.t("dev_display.pool_single_meta",{name:M})}}if(r==="collection"){let _=y?.collection_name||Je(e,c);return{title:_,meta:m===1?e.t("dev_display.pool_collection_one_meta",{collection:_}):e.t("dev_display.pool_collection_meta",{collection:_,count:E(m,e.hass,0)})}}return{title:m===1?e.t("dev_display.pool_custom_one_meta"):e.t("dev_display.pool_custom_meta",{count:E(m,e.hass,0)}),meta:m>0?F.slice(0,3).map(_=>_.name||_.id).join(", ")+(m>3?"\u2026":""):e.t("dev_display.pool_off_meta")}}function Wt(e){let r=e.state,s=r?.config||{},c=r?.live||{},y=(r?.system_config?.custom_colors||[]).filter(t=>G(t.hex)),m=((r?.system_devices||[]).find(t=>t.subentry_id===e.activeSubentryId)||(r?.system_devices||[]).find(t=>t.is_current))?.is_online===!1,_=String(s.display_shape||"square")==="circle"?"circle":"",M=r?.device_photo_previews||null,H=e.entity.getPref("screensaver_mode"),W=e.entity.getPref("screensaver_style"),he=e.entity.getPref("screensaver_clock_face"),be=e.entity.getPref("screensaver_brightness"),Z=e.entity.getPref("screensaver_photo_clock"),Ze=e.entity.getPref("screensaver_camera_layout"),et=e.entity.getPref("screensaver_camera_clock"),tt=e.entity.getPref("clock_show_weather"),at=e.entity.getPref("clock_show_alarm"),A=String(H?.value??s.screensaver_mode??"Docked Only")==="Never",ee=String(W?.value??s.screensaver_style??"Clock Face"),ye=!A&&ee==="Clock Face",st=!A&&ee==="Photo Frame",nt=!A&&ee==="Camera View",T=String(Ze?.value??s.screensaver_camera_layout??"Grid")==="Single"?"Single":"Grid",it=k(et?.value??s.screensaver_camera_clock,!1),p=e.entity.getVisibleCameras(),ct=r?.system_config?.camera_configs||{},lt=new Map((r?.catalog?.cameras||[]).map(t=>[t.id,t])),fe=t=>String(ct[t]?.label||"").trim()||je(lt.get(t)?.name,t),$e=String(s.screensaver_camera_entity||"").trim(),te=p.includes($e)?$e:"",U=Array.isArray(s.screensaver_camera_grid_entities)?s.screensaver_camera_grid_entities.map(t=>String(t||"").trim()).filter((t,n,d)=>t&&p.includes(t)&&d.indexOf(t)===n).slice(0,V.screensaver_camera_grid_max):[],I=U.length>0,ot=k(tt?.value??s.clock_show_weather,!0),rt=k(at?.value??s.clock_show_alarm,!0),ae=Number(be?.value??s.screensaver_brightness??0),we=Number.isFinite(ae)&&ae>=1?Math.min(100,Math.max(1,Math.round(ae))):0,Se=we===0,dt=k(Z?.value??s.screensaver_photo_clock,!1),_t=String(s.screensaver_photo_mode||"off"),pt=String(s.screensaver_photo_source||""),vt=String(s.screensaver_photo_collection||""),ke=Number(s.screensaver_cycle_minutes??5),ut=!!s.screensaver_shuffle,se=M?.screensaver,mt=se?.total_count??0,gt=Ye(e,_t,pt,vt,se),L=[];c.active_screensaver_photo_thumb_url&&L.push(c.active_screensaver_photo_thumb_url);for(let t of se?.previews||[]){let n=t.thumb_url||"";n&&!L.includes(n)&&L.length<3&&L.push(n)}let O=!!c.screensaver_active,ht=!!(H||W||be),Pe=e.entity.getPref("va_visual_profile"),ne=!!(e.entity.getPref("bedtime_active")?.value??s.bedtime_active),bt=!!(e.entity.getPref("bedtime_schedule")?.value??s.bedtime_schedule),q=ne||bt,ie=e.entity.isDevicePrefManagedByGroup("screensaver_mode"),Ce=e.entity.isDevicePrefManagedByGroup("va_visual_profile"),j=e.entity.isDevicePrefManagedByGroup("accent_color"),Ae=e.entity.getPref("auto_brightness_mode"),ce=String(Ae?.value??"").trim(),le=ce==="Disabled",Le=ce==="Time Schedule",g=ce==="Ambient Light",yt=Number(e.entity.getPref("day_brightness")?.value??s.day_brightness??80),ft=Number(e.entity.getPref("night_brightness")?.value??s.night_brightness??20),x=String(c.active_area_id||"").trim(),h=String(c.active_area_name||"").trim(),xe=String(c.active_area_lux_display||"").trim(),oe=String(c.active_area_illuminance_unit||"lx").trim()||"lx",f=x?(c.area_presence_grid||[]).find(t=>t.area_id===x):void 0,Be=String(c.active_area_illuminance_name||f?.illuminance_resolved_name||"").trim(),z=c.active_area_ambient_pct!==null&&c.active_area_ambient_pct!==void 0?Number(c.active_area_ambient_pct):null,K;if(g)if(xe&&z!==null&&Number.isFinite(z)){let t=ze(z,ft,yt),n={area:h||e.t("common.unknown"),lux:xe,unit:oe,level:E(z,e.hass,0),screen:E(t,e.hass,0)};K=Be?e.t("dev_display.ambient_live_status_sensor",{...n,sensor:Be}):e.t("dev_display.ambient_live_status",n)}else h&&h!=="Unassigned"?K=e.t("dev_display.ambient_fallback_status",{area:h}):K=e.t("dev_display.ambient_unassigned_status");let De=!!(h&&h!=="Unassigned"&&f&&f.illuminance_entity!=="disabled"&&((f.illuminance_sensor_choices?.length||0)>0||f.illuminance_resolved_entity)),Me=e.entity.getPrefs(["auto_brightness_mode","manual_brightness","day_brightness","night_brightness","day_start_hour","night_start_hour"]).filter(t=>!(Ae&&(le&&(t.key==="day_brightness"||t.key==="night_brightness")||!le&&t.key==="manual_brightness"||!Le&&(t.key==="day_start_hour"||t.key==="night_start_hour")))),$t=r?.capabilities||{},Te=e.entity.getPref("accent_color"),v=e.entity.getPrefSpec("glass_style"),Oe=!v||Ke(v,$t),B=Oe?e.entity.getPref("glass_style"):void 0,l=e.can("devices.write"),wt=e.can("devices.operate"),re=B?.options&&B.options.length>0?B.options:v?.options&&v.options.length>0?v.options:[],Ne=String(B?.value??s.glass_style??v?.default??""),St=re.includes(Ne)?Ne:String(v?.default??re[0]??""),Re=ue(e.host),kt=G(Re)?Re.toUpperCase():ue(null),b=G(s.device_custom_color)?String(s.device_custom_color).toUpperCase():kt,Pt=`--swatch-color:${b}`,Ct=(e.entity.getPref("home_screen_enabled")?.value??s.home_screen_enabled)!==!1,At=k(e.entity.getPref("weather_background")?.value??s.weather_background,!0),Ve=k(e.entity.getPref("weather_app_background")?.value??s.weather_app_background,!0),Ee=String(s.wallpaper_source||""),Lt=String(s.wallpaper_collection||""),Ge=Number(s.wallpaper_cycle_minutes||0),J=String(s.wallpaper_mode||"off"),Q=M?.wallpaper,xt=Q?.total_count??0,de=Q?.previews?.[0]||null,Fe=J!=="off"&&(xt>0||!!Ee),He=Ye(e,J,Ee||de?.id||c.active_wallpaper_id||"",Lt,Q),$=[];c.active_wallpaper_thumb_url?$.push(c.active_wallpaper_thumb_url):de?.thumb_url&&$.push(de.thumb_url);for(let t of Q?.previews||[]){let n=t.thumb_url||"";n&&!$.includes(n)&&$.length<3&&$.push(n)}let N="";if(Fe){let t=Ct&&At;t&&Ve?N=e.t("dev_display.wp_override_home_and_weather"):t?N=e.t("dev_display.wp_override_home_only"):Ve&&(N=e.t("dev_display.wp_override_weather_only"))}let R=e.entity.getPref("wallpaper_scrim"),w=e.entity.getPrefSpec("wallpaper_scrim"),_e=R?.options&&R.options.length>0?R.options:w?.options&&w.options.length>0?w.options:[],We=String(R?.value??s.wallpaper_scrim??w?.default??""),Bt=_e.includes(We)?We:String(w?.default??_e[0]??"");return a`<section id="view-display">
    ${Xe(e)}

    <div class="columns">
      <div class="column">
        ${ht?D({id:"card-screensaver",heading:a`<h2 class="card-title">${e.t("card.screensaver")}</h2>`,subtitle:ne?e.t("dev_display.bedtime_screensaver_override_note"):void 0,headerActions:ie||q?a`${ie?a`<span class="group-managed-hint">
                          ${e.t("dev_common.managed_by_group",{group:ie})}
                        </span>`:i}
                    ${q?a`<button
                          type="button"
                          id="btn-open-bedtime-mode"
                          class="btn btn-secondary btn-compact"
                          @click=${()=>e.openDeviceSection("power","card-bedtime-mode")}
                        >
                          ${e.t("dev_display.configure_bedtime_mode")}
                        </button>`:i}`:i,footerActions:a`<button
                type="button"
                id="btn-screensaver-sleep-wake"
                class="btn btn-text"
                @click=${()=>e.openDeviceSection("power","card-sleep-wake")}
              >
                ${e.t("dev_display.configure_sleep_wake")}
              </button>`,contentClass:"stack",body:a`<div class="settings-list">
                  ${H?u(e,H):i}
                  ${!A&&W?u(e,W):i}
                  ${ye&&he?u(e,he):i}
                  ${ye?a`${C({id:"cfg-ss-clock_show_weather",label:e.tPrefLabel("clock_show_weather"),description:e.t("dev_display.ss_clock_show_weather_desc"),checked:ot,onChange:t=>e.entity.stageDeviceSetting("clock_show_weather",t,"cfg-ss-clock_show_weather")})}
                        ${C({id:"cfg-ss-clock_show_alarm",label:e.tPrefLabel("clock_show_alarm"),description:e.t("dev_display.ss_clock_show_alarm_desc"),disabled:!l,checked:rt,onChange:t=>e.entity.stageDeviceSetting("clock_show_alarm",t,"cfg-ss-clock_show_alarm")})}`:i}
                  ${A?i:a`${C({id:"cfg-screensaver_auto_brightness",label:e.t("dev_display.screensaver_auto_brightness_label"),description:e.t("dev_display.screensaver_auto_brightness_desc"),disabled:!l,checked:Se,onChange:t=>e.entity.stageDeviceSetting("screensaver_brightness",t?0:20,"cfg-screensaver_auto_brightness")})}
                        ${Se?i:Qe({id:"cfg-screensaver_brightness",label:e.tPrefLabel("screensaver_brightness"),disabled:!l,value:we,min:1,max:100,step:1,unit:"%",is24h:qe(e.hass).startsWith("24"),hass:e.hass,onCommit:t=>e.entity.stageDeviceSetting("screensaver_brightness",t,"cfg-screensaver_brightness")})}`}
                </div>

                ${st?a`<div id="screensaver-photo-frame-section" class="stack">
                      <div class="photo-pool-preview">
                        ${L.length>0?a`<div class="photo-pool-thumbs">
                              ${L.map(t=>a`<img
                                  src=${t}
                                  alt=""
                                  loading="lazy"
                                  decoding="async"
                                  width="48"
                                  height="48"
                                  class="photo-pool-thumb ${_}"
                                />`)}
                            </div>`:i}
                        <div class="photo-pool-info">
                          <span class="photo-pool-title">
                            ${e.t("dev_display.screensaver_pool_label")}
                          </span>
                          <span class="photo-pool-meta">
                            ${mt>0?gt.meta:e.t("dev_display.screensaver_pool_empty")}
                          </span>
                        </div>
                        <div class="photo-pool-actions">
                          <button
                            type="button"
                            id="btn-choose-ss-photos"
                            ?disabled=${!l}
                            @click=${()=>e.entity.openPhotoPickerModal("screensaver")}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("dev_display.screensaver_choose_photos")}
                          </button>
                        </div>
                      </div>

                      <div class="settings-list">
                        ${ge({store:e,controlId:"cfg-screensaver_cycle_minutes",label:e.tPrefLabel("screensaver_cycle_minutes"),value:ke,values:Ie,disabled:!l,onChange:t=>{e.entity.setScreensaverRotation(t)}})}
                        ${C({id:"cfg-screensaver_shuffle",label:e.tPrefLabel("screensaver_shuffle"),description:e.t("dev_display.screensaver_shuffle_desc"),disabled:!l,checked:ut,onChange:t=>{e.entity.setScreensaverRotation(ke,t)}})}
                        ${Z?u(e,Z):C({id:"cfg-screensaver_photo_clock",label:e.tPrefLabel("screensaver_photo_clock"),description:e.t("dev_display.screensaver_photo_clock_desc"),disabled:!l,checked:dt,onChange:t=>e.entity.stageDeviceSetting("screensaver_photo_clock",t,"cfg-screensaver_photo_clock")})}
                      </div>
                    </div>`:i}

                ${nt?a`<div id="screensaver-camera-view-section" class="stack">
                      ${p.length===0?a`<div id="screensaver-camera-empty-hint" class="alert">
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
                          </div>`:i}

                      <div class="settings-list">
                        ${P({label:e.tPrefLabel("screensaver_camera_layout"),forId:"cfg-screensaver_camera_layout",control:a`<select
                            id="cfg-screensaver_camera_layout"
                            ?disabled=${!l}
                            .value=${o(T)}
                            @change=${t=>e.entity.stageDeviceSetting("screensaver_camera_layout",t.currentTarget.value,"cfg-screensaver_camera_layout")}
                          >
                            <option value="Grid" .selected=${o(T==="Grid")}>
                              ${e.t("dev_display.screensaver_camera_layout_grid")}
                            </option>
                            <option value="Single" .selected=${o(T==="Single")}>
                              ${e.t("dev_display.screensaver_camera_layout_single")}
                            </option>
                          </select>`})}

                        ${T==="Single"&&p.length>0?P({label:e.t("dev_display.screensaver_camera_single_label"),description:e.t("dev_display.screensaver_camera_single_desc"),forId:"cfg-screensaver_camera_entity",control:a`<select
                                id="cfg-screensaver_camera_entity"
                                ?disabled=${!l}
                                .value=${o(te)}
                                @change=${t=>e.entity.stageDeviceSetting("screensaver_camera_entity",t.currentTarget.value,"cfg-screensaver_camera_entity")}
                              >
                                <option value="" .selected=${o(te==="")}>
                                  ${e.t("dev_display.screensaver_camera_single_auto")}
                                </option>
                                ${p.map(t=>a`<option
                                    value=${t}
                                    .selected=${o(te===t)}
                                  >
                                    ${fe(t)}
                                  </option>`)}
                              </select>`}):i}

                        ${T==="Grid"&&p.length>1?a`${P({label:e.t("dev_display.screensaver_camera_grid_label"),forId:"cfg-screensaver_camera_grid_mode",control:a`<select
                                  id="cfg-screensaver_camera_grid_mode"
                                  ?disabled=${!l}
                                  .value=${o(I?"custom":"auto")}
                                  @change=${t=>{let n=t.currentTarget.value;e.entity.stageDeviceSetting("screensaver_camera_grid_entities",n==="custom"?p.slice(0,V.screensaver_camera_grid_max):[],"cfg-screensaver_camera_grid_mode")}}
                                >
                                  <option value="auto" .selected=${o(!I)}>
                                    ${e.t("dev_display.screensaver_camera_grid_auto")}
                                  </option>
                                  <option value="custom" .selected=${o(I)}>
                                    ${e.t("dev_display.screensaver_camera_grid_custom")}
                                  </option>
                                </select>`})}
                              ${I?["dev_display.screensaver_camera_slot_0","dev_display.screensaver_camera_slot_1","dev_display.screensaver_camera_slot_2","dev_display.screensaver_camera_slot_3"].slice(0,Math.min(V.screensaver_camera_grid_max,p.length)).map((t,n)=>{let d=U[n]||"",Dt=new Set(U.filter((S,pe)=>pe!==n));return P({label:e.t(t),forId:`cfg-screensaver_camera_grid_${n}`,control:a`<select
                                          id=${`cfg-screensaver_camera_grid_${n}`}
                                          ?disabled=${!l}
                                          .value=${o(d)}
                                          @change=${S=>{let pe=S.currentTarget.value,X=[...U];for(;X.length<=n;)X.push("");X[n]=pe;let ve=[];for(let Y of X)Y&&p.includes(Y)&&!ve.includes(Y)&&ve.push(Y);e.entity.stageDeviceSetting("screensaver_camera_grid_entities",ve.slice(0,V.screensaver_camera_grid_max),`cfg-screensaver_camera_grid_${n}`)}}
                                        >
                                          ${n>0?a`<option
                                                value=""
                                                .selected=${o(d==="")}
                                              >
                                                ${e.t("dev_display.screensaver_camera_slot_empty")}
                                              </option>`:i}
                                          ${p.map(S=>a`<option
                                              value=${S}
                                              .selected=${o(d===S)}
                                              ?disabled=${Dt.has(S)}
                                            >
                                              ${fe(S)}
                                            </option>`)}
                                        </select>`})}):i}`:i}

                        ${C({id:"cfg-screensaver_camera_clock",label:e.tPrefLabel("screensaver_camera_clock"),description:e.t("dev_display.screensaver_camera_clock_desc"),disabled:!l,checked:it,onChange:t=>e.entity.stageDeviceSetting("screensaver_camera_clock",t,"cfg-screensaver_camera_clock")})}
                      </div>
                    </div>`:i}

                ${A?i:a`<div class="settings-list">
                      ${P({id:"row-screensaver-preview",label:O?e.t("dev_overview.qa_exit_screensaver"):e.t("dev_display.screensaver_preview_label"),description:O?e.t("dev_display.screensaver_exit_desc"):void 0,control:a`<button
                          type="button"
                          id="btn-screensaver-preview"
                          ?disabled=${m||!wt}
                          @click=${()=>{let t=O?"deactivate_screensaver":"activate_screensaver",n=O?e.t("dev_overview.qa_exit_screensaver"):e.t("dev_overview.qa_activate_screensaver");e.entity.runDeviceAction(t,e.t("sync.triggered_action",{label:n}))}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${O?e.t("dev_display.exit_screensaver_btn"):e.t("dev_display.preview_btn")}
                        </button>`})}
                    </div>`}`}):i}

        ${Pe?D({heading:a`<h2 class="card-title">
                ${e.t("dev_display.card_voice_assistant")}
              </h2>`,headerActions:Ce?a`<span class="group-managed-hint">
                    ${e.t("dev_common.managed_by_group",{group:Ce})}
                  </span>`:i,contentClass:"settings-list",body:u(e,Pe,void 0,e.t("dev_display.voice_visual_profile_desc"))}):i}

        ${Me.length?D({id:"card-brightness",heading:a`<h2 class="card-title">${e.t("card.brightness")}</h2>`,subtitle:ne?e.t("dev_display.bedtime_brightness_override_note"):K,headerActions:g||q?a`${q?a`<button
                          type="button"
                          id="btn-brightness-bedtime-mode"
                          class="btn btn-secondary btn-compact"
                          @click=${()=>e.openDeviceSection("power","card-bedtime-mode")}
                        >
                          ${e.t("dev_display.configure_bedtime_mode")}
                        </button>`:i}
                    ${g?a`<button
                          type="button"
                          id="btn-configure-ambient-light"
                          class="btn btn-secondary btn-compact"
                          @click=${()=>{x&&e.openFusionAreas.add(x),e.openSystemSection("area_tracking",x?`area-box-${x}`:"card-area-presence")}}
                        >
                          ${e.t("dev_display.configure_ambient_light")}
                        </button>`:i}`:i,contentClass:"settings-list",body:Me.map(t=>{let n=g&&t.key==="day_brightness"?e.t("dev_display.bright_brightness_label"):g&&t.key==="night_brightness"?e.t("dev_display.dark_brightness_label"):void 0,d;return t.key==="auto_brightness_mode"?g?d=e.t("dev_display.auto_brightness_ambient_desc"):Le?d=e.t("dev_display.auto_brightness_schedule_desc"):le?d=e.t("dev_display.auto_brightness_disabled_desc"):d=e.t("dev_display.auto_brightness_sun_desc"):g&&t.key==="day_brightness"?d=De?e.t("dev_display.bright_brightness_area_desc",{lux:me(Number(f.illuminance_bright_lux??40),e.hass),unit:oe,area:h}):e.t("dev_display.bright_brightness_desc"):g&&t.key==="night_brightness"&&(d=De?e.t("dev_display.dark_brightness_area_desc",{lux:me(Number(f.illuminance_dark_lux??.5),e.hass),unit:oe,area:h}):e.t("dev_display.dark_brightness_desc")),u(e,t,n,d)})}):i}
      </div>

      <div class="column">
        ${D({heading:a`<h2 class="card-title">${e.t("card.colors")}</h2>`,headerActions:j?a`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:j})}
              </span>`:i,contentClass:"settings-list",body:a`${Te?u(e,Te):i}
            ${P({label:e.t("dev_display.custom_color_label"),forId:"dev-custom-color-select",description:e.t("dev_display.custom_color_desc"),control:a`<span class="swatch" style=${Pt} aria-hidden="true"></span>
                <select
                  id="dev-custom-color-select"
                  ?disabled=${!l}
                  .value=${o(b)}
                  @change=${t=>{let n=t.currentTarget.value;G(n)&&e.entity.applyDeviceCustomColor(n,!0)}}
                >
                  ${y.length?a`
                        ${y.some(t=>t.hex.toUpperCase()===b)?i:a`<option value=${b} .selected=${o(!0)}>
                              ${e.t("dev_display.current_color_option",{hex:b})}
                            </option>`}
                        ${y.map(t=>{let n=t.hex.toUpperCase();return a`<option value=${n} .selected=${o(n===b)}>
                            ${t.name||n} (${n})
                          </option>`})}
                      `:a`<option value=${b} .selected=${o(!0)}>
                        ${e.t("dev_display.current_color_option",{hex:b})}
                      </option>`}
                </select>
                <button
                  type="button"
                  ?disabled=${!l}
                  @click=${()=>e.tools.openColorWheelModal("device")}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("dev_display.add_color_btn")}
                </button>`})}
            ${Oe&&(B||v)?u(e,B??{key:"glass_style",label:v?.label||"Glass style",section:"display",group_tier:v?.group_tier??"display",domain:"select",value:St,options:[...re]},{description:e.t("dev_display.glass_style_desc")}):i}`})}

        ${D({id:"card-device-wallpapers",heading:a`<h2 class="card-title">${e.t("card.wallpapers")}</h2>`,subtitle:e.t("dev_display.wallpapers_subtitle"),headerActions:a`${j?a`<span class="group-managed-hint">
                  ${e.t("dev_common.managed_by_group",{group:j})}
                </span>`:i}
            <button
              type="button"
              id="btn-manage-photo-library"
              @click=${()=>e.openSystemSection("photos")}
              class="btn btn-text btn-compact"
            >
              ${e.t("dev_display.manage_photo_library")}
            </button>`,contentClass:"stack",body:a`<div id="wp-status-row" class="photo-pool-preview">
              ${$.length>0?a`<div class="photo-pool-thumbs">
                    ${$.map(t=>a`<img
                        src=${t}
                        alt=""
                        loading="lazy"
                        decoding="async"
                        width="48"
                        height="48"
                        class="photo-pool-thumb ${_}"
                      />`)}
                  </div>`:i}
              <div class="photo-pool-info">
                <span class="photo-pool-title">${He.title}</span>
                <span class="photo-pool-meta">${He.meta}</span>
              </div>
              <div class="photo-pool-actions">
                <button
                  type="button"
                  id="btn-choose-wallpaper"
                  ?disabled=${!l}
                  @click=${()=>e.entity.openPhotoPickerModal("wallpaper")}
                  class="btn btn-primary btn-compact"
                >
                  ${e.t("dev_display.choose_wallpaper")}
                </button>
                ${Fe?a`<button
                      type="button"
                      id="btn-turn-off-wp"
                      ?disabled=${!l}
                      @click=${()=>{e.entity.setDevicePhotoPool({target:"wallpaper",mode:"off",cycleMinutes:0},e.t("dev_display.turn_off_wallpaper"))}}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("dev_display.turn_off_wallpaper")}
                    </button>`:i}
              </div>
            </div>

            ${J==="collection"||J==="custom"||Ge>0?a`<div class="settings-list">
                  ${ge({store:e,rowId:"wp-rotation-row",controlId:"cfg-wallpaper_cycle_minutes",label:e.t("dev_display.rotation_interval_label"),value:Ge,values:Ue,disabled:!l,onChange:t=>{e.entity.setWallpaperRotation(t)}})}
                </div>`:i}

            <div class="settings-list">
              ${u(e,R??{key:"wallpaper_scrim",label:w?.label||"Wallpaper contrast scrim",section:"display",group_tier:w?.group_tier??"display",domain:"select",value:Bt,options:[..._e]},{rowId:"wp-scrim-row",description:e.t("dev_display.wallpaper_scrim_desc")})}
            </div>

            ${N?a`<div id="wp-weather-override-note" class="alert">
                  <div class="alert-body">
                    <span>${N}</span>
                  </div>
                  <button
                    type="button"
                    id="btn-wp-open-interface"
                    @click=${()=>e.openDeviceSection("interface","card-home-screen")}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("dev_display.open_interface")}
                  </button>
                </div>`:i}`})}
      </div>
    </div>
  </section>`}export{Wt as renderDeviceDisplayView};
