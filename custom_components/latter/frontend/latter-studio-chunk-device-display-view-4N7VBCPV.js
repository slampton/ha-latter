// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{k as he,p as u,r as Ye}from"./latter-studio-chunk-chunk-SXOGTIS3.js";import{b as D,c as P,e as C,g as Xe}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import{A as Qe,m as Je}from"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as a,d as i,i as o}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as V,H as Ie,Ha as ze,I as qe,Ka as H,Na as me,Va as k,Xa as ge,Ya as Ke,b as N,xa as je}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";function Ze(e,r,n,c,y){let G=y?.previews||[],m=y?.total_count??G.length;if(r==="off"||r==="single"&&!n)return{title:e.t("common.disabled"),meta:e.t("dev_display.pool_off_meta")};if(r==="single"){let M=(G[0]||e.photoKnownMetaCache.get(n)||null)?.name||n;return{title:M,meta:e.t("dev_display.pool_single_meta",{name:M})}}if(r==="collection"){let _=y?.collection_name||Qe(e,c);return{title:_,meta:m===1?e.t("dev_display.pool_collection_one_meta",{collection:_}):e.t("dev_display.pool_collection_meta",{collection:_,count:V(m,e.hass,0)})}}return{title:m===1?e.t("dev_display.pool_custom_one_meta"):e.t("dev_display.pool_custom_meta",{count:V(m,e.hass,0)}),meta:m>0?G.slice(0,3).map(_=>_.name||_.id).join(", ")+(m>3?"\u2026":""):e.t("dev_display.pool_off_meta")}}function Ft(e){let r=e.state,n=r?.config||{},c=r?.live||{},y=(r?.system_config?.custom_colors||[]).filter(t=>H(t.hex)),m=((r?.system_devices||[]).find(t=>t.subentry_id===e.activeSubentryId)||(r?.system_devices||[]).find(t=>t.is_current))?.is_online===!1,_=String(n.display_shape||"square")==="circle"?"circle":"",M=r?.device_photo_previews||null,W=e.entity.getPref("screensaver_mode"),U=e.entity.getPref("screensaver_style"),be=e.entity.getPref("screensaver_clock_face"),ye=e.entity.getPref("screensaver_brightness"),Z=e.entity.getPref("screensaver_photo_clock"),et=e.entity.getPref("screensaver_camera_layout"),tt=e.entity.getPref("screensaver_camera_clock"),at=e.entity.getPref("clock_show_weather"),st=e.entity.getPref("clock_show_alarm"),A=String(W?.value??n.screensaver_mode??"docked_only")==="never",ee=String(U?.value??n.screensaver_style??"clock_face"),fe=!A&&ee==="clock_face",nt=!A&&ee==="photo_frame",it=!A&&ee==="camera_view",T=String(et?.value??n.screensaver_camera_layout??"grid")==="single"?"single":"grid",ct=k(tt?.value??n.screensaver_camera_clock,!1),p=e.entity.getVisibleCameras(),lt=r?.system_config?.camera_configs||{},ot=new Map((r?.catalog?.cameras||[]).map(t=>[t.id,t])),$e=t=>String(lt[t]?.label||"").trim()||ze(ot.get(t)?.name,t),we=String(n.screensaver_camera_entity||"").trim(),te=p.includes(we)?we:"",F=Array.isArray(n.screensaver_camera_grid_entities)?n.screensaver_camera_grid_entities.map(t=>String(t||"").trim()).filter((t,s,d)=>t&&p.includes(t)&&d.indexOf(t)===s).slice(0,N.screensaver_camera_grid_max):[],I=F.length>0,rt=k(at?.value??n.clock_show_weather,!0),dt=k(st?.value??n.clock_show_alarm,!0),ae=Number(ye?.value??n.screensaver_brightness??0),Se=Number.isFinite(ae)&&ae>=1?Math.min(100,Math.max(1,Math.round(ae))):0,ke=Se===0,_t=k(Z?.value??n.screensaver_photo_clock,!1),pt=String(n.screensaver_photo_mode||"off"),vt=String(n.screensaver_photo_source||""),ut=String(n.screensaver_photo_collection||""),Pe=Number(n.screensaver_cycle_minutes??5),mt=!!n.screensaver_shuffle,se=M?.screensaver,gt=se?.total_count??0,ht=Ze(e,pt,vt,ut,se),x=[];c.active_screensaver_photo_thumb_url&&x.push(c.active_screensaver_photo_thumb_url);for(let t of se?.previews||[]){let s=t.thumb_url||"";s&&!x.includes(s)&&x.length<3&&x.push(s)}let O=!!c.screensaver_active,bt=!!(W||U||ye),Ce=e.entity.getPref("va_visual_profile"),ne=!!(e.entity.getPref("bedtime_active")?.value??n.bedtime_active),yt=!!(e.entity.getPref("bedtime_schedule")?.value??n.bedtime_schedule),q=ne||yt,ie=e.entity.isDevicePrefManagedByGroup("screensaver_mode"),Ae=e.entity.isDevicePrefManagedByGroup("va_visual_profile"),j=e.entity.isDevicePrefManagedByGroup("accent_color"),xe=e.entity.getPref("auto_brightness_mode"),ce=String(xe?.value??"").trim(),le=ce==="disabled",Le=ce==="time_schedule",g=ce==="ambient_light",ft=Number(e.entity.getPref("day_brightness")?.value??n.day_brightness??80),$t=Number(e.entity.getPref("night_brightness")?.value??n.night_brightness??20),L=String(c.active_area_id||"").trim(),h=String(c.active_area_name||"").trim(),Be=String(c.active_area_lux_display||"").trim(),oe=String(c.active_area_illuminance_unit||"lx").trim()||"lx",f=L?(c.area_presence_grid||[]).find(t=>t.area_id===L):void 0,De=String(c.active_area_illuminance_name||f?.illuminance_resolved_name||"").trim(),z=c.active_area_ambient_pct!==null&&c.active_area_ambient_pct!==void 0?Number(c.active_area_ambient_pct):null,K;if(g)if(Be&&z!==null&&Number.isFinite(z)){let t=Ke(z,$t,ft),s={area:h||e.t("common.unknown"),lux:Be,unit:oe,level:V(z,e.hass,0),screen:V(t,e.hass,0)};K=De?e.t("dev_display.ambient_live_status_sensor",{...s,sensor:De}):e.t("dev_display.ambient_live_status",s)}else h&&h!=="Unassigned"?K=e.t("dev_display.ambient_fallback_status",{area:h}):K=e.t("dev_display.ambient_unassigned_status");let Me=!!(h&&h!=="Unassigned"&&f&&f.illuminance_entity!=="disabled"&&((f.illuminance_sensor_choices?.length||0)>0||f.illuminance_resolved_entity)),Te=e.entity.getPrefs(["auto_brightness_mode","manual_brightness","day_brightness","night_brightness","day_start_hour","night_start_hour"]).filter(t=>!(xe&&(le&&(t.key==="day_brightness"||t.key==="night_brightness")||!le&&t.key==="manual_brightness"||!Le&&(t.key==="day_start_hour"||t.key==="night_start_hour")))),wt=r?.capabilities||{},Oe=e.entity.getPref("accent_color"),v=e.entity.getPrefSpec("glass_style"),Re=!v||Je(v,wt),B=Re?e.entity.getPref("glass_style"):void 0,l=e.can("devices.write"),St=e.can("devices.operate"),re=B?.options&&B.options.length>0?B.options:v?.options&&v.options.length>0?v.options:[],Ee=String(B?.value??n.glass_style??v?.default??""),kt=re.includes(Ee)?Ee:String(v?.default??re[0]??""),Ne=me(e.host),Pt=H(Ne)?Ne.toUpperCase():me(null),de=n.theme_color_hex??e.entity.getPref("theme_color_hex")?.value,b=H(typeof de=="string"?de:null)?String(de).toUpperCase():Pt,Ct=`--swatch-color:${b}`,At=(e.entity.getPref("home_screen_enabled")?.value??n.home_screen_enabled)!==!1,xt=k(e.entity.getPref("weather_background")?.value??n.weather_background,!0),Ve=k(e.entity.getPref("weather_app_background")?.value??n.weather_app_background,!0),He=String(n.wallpaper_source||""),Lt=String(n.wallpaper_collection||""),Ge=Number(n.wallpaper_cycle_minutes||0),J=String(n.wallpaper_mode||"off"),Q=M?.wallpaper,Bt=Q?.total_count??0,_e=Q?.previews?.[0]||null,We=J!=="off"&&(Bt>0||!!He),Ue=Ze(e,J,He||_e?.id||c.active_wallpaper_id||"",Lt,Q),$=[];c.active_wallpaper_thumb_url?$.push(c.active_wallpaper_thumb_url):_e?.thumb_url&&$.push(_e.thumb_url);for(let t of Q?.previews||[]){let s=t.thumb_url||"";s&&!$.includes(s)&&$.length<3&&$.push(s)}let R="";if(We){let t=At&&xt;t&&Ve?R=e.t("dev_display.wp_override_home_and_weather"):t?R=e.t("dev_display.wp_override_home_only"):Ve&&(R=e.t("dev_display.wp_override_weather_only"))}let E=e.entity.getPref("wallpaper_scrim"),w=e.entity.getPrefSpec("wallpaper_scrim"),pe=E?.options&&E.options.length>0?E.options:w?.options&&w.options.length>0?w.options:[],Fe=String(E?.value??n.wallpaper_scrim??w?.default??""),Dt=pe.includes(Fe)?Fe:String(w?.default??pe[0]??"");return a`<section id="view-display">
    ${Ye(e)}

    <div class="columns">
      <div class="column">
        ${bt?D({id:"card-screensaver",heading:a`<h2 class="card-title">${e.t("card.screensaver")}</h2>`,subtitle:ne?e.t("dev_display.bedtime_screensaver_override_note"):void 0,headerActions:ie||q?a`${ie?a`<span class="group-managed-hint">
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
                  ${W?u(e,W):i}
                  ${!A&&U?u(e,U):i}
                  ${fe&&be?u(e,be):i}
                  ${fe?a`${C({id:"cfg-ss-clock_show_weather",label:e.tPrefLabel("clock_show_weather"),description:e.t("dev_display.ss_clock_show_weather_desc"),checked:rt,onChange:t=>e.entity.stageDeviceSetting("clock_show_weather",t,"cfg-ss-clock_show_weather")})}
                        ${C({id:"cfg-ss-clock_show_alarm",label:e.tPrefLabel("clock_show_alarm"),description:e.t("dev_display.ss_clock_show_alarm_desc"),disabled:!l,checked:dt,onChange:t=>e.entity.stageDeviceSetting("clock_show_alarm",t,"cfg-ss-clock_show_alarm")})}`:i}
                  ${A?i:a`${C({id:"cfg-screensaver_auto_brightness",label:e.t("dev_display.screensaver_auto_brightness_label"),description:e.t("dev_display.screensaver_auto_brightness_desc"),disabled:!l,checked:ke,onChange:t=>e.entity.stageDeviceSetting("screensaver_brightness",t?0:20,"cfg-screensaver_auto_brightness")})}
                        ${ke?i:Xe({id:"cfg-screensaver_brightness",label:e.tPrefLabel("screensaver_brightness"),disabled:!l,value:Se,min:1,max:100,step:1,unit:"%",is24h:je(e.hass).startsWith("24"),hass:e.hass,onCommit:t=>e.entity.stageDeviceSetting("screensaver_brightness",t,"cfg-screensaver_brightness")})}`}
                </div>

                ${nt?a`<div id="screensaver-photo-frame-section" class="stack">
                      <div class="photo-pool-preview">
                        ${x.length>0?a`<div class="photo-pool-thumbs">
                              ${x.map(t=>a`<img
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
                            ${gt>0?ht.meta:e.t("dev_display.screensaver_pool_empty")}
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
                        ${he({store:e,controlId:"cfg-screensaver_cycle_minutes",label:e.tPrefLabel("screensaver_cycle_minutes"),value:Pe,values:qe,disabled:!l,onChange:t=>{e.entity.setScreensaverRotation(t)}})}
                        ${C({id:"cfg-screensaver_shuffle",label:e.tPrefLabel("screensaver_shuffle"),description:e.t("dev_display.screensaver_shuffle_desc"),disabled:!l,checked:mt,onChange:t=>{e.entity.setScreensaverRotation(Pe,t)}})}
                        ${Z?u(e,Z):C({id:"cfg-screensaver_photo_clock",label:e.tPrefLabel("screensaver_photo_clock"),description:e.t("dev_display.screensaver_photo_clock_desc"),disabled:!l,checked:_t,onChange:t=>e.entity.stageDeviceSetting("screensaver_photo_clock",t,"cfg-screensaver_photo_clock")})}
                      </div>
                    </div>`:i}

                ${it?a`<div id="screensaver-camera-view-section" class="stack">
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
                            <option value="grid" .selected=${o(T==="grid")}>
                              ${e.t("dev_display.screensaver_camera_layout_grid")}
                            </option>
                            <option value="single" .selected=${o(T==="single")}>
                              ${e.t("dev_display.screensaver_camera_layout_single")}
                            </option>
                          </select>`})}

                        ${T==="single"&&p.length>0?P({label:e.t("dev_display.screensaver_camera_single_label"),description:e.t("dev_display.screensaver_camera_single_desc"),forId:"cfg-screensaver_camera_entity",control:a`<select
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
                                    ${$e(t)}
                                  </option>`)}
                              </select>`}):i}

                        ${T==="grid"&&p.length>1?a`${P({label:e.t("dev_display.screensaver_camera_grid_label"),forId:"cfg-screensaver_camera_grid_mode",control:a`<select
                                  id="cfg-screensaver_camera_grid_mode"
                                  ?disabled=${!l}
                                  .value=${o(I?"custom":"auto")}
                                  @change=${t=>{let s=t.currentTarget.value;e.entity.stageDeviceSetting("screensaver_camera_grid_entities",s==="custom"?p.slice(0,N.screensaver_camera_grid_max):[],"cfg-screensaver_camera_grid_mode")}}
                                >
                                  <option value="auto" .selected=${o(!I)}>
                                    ${e.t("dev_display.screensaver_camera_grid_auto")}
                                  </option>
                                  <option value="custom" .selected=${o(I)}>
                                    ${e.t("dev_display.screensaver_camera_grid_custom")}
                                  </option>
                                </select>`})}
                              ${I?["dev_display.screensaver_camera_slot_0","dev_display.screensaver_camera_slot_1","dev_display.screensaver_camera_slot_2","dev_display.screensaver_camera_slot_3"].slice(0,Math.min(N.screensaver_camera_grid_max,p.length)).map((t,s)=>{let d=F[s]||"",Mt=new Set(F.filter((S,ve)=>ve!==s));return P({label:e.t(t),forId:`cfg-screensaver_camera_grid_${s}`,control:a`<select
                                          id=${`cfg-screensaver_camera_grid_${s}`}
                                          ?disabled=${!l}
                                          .value=${o(d)}
                                          @change=${S=>{let ve=S.currentTarget.value,X=[...F];for(;X.length<=s;)X.push("");X[s]=ve;let ue=[];for(let Y of X)Y&&p.includes(Y)&&!ue.includes(Y)&&ue.push(Y);e.entity.stageDeviceSetting("screensaver_camera_grid_entities",ue.slice(0,N.screensaver_camera_grid_max),`cfg-screensaver_camera_grid_${s}`)}}
                                        >
                                          ${s>0?a`<option
                                                value=""
                                                .selected=${o(d==="")}
                                              >
                                                ${e.t("dev_display.screensaver_camera_slot_empty")}
                                              </option>`:i}
                                          ${p.map(S=>a`<option
                                              value=${S}
                                              .selected=${o(d===S)}
                                              ?disabled=${Mt.has(S)}
                                            >
                                              ${$e(S)}
                                            </option>`)}
                                        </select>`})}):i}`:i}

                        ${C({id:"cfg-screensaver_camera_clock",label:e.tPrefLabel("screensaver_camera_clock"),description:e.t("dev_display.screensaver_camera_clock_desc"),disabled:!l,checked:ct,onChange:t=>e.entity.stageDeviceSetting("screensaver_camera_clock",t,"cfg-screensaver_camera_clock")})}
                      </div>
                    </div>`:i}

                ${A?i:a`<div class="settings-list">
                      ${P({id:"row-screensaver-preview",label:O?e.t("dev_overview.qa_exit_screensaver"):e.t("dev_display.screensaver_preview_label"),description:O?e.t("dev_display.screensaver_exit_desc"):void 0,control:a`<button
                          type="button"
                          id="btn-screensaver-preview"
                          ?disabled=${m||!St}
                          @click=${()=>{let t=O?"deactivate_screensaver":"activate_screensaver",s=O?e.t("dev_overview.qa_exit_screensaver"):e.t("dev_overview.qa_activate_screensaver");e.entity.runDeviceAction(t,e.t("sync.triggered_action",{label:s}))}}
                          class="btn btn-secondary btn-compact"
                        >
                          ${O?e.t("dev_display.exit_screensaver_btn"):e.t("dev_display.preview_btn")}
                        </button>`})}
                    </div>`}`}):i}

        ${Ce?D({heading:a`<h2 class="card-title">
                ${e.t("dev_display.card_voice_assistant")}
              </h2>`,headerActions:Ae?a`<span class="group-managed-hint">
                    ${e.t("dev_common.managed_by_group",{group:Ae})}
                  </span>`:i,contentClass:"settings-list",body:u(e,Ce,void 0,e.t("dev_display.voice_visual_profile_desc"))}):i}

        ${Te.length?D({id:"card-brightness",heading:a`<h2 class="card-title">${e.t("card.brightness")}</h2>`,subtitle:ne?e.t("dev_display.bedtime_brightness_override_note"):K,headerActions:g||q?a`${q?a`<button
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
                          @click=${()=>{L&&e.openFusionAreas.add(L),e.openSystemSection("area_tracking",L?`area-box-${L}`:"card-area-presence")}}
                        >
                          ${e.t("dev_display.configure_ambient_light")}
                        </button>`:i}`:i,contentClass:"settings-list",body:Te.map(t=>{let s=g&&t.key==="day_brightness"?e.t("dev_display.bright_brightness_label"):g&&t.key==="night_brightness"?e.t("dev_display.dark_brightness_label"):void 0,d;return t.key==="auto_brightness_mode"?g?d=e.t("dev_display.auto_brightness_ambient_desc"):Le?d=e.t("dev_display.auto_brightness_schedule_desc"):le?d=e.t("dev_display.auto_brightness_disabled_desc"):d=e.t("dev_display.auto_brightness_sun_desc"):g&&t.key==="day_brightness"?d=Me?e.t("dev_display.bright_brightness_area_desc",{lux:ge(Number(f.illuminance_bright_lux??40),e.hass),unit:oe,area:h}):e.t("dev_display.bright_brightness_desc"):g&&t.key==="night_brightness"&&(d=Me?e.t("dev_display.dark_brightness_area_desc",{lux:ge(Number(f.illuminance_dark_lux??.5),e.hass),unit:oe,area:h}):e.t("dev_display.dark_brightness_desc")),u(e,t,s,d)})}):i}
      </div>

      <div class="column">
        ${D({heading:a`<h2 class="card-title">${e.t("card.colors")}</h2>`,headerActions:j?a`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:j})}
              </span>`:i,contentClass:"settings-list",body:a`${Oe?u(e,Oe):i}
            ${P({label:e.t("dev_display.custom_color_label"),forId:"dev-custom-color-select",description:e.t("dev_display.custom_color_desc"),control:a`<span class="swatch" style=${Ct} aria-hidden="true"></span>
                <select
                  id="dev-custom-color-select"
                  ?disabled=${!l}
                  .value=${o(b)}
                  @change=${t=>{let s=t.currentTarget.value;H(s)&&e.entity.applyDeviceCustomColor(s,!0)}}
                >
                  ${y.length?a`
                        ${y.some(t=>t.hex.toUpperCase()===b)?i:a`<option value=${b} .selected=${o(!0)}>
                              ${e.t("dev_display.current_color_option",{hex:b})}
                            </option>`}
                        ${y.map(t=>{let s=t.hex.toUpperCase();return a`<option value=${s} .selected=${o(s===b)}>
                            ${t.name||s} (${s})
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
            ${Re&&(B||v)?u(e,B??{key:"glass_style",label:v?.label||"Glass style",section:"display",group_tier:v?.group_tier??"display",domain:"select",value:kt,options:[...re]},{description:e.t("dev_display.glass_style_desc")}):i}`})}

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
                <span class="photo-pool-title">${Ue.title}</span>
                <span class="photo-pool-meta">${Ue.meta}</span>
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
                ${We?a`<button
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
                  ${he({store:e,rowId:"wp-rotation-row",controlId:"cfg-wallpaper_cycle_minutes",label:e.t("dev_display.rotation_interval_label"),value:Ge,values:Ie,disabled:!l,onChange:t=>{e.entity.setWallpaperRotation(t)}})}
                </div>`:i}

            <div class="settings-list">
              ${u(e,E??{key:"wallpaper_scrim",label:w?.label||"Wallpaper contrast scrim",section:"display",group_tier:w?.group_tier??"display",domain:"select",value:Dt,options:[...pe]},{rowId:"wp-scrim-row",description:e.t("dev_display.wallpaper_scrim_desc")})}
            </div>

            ${R?a`<div id="wp-weather-override-note" class="alert">
                  <div class="alert-body">
                    <span>${R}</span>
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
  </section>`}export{Ft as renderDeviceDisplayView};
