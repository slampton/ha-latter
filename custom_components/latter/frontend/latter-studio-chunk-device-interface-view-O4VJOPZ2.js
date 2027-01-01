// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{e as Qe,f as W}from"./latter-studio-chunk-chunk-B47EUMI5.js";import{c as nt}from"./latter-studio-chunk-chunk-VXY44FZI.js";import{m as tt,n as Z,r as at}from"./latter-studio-chunk-chunk-SXOGTIS3.js";import{b as Q,c as B,d as h,e as p}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import{f as ze,g as Xe,j as Je,p as Ze,q as et}from"./latter-studio-chunk-chunk-ZR45K5YS.js";import{m as v}from"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as r,d as o,i as k,k as Ve,q as qe}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Aa as xe,Ba as _,Ha as je,Q as z,Va as J,X as Fe,Y as X,Z as We,h as De,ha as Be,i as q,ia as Ge,ja as He,ka as Ue,l as Re,m as Ne,sa as Ke,xa as Ye}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var ct=new WeakMap,ta=new Map,aa=new Map(De.map(e=>[e.token,e]));function na(e){if(!e||e.length===0)return ta;let l=ct.get(e);return l||(l=new Map(e.map(n=>[n.id,n])),ct.set(e,l)),l}function G(e){return et(e)}function it(e,l,n){let m=`dev_interface.activity_src_${l}`,S=e.t(m);return S===m?n:S}function ua(e){let l=e.state,n=l?.config||{},m=l?.capabilities||{},S=l?.system_config?.remote_groups||[],ee=e.entity.getPref("home_screen_enabled"),d=ee?!!ee.value:n.home_screen_enabled!==!1,P=e.entity.getPref("start_screen"),te=P?.options&&P.options.length>0?P.options:Be,ot=(d?te:te.filter(t=>t!=="home")).map(t=>({value:t,label:e.tPrefOption("start_screen",t)})),ae=String(P?.value??n.start_screen??(d?"home":"time_app")),y=!d&&ae==="home"?"time_app":ae,ne=d?null:We[y]||null,$=e.entity.getPref("home_clock_tap_action"),rt=($?.options&&$.options.length>0?$.options:Ge).map(t=>({value:t,label:e.tPrefOption("home_clock_tap_action",t)})),ce=String($?.value??n.home_clock_tap_action??"time_app"),T=e.entity.getPref("home_date_tap_action"),lt=(T?.options&&T.options.length>0?T.options:He).map(t=>({value:t,label:e.tPrefOption("home_date_tap_action",t)})),st=String(T?.value??n.home_date_tap_action??"overview"),C=e.entity.getPref("home_weather_tap_action"),_t=(C?.options&&C.options.length>0?C.options:Ue).map(t=>({value:t,label:e.tPrefOption("home_weather_tap_action",t)})),dt=String(C?.value??n.home_weather_tap_action??"current_weather"),O=e.entity.getPref("return_to_home_timeout"),mt=(O?.options&&O.options.length>0?O.options:Ke).map(t=>({value:t,label:e.tPrefOption("return_to_home_timeout",t)})),pt=String(O?.value??n.return_to_home_timeout??"30s"),ie=n.activity_card!==!1,oe=e.entity.getEnabledActivitySources(),ut=new Set(oe),gt=new Map(q.map(t=>[t.token,t])),re=[...oe.map(t=>gt.get(t)).filter(t=>!!(t&&v(t,m))).map(t=>({token:t.token,label:it(e,t.token,t.label),enabled:!0})),...q.filter(t=>!ut.has(t.token)&&v(t,m)).map(t=>({token:t.token,label:it(e,t.token,t.label),enabled:!1}))],w=e.entity.getDockItems(),A=e.entity.getPinnedItems(),le=e.entity.getEnabledHomeCategories(),se=e.entity.getEnabledAreaCategories(),ht=e.entity.getEnabledToolsItems(),ft=new Map(Re.map(t=>[t.token,t])),_e=ht.filter(t=>{let a=ft.get(t);return a?v(a,m):!0}).length,bt=e.entity.getEnabledGamesItems(),vt=new Map(Ne.map(t=>[t.token,t])),de=bt.filter(t=>{let a=vt.get(t);return a?v(a,m):!0}).length,yt=(l?.system_devices||[]).find(t=>t.subentry_id===e.activeSubentryId),H=String(n.device_remote_group||yt?.device_remote_group||"area_auto").trim()||"area_auto",wt=e.entity.getPref("album_art_style"),kt=String(wt?.value??n.album_art_style??"full_screen"),St=e.tPrefOption("album_art_style",kt),Pt=e.entity.getPref("album_sort_order"),$t=String(Pt?.value??n.album_sort_order??"alphabetical"),Tt=e.tPrefOption("album_sort_order",$t),me=e.entity.getPref("show_utc_clock"),pe=me?!!me.value:!!n.show_utc_clock,Ct=e.entity.getPref("world_clocks"),f=nt(Ct?.value??n.world_clocks??"").length,E=e.entity.getPref("clock_face"),Ot=e.entity.getPrefSpec("clock_face"),I=E?.options&&E.options.length>0?E.options:Ot?.options||[],ue=String(E?.value??n.clock_face??"minimal_digital"),ge=(I.length>0&&!I.includes(ue)?I[0]:void 0)??ue,he=I.map(t=>({value:t,label:e.tPrefOption("clock_face",t)})),At=e.tPrefOption("clock_face",ge),M=e.entity.getPref("time_format"),Et=e.entity.getPrefSpec("time_format"),L=M?.options&&M.options.length>0?M.options:Et?.options||[],D=M?.value??n.time_format,fe=D!=null&&String(D).trim()!==""?String(D):Ye(e.hass),be=(L.length>0&&!L.includes(fe)?L[0]:void 0)??fe,ve=L.map(t=>({value:t,label:e.tPrefOption("time_format",t)})),It=be.startsWith("24")?e.t("dev_interface.clock_24h"):e.t("dev_interface.clock_12h"),u=(t,a=!0)=>{let i=e.entity.getPref(t);return J(i?.value??n[t],a)},U=u("home_show_time",!0),ye=u("home_show_date",!0),we=u("home_show_weather",!0),Mt=e.entity.getPrefSpec("home_show_battery")||{capability:"battery"},Lt=v(Mt,m),Dt=u("home_show_battery",!0),Rt=u("wake_greeting",!0),ke=u("weather_background",!0),Se=["home_sun","home_moon"].map(t=>{let a=e.entity.getPref(t);return{token:t,label:e.tPrefLabel(t,a?.label),enabled:u(t,!0)}}),Pe=()=>he.length>0?h({id:"cfg-clock_face",label:e.tPrefLabel("clock_face"),description:e.t("dev_interface.clock_face_desc"),value:ge,rawOptions:he,onChange:t=>{e.entity.stageDeviceSetting("clock_face",t,"cfg-clock_face")}}):o,Nt=e.entity.getPref("calendar_default_tab"),Vt=String(Nt?.value??n.calendar_default_tab??"overview"),Ft=e.tPrefOption("calendar_default_tab",Vt),R=e.entity.getPref("calendar_lookahead_days"),$e=e.entity.getPrefSpec("calendar_lookahead_days"),K=R?.options&&R.options.length>0?R.options:$e?.options||[],Te=String(R?.value??n.calendar_lookahead_days??$e?.default??"14"),Wt=K.length>0&&!K.includes(Te)?K[0]??"14":Te,N=e.entity.getPref("calendar_week_start")?.value??n.calendar_week_start,Bt=N!=null&&String(N).trim()!==""?String(N):xe(e.hass),Gt=e.tPrefOption("calendar_week_start",Bt==="monday"?"monday":"sunday"),Ht=e.entity.getSystemCameraEntities(),Ce=e.entity.getVisibleCameras(),V=e.entity.getPinnedCamera(),Ut=l?.system_config?.camera_configs||{},Kt=new Map((l?.catalog?.cameras||[]).map(t=>[t.id,t])),Oe=V?String(Ut[V]?.label||"").trim()||je(Kt.get(V)?.name,V):"",Yt=e.entity.getPref("camera_default_view"),Ae=String(Yt?.value??n.camera_default_view??"grid"),Ee=Ae==="pinned"&&Oe?e.t("dialogs.camera_default_pinned_option",{camera:Oe}):e.tPrefOption("camera_default_view",Ae),xt=e.entity.getPref("camera_framing"),jt=String(xt?.value??n.camera_framing??"uncropped"),Ie=e.tPrefOption("camera_framing",jt),qt=e.entity.getPref("weather_app_background")?.value??n.weather_app_background,zt=J(qt,!0),Me=t=>{switch(t){case"app:pinned":{if(A.length===0)return e.t("dev_interface.pinned_empty_meta");let a=Xe(m),i=Je(A,a.cols,a.rows).pageCount;return e.t("dev_interface.pinned_count_meta",{count:_(A.length,e.hass,0),shortcutWord:A.length===1?e.t("dev_interface.word_shortcut_one"):e.t("dev_interface.word_shortcut_many"),pages:_(i,e.hass,0),pageWord:i===1?e.t("dev_interface.word_page_one"):e.t("dev_interface.word_page_many")})}case"app:music":return e.t("dev_interface.music_meta",{art:St,albums:Tt});case"app:home_hub":return le.length===1?e.t("dev_interface.categories_enabled_one"):e.t("dev_interface.categories_enabled_many",{count:_(le.length,e.hass,0)});case"app:cameras":return Ht.length===0?e.t("dev_interface.cameras_empty_meta"):Ce.length===1?e.t("dev_interface.cameras_meta_one",{view:Ee,framing:Ie}):e.t("dev_interface.cameras_meta_many",{view:Ee,framing:Ie,count:_(Ce.length,e.hass,0)});case"app:area":return se.length===1?e.t("dev_interface.categories_enabled_one"):e.t("dev_interface.categories_enabled_many",{count:_(se.length,e.hass,0)});case"app:remote":{if(H==="all")return e.t("dev_interface.remote_all");if(H.startsWith("group:")){let a=H.slice(6);return S.find(i=>i.id===a)?.name||a}return e.t("dev_interface.remote_follow_area")}case"app:weather":return zt?e.t("dev_interface.weather_meta_live_sky"):e.t("dev_interface.weather_meta_wallpaper");case"app:time":return pe&&f>0?f===1?e.t("dev_interface.time_utc_world_one"):e.t("dev_interface.time_utc_world_many",{count:_(f,e.hass,0)}):f>0?f===1?e.t("dev_interface.time_world_one"):e.t("dev_interface.time_world_many",{count:_(f,e.hass,0)}):pe?e.t("dev_interface.time_local_utc"):e.t("dev_interface.time_local");case"app:clock":return`${At} \u2022 ${It}`;case"app:calendar":return e.t("dev_interface.calendar_meta",{tab:Ft,days:_(Wt,e.hass,0),weekday:Gt});case"app:tools":return _e===1?e.t("dev_interface.tools_enabled_one"):e.t("dev_interface.tools_enabled_many",{count:_(_e,e.hass,0)});case"app:games":return de===1?e.t("dev_interface.games_enabled_one"):e.t("dev_interface.games_enabled_many",{count:_(de,e.hass,0)});default:return t}},Xt=na(l?.catalog?.shortcut_entities),Y=aa,F=e.entity.isDevicePrefManagedByGroup("home_screen_enabled"),Jt=new Set(w.filter(t=>G(t)).map(t=>t.target)),Le=Fe.filter(t=>!Jt.has(t)),Qt=(()=>{let t=new Map;return w.map(a=>{let i=G(a)?`native:${a.target}`:`custom:${a.kind}:${a.target}:${a.action}:${a.label}:${a.icon}`,s=(t.get(i)||0)+1;return t.set(i,s),s===1?i:`${i}#${s}`})})(),x=t=>{if(G(t))return{title:Y.get(t.target)?.label||t.target,meta:Me(t.target),icon:W[t.target]||"mdi:apps"};if(t.kind==="route"){let g=Y.get(t.target),Zt=t.label||g?.label||t.target,ea=g?`${g.group} \u2022 ${g.label}`:t.target;return{title:Zt,meta:e.t("dev_interface.custom_route_meta",{target:ea}),icon:t.icon||W[t.target]||"mdi:apps"}}let a=Xt.get(t.target),i=t.target.split(".",1)[0]||"",s=Qe(i,t.action,g=>e.t(g)),b=t.label||a?.name||t.target,j=t.confirm?e.t("dev_interface.custom_entity_confirm_meta",{action:s,target:t.target}):e.t("dev_interface.custom_entity_tap_meta",{action:s,target:t.target});return{title:b,meta:j,icon:t.icon||a?.icon||"mdi:flash"}},c=e.can("devices.write");return r`<section id="view-interface">
    ${at(e)}

    <div class="columns">
      <div class="column">
        ${Q({id:"card-home-screen",handoffActive:e.isHandoffTarget("card-home-screen"),heading:r`<h2 class="card-title">${e.t("card.home_screen")}</h2>`,headerActions:F?r`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:F})}
              </span>`:o,contentClass:"settings-list",body:r`${p({id:"cfg-home_screen_enabled",label:e.tPrefLabel("home_screen_enabled"),description:e.t("dev_interface.enable_home_desc"),disabled:!c,checked:d,onChange:t=>{e.entity.stageDeviceSetting("home_screen_enabled",t,"cfg-home_screen_enabled")}})}
            ${B({label:e.tPrefLabel("start_screen"),forId:"cfg-start_screen",description:d?e.t("dev_interface.start_screen_multi_desc"):e.t("dev_interface.start_screen_single_desc"),control:r`<select
                  id="cfg-start_screen"
                  ?disabled=${!c}
                  .value=${k(y)}
                  @change=${t=>{e.entity.stageDeviceSetting("start_screen",t.currentTarget.value,"cfg-start_screen")}}
                >
                  ${ot.map(t=>r`<option value=${t.value} .selected=${k(t.value===y)}>
                        ${t.label}
                      </option>`)}
                </select>
                ${ne?r`<button
                      type="button"
                      id="btn-configure-start-screen"
                      @click=${()=>e.entity.openAppConfigModal(ne)}
                      class="btn btn-secondary btn-compact"
                    >
                      ${e.t("action.configure")}
                    </button>`:o}`})}
            ${d?h({id:"cfg-return_to_home_timeout",label:e.tPrefLabel("return_to_home_timeout"),description:e.t("dev_interface.return_timeout_desc"),disabled:!c,value:pt,rawOptions:mt,onChange:t=>{e.entity.stageDeviceSetting("return_to_home_timeout",t,"cfg-return_to_home_timeout")}}):o}
            ${ve.length>0?h({id:"cfg-time_format",label:e.tPrefLabel("time_format"),description:e.t("dev_interface.time_format_desc"),disabled:!c,value:be,rawOptions:ve,onChange:t=>{e.entity.stageDeviceSetting("time_format",t,"cfg-time_format")}}):o}
            ${(!d||!U)&&y==="clock_face"?Pe():o}
            ${d?r`<h3 class="subsection-title">
                    ${e.t("dev_interface.section_home_elements")}
                  </h3>
                  ${p({id:"cfg-home_show_time",label:e.tPrefLabel("home_show_time"),disabled:!c,checked:U,onChange:t=>{e.entity.stageDeviceSetting("home_show_time",t,"cfg-home_show_time")}})}
                  ${U?r`${h({id:"cfg-home_clock_tap_action",label:e.tPrefLabel("home_clock_tap_action"),description:e.t("dev_interface.home_clock_tap_desc"),disabled:!c,value:ce,rawOptions:rt,onChange:t=>{e.entity.stageDeviceSetting("home_clock_tap_action",t,"cfg-home_clock_tap_action")}})}
                        ${ce==="clock_face"||y==="clock_face"?Pe():o}`:o}
                  ${p({id:"cfg-home_show_date",label:e.tPrefLabel("home_show_date"),disabled:!c,checked:ye,onChange:t=>{e.entity.stageDeviceSetting("home_show_date",t,"cfg-home_show_date")}})}
                  ${ye?h({id:"cfg-home_date_tap_action",label:e.tPrefLabel("home_date_tap_action"),description:e.t("dev_interface.home_date_tap_desc"),disabled:!c,value:st,rawOptions:lt,onChange:t=>{e.entity.stageDeviceSetting("home_date_tap_action",t,"cfg-home_date_tap_action")}}):o}
                  ${p({id:"cfg-home_show_weather",label:e.tPrefLabel("home_show_weather"),disabled:!c,checked:we,onChange:t=>{e.entity.stageDeviceSetting("home_show_weather",t,"cfg-home_show_weather")}})}
                  ${we?h({id:"cfg-home_weather_tap_action",label:e.tPrefLabel("home_weather_tap_action"),description:e.t("dev_interface.home_weather_tap_desc"),disabled:!c,value:dt,rawOptions:_t,onChange:t=>{e.entity.stageDeviceSetting("home_weather_tap_action",t,"cfg-home_weather_tap_action")}}):o}
                  ${Lt?p({id:"cfg-home_show_battery",label:e.tPrefLabel("home_show_battery"),disabled:!c,checked:Dt,onChange:t=>{e.entity.stageDeviceSetting("home_show_battery",t,"cfg-home_show_battery")}}):o}
                  ${p({id:"cfg-wake_greeting",label:e.tPrefLabel("wake_greeting"),description:e.t("dev_interface.wake_greeting_desc"),disabled:!c,checked:Rt,onChange:t=>{e.entity.stageDeviceSetting("wake_greeting",t,"cfg-wake_greeting")}})}
                  ${p({id:"cfg-activity_card",label:e.tPrefLabel("activity_card"),description:e.t("dev_interface.activity_card_desc"),disabled:!c,checked:ie,onChange:t=>e.entity.stageDeviceSetting("activity_card",t,"cfg-activity_card")})}
                  ${ie?B({id:"activity-sources",label:e.tPrefLabel("activity_sources"),description:e.t("dev_interface.activity_sources_desc"),stacked:!0,control:Z({id:"activity-sources-pills",ariaLabel:e.tPrefLabel("activity_sources"),items:c?re:re.map(t=>({...t,disabled:!0})),onToggle:(t,a)=>{e.entity.toggleActivitySource(t,a)},onReorder:c?(t,a)=>{e.entity.reorderActivitySources(t,a)}:void 0,overlay:e.localeOverlay})}):o}
                  <h3 class="subsection-title">
                    ${e.t("dev_interface.section_home_background")}
                  </h3>
                  ${p({id:"cfg-weather_background",label:e.tPrefLabel("weather_background"),description:e.t("dev_interface.weather_bg_desc"),disabled:!c,checked:ke,onChange:t=>{e.entity.stageDeviceSetting("weather_background",t,"cfg-weather_background")}})}
                  ${ke?B({id:"weather-celestial-bodies",label:e.t("dev_interface.sun_moon_label"),description:e.t("dev_interface.sun_moon_desc"),control:Z({id:"weather-celestial-pills",ariaLabel:e.t("dev_interface.sun_moon_label"),items:c?Se:Se.map(t=>({...t,disabled:!0})),onToggle:(t,a)=>{e.entity.stageDeviceSetting(t,a)},overlay:e.localeOverlay})}):o}`:o}`})}
      </div>

      <div class="column">
        ${d?Q({id:"card-app-dock",heading:r`<h2 class="card-title">${e.t("card.app_dock")}</h2>`,headerActions:F?r`<span class="group-managed-hint">
                    ${e.t("dev_common.managed_by_group",{group:F})}
                  </span>`:o,contentClass:"stack",body:r`<p class="row-description">
                  ${e.t("dev_interface.app_dock_desc")}
                </p>
                <div id="dock-shortcuts-container" class="stack">
                  ${tt({id:"dock-shortcuts-list",ariaLabel:e.t("dev_interface.active_dock_aria"),items:w,rowClass:"dock-row",getKey:(t,a)=>Qt[a]??String(a),getLabel:t=>x(t).title,canMoveItem:()=>c,onReorder:(t,a)=>{e.entity.reorderShortcutItems("dock_items",t,a)},renderContent:t=>{let a=x(t);return r`<div class="input-action-row">
                        <span
                          class=${Ze(t.badge_style,t.accent)}
                          style=${ze(t.accent)||o}
                          aria-hidden="true"
                        >
                          <ha-icon .icon=${a.icon} aria-hidden="true"></ha-icon>
                        </span>
                        <div class="shortcut-item-info">
                          <span class="shortcut-item-title">${a.title}</span>
                          <span class="shortcut-item-meta">${a.meta}</span>
                        </div>
                      </div>`},renderActions:(t,a)=>{let i=x(t);if(G(t)){let s=X[t.target];return r`${s?r`<button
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
                            .checked=${k(!0)}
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
                        ${qe(e.t("action.remove_item",{item:i.title}),()=>e.entity.removeShortcutItem("dock_items",a),!c)}`},overlay:e.localeOverlay})}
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
                    ?disabled=${!c||w.length>=z}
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
                ${Le.length>0?r`<div
                      id="dock-hidden-native-apps"
                      class="stack"
                      role="group"
                      aria-label=${e.t("dev_interface.hidden_from_dock")}
                    >
                      <h3 class="subsection-title">
                        ${e.t("dev_interface.hidden_from_dock")}
                      </h3>
                      ${Ve(Le,t=>t,t=>{let i=Y.get(t)?.label||t,s=W[t]||"mdi:apps",b=X[t];return r`<div class="dock-row shortcut-item-hidden">
                            <span class="shortcut-icon-badge" aria-hidden="true">
                              <ha-icon .icon=${s} aria-hidden="true"></ha-icon>
                            </span>
                            <div class="shortcut-item-info">
                              <span class="shortcut-item-title">${i}</span>
                              <span class="shortcut-item-meta">${Me(t)}</span>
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
                              ?disabled=${!c||w.length>=z}
                              .checked=${k(!1)}
                              @change=${j=>e.entity.toggleNativeDockApp(t,j.currentTarget.checked)}
                              class="switch"
                            />
                          </div>`})}
                    </div>`:o}`}):o}
      </div>
    </div>
  </section>`}export{ua as renderDeviceInterfaceView};
