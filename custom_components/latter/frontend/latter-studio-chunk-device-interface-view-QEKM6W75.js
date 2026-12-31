// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{e as ze,f as V}from"./latter-studio-chunk-chunk-JK4EMWFQ.js";import{c as et}from"./latter-studio-chunk-chunk-UWJATESO.js";import{m as Qe,n as J,r as Ze}from"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{b as X,c as W,d as h,e as p}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import{f as xe,g as je,j as qe,p as Xe,q as Je}from"./latter-studio-chunk-chunk-QZFC6OT2.js";import{m as v}from"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as r,d as o,i as S,k as De,q as Ye}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ba as He,Ca as _,Ia as Ue,R as j,Wa as z,Xa as Ke,Y as Le,Z as q,_ as Re,h as Ee,i as x,ia as Ne,ja as Fe,ka as Ve,l as Ie,la as We,m as Me,ta as Ge,ya as Be}from"./latter-studio-chunk-chunk-PO635SOY.js";var tt=new WeakMap,Zt=new Map,ea=new Map(Ee.map(e=>[e.token,e]));function ta(e){if(!e||e.length===0)return Zt;let l=tt.get(e);return l||(l=new Map(e.map(n=>[n.id,n])),tt.set(e,l)),l}function G(e){return Je(e)}function at(e,l,n){let m=`dev_interface.activity_src_${l}`,k=e.t(m);return k===m?n:k}function ma(e){let l=e.state,n=l?.config||{},m=l?.capabilities||{},k=l?.system_config?.remote_groups||[],Q=e.entity.getPref("home_screen_enabled"),d=Q?!!Q.value:n.home_screen_enabled!==!1,P=e.entity.getPref("start_screen"),Z=P?.options&&P.options.length>0?P.options:Ne,nt=(d?Z:Z.filter(t=>t!=="Home")).map(t=>({value:t,label:e.tPrefOption("start_screen",t)})),ee=String(P?.value??n.start_screen??(d?"Home":"Time App")),y=!d&&ee==="Home"?"Time App":ee,te=d?null:Re[y]||null,$=e.entity.getPref("home_clock_tap_action"),ct=($?.options&&$.options.length>0?$.options:Fe).map(t=>({value:t,label:e.tPrefOption("home_clock_tap_action",t)})),ae=String($?.value??n.home_clock_tap_action??"Time App"),T=e.entity.getPref("home_date_tap_action"),it=(T?.options&&T.options.length>0?T.options:Ve).map(t=>({value:t,label:e.tPrefOption("home_date_tap_action",t)})),ot=String(T?.value??n.home_date_tap_action??"Overview"),C=e.entity.getPref("home_weather_tap_action"),rt=(C?.options&&C.options.length>0?C.options:We).map(t=>({value:t,label:e.tPrefOption("home_weather_tap_action",t)})),lt=String(C?.value??n.home_weather_tap_action??"Current Weather"),O=e.entity.getPref("return_to_home_timeout"),st=(O?.options&&O.options.length>0?O.options:Ge).map(t=>({value:t,label:e.tPrefOption("return_to_home_timeout",t)})),_t=String(O?.value??n.return_to_home_timeout??"30s"),ne=n.activity_card!==!1,ce=e.entity.getEnabledActivitySources(),dt=new Set(ce),mt=new Map(x.map(t=>[t.token,t])),ie=[...ce.map(t=>mt.get(t)).filter(t=>!!(t&&v(t,m))).map(t=>({token:t.token,label:at(e,t.token,t.label),enabled:!0})),...x.filter(t=>!dt.has(t.token)&&v(t,m)).map(t=>({token:t.token,label:at(e,t.token,t.label),enabled:!1}))],w=e.entity.getDockItems(),A=e.entity.getPinnedItems(),oe=e.entity.getEnabledHomeCategories(),re=e.entity.getEnabledAreaCategories(),pt=e.entity.getEnabledToolsItems(),ut=new Map(Ie.map(t=>[t.token,t])),le=pt.filter(t=>{let a=ut.get(t);return a?v(a,m):!0}).length,gt=e.entity.getEnabledGamesItems(),ht=new Map(Me.map(t=>[t.token,t])),se=gt.filter(t=>{let a=ht.get(t);return a?v(a,m):!0}).length,ft=(l?.system_devices||[]).find(t=>t.subentry_id===e.activeSubentryId),B=String(n.device_remote_group||ft?.device_remote_group||"area_auto").trim()||"area_auto",bt=e.entity.getPref("album_art_style"),vt=String(bt?.value??n.album_art_style??"Full Screen"),yt=e.tPrefOption("album_art_style",vt),wt=e.entity.getPref("album_sort_order"),St=String(wt?.value??n.album_sort_order??"Alphabetical"),kt=e.tPrefOption("album_sort_order",St),_e=e.entity.getPref("show_utc_clock"),de=_e?!!_e.value:!!n.show_utc_clock,Pt=e.entity.getPref("world_clocks"),f=et(Pt?.value??n.world_clocks??"").length,E=e.entity.getPref("clock_face"),$t=e.entity.getPrefSpec("clock_face"),I=E?.options&&E.options.length>0?E.options:$t?.options||[],me=String(E?.value??n.clock_face??"Minimal Digital"),pe=(I.length>0&&!I.includes(me)?I[0]:void 0)??me,ue=I.map(t=>({value:t,label:e.tPrefOption("clock_face",t)})),Tt=e.tPrefOption("clock_face",pe),M=e.entity.getPref("time_format"),Ct=e.entity.getPrefSpec("time_format"),D=M?.options&&M.options.length>0?M.options:Ct?.options||[],L=M?.value??n.time_format,ge=L!=null&&String(L).trim()!==""?String(L):Be(e.hass),he=(D.length>0&&!D.includes(ge)?D[0]:void 0)??ge,fe=D.map(t=>({value:t,label:e.tPrefOption("time_format",t)})),Ot=he.startsWith("24")?e.t("dev_interface.clock_24h"):e.t("dev_interface.clock_12h"),u=(t,a=!0)=>{let i=e.entity.getPref(t);return z(i?.value??n[t],a)},H=u("home_show_time",!0),be=u("home_show_date",!0),ve=u("home_show_weather",!0),At=e.entity.getPrefSpec("home_show_battery")||{capability:"battery"},Et=v(At,m),It=u("home_show_battery",!0),Mt=u("wake_greeting",!0),ye=u("weather_background",!0),we=["home_sun","home_moon"].map(t=>{let a=e.entity.getPref(t);return{token:t,label:e.tPrefLabel(t,a?.label),enabled:u(t,!0)}}),Se=()=>ue.length>0?h({id:"cfg-clock_face",label:e.tPrefLabel("clock_face"),description:e.t("dev_interface.clock_face_desc"),value:pe,rawOptions:ue,onChange:t=>{e.entity.stageDeviceSetting("clock_face",t,"cfg-clock_face")}}):o,Dt=e.entity.getPref("calendar_default_tab"),Lt=String(Dt?.value??n.calendar_default_tab??"Overview"),Rt=e.tPrefOption("calendar_default_tab",Lt),Nt=e.entity.getPref("calendar_lookahead_days"),Ft=Ke(Nt?.value??n.calendar_lookahead_days??30),R=e.entity.getPref("calendar_week_start")?.value??n.calendar_week_start,Vt=R!=null&&String(R).trim()!==""?String(R):He(e.hass),Wt=e.tPrefOption("calendar_week_start",Vt==="Monday"?"Monday":"Sunday"),Gt=e.entity.getSystemCameraEntities(),ke=e.entity.getVisibleCameras(),N=e.entity.getPinnedCamera(),Bt=l?.system_config?.camera_configs||{},Ht=new Map((l?.catalog?.cameras||[]).map(t=>[t.id,t])),Pe=N?String(Bt[N]?.label||"").trim()||Ue(Ht.get(N)?.name,N):"",Ut=e.entity.getPref("camera_default_view"),$e=String(Ut?.value??n.camera_default_view??"Grid"),Te=$e==="Pinned"&&Pe?e.t("dialogs.camera_default_pinned_option",{camera:Pe}):e.tPrefOption("camera_default_view",$e),Kt=e.entity.getPref("camera_framing"),Yt=String(Kt?.value??n.camera_framing??"Uncropped"),Ce=e.tPrefOption("camera_framing",Yt),xt=e.entity.getPref("weather_app_background")?.value??n.weather_app_background,jt=z(xt,!0),Oe=t=>{switch(t){case"app:pinned":{if(A.length===0)return e.t("dev_interface.pinned_empty_meta");let a=je(m),i=qe(A,a.cols,a.rows).pageCount;return e.t("dev_interface.pinned_count_meta",{count:_(A.length,e.hass,0),shortcutWord:A.length===1?e.t("dev_interface.word_shortcut_one"):e.t("dev_interface.word_shortcut_many"),pages:_(i,e.hass,0),pageWord:i===1?e.t("dev_interface.word_page_one"):e.t("dev_interface.word_page_many")})}case"app:music":return e.t("dev_interface.music_meta",{art:yt,albums:kt});case"app:home_hub":return oe.length===1?e.t("dev_interface.categories_enabled_one"):e.t("dev_interface.categories_enabled_many",{count:_(oe.length,e.hass,0)});case"app:cameras":return Gt.length===0?e.t("dev_interface.cameras_empty_meta"):ke.length===1?e.t("dev_interface.cameras_meta_one",{view:Te,framing:Ce}):e.t("dev_interface.cameras_meta_many",{view:Te,framing:Ce,count:_(ke.length,e.hass,0)});case"app:area":return re.length===1?e.t("dev_interface.categories_enabled_one"):e.t("dev_interface.categories_enabled_many",{count:_(re.length,e.hass,0)});case"app:remote":{if(B==="all")return e.t("dev_interface.remote_all");if(B.startsWith("group:")){let a=B.slice(6);return k.find(i=>i.id===a)?.name||a}return e.t("dev_interface.remote_follow_area")}case"app:weather":return jt?e.t("dev_interface.weather_meta_live_sky"):e.t("dev_interface.weather_meta_wallpaper");case"app:time":return de&&f>0?f===1?e.t("dev_interface.time_utc_world_one"):e.t("dev_interface.time_utc_world_many",{count:_(f,e.hass,0)}):f>0?f===1?e.t("dev_interface.time_world_one"):e.t("dev_interface.time_world_many",{count:_(f,e.hass,0)}):de?e.t("dev_interface.time_local_utc"):e.t("dev_interface.time_local");case"app:clock":return`${Tt} \u2022 ${Ot}`;case"app:calendar":return e.t("dev_interface.calendar_meta",{tab:Rt,days:_(Ft,e.hass,0),weekday:Wt});case"app:tools":return le===1?e.t("dev_interface.tools_enabled_one"):e.t("dev_interface.tools_enabled_many",{count:_(le,e.hass,0)});case"app:games":return se===1?e.t("dev_interface.games_enabled_one"):e.t("dev_interface.games_enabled_many",{count:_(se,e.hass,0)});default:return t}},qt=ta(l?.catalog?.shortcut_entities),U=ea,F=e.entity.isDevicePrefManagedByGroup("home_screen_enabled"),zt=new Set(w.filter(t=>G(t)).map(t=>t.target)),Ae=Le.filter(t=>!zt.has(t)),Xt=(()=>{let t=new Map;return w.map(a=>{let i=G(a)?`native:${a.target}`:`custom:${a.kind}:${a.target}:${a.action}:${a.label}:${a.icon}`,s=(t.get(i)||0)+1;return t.set(i,s),s===1?i:`${i}#${s}`})})(),K=t=>{if(G(t))return{title:U.get(t.target)?.label||t.target,meta:Oe(t.target),icon:V[t.target]||"mdi:apps"};if(t.kind==="route"){let g=U.get(t.target),Jt=t.label||g?.label||t.target,Qt=g?`${g.group} \u2022 ${g.label}`:t.target;return{title:Jt,meta:e.t("dev_interface.custom_route_meta",{target:Qt}),icon:t.icon||V[t.target]||"mdi:apps"}}let a=qt.get(t.target),i=t.target.split(".",1)[0]||"",s=ze(i,t.action,g=>e.t(g)),b=t.label||a?.name||t.target,Y=t.confirm?e.t("dev_interface.custom_entity_confirm_meta",{action:s,target:t.target}):e.t("dev_interface.custom_entity_tap_meta",{action:s,target:t.target});return{title:b,meta:Y,icon:t.icon||a?.icon||"mdi:flash"}},c=e.can("devices.write");return r`<section id="view-interface">
    ${Ze(e)}

    <div class="columns">
      <div class="column">
        ${X({id:"card-home-screen",handoffActive:e.isHandoffTarget("card-home-screen"),heading:r`<h2 class="card-title">${e.t("card.home_screen")}</h2>`,headerActions:F?r`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:F})}
              </span>`:o,contentClass:"settings-list",body:r`${p({id:"cfg-home_screen_enabled",label:e.tPrefLabel("home_screen_enabled"),description:e.t("dev_interface.enable_home_desc"),disabled:!c,checked:d,onChange:t=>{e.entity.stageDeviceSetting("home_screen_enabled",t,"cfg-home_screen_enabled")}})}
            ${W({label:e.tPrefLabel("start_screen"),forId:"cfg-start_screen",description:d?e.t("dev_interface.start_screen_multi_desc"):e.t("dev_interface.start_screen_single_desc"),control:r`<select
                  id="cfg-start_screen"
                  ?disabled=${!c}
                  .value=${S(y)}
                  @change=${t=>{e.entity.stageDeviceSetting("start_screen",t.currentTarget.value,"cfg-start_screen")}}
                >
                  ${nt.map(t=>r`<option value=${t.value} .selected=${S(t.value===y)}>
                        ${t.label}
                      </option>`)}
                </select>
                ${te?r`<button
                      type="button"
                      id="btn-configure-start-screen"
                      @click=${()=>e.entity.openAppConfigModal(te)}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("action.configure")}
                    </button>`:o}`})}
            ${d?h({id:"cfg-return_to_home_timeout",label:e.tPrefLabel("return_to_home_timeout"),description:e.t("dev_interface.return_timeout_desc"),disabled:!c,value:_t,rawOptions:st,onChange:t=>{e.entity.stageDeviceSetting("return_to_home_timeout",t,"cfg-return_to_home_timeout")}}):o}
            ${fe.length>0?h({id:"cfg-time_format",label:e.tPrefLabel("time_format"),description:e.t("dev_interface.time_format_desc"),disabled:!c,value:he,rawOptions:fe,onChange:t=>{e.entity.stageDeviceSetting("time_format",t,"cfg-time_format")}}):o}
            ${(!d||!H)&&y==="Clock Face"?Se():o}
            ${d?r`<h3 class="subsection-title">
                    ${e.t("dev_interface.section_home_elements")}
                  </h3>
                  ${p({id:"cfg-home_show_time",label:e.tPrefLabel("home_show_time"),disabled:!c,checked:H,onChange:t=>{e.entity.stageDeviceSetting("home_show_time",t,"cfg-home_show_time")}})}
                  ${H?r`${h({id:"cfg-home_clock_tap_action",label:e.tPrefLabel("home_clock_tap_action"),description:e.t("dev_interface.home_clock_tap_desc"),disabled:!c,value:ae,rawOptions:ct,onChange:t=>{e.entity.stageDeviceSetting("home_clock_tap_action",t,"cfg-home_clock_tap_action")}})}
                        ${ae==="Clock Face"||y==="Clock Face"?Se():o}`:o}
                  ${p({id:"cfg-home_show_date",label:e.tPrefLabel("home_show_date"),disabled:!c,checked:be,onChange:t=>{e.entity.stageDeviceSetting("home_show_date",t,"cfg-home_show_date")}})}
                  ${be?h({id:"cfg-home_date_tap_action",label:e.tPrefLabel("home_date_tap_action"),description:e.t("dev_interface.home_date_tap_desc"),disabled:!c,value:ot,rawOptions:it,onChange:t=>{e.entity.stageDeviceSetting("home_date_tap_action",t,"cfg-home_date_tap_action")}}):o}
                  ${p({id:"cfg-home_show_weather",label:e.tPrefLabel("home_show_weather"),disabled:!c,checked:ve,onChange:t=>{e.entity.stageDeviceSetting("home_show_weather",t,"cfg-home_show_weather")}})}
                  ${ve?h({id:"cfg-home_weather_tap_action",label:e.tPrefLabel("home_weather_tap_action"),description:e.t("dev_interface.home_weather_tap_desc"),disabled:!c,value:lt,rawOptions:rt,onChange:t=>{e.entity.stageDeviceSetting("home_weather_tap_action",t,"cfg-home_weather_tap_action")}}):o}
                  ${Et?p({id:"cfg-home_show_battery",label:e.tPrefLabel("home_show_battery"),disabled:!c,checked:It,onChange:t=>{e.entity.stageDeviceSetting("home_show_battery",t,"cfg-home_show_battery")}}):o}
                  ${p({id:"cfg-wake_greeting",label:e.tPrefLabel("wake_greeting"),description:e.t("dev_interface.wake_greeting_desc"),disabled:!c,checked:Mt,onChange:t=>{e.entity.stageDeviceSetting("wake_greeting",t,"cfg-wake_greeting")}})}
                  ${p({id:"cfg-activity_card",label:e.tPrefLabel("activity_card"),description:e.t("dev_interface.activity_card_desc"),disabled:!c,checked:ne,onChange:t=>e.entity.stageDeviceSetting("activity_card",t,"cfg-activity_card")})}
                  ${ne?W({id:"activity-sources",label:e.tPrefLabel("activity_sources"),description:e.t("dev_interface.activity_sources_desc"),stacked:!0,control:J({id:"activity-sources-pills",ariaLabel:e.tPrefLabel("activity_sources"),items:c?ie:ie.map(t=>({...t,disabled:!0})),onToggle:(t,a)=>{e.entity.toggleActivitySource(t,a)},onReorder:c?(t,a)=>{e.entity.reorderActivitySources(t,a)}:void 0,overlay:e.localeOverlay})}):o}
                  <h3 class="subsection-title">
                    ${e.t("dev_interface.section_home_background")}
                  </h3>
                  ${p({id:"cfg-weather_background",label:e.tPrefLabel("weather_background"),description:e.t("dev_interface.weather_bg_desc"),disabled:!c,checked:ye,onChange:t=>{e.entity.stageDeviceSetting("weather_background",t,"cfg-weather_background")}})}
                  ${ye?W({id:"weather-celestial-bodies",label:e.t("dev_interface.sun_moon_label"),description:e.t("dev_interface.sun_moon_desc"),control:J({id:"weather-celestial-pills",ariaLabel:e.t("dev_interface.sun_moon_label"),items:c?we:we.map(t=>({...t,disabled:!0})),onToggle:(t,a)=>{e.entity.stageDeviceSetting(t,a)},overlay:e.localeOverlay})}):o}`:o}`})}
      </div>

      <div class="column">
        ${d?X({id:"card-app-dock",heading:r`<h2 class="card-title">${e.t("card.app_dock")}</h2>`,headerActions:F?r`<span class="group-managed-hint">
                    ${e.t("dev_common.managed_by_group",{group:F})}
                  </span>`:o,contentClass:"stack",body:r`<p class="row-description">
                  ${e.t("dev_interface.app_dock_desc")}
                </p>
                <div id="dock-shortcuts-container" class="stack">
                  ${Qe({id:"dock-shortcuts-list",ariaLabel:e.t("dev_interface.active_dock_aria"),items:w,rowClass:"dock-row",getKey:(t,a)=>Xt[a]??String(a),getLabel:t=>K(t).title,canMoveItem:()=>c,onReorder:(t,a)=>{e.entity.reorderShortcutItems("dock_items",t,a)},renderContent:t=>{let a=K(t);return r`<div class="input-action-row">
                        <span
                          class=${Xe(t.badge_style,t.accent)}
                          style=${xe(t.accent)||o}
                          aria-hidden="true"
                        >
                          <ha-icon .icon=${a.icon} aria-hidden="true"></ha-icon>
                        </span>
                        <div class="shortcut-item-info">
                          <span class="shortcut-item-title">${a.title}</span>
                          <span class="shortcut-item-meta">${a.meta}</span>
                        </div>
                      </div>`},renderActions:(t,a)=>{let i=K(t);if(G(t)){let s=q[t.target];return r`${s?r`<button
                                type="button"
                                aria-label=${e.t("action.configure_item",{item:i.title})}
                                @click=${()=>e.entity.openAppConfigModal(s)}
                                class="btn btn-secondary btn-compact"
                              >
                                ${e.t("action.configure")}
                              </button>`:o}
                          <input
                            type="checkbox"
                            role="switch"
                            ?disabled=${!c}
                            aria-label=${e.t("dev_interface.show_on_dock_aria",{title:i.title})}
                            .checked=${S(!0)}
                            @change=${b=>e.entity.toggleNativeDockApp(t.target,b.currentTarget.checked)}
                            class="switch"
                          />`}return r`<button
                          type="button"
                          ?disabled=${!c}
                          aria-label=${e.t("action.edit_item",{item:i.title})}
                          @click=${()=>e.entity.openShortcutModal("dock_items",a)}
                          class="btn btn-secondary btn-compact"
                        >
                          ${e.t("action.edit")}
                        </button>
                        ${Ye(e.t("action.remove_item",{item:i.title}),()=>e.entity.removeShortcutItem("dock_items",a),!c)}`},overlay:e.localeOverlay})}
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
                    ?disabled=${!c||w.length>=j}
                    @click=${()=>e.entity.openShortcutModal("dock_items",null)}
                    class="btn btn-secondary"
                  >
                    ${e.t("action.add_custom_shortcut")}
                  </button>
                  <button
                    type="button"
                    id="btn-reset-dock-items"
                    ?disabled=${!c}
                    @click=${()=>e.entity.requestResetDockItems()}
                    class="btn btn-text"
                  >
                    ${e.t("action.reset_default_dock")}
                  </button>
                </div>
                ${Ae.length>0?r`<div
                      id="dock-hidden-native-apps"
                      class="stack"
                      role="group"
                      aria-label=${e.t("dev_interface.hidden_from_dock")}
                    >
                      <h3 class="subsection-title">
                        ${e.t("dev_interface.hidden_from_dock")}
                      </h3>
                      ${De(Ae,t=>t,t=>{let i=U.get(t)?.label||t,s=V[t]||"mdi:apps",b=q[t];return r`<div class="dock-row shortcut-item-hidden">
                            <span class="shortcut-icon-badge" aria-hidden="true">
                              <ha-icon .icon=${s} aria-hidden="true"></ha-icon>
                            </span>
                            <div class="shortcut-item-info">
                              <span class="shortcut-item-title">${i}</span>
                              <span class="shortcut-item-meta">${Oe(t)}</span>
                            </div>
                            ${b?r`<button
                                  type="button"
                                  aria-label=${e.t("action.configure_item",{item:i})}
                                  @click=${()=>e.entity.openAppConfigModal(b)}
                                  class="btn btn-secondary btn-compact"
                                >
                                  ${e.t("action.configure")}
                                </button>`:o}
                            <input
                              type="checkbox"
                              role="switch"
                              aria-label=${e.t("dev_interface.show_on_dock_aria",{title:i})}
                              ?disabled=${!c||w.length>=j}
                              .checked=${S(!1)}
                              @change=${Y=>e.entity.toggleNativeDockApp(t,Y.currentTarget.checked)}
                              class="switch"
                            />
                          </div>`})}
                    </div>`:o}`}):o}
      </div>
    </div>
  </section>`}export{ma as renderDeviceInterfaceView};
