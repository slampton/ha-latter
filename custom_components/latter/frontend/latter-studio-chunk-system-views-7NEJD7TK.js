// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as _a,b as We,c as ma}from"./latter-studio-chunk-chunk-JQ6BVSNZ.js";import{a as pa,b as ua}from"./latter-studio-chunk-chunk-EN6HV6Q6.js";import{$ as ut,K as Jt,M as Fe,N as ta,O as na,P as sa,T as qe,V as Ee,X as oa,Y as je,Z as Le,_ as we,aa as ca,ba as ra,ca as da,m as Qt,s as dt,t as Xt}from"./latter-studio-chunk-chunk-QG6PEZ5A.js";import{$a as Ae,A as Dt,Ca as K,Cb as ea,Da as Ve,Db as aa,E as Bt,Ea as ot,Eb as V,F as Pt,Fa as Ft,Fb as q,G as Ht,Ga as qt,Gb as ge,H as Kt,Ha as Ue,Hb as pt,I as Nt,Ia as oe,Ja as jt,Jb as ia,Ka as Wt,La as Te,Mb as la,O as t,P as lt,Q as l,S as Vt,T as Ut,Ta as Yt,U as S,V as Y,W as le,Wa as zt,Xa as Ge,a as Ce,ab as he,b as O,bb as ce,cb as ct,db as Zt,eb as rt,f as Ct,g as xt,h as Tt,ha as Be,i as At,ia as xe,j as Et,ja as Pe,ka as He,la as Ke,lb as re,r as Lt,s as It,u as Mt,ua as Ne,va as Gt,w as Rt,y as Ot,ya as ye}from"./latter-studio-chunk-chunk-ZFMNRPD4.js";var ba=[{id:"display",labelKey:"batch.cat_display"},{id:"interface",labelKey:"batch.cat_interface"},{id:"audio",labelKey:"batch.cat_audio"},{id:"power",labelKey:"batch.cat_power"},{id:"presence",labelKey:"batch.cat_presence"},{id:"system",labelKey:"batch.cat_system"}],Ka={brightness:"batch.sub_brightness",screensaver:"batch.sub_screensaver",colors_wallpapers:"batch.sub_colors_wallpapers",voice_visuals:"batch.sub_voice_visuals",home_screen:"batch.sub_home_screen",clock_time:"batch.sub_clock_time",calendar:"batch.sub_calendar",music:"batch.sub_music",cameras:"batch.sub_cameras",weather_sky:"batch.sub_weather_sky",apps_launchers:"batch.sub_apps_launchers",voice_assistant:"batch.sub_voice_assistant",wake_word_sensitivity:"batch.sub_wake_word_sensitivity",sound_playback:"batch.sub_sound_playback",sleep_wake:"batch.sub_sleep_wake",dnd_notifications:"batch.sub_dnd_notifications",bedtime:"batch.sub_bedtime",area_tracking:"batch.sub_area_tracking",security:"batch.sub_security"};function ga(e,a,o){let h=a.pref_key||"",p=Ne[h];if(!p||e.batchDraft.has(h))return!0;let y=o.find(i=>i.pref_key===p.sensKey);if(!y)return!1;let _=e.groups.getEffectiveBatchValue(y);return _.staged||!_.mixed?_.value==="custom":e.groups.filteredControlTargets(y).some(i=>String(i.state)==="custom")}function ya(e,a,o,h){if(a==="wallpaper_cycle_minutes"||a==="screensaver_cycle_minutes"){let _=Number(o);if(Number.isFinite(_))return Ht(i=>e.t(i),_,h[o]||e.t("dev_display.rot_custom_minutes",{minutes:K(_,e.hass,0)}))}if(a==="device_remote_group"){if(o==="area_auto"||o==="")return e.t("groups.remote_match_area");if(o==="all")return e.t("groups.remote_all_system");if(o.startsWith("group:")){let _=o.slice(6),i=(e.state?.system_config?.remote_groups||[]).find(w=>w.id===_);return i?e.t("groups.remote_group_prefix",{name:i.name}):h[o]||e.t("dialogs.remote_missing_group",{id:_})}}let p=a?e.tPrefOption(a,o):o,y=p!==o?p:h[o]||p;return a?Yt(a,o,y):y}function Na(e,a,o){let h=e.groups.filteredControlTargets(a);if(!h.length)return l;let p=a.pref_key||"";if(p in Ne&&!ga(e,a,o))return l;let{value:y,mixed:_,staged:i}=e.groups.getEffectiveBatchValue(a),w=p==="day_brightness"||p==="night_brightness"?o.find(m=>m.pref_key==="auto_brightness_mode"):void 0,r=w?e.groups.getEffectiveBatchValue(w):null,g=!!(r&&(r.staged||!r.mixed)&&r.value==="ambient_light"),I=g&&p==="day_brightness"?e.t("dev_display.bright_brightness_label"):g&&p==="night_brightness"?e.t("dev_display.dark_brightness_label"):p?e.tPrefLabel(p,Ue(a.name)):Ue(a.name),f=Ue(a.section_title||a.section),x=h.length===1?e.t("batch.row_meta_one",{section:f}):e.t("batch.row_meta_many",{section:f,count:K(h.length,e.hass,0)}),E=p==="screensaver_brightness"?` \u2022 ${e.t("batch.screensaver_auto_brightness_hint")}`:"",U=`${x}${E}${_?` \u2022 ${e.t("batch.mixed_hint")}`:""}`,H=a.option_labels||{},P=e.can("groups.write"),G=i?t`<span class="chip chip-primary">${e.t("batch.staged_badge")}</span>`:_?t`<span class="chip chip-warning">${e.t("batch.mixed_badge")}</span>`:l;if(a.domain==="select"&&(p==="wallpaper_source"||p==="screensaver_photo_source")){let m=p==="screensaver_photo_source",T=new Set,M=[{id:"__off__",name:H[""]||e.t("groups.pool_off")}];for(let u of a.options||[])!u||T.has(u)||(T.add(u),M.push({id:u,name:ya(e,p,u,H)}));return y&&!T.has(y)&&(T.add(y),M.push({id:y,name:e.photoKnownMetaCache.get(y)?.name||y})),q({label:I,description:U,control:t`<div class="input-action-row">
        ${G}
        ${sa({id:`batch-ctrl-${p}`,value:_&&!i?"":y||"__off__",options:M,ariaLabel:I,placeholder:_&&!i?e.t("batch.mixed_badge"):H[""]||e.t("groups.pool_off"),allowClear:!1,disabled:!P,maxResults:80,host:e.host,overlay:e.localeOverlay,onChange:u=>e.groups.stageBatchSetting(p,u==="__off__"?"":u)})}
        <button
          type="button"
          ?disabled=${!P}
          @click=${()=>e.entity.openPhotoPickerModal(m?"batch_screensaver":"batch_wallpaper",{singleOnly:!0,batchKey:p,initialSelectedIds:y?[y]:[]})}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("photo_picker.choose_photo_btn")}
        </button>
      </div>`})}if(a.domain==="select"||a.domain==="switch"||a.domain==="number")return je(e,p,{label:I,description:U,binding:{kind:"batch",control:a,curState:y,mixed:_,staged:i,statusBadge:G,formatOptionLabel:m=>ya(e,p,m,H)}});if(a.domain==="color"){let m=Te(y)?y.toUpperCase():"#3898FF";return q({label:I,description:U,control:t`${G}
        <div class="color-inline-group">
          <input
            type="color"
            aria-label=${I}
            ?disabled=${!P}
            .value=${S(m)}
            @change=${T=>e.groups.stageBatchColor(a,T.currentTarget.value)}
          />
          <input
            type="text"
            maxlength="7"
            placeholder=${_&&!i?e.t("batch.mixed_badge"):"#RRGGBB"}
            spellcheck="false"
            autocorrect="off"
            autocapitalize="none"
            aria-label=${e.t("dialogs.cw_hex_aria")}
            ?disabled=${!P}
            .value=${Y(_&&!i?"":m)}
            @change=${T=>{let M=T.currentTarget,u=M.value.trim().toUpperCase();Te(u)?(M.value=u,e.groups.stageBatchColor(a,u)):M.value=_&&!i?"":m}}
          />
        </div>`})}if(a.domain==="pills"&&a.options?.length){let m=e.groups.getEffectiveBatchPillStates(a),T=m.some(M=>M.staged)?t`<span class="chip chip-primary">${e.t("batch.staged_badge")}</span>`:m.some(M=>M.state==="mixed")?t`<span class="chip chip-warning">${e.t("batch.mixed_badge")}</span>`:l;return q({label:I,description:U,stacked:!0,control:t`<div role="group" aria-label=${I} class="pill-list">
        ${T}
        ${m.map(M=>{let u=M.state==="on",R=M.state==="mixed";return t`<span class="pill ${u?"enabled":""}">
            <button
              type="button"
              aria-pressed=${R?"mixed":u?"true":"false"}
              ?disabled=${!P}
              @click=${()=>e.groups.stageBatchPillToggle(a,M.token)}
              class="pill-toggle"
            >
              ${R?e.t("batch.mixed_pill_suffix",{label:M.label}):M.label}
            </button>
          </span>`})}
      </div>`})}return q({label:I,description:U,control:t`${G}<span class="chip">${_?e.t("batch.mixed_badge"):y}</span>`})}function ha(e,a,o){let h=[],p=new Map;for(let y of a){let _=Na(e,y,o);if(_===l)continue;let i=String(y.subgroup||"").trim(),w=p.get(i);w||(w={subgroup:i,rows:[]},p.set(i,w),h.push(w)),w.rows.push(_)}return h.map(y=>{let _=y.subgroup?Ka[y.subgroup]:void 0;return t`<div class="settings-list">
      ${_?t`<h3 class="subsection-title">${e.t(_)}</h3>`:l}
      ${y.rows}
    </div>`})}function va(e,a,o,h=e.groups.getBatchControls()){let y=[...[{value:"all",label:e.t("batch.all_latter_devices")},{value:"online",label:e.t("batch.online_devices")},{value:"roaming",label:e.t("batch.roaming_devices")},{value:"stationary",label:e.t("batch.stationary_devices")}],...a.map(m=>({value:`group:${m.id}`,label:m.name})),{value:"group:custom",label:e.t("common.custom")}],_=y.some(m=>m.value===(e.batchTargetFilter||"all"))&&e.batchTargetFilter||"all",i=e.batchCategoryFilter||"all",w=y.find(m=>m.value===_)?.label||_.replace(/^group:/,""),r=e.groups.matchingBatchDevices(),g=new Set(o.map(m=>m.subentry_id)),I=g.has(e.batchCopySourceSubentryId)?e.batchCopySourceSubentryId:g.has(e.activeSubentryId)?e.activeSubentryId:o[0]?.subentry_id||"",f=e.groups.batchDraftCount,x=e.groups.hasBatchDraft,E=e.groups.previewBatchDetachmentCount(),U=e.can("groups.write"),H=r.length===1?e.t("batch.apply_to_one"):e.t("batch.apply_to_n",{count:K(r.length,e.hass,0)}),P=[{btnKey:"batch.push_dock",labelKey:"card.app_dock",keys:["dock_items"]},{btnKey:"batch.push_pinned",labelKey:"dialogs.pinned_label",keys:["pinned_items","pinned_page_titles"]},{btnKey:"batch.push_clocks",labelKey:"dialogs.world_clocks_label",keys:["world_clocks"]}],G=()=>!o.length||!r.length?l:t`<div class="settings-list">
          <h3 class="subsection-title">${e.t("batch.copy_lists_title")}</h3>
          ${q({forId:"batch-copy-source",label:e.t("batch.template_device"),description:e.t("batch.template_device_desc",{target:w}),control:t`<select
              id="batch-copy-source"
              .value=${S(I)}
              @change=${m=>{e.batchCopySourceSubentryId=m.currentTarget.value,e.host.requestUpdate()}}
            >
              ${o.map(m=>t`<option value=${m.subentry_id} .selected=${S(m.subentry_id===I)}>${m.title}</option>`)}
            </select>`})}
          <div class="input-action-row">
            ${P.map(m=>t`<button
                type="button"
                ?disabled=${!U}
                @click=${()=>{let T=e.t(m.labelKey);if(r.length<=1){e.groups.applyBatchCopyFromDevice(I,m.keys);return}let M=o.find(u=>u.subentry_id===I)?.title||I;e.openConfirm({kind:"batch_copy_list",title:e.t("batch.confirm_push_list_title",{listLabel:T,target:w}),consequence:e.t("batch.confirm_push_list_body",{listLabel:T,device:M}),confirmLabel:e.t("batch.confirm_push_list_confirm"),danger:!1,blastRadiusCount:r.length,onConfirm:async()=>{await e.groups.applyBatchCopyFromDevice(I,m.keys)}})}}
                class="btn btn-secondary btn-compact"
              >
                ${e.t(m.btnKey)}
              </button>`)}
          </div>
        </div>`;return V({id:"card-batch-controls",title:e.t("batch.title"),subtitle:e.t("batch.subtitle"),headerActions:t`${x?t`<span class="chip chip-primary">${e.t("batch.staged_count",{count:K(f,e.hass,0)})}</span>`:l}
      <select
        id="batch-target-filter"
        aria-label=${e.t("batch.target_filter_aria")}
        .value=${S(_)}
        @change=${m=>e.groups.setBatchTargetFilter(m.currentTarget.value||"all")}
      >
        ${y.map(m=>t`<option value=${m.value} .selected=${S(_===m.value)}>${m.label}</option>`)}
      </select>
      <select
        id="batch-cat-filter"
        aria-label=${e.t("batch.category_filter_aria")}
        .value=${S(i)}
        @change=${m=>{e.batchCategoryFilter=m.currentTarget.value||"all",e.host.requestUpdate()}}
      >
        <option value="all" .selected=${S(i==="all")}>${e.t("batch.all_categories")}</option>
        ${ba.map(m=>t`<option value=${m.id} .selected=${S(i===m.id)}>${e.t(m.labelKey)}</option>`)}
      </select>`,contentClass:"stack",body:r.length?t`<div class="help-text">
            ${e.t("batch.target_summary",{count:K(r.length,e.hass,0),names:r.map(m=>m.title).join(", ")})}
          </div>
          ${x&&E>0?t`<div role="status" class="alert alert-warning">
                <div class="alert-body">
                  <span>${E===1?e.t("batch.detachment_note_one"):e.t("batch.detachment_note_many",{count:K(E,e.hass,0)})}</span>
                </div>
              </div>`:l}
          <div id="system-controls-list" class="stack">
            ${i==="all"?ba.map(m=>{let T=h.filter(n=>n.section===m.id),M=T.some(n=>e.groups.filteredControlTargets(n).length>0&&(!(n.pref_key&&n.pref_key in Ne)||ga(e,n,h))),u=m.id==="interface"&&o.length>0&&r.length>0;if(!M&&!u)return l;let R=e.openBatchCategories.has(m.id);return t`<details
                    ?open=${R}
                    @toggle=${n=>{if(n.target!==n.currentTarget)return;let k=n.currentTarget.open;e.openBatchCategories.has(m.id)!==k&&(k?e.openBatchCategories.add(m.id):e.openBatchCategories.delete(m.id),e.host.requestUpdate())}}
                    class="sub-collapsible"
                  >
                    <summary>${e.t(m.labelKey)}</summary>
                    ${R?t`<div class="card-content stack">
                          ${ha(e,T,h)}
                          ${m.id==="interface"?G():l}
                        </div>`:l}
                  </details>`}):(()=>{let m=ha(e,h.filter(M=>M.section===i),h),T=i==="interface"?G():l;return!m.length&&T===l?t`<p class="empty-state">${e.t("batch.empty_category")}</p>`:t`${m}${T}`})()}
          </div>`:t`<p class="empty-state">${_==="all"?e.t("batch.empty_all"):e.t("batch.empty_target",{target:w})}</p>`,footerActions:r.length?t`<button type="button" id="btn-batch-reset" ?disabled=${!x||e.groups.batchBusy} @click=${()=>e.groups.resetBatchDraft()} class="btn btn-secondary">${e.t("batch.reset_staged")}</button>
          <button type="button" id="btn-batch-apply" ?disabled=${!x||e.groups.batchBusy||!U} @click=${()=>e.groups.requestApplyBatchDraft()} class="btn btn-primary">${H}</button>`:l})}var Va=["tap_to_wake","pickup_to_wake","battery_screen_timeout","docked_idle_timeout","battery_hibernate_timeout","screensaver_mode","wake_word_mode","ble_beacon_mode"],Ua=["time_format","clock_face","show_clock_seconds","clock_show_weather","clock_show_alarm","show_utc_clock"],Ga=["music_default_tab","album_art_style","music_overlay_style","music_auto_open","album_sort_order","artist_album_sort_order","podcast_sort_order"],Fa=["camera_framing","camera_carousel_interval","camera_stream_mode","camera_hud_timeout","camera_doorbell_popup"];function $a(e,a,o,h,p,y,_){let i=p.find(w=>w.subentry_id===h)?.title||h;e.openConfirm({kind:"copy_group_baseline",title:e.t("groups.confirm_copy_title",{group:a.name}),consequence:_?e.t("groups.confirm_copy_list_body",{listLabel:_,device:i,group:a.name}):e.t("groups.confirm_copy_body",{group:a.name,device:i}),confirmLabel:e.t("groups.confirm_copy_confirm"),danger:!1,blastRadiusCount:o>0?o:null,onConfirm:async()=>{await e.groups.copyDeviceToGroupBaseline(a.id,h,y)}})}function fa(e,a,o,h){let p=a.id,y=e.openGroupIds.has(p);return t`<details
    ?open=${y}
    @toggle=${_=>{if(_.target!==_.currentTarget)return;let i=_.currentTarget.open;e.openGroupIds.has(p)!==i&&(i?e.openGroupIds.add(p):e.openGroupIds.delete(p),e.host.requestUpdate())}}
    class="sub-collapsible"
  >
    <summary>${e.t("groups.baseline_settings")}</summary>
    ${y?(()=>{let _=oa(a,o),i=a.device_config||{},w=e.can("groups.write"),r=e.groupCopySourceDrafts.get(p)||e.activeSubentryId||h[0]?.subentry_id||"",g=(v,Q=i[v],se,ne=!0)=>je(e,v,{binding:{kind:"group",group:a,caps:_,currentVal:Q,excludeOptions:se,extraGate:ne}}),I=a.include_display?[String(i.wallpaper_source||"").trim(),String(i.screensaver_photo_source||"").trim()].filter(v=>!!v&&!e.photoKnownMetaCache.has(v)):[];I.length>0&&e.ws.hass&&queueMicrotask(()=>{e.entity.resolvePhotoMetaByIds(I)});let f=v=>Nt((Q,se)=>e.t(Q,se),v).map(Q=>({value:String(Q.value),label:Q.label})),x=String(i.screensaver_style??"clock_face"),E=i.home_screen_enabled!==!1,U=i.weather_background!==!1,H=i.activity_card!==!1,P=e.state?.system_config?.remote_groups||[],G=[{value:"area_auto",label:e.t("groups.remote_match_area")},...P.map(v=>({value:`group:${v.id}`,label:e.t("groups.remote_group_prefix",{name:v.name})})),{value:"all",label:e.t("groups.remote_all_system")}],m=e.state?.system_config?.camera_entities||[],T=e.state?.system_config?.camera_configs||{},M=new Map((e.state?.catalog?.cameras||[]).map(v=>[v.id,v])),u=v=>String(T[v]?.label||"").trim()||oe(M.get(v)?.name,v),R=String(i.camera_pinned_entity||"").trim(),n=m.includes(R)?R:"",k=e.entity.getPrefSpec("camera_default_view"),A=k?.options||[],N=typeof i.camera_default_view=="string"&&A.includes(i.camera_default_view)?i.camera_default_view:String(k?.default??A[0]??"grid"),d=N==="pinned"&&!n?"grid":N,L=Array.isArray(i.dock_items)?i.dock_items.length:Lt.length,C=Array.isArray(i.pinned_items)?i.pinned_items.length:0,c=typeof i.world_clocks=="string"?i.world_clocks.trim():"",D=c?c.split(";").filter(Boolean).length:0,z=Array.isArray(i.broadcast_speaker_entities)?i.broadcast_speaker_entities.length:0,J=Array.isArray(i.camera_visible_entities)?i.camera_visible_entities.length:0,ee=v=>K(v,e.hass,0),te=[{descId:`grp-${p}-dock-desc`,label:e.t("card.app_dock"),description:L===1?e.t("groups.dock_baseline_desc_one"):e.t("groups.dock_baseline_desc_many",{count:ee(L)}),buttonLabel:e.t("groups.copy_dock"),keys:["dock_items"]},{descId:`grp-${p}-pinned-desc`,label:e.t("dialogs.pinned_label"),description:C===1?e.t("groups.pinned_baseline_desc_one"):e.t("groups.pinned_baseline_desc_many",{count:ee(C)}),buttonLabel:e.t("groups.copy_pinned"),keys:["pinned_items","pinned_page_titles"]},{descId:`grp-${p}-clocks-desc`,label:e.t("dialogs.world_clocks_label"),description:D===1?e.t("groups.clocks_baseline_desc_one"):e.t("groups.clocks_baseline_desc_many",{count:ee(D)}),buttonLabel:e.t("groups.copy_clocks"),keys:["world_clocks"]},{descId:`grp-${p}-speakers-desc`,label:e.t("dialogs.broadcast_speakers_label"),description:z===0?e.t("groups.speakers_baseline_desc_all"):z===1?e.t("groups.speakers_baseline_desc_one"):e.t("groups.speakers_baseline_desc_many",{count:ee(z)}),buttonLabel:e.t("groups.copy_speakers"),keys:["broadcast_speaker_entities"]},{descId:`grp-${p}-cameras-desc`,label:e.t("dialogs.app_cameras"),description:J===0?e.t("groups.cameras_baseline_desc_all"):J===1?e.t("groups.cameras_baseline_desc_one"):e.t("groups.cameras_baseline_desc_many",{count:ee(J)}),buttonLabel:e.t("groups.copy_cameras"),keys:["camera_visible_entities","camera_carousel_entities","camera_pinned_entity"]}];return t`<div class="card-content stack">
            <div class="settings-list">
              ${pt({descId:`grp-${p}-include-display-desc`,label:e.t("groups.include_display"),description:e.t("groups.include_display_desc"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.include_display"),group:a.name}),disabled:!w,checked:!!a.include_display,onChange:v=>{e.groups.updateGroupScope(p,{include_display:v})}})}
              ${pt({descId:`grp-${p}-include-interface-desc`,label:e.t("groups.include_interface"),description:e.t("groups.include_interface_desc"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.include_interface"),group:a.name}),disabled:!w,checked:!!a.include_interface,onChange:v=>{e.groups.updateGroupScope(p,{include_interface:v})}})}
            </div>

            ${h.length?t`<div class="settings-list">
                  <h4 class="subsection-title">${e.t("groups.copy_from_device")}</h4>
                  ${q({descId:`grp-${p}-copy-source-desc`,label:e.t("groups.source_device"),description:e.t("groups.source_device_desc"),control:t`<select
                        aria-label=${e.t("groups.copy_into_aria",{name:a.name})}
                        ?disabled=${!w}
                        .value=${S(r)}
                        @change=${v=>{e.groupCopySourceDrafts.set(p,v.currentTarget.value),e.host.requestUpdate()}}
                      >
                        ${h.map(v=>t`<option value=${v.subentry_id} .selected=${S(v.subentry_id===r)}>${v.title}</option>`)}
                      </select>
                      <button
                        type="button"
                        ?disabled=${!w}
                        @click=${()=>$a(e,a,o.length,r,h)}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("groups.copy_settings")}
                      </button>`})}
                </div>`:l}

            <details class="sub-collapsible" open>
              <summary>${e.t("groups.section_power_wake")}</summary>
              <div class="card-content settings-list">${Va.map(v=>g(v))}</div>
            </details>

            ${a.include_display?t`<details class="sub-collapsible">
                  <summary>${e.t("groups.section_display")}</summary>
                  <div class="card-content settings-list">
                    ${ut(e,a,"group_wallpaper")}
                    ${Le(e,a,"wallpaper_cycle_minutes",i.wallpaper_cycle_minutes,f(Bt),"0",!0)}
                    ${g("wallpaper_scrim")}
                    ${g("screensaver_style")}
                    ${g("screensaver_clock_face",i.screensaver_clock_face,void 0,x==="clock_face")}
                    ${ca(e,a)}
                    ${x==="photo_frame"?t`${ut(e,a,"group_screensaver")}
                          ${Le(e,a,"screensaver_cycle_minutes",i.screensaver_cycle_minutes,f(Pt),"5",!0)}
                          ${g("screensaver_shuffle",!!i.screensaver_shuffle)}
                          ${g("screensaver_photo_clock")}`:l}
                    ${x==="camera_view"?ra(e,a,_):l}
                    ${g("accent_color")}
                    ${String(i.accent_color||"steel_blue")==="custom"?da(e,a):l}
                    ${g("glass_style")}
                    ${g("va_visual_profile")}
                  </div>
                </details>`:l}

            ${a.include_interface?t`<details class="sub-collapsible">
                  <summary>${e.t("groups.section_interface")}</summary>
                  <div class="card-content settings-list">
                    <h4 class="subsection-title">${e.t("batch.sub_home_screen")}</h4>
                    ${g("home_screen_enabled")}
                    ${g("start_screen",i.start_screen,E?void 0:["home"])}
                    ${g("return_to_home_timeout",i.return_to_home_timeout,void 0,E)}
                    ${E?t`${g("home_show_time")}
                          ${g("home_clock_tap_action",i.home_clock_tap_action,void 0,i.home_show_time!==!1)}
                          ${g("home_show_date")}
                          ${g("home_date_tap_action",i.home_date_tap_action,void 0,i.home_show_date!==!1)}
                          ${g("home_show_weather")}
                          ${g("home_weather_tap_action",i.home_weather_tap_action,void 0,i.home_show_weather!==!1)}
                          ${g("home_show_battery")}
                          ${g("wake_greeting")}
                          ${g("weather_background")}`:l}
                    ${g("weather_app_background")}
                    ${E&&U?t`${g("home_sun")}${g("home_moon")}`:l}
                    ${E?t`${g("activity_card",H)}
                          ${H?we(e,a,"activity_sources",i.activity_sources,Ct,It,0,_):l}`:l}

                    <h4 class="subsection-title">${e.t("batch.sub_clock_time")}</h4>
                    ${Ua.map(v=>g(v))}

                    <h4 class="subsection-title">${e.t("batch.sub_apps_launchers")}</h4>
                    ${we(e,a,"home_categories",i.home_categories,Tt,Rt,1,_)}
                    ${we(e,a,"area_categories",i.area_categories,xt,Mt,1,_)}
                    ${g("nav_bar_overflow")}
                    ${we(e,a,"tools_items",i.tools_items,At,Ot,1,_)}
                    ${we(e,a,"games_items",i.games_items,Et,Dt,1,_)}
                    ${Le(e,a,"device_remote_group",i.device_remote_group,G,"area_auto")}

                    <h4 class="subsection-title">${e.t("batch.sub_calendar")}</h4>
                    ${["calendar_default_tab","calendar_lookahead_days","calendar_week_start"].map(v=>g(v))}

                    <h4 class="subsection-title">${e.t("batch.sub_music")}</h4>
                    ${Ga.map(v=>g(v))}

                    <h4 class="subsection-title">${e.t("batch.sub_cameras")}</h4>
                    ${m.length>0?ge({label:e.tPrefLabel("camera_pinned_entity"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("camera_pinned_entity"),group:a.name}),disabled:!w,value:n,rawOptions:[{value:"",label:e.t("dialogs.camera_pinned_none")},...m.map(v=>({value:v,label:u(v)}))],onChange:v=>{e.groups.updateGroupBaseline(p,v?{camera_pinned_entity:v}:i.camera_default_view==="pinned"?{camera_pinned_entity:"",camera_default_view:"grid"}:{camera_pinned_entity:""})}}):l}
                    ${ge({label:e.tPrefLabel("camera_default_view",k?.label),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("camera_default_view",k?.label),group:a.name}),disabled:!w,value:d,rawOptions:A.map(v=>({value:v,disabled:v==="pinned"&&!n,label:v==="pinned"&&n?e.t("dialogs.camera_default_pinned_option",{camera:u(n)}):e.tPrefOption("camera_default_view",v)})),onChange:v=>{e.groups.updateGroupBaseline(p,{camera_default_view:v})}})}
                    ${Fa.map(v=>g(v))}

                    <h4 class="subsection-title">${e.t("batch.sub_security")}</h4>
                    ${Le(e,a,"security_pin_policy",String(i.security_pin_policy||"auto"),Kt((v,Q)=>e.t(v,Q)).map(v=>({value:v.value,label:e.tPrefOption("security_pin_policy",v.value)||v.label})),"auto")}
                    ${g("settings_access_policy")}

                    ${h.length?t`<h4 class="subsection-title">${e.t("batch.copy_lists_title")}</h4>
                          ${te.map(v=>q({descId:v.descId,label:v.label,description:v.description,control:t`<button
                                type="button"
                                ?disabled=${!w}
                                @click=${()=>$a(e,a,o.length,r,h,v.keys,v.label)}
                                class="btn btn-secondary btn-compact"
                              >
                                ${v.buttonLabel}
                              </button>`}))}`:l}
                  </div>
                </details>`:l}
          </div>`})():l}
  </details>`}function Sa(e){let a=e.state,o=(a?.system_devices||[]).filter(r=>r.kind!=="ble_tag"),h=a?.device_groups||[],p=new Map,y=[];for(let r of o)if(!r.device_group||r.device_group==="custom")y.push(r);else{let g=p.get(r.device_group)||[];g.push(r),p.set(r.device_group,g)}let _=e.fieldErrors["new-group-name"]||"",i=e.can("groups.write"),w=r=>t`<span class="chip ${r?"chip-primary":""}">
      ${r===1?e.t("groups.members_one"):e.t("groups.members_many",{count:K(r,e.hass,0)})}
    </span>`;return t`<section id="view-system_sync">
    <div class="columns">
      <div class="column">
        ${V({id:"card-device-groups",title:e.t("groups.card_title"),subtitle:e.t("groups.card_subtitle"),headerActions:e.newGroupFormOpen?l:t`<button type="button" id="btn-open-create-group" ?disabled=${!i} @click=${()=>e.groups.toggleNewGroupForm(!0)} class="btn btn-secondary btn-compact">${e.t("groups.create_group")}</button>`,contentClass:"stack",body:t`${e.newGroupFormOpen?t`<div id="create-group-form" class="list-block">
                  <div class="list-row-main">
                    <div class="stacked-field">
                      <label for="new-group-name">${e.t("groups.group_name")}</label>
                      <input
                        type="text"
                        id="new-group-name"
                        maxlength=${String(O.device_group_name_max_len)}
                        required
                        aria-invalid=${_?"true":l}
                        aria-describedby=${_?"new-group-name-error":l}
                        placeholder=${e.t("groups.group_name_placeholder")}
                        .value=${Y(e.newGroupName)}
                        @input=${r=>{e.fieldErrors["new-group-name"]&&e.clearFieldError("new-group-name"),e.newGroupName=r.currentTarget.value}}
                      />
                      ${_?t`<span id="new-group-name-error" class="field-error-text">${_}</span>`:l}
                    </div>
                    <div class="stacked-field">
                      <label for="new-group-desc">${e.t("groups.description_optional")}</label>
                      <input
                        type="text"
                        id="new-group-desc"
                        maxlength=${String(O.device_group_desc_max_len)}
                        placeholder=${e.t("groups.description_placeholder")}
                        .value=${Y(e.newGroupDesc)}
                        @input=${r=>{e.newGroupDesc=r.currentTarget.value}}
                      />
                    </div>
                  </div>
                  <div role="group" aria-label=${e.t("groups.card_title")} class="pill-list">
                    <span class="pill ${e.newGroupIncludeDisplay?"enabled":""}">
                      <button type="button" aria-pressed=${e.newGroupIncludeDisplay?"true":"false"} @click=${()=>{e.newGroupIncludeDisplay=!e.newGroupIncludeDisplay,e.host.requestUpdate()}} class="pill-toggle">${e.t("groups.include_display")}</button>
                    </span>
                    <span class="pill ${e.newGroupIncludeInterface?"enabled":""}">
                      <button type="button" aria-pressed=${e.newGroupIncludeInterface?"true":"false"} @click=${()=>{e.newGroupIncludeInterface=!e.newGroupIncludeInterface,e.host.requestUpdate()}} class="pill-toggle">${e.t("groups.include_interface")}</button>
                    </span>
                  </div>
                  <div class="input-action-row">
                    <select
                      id="new-group-source"
                      aria-label=${e.t("groups.copy_from_aria")}
                      .value=${S(e.newGroupSourceSubentryId)}
                      @change=${r=>{e.newGroupSourceSubentryId=r.currentTarget.value}}
                    >
                      <option value="" .selected=${S(!e.newGroupSourceSubentryId)}>${e.t("groups.start_from_defaults")}</option>
                      ${o.map(r=>t`<option value=${r.subentry_id} .selected=${S(r.subentry_id===e.newGroupSourceSubentryId)}>${e.t("groups.copy_from_prefix",{title:r.title})}</option>`)}
                    </select>
                    <button type="button" id="btn-cancel-create-group" @click=${()=>e.groups.toggleNewGroupForm(!1)} class="btn btn-secondary">${e.t("action.cancel")}</button>
                    <button type="button" id="btn-create-device-group" ?disabled=${!i||e.isCommandPending("create_device_group")} @click=${()=>{e.groups.createDeviceGroup()}} class="btn btn-primary">${e.t("groups.create_group")}</button>
                  </div>
                </div>`:l}

            <div id="device-groups-list" class="stack">
              ${h.length?le(h,r=>r.id,r=>{let g=p.get(r.id)||[],I=Gt.has(r.id)||!!r.builtin,f=[r.description||"",g.length?e.t("groups.devices_list_meta",{names:g.map(E=>E.title).join(", ")}):e.t("groups.no_devices_assigned")].filter(Boolean),x=`group-box-${r.id}`;return t`<div id=${x} class="area-presence-box${e.isHandoffTarget(x)?" handoff-active":""}">
                        <div class="area-box-head">
                          <div class="area-box-heading">
                            <h3 class="area-box-title">${r.name}</h3>
                            ${w(g.length)}
                            ${r.include_display?t`<span class="chip">${e.t("groups.scope_display_chip")}</span>`:l}
                            ${r.include_interface?t`<span class="chip">${e.t("groups.scope_interface_chip")}</span>`:l}
                          </div>
                          <div class="area-box-actions">
                            ${g.length?t`<button type="button" aria-label=${e.t("groups.view_devices_aria",{name:r.name})} @click=${()=>e.openDevicesWithCategory(`group:${r.id}`)} class="btn btn-text btn-compact">${e.t("groups.view_devices")}</button>`:l}
                            ${I?t`<button type="button" id="btn-reset-group-${r.id}" ?disabled=${!i} aria-label=${e.t("groups.reset_preset_aria",{name:r.name})} @click=${()=>e.groups.requestResetDeviceGroup(r.id,r.name,g.length)} class="btn btn-text btn-compact">${e.t("groups.reset_preset")}</button>`:ce(e.t("groups.delete_group_aria",{name:r.name}),()=>e.groups.requestDeleteDeviceGroup(r.id,r.name,g.length),!i)}
                          </div>
                        </div>
                        <div class="area-box-meta">${f.join(" \u2022 ")}</div>
                        ${fa(e,r,g,o)}
                      </div>`}):t`<p class="empty-state">${e.t("groups.empty_groups")}</p>`}

              <div id="group-box-custom" class="area-presence-box${e.isHandoffTarget("group-box-custom")?" handoff-active":""}">
                <div class="area-box-head">
                  <div class="area-box-heading">
                    <h3 class="area-box-title">${e.t("groups.custom_summary_title")}</h3>
                    ${w(y.length)}
                  </div>
                  <div class="area-box-actions">
                    ${y.length>0?t`<button type="button" id="btn-view-custom-devices" aria-label=${e.t("groups.view_devices_aria",{name:e.t("common.custom")})} @click=${()=>e.openDevicesWithCategory("group:custom")} class="btn btn-text btn-compact">${e.t("groups.view_devices")}</button>`:l}
                  </div>
                </div>
                <div class="area-box-meta">${e.t("groups.custom_summary_desc")}</div>
              </div>
            </div>`})}
      </div>

      <div class="column">
        ${va(e,h,o,e.groups.getBatchControls())}
      </div>
    </div>
  </section>`}var qa="M4,6H20V16H4M20,18A2,2 0 0,0 22,16V6C22,4.89 21.1,4 20,4H4C2.89,4 2,4.89 2,6V16A2,2 0 0,0 4,18H0V20H24V18H20Z",ja="M12,6.5A2.5,2.5 0 0,1 14.5,9A2.5,2.5 0 0,1 12,11.5A2.5,2.5 0 0,1 9.5,9A2.5,2.5 0 0,1 12,6.5M12,2A7,7 0 0,1 19,9C19,14.25 12,22 12,22C12,22 5,14.25 5,9A7,7 0 0,1 12,2M12,4A5,5 0 0,0 7,9C7,10 7,12 12,18.71C17,12 17,10 17,9A5,5 0 0,0 12,4Z",Wa="M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12C22,10.84 21.79,9.69 21.39,8.61L19.79,10.21C19.93,10.8 20,11.4 20,12A8,8 0 0,1 12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4C12.6,4 13.2,4.07 13.79,4.21L15.4,2.6C14.31,2.21 13.16,2 12,2M19,2A2,2 0 0,0 17,4A2,2 0 0,0 19,6A2,2 0 0,0 21,4A2,2 0 0,0 19,2M12,6A6,6 0 0,0 6,12A6,6 0 0,0 12,18A6,6 0 0,0 18,12H16A4,4 0 0,1 12,16A4,4 0 0,1 8,12A4,4 0 0,1 12,8V6M12,10A2,2 0 0,0 10,12A2,2 0 0,0 12,14A2,2 0 0,0 14,12A2,2 0 0,0 12,10Z",Ya="M17,17H7V7H17M21,11V9H19V7C19,5.89 18.1,5 17,5H15V3H13V5H11V3H9V5H7C5.89,5 5,5.89 5,7V9H3V11H5V13H3V15H5V17A2,2 0 0,0 7,19H9V21H11V19H13V21H15V19H17A2,2 0 0,0 19,17V15H21V13H19V11M15,15H9V9H15V15Z",ze=e=>!e.is_online&&e.kind!=="ble_tag"&&String(e.status_label||"").trim().toLowerCase()==="sleeping",ka=e=>!e.is_online&&e.kind==="ble_tag"&&(e.status_code==="away"||String(e.status_label||"").trim().toLowerCase()==="away"),Ca=e=>!e.is_online&&e.kind==="ble_tag"&&(e.status_code==="scanning"||String(e.status_label||"").trim().toLowerCase()==="scanning"),_t=e=>e.kind!=="ble_tag"&&!!e.has_battery&&!e.is_charging&&e.battery_level!==null&&e.battery_level!==void 0&&Number.isFinite(Number(e.battery_level))&&Number(e.battery_level)<=20,Ye=e=>e.is_online||ze(e),wa=e=>e.is_online?0:ze(e)?1:Ca(e)?2:ka(e)?3:4,za=e=>_t(e)?"status-dot update":e.is_online?"status-dot online":"status-dot";function xa(e){let a=e.state,o=a?.system_devices||[],h=a?.issues||[],p=a?.discovered_latter_devices||[],y=a?.live?.area_presence_grid||[],_=a?.ble_area_signatures||[],i=s=>K(s,e.hass,0),w=o.length,r=o.filter(s=>s.is_online).length,g=o.filter(ze).length,I=o.filter(ka).length,f=o.filter(Ca).length,x=Math.max(0,w-r-g-I-f),E=o.filter(_t).length,U=o.filter(s=>s.kind!=="ble_tag").length,H=o.filter(s=>s.kind==="ble_tag"&&s.ble_category==="phone").length,P=o.filter(s=>s.kind==="ble_tag"&&s.ble_category!=="phone").length,G=o.filter(s=>s.ble_tracked||s.kind==="ble_tag").length,m=o.filter(s=>!!s.assigned_person).length,T=Math.max(o.filter(s=>s.status_code==="update"||s.status_label==="Update available").length,Number(a?.update_check?.available||0)),M=!!(a?.update_check&&a.update_check.checked>0),u=a?.version?`v${String(a.version).replace(/^v/i,"")}`:e.t("common.unknown"),R=Number(a?.ble_proxy_count??0),n=h.some(s=>s.severity==="error"||s.severity==="critical"),k="chip",A="status-dot",N=e.t("sys_overview.no_devices");h.length>0?(k=n?"chip chip-error":"chip chip-warning",A="status-dot update",N=h.length===1?e.t("sys_overview.issues_one"):e.t("sys_overview.issues_many",{count:i(h.length)})):w>0&&T>0?(k="chip chip-warning",A="status-dot update",N=T===1?e.t("sys_overview.updates_one"):e.t("sys_overview.updates_many",{count:i(T)})):w>0&&x===w?N=e.t("status.offline"):w>0&&x>0?(k="chip chip-warning",A="status-dot update",N=e.t("sys_overview.offline_count",{count:i(x)})):w>0&&E>0?(k="chip chip-warning",A="status-dot update",N=e.t("sys_overview.low_battery_count",{count:i(E)})):w>0&&(k="chip chip-success",A="status-dot online",N=e.t(r===w?"sys_overview.all_online":"sys_overview.healthy"));let L=`--signal-pct:${w>0?Math.round(r/w*100):0}%`,C=[];if(w===0)C.push(e.t("sys_overview.ready_to_onboard"));else{let s=x>0||g>0||I>0||f>0;x>0&&C.push(e.t("sys_overview.offline_count",{count:i(x)})),E>0&&C.push(e.t("sys_overview.low_battery_count",{count:i(E)})),g>0&&C.push(e.t("sys_overview.sleeping_count",{count:i(g)})),I>0&&C.push(e.t("sys_overview.away_count",{count:i(I)})),f>0&&C.push(e.t("sys_overview.scanning_count",{count:i(f)})),s||(C.push(U===1?e.t("sys_overview.displays_one"):e.t("sys_overview.displays_many",{count:i(U)})),H>0&&C.push(H===1?e.t("sys_overview.phones_one"):e.t("sys_overview.phones_many",{count:i(H)})),P>0&&C.push(P===1?e.t("sys_overview.ble_tags_one"):e.t("sys_overview.ble_tags_many",{count:i(P)})))}let c=new Map(_.filter(s=>s.area_id).map(s=>[s.area_id,s])),D=new Map(y.filter(s=>s.area_id).map(s=>[s.area_id,s])),z=new Map((a?.catalog?.persons||[]).filter(s=>s.id).map(s=>[s.id,s.name||s.id])),J=new Map((a?.catalog?.areas||[]).filter(s=>s.id).map(s=>[s.id,s.name])),ee=new Map,te=new Map;for(let s of o){if(!s.area_id)continue;let B=s.has_assigned_area?ee:Ye(s)?te:null;if(B){let ae=B.get(s.area_id)||[];ae.push(s),B.set(s.area_id,ae)}}let v=new Set,Q=[];for(let s of[...y.map(B=>B.area_id),..._.map(B=>B.area_id),...J.keys()])s&&!v.has(s)&&(v.add(s),Q.push(s));let se=Q.map(s=>{let B=D.get(s),ae=c.get(s);return{areaId:s,areaName:B?.area_name||ae?.area_name||J.get(s)||s,isOccupied:!!B?.is_occupied,occupants:B?.occupant_names||[],stationedDevices:ee.get(s)||[],roamingDevicesHere:te.get(s)||[],activeSensorCount:(B?.active_sensors||[]).length}}),ne=se.length,b=se.filter(s=>s.isOccupied).toSorted((s,B)=>ye(s.areaName,B.areaName,e.hass)),F=se.filter(s=>!s.isOccupied).toSorted((s,B)=>s.stationedDevices.length>0!=B.stationedDevices.length>0?s.stationedDevices.length>0?-1:1:ye(s.areaName,B.areaName,e.hass)),$=o.filter(s=>!s.has_assigned_area&&(s.is_roaming||s.kind==="ble_tag")).toSorted((s,B)=>wa(s)-wa(B)||ye(s.title||"",B.title||"",e.hass)),j=$.filter(Ye).length,ve=$.length>6,Qe=ve?$.filter(Ye):$,$e=ve?$.filter(s=>!Ye(s)):[],me=p.slice(0,3).map(s=>s.title||s.node_name).join(", ")+(p.length>3?"\u2026":""),Ie=s=>{let B=[],ae=new Set;for(let ie of[...s.occupants,...s.roamingDevicesHere.map(X=>X.title)]){let X=ie.trim();X&&!ae.has(X.toLowerCase())&&(ae.add(X.toLowerCase()),B.push(X))}!B.length&&s.activeSensorCount>0&&B.push(s.activeSensorCount===1?e.t("sys_overview.active_sensors_one"):e.t("sys_overview.active_sensors_many",{count:i(s.activeSensorCount)})),B.length||B.push(e.t("sys_overview.occupied"));let pe=[...s.roamingDevicesHere,...s.stationedDevices];return t`<details id=${`overview-area-${s.areaId}`} class="overview-box">
      <summary>
        <span class="overview-box-head">
          <span class="overview-box-title"><span class="status-dot online" aria-hidden="true"></span><span>${s.areaName}</span></span>
          <span class="overview-box-end"><span class="overview-box-summary">${B.join(" \u2022 ")}</span><span class="overview-box-chevron" aria-hidden="true">▾</span></span>
        </span>
      </summary>
      <div class="overview-box-body">
        <div class="kv-list">
          ${s.occupants.length>0?t`<div class="kv-row"><span class="kv-label">${e.t("sys_overview.people_label")}</span><span class="kv-value">${s.occupants.join(", ")}</span></div>`:l}
          ${pe.length>0?t`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.devices_here_label")}</span>
                <span class="overview-box-links">
                  ${pe.map(ie=>t`<button type="button" @click=${()=>{e.switchSystemDevice(ie.subentry_id)}} class="btn btn-text btn-compact">${ie.title}</button>`)}
                </span>
              </div>`:l}
          ${s.activeSensorCount>0?t`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.sensors_label")}</span>
                <span class="kv-value">${s.activeSensorCount===1?e.t("sys_overview.active_sensors_one"):e.t("sys_overview.active_sensors_many",{count:i(s.activeSensorCount)})}</span>
              </div>`:l}
        </div>
        <div class="overview-box-actions">
          <button type="button" @click=${()=>e.openSystemSection("area_tracking",`area-box-${s.areaId}`)} class="btn btn-text btn-compact">${e.t("sys_overview.open_in_areas")}</button>
        </div>
      </div>
    </details>`},Me=s=>{let B=s.active_area_name||(s.area_id?s.area_label:""),ae=s.status_label||e.t(s.is_online?"status.online":"status.offline"),pe=s.is_online&&B?B:ze(s)&&B?`${B} \u2022 ${e.t("status.sleeping")}`:ae,ie=s.assigned_person?z.get(s.assigned_person)||s.assigned_person:"",X=[];return s.has_battery&&s.battery_level!==null&&s.battery_level!==void 0&&Number.isFinite(Number(s.battery_level))&&(X.push(Ve(Number(s.battery_level),e.hass)),s.is_charging?X.push(e.t("status.charging")):_t(s)&&X.push(e.t("sys_overview.low_battery_tag"))),t`<details id=${`overview-roaming-${s.subentry_id}`} class="overview-box">
      <summary>
        <span class="overview-box-head">
          <span class="overview-box-title"><span class=${za(s)} aria-hidden="true"></span><span>${s.title}</span></span>
          <span class="overview-box-end"><span class="overview-box-summary">${pe}</span><span class="overview-box-chevron" aria-hidden="true">▾</span></span>
        </span>
      </summary>
      <div class="overview-box-body">
        <div class="kv-list">
          <div class="kv-row"><span class="kv-label">${e.t("devices.col_status")}</span><span class="kv-value">${ae}</span></div>
          <div class="kv-row"><span class="kv-label">${e.t("devices.col_area")}</span><span class="kv-value">${B||e.t("common.unknown")}</span></div>
          ${ie?t`<div class="kv-row"><span class="kv-label">${e.t("sys_overview.person_label")}</span><span class="kv-value">${ie}</span></div>`:l}
          ${X.length>0?t`<div class="kv-row"><span class="kv-label">${e.t("sys_overview.battery_label")}</span><span class="kv-value">${X.join(" \u2022 ")}</span></div>`:l}
          ${s.model_label?t`<div class="kv-row"><span class="kv-label">${e.t("devices.col_model")}</span><span class="kv-value">${s.model_label}</span></div>`:l}
        </div>
        <div class="overview-box-actions">
          <button type="button" @click=${()=>{e.switchSystemDevice(s.subentry_id)}} class="btn btn-secondary btn-compact">${e.t("sys_overview.open_device")}</button>
        </div>
      </div>
    </details>`};return t`<section id="view-system_overview" class="stack">
    ${h.length?t`<div id="sys-issues-banner" role="region" aria-labelledby="sys-issues-heading" class="alert ${n?"alert-error":"alert-warning"}">
          <div class="alert-body">
            <h2 id="sys-issues-heading" class="row-label">${e.t("status.needs_attention")}</h2>
            <ul class="alert-list">
              ${h.map(s=>t`<li>
                  <strong>${s.device_title||e.t("shell.title")}:</strong> ${jt(s,e.hass)}
                  ${s.subentry_id?t`<button type="button" @click=${()=>{e.switchSystemDevice(String(s.subentry_id))}} class="btn btn-text btn-compact">${e.t("sys_overview.open_device")}</button>`:l}
                </li>`)}
            </ul>
          </div>
          <button type="button" @click=${()=>e.openHaPage("/config/repairs")} class="btn btn-secondary btn-compact">${e.t("action.open_repairs")}</button>
        </div>`:l}

    ${p.length?t`<div id="sys-discovered-banner" class="alert">
          <div class="alert-body">
            <strong>${e.t("sys_overview.discovered_banner_title")}</strong>
            <p class="row-description">
              ${p.length===1?e.t("sys_overview.discovered_banner_one",{names:me}):e.t("sys_overview.discovered_banner_many",{count:i(p.length),names:me})}
            </p>
          </div>
          <button type="button" @click=${()=>e.openDiscoveredDevices("card-discovered-latter")} class="btn btn-secondary btn-compact">${e.t("sys_overview.open_discovered")}</button>
        </div>`:l}

    ${V({id:"card-system-status",title:e.t("card.status"),headerActions:t`<button type="button" @click=${()=>e.openHaPage("/config/repairs")} class="btn btn-text btn-compact">${e.t("action.open_repairs")}</button>
        <button type="button" ?disabled=${!e.can("devices.operate")||e.isCommandPending("check_system_updates")} @click=${()=>{e.tools.checkSystemUpdates()}} class="btn btn-text btn-compact">${e.t("sys_overview.check_fw_updates")}</button>
        <span id="sys-status-chip" class=${k}><span class=${A} aria-hidden="true"></span>${N}</span>`,contentClass:"stack",body:t`<div class="status-tiles">
        <button type="button" id="sys-tile-devices" @click=${()=>e.openDevicesWithCategory("all")} class="status-tile">
          <span class="status-tile-head">${he(qa)}<span>${e.t("sys_overview.tile_devices")}</span></span>
          <strong class="status-tile-value">
            ${w>0?e.t("sys_overview.online_ratio",{online:i(r),total:i(w)}):e.t("sys_overview.zero_devices")}
          </strong>
          <span class="status-tile-meta">${C.join(" \u2022 ")}</span>
          ${w>0?t`<span class="signal-track" aria-hidden="true"><span class="signal-fill${x>0&&r===0?" low":""}" style=${L}></span></span>`:l}
        </button>

        <button type="button" id="sys-tile-areas" @click=${()=>e.openSystemSection("area_tracking")} class="status-tile">
          <span class="status-tile-head">${he(ja)}<span>${e.t("sys_overview.tile_areas")}</span></span>
          <strong class="status-tile-value">${ne>0?e.t("sys_overview.occupied_count",{count:i(b.length)}):e.t("common.unknown")}</strong>
          <span class="status-tile-meta">
            ${ne>0?e.t("sys_overview.areas_proxies_meta",{areas:ne===1?e.t("sys_overview.areas_one"):e.t("sys_overview.areas_many",{count:i(ne)}),proxies:R===1?e.t("sys_overview.proxies_one"):e.t("sys_overview.proxies_many",{count:i(R)})}):e.t("sys_overview.no_areas")}
          </span>
        </button>

        <button
          type="button"
          id="sys-tile-roaming"
          @click=${()=>e.openDevicesWithCategory(m>0?"assigned_person":G>0?"ble_tracked":"roaming")}
          class="status-tile"
        >
          <span class="status-tile-head">${he(Wa)}<span>${e.t("sys_overview.tile_people_roaming")}</span></span>
          <strong class="status-tile-value">
            ${m===1?e.t("sys_overview.people_assigned_one"):e.t("sys_overview.people_assigned_many",{count:i(m)})}
          </strong>
          <span class="status-tile-meta">${e.t("sys_overview.ble_tracked_meta",{count:i(G)})}</span>
        </button>

        <button
          type="button"
          id="sys-tile-release"
          @click=${()=>T>0?e.openDevicesWithCategory("updates"):e.openSystemSection("system_tools","card-support-diagnostics")}
          class="status-tile"
        >
          <span class="status-tile-head">${he(Ya)}<span>${e.t("sys_overview.tile_release")}</span></span>
          <strong class="status-tile-value">${u}</strong>
          <span class="status-tile-meta">
            ${T>0?T===1?e.t("sys_overview.fw_updates_one"):e.t("sys_overview.fw_updates_many",{count:i(T)}):e.t(M?"status.up_to_date":"sys_overview.release_not_checked")}
          </span>
        </button>
      </div>`})}

    <div class="columns">
      <div class="column">
        ${V({id:"card-occupied-areas",title:e.t("card.occupied_areas"),contentClass:"stack",body:t`${b.length>0?b.map(Ie):ne>0?t`<p class="empty-state">${e.t("sys_overview.all_areas_clear")}</p>`:t`<div class="stack">
                    <p class="empty-state">${e.t("sys_overview.empty_deployment")}</p>
                    <div class="input-action-row">
                      <button type="button" @click=${()=>e.openDiscoveredDevices()} class="btn btn-secondary btn-compact">${e.t("devices.open_discovered")}</button>
                      <button type="button" @click=${()=>e.openSystemSection("area_tracking")} class="btn btn-text btn-compact">${e.t("view.area_tracking")}</button>
                    </div>
                  </div>`}
            ${F.length>0?t`<details id="overview-clear-areas-drawer" class="sub-collapsible">
                  <summary>${e.t("sys_overview.clear_areas_drawer",{count:i(F.length)})}</summary>
                  <div class="card-content kv-list">
                    ${F.map(s=>t`<div class="kv-row">
                        <span class="kv-label">${s.areaName}</span>
                        ${s.stationedDevices.length>0?t`<span class="overview-box-links">
                              ${s.stationedDevices.map(B=>t`<button type="button" @click=${()=>{e.switchSystemDevice(B.subentry_id)}} class="btn btn-text btn-compact">${B.title}</button>`)}
                            </span>`:t`<span class="kv-value">${e.t("sys_overview.area_clear")}</span>`}
                      </div>`)}
                  </div>
                </details>`:l}`})}
      </div>

      <div class="column">
        ${V({id:"card-roaming-devices",title:e.t("card.roaming_devices"),headerActions:$.length>0?t`<span class="chip ${j>0?"chip-primary":""}">
                  ${e.t("sys_overview.roaming_home_ratio",{home:i(j),total:i($.length)})}
                </span>`:l,contentClass:"stack",body:t`${$.length>0?t`${Qe.map(Me)}
                  ${$e.length>0?t`<details id="overview-roaming-away-drawer" class="sub-collapsible">
                        <summary>${e.t("sys_overview.roaming_away_drawer",{count:i($e.length)})}</summary>
                        <div class="card-content stack">${$e.map(Me)}</div>
                      </details>`:l}`:t`<div class="stack">
                  <p class="empty-state">${e.t("sys_overview.no_roaming_devices")}</p>
                  <div class="input-action-row">
                    <button type="button" @click=${()=>e.tools.openAddBleModal()} class="btn btn-secondary btn-compact">${e.t("action.add_ble_tag")}</button>
                    <button type="button" @click=${()=>e.openDiscoveredDevices()} class="btn btn-text btn-compact">${e.t("devices.open_discovered")}</button>
                  </div>
                </div>`}`})}
      </div>
    </div>
  </section>`}var Za="M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z",Qa="M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",Xa=120,Ze=new WeakMap;function Ja(e){let a=Ze.get(e);a&&(a.timer!==null&&clearTimeout(a.timer),a.timer=null,a.committedQuery=e.photosSearch),e.cancelTransientTimer("photos_search")}function en(e,a){let o=Ze.get(e);o||(o={timer:null,committedQuery:e.photosSearch},Ze.set(e,o)),e.photosSearch=a,e.photosPage=1,e.cancelTransientTimer("photos_search"),o.timer!==null&&clearTimeout(o.timer),o.timer=setTimeout(()=>{o.timer=null,o.committedQuery=e.photosSearch,e.cancelTransientTimer("photos_search"),e.host.isConnected!==!1&&e.entity.loadPhotosPage(!0)},Xa),e.registerTransientTimer("photos_search",()=>Ja(e))}function Ta(e){let a=e.state,o=a?.photo_collections||[],h=new Map(o.map(u=>[u.id,u.name])),y=new Set([xe,Pe,He,Ke]).has(e.photosFilterCollection)||o.some(u=>u.id===e.photosFilterCollection)?e.photosFilterCollection:xe,_=Ze.get(e),i=_&&_.timer!==null?_.committedQuery:e.photosSearch;_&&_.timer===null&&(_.committedQuery=e.photosSearch);let w=`${y}|${i.trim()}|${Math.max(1,e.photosPage||1)}|${a?.wallpaper_token??0}`;e.ws.hass&&!e.photosPageLoading&&!e.photosPageError&&e.photosPageQueryKey!==w&&(!_||_.timer===null)&&queueMicrotask(()=>{e.currentScope==="system"&&e.currentViewId==="photos"&&e.entity.loadPhotosPage()});let r=e.photosPageData,g=r?.counts||a?.photo_library_counts||{},I=r?.items||[],f=r?.total??I.length,x=Math.max(1,r?.total_pages??Math.ceil(f/Be)),E=Math.min(Math.max(1,r?.page??(e.photosPage||1)),x),U=(E-1)*Be,H=u=>K(u,e.hass,0),P=e.photosSelectedIds.size,G=0;for(let u of e.photosSelectedIds){let R=e.photoKnownMetaCache.get(u);(R?dt(R):u.startsWith("photo:"))&&(G+=1)}let m=u=>{e.photosFilterCollection=u,e.photosPage=1,e.entity.loadPhotosPage(!0)},T=[{id:xe,label:e.t("photos.filter_all"),count:Number(g[xe]??0)},{id:Pe,label:e.t("photos.filter_defaults"),count:Number(g[Pe]??0)},{id:He,label:e.t("photos.filter_my_photos"),count:Number(g[He]??0)},{id:Ke,label:e.t("photos.filter_uncategorized"),count:Number(g[Ke]??0)}],M=e.can("photos.write");return t`<section id="view-photos" class="stack">
    ${V({id:"card-photo-library",handoffActive:e.isHandoffTarget("card-photo-library"),title:e.t("card.photo_library"),subtitle:e.t("photos.subtitle"),headerActions:t`<button type="button" id="btn-photos-upload" ?disabled=${!M} @click=${()=>e.entity.openPhotoUploadModal()} class="btn ${e.photosNewCollectionOpen?"btn-secondary":"btn-primary"} btn-compact">${e.t("photos.upload_btn")}</button>
        <button type="button" id="btn-photos-import-media" ?disabled=${!M} @click=${()=>e.entity.openMediaImportModal()} class="btn btn-secondary btn-compact">${e.t("photos.import_media_btn")}</button>
        <button
          type="button"
          id="btn-photos-new-collection"
          ?disabled=${!M}
          aria-expanded=${String(e.photosNewCollectionOpen)}
          aria-controls="photos-new-collection-bar"
          @click=${()=>{e.photosNewCollectionOpen=!e.photosNewCollectionOpen,e.photosNewCollectionOpen||(e.photosNewCollectionName=""),e.host.requestUpdate()}}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("photos.new_collection_btn")}
        </button>`,contentClass:"stack",body:t`${e.photosNewCollectionOpen?t`<div id="photos-new-collection-bar" class="input-action-row">
              <input
                type="text"
                id="input-new-collection-name"
                maxlength=${String(O.photo_collection_name_max_len)}
                aria-label=${e.t("photos.new_collection_btn")}
                placeholder=${e.t("photos.new_collection_placeholder")}
                .value=${Y(e.photosNewCollectionName)}
                @input=${u=>{e.photosNewCollectionName=u.currentTarget.value}}
                @keydown=${u=>{ct(u)?(u.preventDefault(),e.entity.createPhotoCollection(e.photosNewCollectionName)):u.key==="Escape"&&(e.photosNewCollectionOpen=!1,e.photosNewCollectionName="",e.host.requestUpdate())}}
              />
              <button type="button" id="btn-create-collection-submit" ?disabled=${e.isCommandPending("create_photo_collection")} @click=${()=>{e.entity.createPhotoCollection(e.photosNewCollectionName)}} class="btn btn-primary btn-compact">${e.t("photos.create_collection")}</button>
              <button type="button" @click=${()=>{e.photosNewCollectionOpen=!1,e.photosNewCollectionName="",e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("action.cancel")}</button>
            </div>`:l}

        <div id="photos-collection-strip" class="collection-strip" role="group" aria-label=${e.t("photo_edit.collections_label")}>
          ${T.map(u=>{let R=y===u.id;return t`<div class="collection-chip-wrap ${R?"active":""}">
              <button type="button" data-collection-filter=${u.id} aria-pressed=${R?"true":"false"} @click=${()=>m(u.id)} class="collection-chip-btn">
                <span>${u.label}</span><span>(${H(u.count)})</span>
              </button>
            </div>`})}

          ${o.map(u=>{let R=y===u.id;return e.photosRenamingCollectionId===u.id?t`<div class="input-action-row">
                <input
                  type="text"
                  id="input-rename-collection"
                  maxlength=${String(O.photo_collection_name_max_len)}
                  aria-label=${e.t("photos.rename_collection_aria",{name:u.name})}
                  placeholder=${e.t("photos.rename_collection_placeholder")}
                  .value=${Y(e.photosRenamingCollectionName)}
                  @input=${n=>{e.photosRenamingCollectionName=n.currentTarget.value}}
                  @keydown=${n=>{ct(n)?(n.preventDefault(),e.entity.renamePhotoCollection(u.id,e.photosRenamingCollectionName)):n.key==="Escape"&&(e.photosRenamingCollectionId="",e.photosRenamingCollectionName="",e.host.requestUpdate())}}
                />
                <button type="button" ?disabled=${e.isCommandPending(`rename_photo_collection:${u.id}`)} @click=${()=>{e.entity.renamePhotoCollection(u.id,e.photosRenamingCollectionName)}} class="btn btn-secondary btn-compact">${e.t("action.save")}</button>
                <button type="button" @click=${()=>{e.photosRenamingCollectionId="",e.photosRenamingCollectionName="",e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("action.cancel")}</button>
              </div>`:t`<div class="collection-chip-wrap ${R?"active":""}">
              <button type="button" data-collection-filter=${u.id} aria-pressed=${R?"true":"false"} @click=${()=>m(u.id)} class="collection-chip-btn">
                <span>${u.name}</span><span>(${H(u.count)})</span>
              </button>
              <button
                type="button"
                ?disabled=${!M}
                aria-label=${e.t("photos.rename_collection_aria",{name:u.name})}
                @click=${()=>{e.photosRenamingCollectionId=u.id,e.photosRenamingCollectionName=u.name,e.host.requestUpdate()}}
                class="collection-chip-action"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d=${Za} /></svg>
              </button>
              <button
                type="button"
                aria-label=${e.t("photos.delete_collection_aria",{name:u.name})}
                ?disabled=${!M||e.isCommandPending(`delete_photo_collection:${u.id}`)}
                @click=${()=>e.entity.requestDeletePhotoCollection(u.id,u.name)}
                class="collection-chip-action"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d=${Qa} /></svg>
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
              .value=${Y(e.photosSearch)}
              @input=${u=>en(e,u.currentTarget.value)}
              class="photo-search-input"
            />
          </search>
          <div class="photo-toolbar-end">
            <button
              type="button"
              id="btn-photos-toggle-select"
              ?disabled=${!M}
              aria-pressed=${String(e.photosSelectMode)}
              @click=${()=>{e.photosSelectMode=!e.photosSelectMode,e.photosSelectMode||e.photosSelectedIds.clear(),e.host.requestUpdate()}}
              class="btn btn-secondary btn-compact"
            >
              ${e.t(e.photosSelectMode?"photos.done_selecting_btn":"photos.select_mode_btn")}
            </button>
          </div>
        </div>

        ${e.photosSelectMode?t`<div id="photos-bulk-bar" class="photo-bulk-bar">
              <div class="photo-toolbar-start">
                <span class="chip chip-primary">
                  ${P===1?e.t("photos.selected_count_one"):e.t("photos.selected_count_many",{count:H(P)})}
                </span>
                <button type="button" id="btn-photos-select-page" @click=${()=>{for(let u of I)e.photosSelectedIds.add(u.id);e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("photos.select_all_page")}</button>
                ${P>0?t`<button type="button" id="btn-photos-clear-selection" @click=${()=>{e.photosSelectedIds.clear(),e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("photos.clear_selection")}</button>`:l}
              </div>
              <div class="photo-toolbar-end">
                ${o.length>0?t`<select
                        id="select-bulk-collection"
                        aria-label=${e.t("photos.bulk_collection_aria")}
                        .value=${S(e.photosBulkTargetCollectionId)}
                        @change=${u=>{e.photosBulkTargetCollectionId=u.currentTarget.value,e.host.requestUpdate()}}
                      >
                        <option value="" .selected=${S(!e.photosBulkTargetCollectionId)}>${e.t("photos.bulk_choose_collection")}</option>
                        ${o.map(u=>t`<option value=${u.id} .selected=${S(e.photosBulkTargetCollectionId===u.id)}>${u.name}</option>`)}
                      </select>
                      <button type="button" id="btn-bulk-add-collection" ?disabled=${P===0||!e.photosBulkTargetCollectionId||e.isCommandPending("bulk_update_photos")} @click=${()=>{e.entity.bulkUpdatePhotos({addCollection:e.photosBulkTargetCollectionId})}} class="btn btn-secondary btn-compact">${e.t("photos.bulk_add_to_collection")}</button>
                      <button type="button" id="btn-bulk-remove-collection" ?disabled=${P===0||!e.photosBulkTargetCollectionId||e.isCommandPending("bulk_update_photos")} @click=${()=>{e.entity.bulkUpdatePhotos({removeCollection:e.photosBulkTargetCollectionId})}} class="btn btn-secondary btn-compact">${e.t("photos.bulk_remove_from_collection")}</button>`:l}
                <button
                  type="button"
                  id="btn-bulk-delete-photos"
                  ?disabled=${G===0}
                  aria-describedby=${P>0&&G===0?"photos-delete-defaults-hint":l}
                  @click=${()=>e.entity.requestBulkDeletePhotos()}
                  class="btn btn-danger btn-compact"
                >
                  ${e.t("photos.bulk_delete_btn")}
                </button>
              </div>
              ${P>0&&G===0?t`<span id="photos-delete-defaults-hint" class="row-description">${e.t("photos.delete_defaults_hint")}</span>`:l}
            </div>`:l}

        ${e.photosPageError?t`<div role="alert" class="alert alert-error">
              <div class="alert-body"><span>${e.photosPageError}</span></div>
              <button type="button" @click=${()=>{e.entity.loadPhotosPage(!0)}} class="btn btn-secondary btn-compact">${e.t("shell.retry")}</button>
            </div>`:l}

        <div id="photos-grid" class="photo-grid">
          ${e.photosPageLoading&&I.length===0?t`<p class="loading-state">${e.t("shell.loading")}</p>`:I.length===0?t`<p class="empty-state">${e.t("photos.empty_library")}</p>`:le(I,u=>u.id,u=>{let R=e.photosSelectedIds.has(u.id),n=Xt(u),k=dt(u),A=(u.collections||[]).map(L=>h.get(L)).filter(L=>!!L),N=n?e.t("photos.badge_dynamic"):k?u.source_kind==="media_import"?e.t("photos.badge_media"):"":e.t("photos.badge_default"),d=e.t(e.photosSelectMode?"photos.select_photo_aria":"photos.edit_photo_aria",{name:u.name||u.id});return t`<div data-photo-id=${u.id} class="photo-tile ${R?"selected":""}">
                      <button
                        type="button"
                        aria-label=${N?`${d}, ${N}`:d}
                        aria-pressed=${e.photosSelectMode?R?"true":"false":l}
                        @click=${()=>{if(!e.photosSelectMode){e.entity.openPhotoEditModal(u);return}e.photosSelectedIds.has(u.id)?e.photosSelectedIds.delete(u.id):e.photosSelectedIds.add(u.id),e.host.requestUpdate()}}
                        class="photo-tile-thumb-btn"
                      >
                        ${e.photosSelectMode?t`<span class="photo-tile-check-badge" aria-hidden="true">${R?"\u2713":""}</span>`:l}
                        ${u.thumb_url?t`<img src=${u.thumb_url} alt="" loading="lazy" decoding="async" width="180" height="180" class="photo-tile-img" />`:l}
                        ${N?t`<span class="photo-tile-badge">${N}</span>`:l}
                      </button>
                      <div class="photo-tile-meta">
                        <span class="photo-tile-name">${u.name||u.id}</span>
                        ${A.length>0?t`<div class="photo-tile-sub">
                              ${A.slice(0,2).map(L=>t`<span class="chip">${L}</span>`)}
                              ${A.length>2?t`<span class="chip">+${A.length-2}</span>`:l}
                            </div>`:l}
                      </div>
                    </div>`})}
        </div>

        ${f>Be?t`<nav aria-label=${e.t("common.pagination_nav_aria")} class="photo-pagination">
              <span class="row-description">
                ${e.t("photos.page_status",{start:H(U+1),end:H(Math.min(U+I.length,f)),total:H(f)})}
              </span>
              <div class="photo-toolbar-end">
                <button type="button" id="btn-photos-prev-page" ?disabled=${E<=1||e.photosPageLoading} @click=${()=>{e.photosPage=Math.max(1,E-1),e.entity.loadPhotosPage(!0)}} class="btn btn-secondary btn-compact">${e.t("photos.prev_page")}</button>
                <button type="button" id="btn-photos-next-page" ?disabled=${E>=x||e.photosPageLoading} @click=${()=>{e.photosPage=Math.min(x,E+1),e.entity.loadPhotosPage(!0)}} class="btn btn-secondary btn-compact">${e.t("photos.next_page")}</button>
              </div>
            </nav>`:l}`})}
  </section>`}var tn={},mt=Vt(class extends Ut{constructor(){super(...arguments),this.ot=tn}render(e,a){return a()}update(e,[a,o]){if(Array.isArray(a)){if(Array.isArray(this.ot)&&this.ot.length===a.length&&a.every((h,p)=>h===this.ot[p]))return lt}else if(this.ot===a)return lt;return this.ot=Array.isArray(a)?Array.from(a):a,this.render(a,o)}});var de=3.28084;function an(e,a,o){let h=a?.title||e.t("presence_sys.this_device"),p=w=>({message:w,isWarning:!0});if(!e.bleLiveStreamActive)return{message:e.t("presence_sys.quiet_stream_paused",{device:h}),isWarning:!1};if(o<=0)return p(e.t("presence_sys.quiet_no_proxies"));if(a?.kind==="ble_tag"){let w=String(a.ble_transmitter_state||"").trim();return w&&w.toLowerCase()!=="transmitting"?p(e.t("presence_sys.quiet_companion_off",{device:h,state:w})):a.ble_transmitter_low_power?p(e.t("presence_sys.quiet_companion_low_power",{device:h})):p(e.t(a.ble_category==="phone"?"presence_sys.quiet_phone_general":"presence_sys.quiet_tag_general",{device:h}))}if(a&&a.is_online===!1)return p(e.t(a.status_label==="Sleeping"?"presence_sys.quiet_sleeping":"presence_sys.quiet_offline",{device:h}));let y=String(a?.ble_beacon_mode||"").trim(),_=!!(a?.has_battery&&a.is_roaming),i=!!(a&&(a.is_usb_connected||a.is_charging));return i&&_&&y!=="always"?p(e.t("presence_sys.quiet_plugged_in",{device:h,mode:e.tPrefOption("ble_beacon_mode",y||"handheld_only")})):!i&&_&&a?.display_power_state===2&&(y==="handheld_only"||y==="handheld_screen_off")?p(e.t(y==="handheld_only"?"presence_sys.quiet_screen_off_handheld":"presence_sys.quiet_screen_off_burst",{device:h,mode:e.tPrefOption("ble_beacon_mode",y)})):p(e.t(_&&y!=="always"?"presence_sys.quiet_roaming_general":"presence_sys.quiet_always_on_general",{device:h}))}function bt(e,a){let o=new Set(a.areaChoices.map(r=>r.entity_id)),h=a.systemChoices.filter(r=>r.entity_id&&!o.has(r.entity_id)),p=[...a.areaChoices,...h],y=new Map;for(let r of p){let g=String(r.name||"").trim();g&&y.set(g,(y.get(g)||0)+1)}let _=(r,g)=>{let I=String(r.name||r.entity_id),f=g&&r.area_name?`${r.area_name} \u2014 `:"",x=(y.get(I.trim())||0)>1?` (${r.entity_id})`:"",E=r.available===!1?` (${e.t("presence_sys.ambient_sensor_unavailable")})`:r.reading?` (${r.reading})`:"";return`${f}${I}${x}${E}`},i=a.currentVal,w=i!=="auto"&&i!=="average"&&i!=="disabled"&&!p.some(r=>r.entity_id===i);return q({descId:a.descId,label:a.label,description:a.description,control:t`<select
      id=${a.id||l}
      aria-label=${a.ariaLabel}
      .value=${S(i)}
      @change=${r=>a.onChange(r.currentTarget.value)}
    >
      <option value="auto" .selected=${S(i==="auto")}>${a.autoLabel}</option>
      ${a.averageLabel?t`<option value="average" .selected=${S(i==="average")}>${a.averageLabel}</option>`:l}
      ${a.areaChoices.length>0?t`<optgroup label=${e.t("presence_sys.ambient_group_area")}>
            ${a.areaChoices.map(r=>t`<option value=${r.entity_id} .selected=${S(i===r.entity_id)}>${_(r,!1)}</option>`)}
          </optgroup>`:l}
      ${h.length>0?t`<optgroup label=${e.t("presence_sys.ambient_group_other")}>
            ${h.map(r=>t`<option value=${r.entity_id} .selected=${S(i===r.entity_id)}>${_(r,!0)}</option>`)}
          </optgroup>`:l}
      ${w?t`<option value=${i} .selected=${S(!0)}>${e.t("common.missing_suffix",{id:i})}</option>`:l}
      <option value="disabled" .selected=${S(i==="disabled")}>${a.disabledOptionLabel}</option>
    </select>`})}function Aa(e,a){let o=e.fieldErrors[a.errKey]||"";return t`<label class="lux-bound-field">
    <span>${a.label}</span>
    <input
      type="number"
      class="lux-number-input"
      min=${String(a.min)}
      max=${String(a.max)}
      step="0.1"
      aria-label=${`${a.label} (${a.areaName})`}
      aria-invalid=${o?"true":l}
      aria-describedby=${o?a.luxErrId:l}
      .value=${Y(String(a.currentVal))}
      @input=${()=>{e.fieldErrors[a.errKey]&&e.clearFieldError(a.errKey)}}
      @change=${h=>{let p=h.currentTarget,y=Number(p.value);if(!Number.isFinite(y)||y<a.min||y>a.max){p.value=String(a.currentVal),e.setFieldError(a.errKey,e.t("presence_sys.lux_bounds_error"));return}if(a.violatesCrossBound(y)){p.value=String(a.currentVal),e.setFieldError(a.errKey,e.t("presence_sys.lux_bounds_error")),e.showToast(e.t("presence_sys.lux_bounds_error"),!0);return}e.clearFieldError(a.errKey),e.clearFieldError(a.siblingErrKey),a.onSave(y)}}
    />
  </label>`}function nn(e){let a=e.state,o=a?.system_config,h=String(e.hass?.config?.unit_system?.length||"").toLowerCase(),p=h==="mi"||h==="ft",y=a?.live?.area_presence_grid||[],_=a?.ble_area_signatures||[],i=(a?.system_devices||[]).filter(d=>d.ble_tracked||d.kind==="ble_tag"),w=e.groups.getActiveSurveyDevice()||i[0],r=w?.ble_survey_rows||[],g=w?.ble_packets_seen??0,I=new Map(_.filter(d=>d.area_id).map(d=>[d.area_id,d])),f=_.length?_.map(d=>({area_id:d.area_id,area_name:d.area_name})):(a?.catalog?.areas||[]).map(d=>({area_id:d.id,area_name:d.name})),x=e.bleCalibrateAreaId&&f.some(d=>d.area_id===e.bleCalibrateAreaId)?e.bleCalibrateAreaId:f[0]?.area_id||"",E=I.get(x),U=E?.area_name||f.find(d=>d.area_id===x)?.area_name||e.t("presence_sys.this_area"),H=E?.spot_count??(E?.has_signature?1:0),P=E?.max_spots??O.ble_signature_spots_max,G=f.length?E?.has_signature?e.t("presence_sys.cal_desc_add_spot",{spots:K(H,e.hass,0),max:K(P,e.hass,0),count:K(E.scanner_count,e.hass,0),area:U}):E&&!E.has_ble_proxy?e.t("presence_sys.cal_desc_proxyless",{area:U}):e.t("presence_sys.cal_desc_new",{area:U}):e.t("presence_sys.cal_desc_no_areas"),m=r.some(d=>!!d.is_fresh&&d.effective_rssi!==null&&d.effective_rssi!==void 0),T=y.some(d=>!I.has(d.area_id)),M=T?Array.from(new Set(r.map(d=>d.area_id).filter(Boolean))).sort().join(","):"",u=e.groups.calibratingAllIlluminance?"*":e.groups.calibratingIlluminanceAreas.size>0?Array.from(e.groups.calibratingIlluminanceAreas).sort().join(","):"",R=e.openFusionAreas.size>0?Array.from(e.openFusionAreas).sort().join(","):"",n=e.handoffTargetIds.size>0?Array.from(e.handoffTargetIds).sort().join(","):"",k=Object.entries(e.fieldErrors).filter(([d])=>d.startsWith("lux-")).map(([d,L])=>`${d}=${L}`).sort().join("|"),A=`${h}|${e.hass?.locale?.language||""}|${e.hass?.locale?.number_format||""}|${e.hass?.locale?.date_format||""}|${e.hass?.locale?.time_format||""}|${e.hass?.config?.time_zone||""}`,N=()=>{let d=[{val:"weighted",label:e.t("presence_sys.mode_weighted")},{val:"any_or",label:e.t("presence_sys.mode_any_or")},{val:"ble_only",label:e.t("presence_sys.mode_ble_only")},{val:"ble_and_sensor",label:e.t("presence_sys.mode_both")},{val:"sensor_only",label:e.t("presence_sys.mode_sensor_only")}],L=i.length>0||Number(a?.ble_proxy_count??0)>0||_.some(b=>b.has_ble_proxy||b.has_signature),C=b=>({entity_id:b.entity_id,name:b.name,available:b.available,area_name:b.area_name,reading:b.lux_display?`${b.lux_display} ${b.unit||"lx"}`:void 0}),c=b=>({entity_id:b.entity_id,name:b.name,available:b.available,area_name:b.area_name,reading:b.value_display}),D=(a?.catalog?.illuminance_sensors||[]).map(C),z=(a?.catalog?.temperature_sensors||[]).map(c),J=(a?.catalog?.humidity_sensors||[]).map(c),ee=new Map(y.filter(b=>b.area_id).map(b=>[b.area_id,b])),te=y.map(b=>({areaId:b.area_id,areaName:b.area_name,row:b,sig:I.get(b.area_id)})),v=[];for(let b of _)ee.has(b.area_id)||(b.has_ble_proxy||b.has_signature?te:v).push({areaId:b.area_id,areaName:b.area_name,sig:b});te.sort((b,F)=>ye(b.areaName,F.areaName,e.hass)),v.sort((b,F)=>ye(b.areaName,F.areaName,e.hass));let Q=te.some(({row:b})=>{let F=String(b?.illuminance_entity||"auto");return F!=="disabled"&&((b?.illuminance_sensor_choices?.length||0)>0||F!=="auto")}),se=T?new Set(r.map(b=>b.area_id).filter(Boolean)):null,ne=({areaId:b,areaName:F,row:$,sig:j})=>{let ve=!!$?.is_occupied,Qe=$?.confidence_pct!==null&&$?.confidence_pct!==void 0&&Number.isFinite(Number($.confidence_pct))?Ve(Number($.confidence_pct),e.hass):e.t("common.unknown"),$e=String($?.floor_name||$?.floor_id||j?.floor_id||"").trim(),me=$?.has_ble_proxy!==void 0?!!$.has_ble_proxy:j?!!j.has_ble_proxy:!!($?.winning_rssi!==null&&$?.winning_rssi!==void 0||se?.has(b)),Ie=me||!!j?.has_signature||($?.available_sensors?.length||0)>0||($?.fusion_sensors?.length||0)>0||ve,Me=($?.illuminance_sensor_choices?.length||0)>0||!!($?.illuminance_entity&&$.illuminance_entity!=="auto"&&$.illuminance_entity!=="disabled"),s=[];if(!Ie&&Me)s.push(e.t("presence_sys.ambient_light_only_meta")),$?.illuminance_resolved_name&&s.push($.illuminance_resolved_name);else{let Z=$?.occupant_names||[];if(s.push(Z.length?Z.join(", "):e.t(ve?"presence_sys.occupied_sensor":"presence_sys.empty")),$?.winning_rssi!==null&&$?.winning_rssi!==void 0){let _e=$.closest_distance_m!==null&&$.closest_distance_m!==void 0?` (~${ot($.closest_distance_m,e.hass)})`:"";s.push(e.t("presence_sys.ble_dbm",{rssi:K($.winning_rssi,e.hass,0),distance:_e}))}$?.match_method==="signature"&&s.push(e.t("presence_sys.signature_match")),$?.active_sensors?.length?s.push($.active_sensors.length===1?e.t("presence_sys.active_sensors_one"):e.t("presence_sys.active_sensors_many",{count:$.active_sensors.length})):$?.available_sensors?.length&&s.push($.available_sensors.length===1?e.t("presence_sys.clear_sensors_one"):e.t("presence_sys.clear_sensors_many",{count:$.available_sensors.length})),$?.unavailable_sensors?.length&&s.push($.unavailable_sensors.length===1?e.t("presence_sys.unavailable_sensors_one"):e.t("presence_sys.unavailable_sensors_many",{count:$.unavailable_sensors.length})),j?.has_signature&&j.captured_at?s.push(e.t("presence_sys.calibrated_meta",{when:qt(j.captured_at,e.hass),samples:K(j.sample_count,e.hass,0)})):i.length>0&&!me&&!j?.has_signature&&s.push(e.t("presence_sys.calibrate_hint"))}let B=$?.fusion_mode||"weighted",ae=String($?.illuminance_lux_display||""),pe=String($?.illuminance_unit||"lx"),ie=$?.illuminance_ambient_pct!==null&&$?.illuminance_ambient_pct!==void 0?Number($.illuminance_ambient_pct):null,X=`area-box-${b}`,ht=e.openFusionAreas.has(b),Xe=Ie||L,gt=!me&&!j?.has_signature&&(B==="ble_only"||B==="ble_and_sensor"),ue=String($?.illuminance_entity||"auto"),Je=String($?.climate_temperature_entity||"auto"),et=String($?.climate_humidity_entity||"auto"),vt=[String($?.climate_temperature_display||""),String($?.climate_humidity_display||"")].filter(Boolean).join(" \xB7 "),be=($?.illuminance_sensor_choices?.length||0)>0||ue!=="auto"||D.length>0,fe=($?.climate_temperature_choices?.length||0)>0||($?.climate_humidity_choices?.length||0)>0||Je!=="auto"||et!=="auto"||z.length>0||J.length>0,Se=Xe||!be&&!fe,Oa=e.t(Se&&be&&fe?"presence_sys.area_sensors_drawer":Se&&be?"presence_sys.occupancy_and_ambient_drawer":be?"presence_sys.ambient_only_drawer":fe&&!Se?"presence_sys.climate_only_drawer":"presence_sys.sensor_threshold_drawer");return t`<div id=${X} class="area-presence-box${e.isHandoffTarget(X)?" handoff-active":""}">
        <div class="area-box-head">
          <h3 id=${`area-box-title-${b}`} class="area-box-title">${F}</h3>
          <div class="area-box-actions">
            ${j?.has_signature?t`<button type="button" ?disabled=${!e.can("presence.write")} aria-label=${e.t("presence_sys.clear_signature_aria",{area:F})} @click=${()=>e.groups.requestClearBleAreaSignature(b,F)} class="btn btn-text btn-compact">${e.t("presence_sys.clear_signature")}</button>`:l}
            ${i.length>0?t`<button type="button" aria-describedby=${`area-box-title-${b}`} @click=${()=>e.groups.selectBleCalibrateArea(b,!0)} class="btn btn-secondary btn-compact">${e.t("presence_sys.calibrate")}</button>`:l}
          </div>
        </div>

        <div class="area-box-badges">
          ${Xe?ve?t`<span class="chip chip-success">${e.t("presence_sys.occupied_chip",{confidence:Qe})}</span>`:t`<span class="chip">${e.t("presence_sys.clear_chip")}</span>`:l}
          ${$e?t`<span class="chip">${$e}</span>`:l}
          ${j?.has_signature?t`<span class="chip chip-primary">${(j.spot_count??1)>1?e.t("presence_sys.signature_spots_proxies",{spots:K(j.spot_count??1,e.hass,0),proxies:K(j.scanner_count,e.hass,0)}):j.scanner_count===1?e.t("presence_sys.signature_proxies_one"):e.t("presence_sys.signature_proxies_many",{count:K(j.scanner_count,e.hass,0)})}</span>`:me?t`<span class="chip">${e.t("sys_overview.ble_proxy")}</span>`:L?t`<span class="chip chip-warning">${e.t("sys_overview.no_ble_proxy")}</span>`:l}
          ${ae&&ie!==null&&Number.isFinite(ie)?t`<span class="chip">${e.t("presence_sys.lux_chip",{lux:ae,unit:pe,level:K(ie,e.hass,0)})}</span>`:l}
          ${vt?t`<span class="chip">${vt}</span>`:l}
        </div>

        <div class="area-box-meta">${s.join(" \u2022 ")}</div>

        ${Xe?q({label:e.t("presence_sys.presence_mode"),descId:gt?`area-${b}-mode-desc`:void 0,description:gt?e.t("presence_sys.sensor_only_mode_warning"):void 0,control:t`<select
                aria-label=${e.t("presence_sys.presence_mode_aria",{area:F})}
                ?disabled=${!e.can("presence.write")}
                .value=${S(B)}
                @change=${Z=>{e.groups.setAreaFusion(b,{mode:Z.currentTarget.value})}}
              >
                ${d.map(Z=>t`<option value=${Z.val} .selected=${S(Z.val===B)}>${Z.label}</option>`)}
              </select>`}):l}

        <details
          ?open=${ht}
          @toggle=${Z=>{let _e=Z.currentTarget.open;e.openFusionAreas.has(b)!==_e&&(_e?e.openFusionAreas.add(b):e.openFusionAreas.delete(b),e.host.requestUpdate())}}
          class="sub-collapsible"
        >
          <summary>${Oa}</summary>
          ${ht?(()=>{let Z=$?.fusion_sensors||[],_e=$?.fusion_sensor_choices??[],tt=($?.illuminance_sensor_choices||[]).map(C),$t=String($?.illuminance_resolved_name||$?.illuminance_resolved_entity||""),Re=Number($?.illuminance_dark_lux??.5),Oe=Number($?.illuminance_bright_lux??40),ft=!!$?.illuminance_calibrated,Da=zt(Re,Oe),Ba=e.t("presence_sys.ambient_curve_summary",{dark:Ge(Re,e.hass),mid:Ge(Da,e.hass),bright:Ge(Oe,e.hass),unit:pe}),at=Number(Se)+Number(be)+Number(fe),St=String($?.climate_temperature_resolved_name||$?.climate_temperature_resolved_entity||""),wt=String($?.climate_humidity_resolved_name||$?.climate_humidity_resolved_entity||""),nt=`lux-dark-${b}`,st=`lux-bright-${b}`,kt=e.fieldErrors[nt]||e.fieldErrors[st]||"",it=`lux-err-${b}`;return t`<div class="card-content settings-list">
                  ${Se&&at>1?t`<h4 class="subsection-title">${e.t("presence_sys.subsection_occupancy")}</h4>`:l}
                  ${Se?t`${ia({id:`fusion-threshold-${b}`,label:e.t("presence_sys.occupied_at"),ariaLabel:e.t("presence_sys.occupied_at"),description:e.t(B==="weighted"?"presence_sys.occupied_at_weighted_desc":"presence_sys.occupied_at_other_desc"),value:Number($?.fusion_threshold_pct??50),min:O.fusion_threshold_min_pct,max:O.fusion_threshold_max_pct,step:5,unit:"%",disabled:B!=="weighted",hass:e.hass,onCommit:W=>{e.groups.setAreaFusion(b,{threshold_pct:W})}})}
                        ${q({descId:`area-${b}-sensors-desc`,label:e.t("presence_sys.sensors_that_count"),description:Z.length?e.t("presence_sys.sensors_selected_desc",{selected:Z.length,total:_e.length}):e.t("presence_sys.sensors_all_desc"),stacked:!0,control:_e.length?t`<div role="group" aria-label=${e.t("presence_sys.sensors_group_aria",{area:F})} class="pill-list">
                                ${_e.map(W=>{let De=Z.includes(W.entity_id),Pa=De?Z.filter(Ha=>Ha!==W.entity_id):Z.concat([W.entity_id]);return t`<span class="pill ${De?"enabled":""}">
                                    <button type="button" aria-pressed=${String(De)} title=${W.entity_id} @click=${()=>{e.groups.setAreaFusion(b,{sensors:Pa})}} class="pill-toggle">${De?"\u2713 ":""}${W.name}</button>
                                  </span>`})}
                              </div>`:t`<p class="empty-state">${e.t("presence_sys.no_area_sensors")}</p>`})}`:l}

                  ${be&&at>1?t`<h4 class="subsection-title">${e.t("presence_sys.subsection_ambient_light")}</h4>`:l}
                  ${be?t`${bt(e,{descId:`area-${b}-lux-sensor-desc`,label:e.t("presence_sys.ambient_sensor"),description:e.t(ue==="disabled"?"presence_sys.ambient_sensor_disabled_desc":ue==="average"?"presence_sys.ambient_sensor_average_desc":"presence_sys.ambient_sensor_desc"),ariaLabel:e.t("presence_sys.ambient_sensor_aria",{area:F}),currentVal:ue,autoLabel:$t&&ue==="auto"?e.t("presence_sys.ambient_sensor_auto",{sensor:$t}):e.t("presence_sys.ambient_sensor_auto_none"),averageLabel:tt.length>=2||ue==="average"?e.t("presence_sys.ambient_sensor_average",{count:tt.length}):void 0,disabledOptionLabel:e.t("presence_sys.ambient_sensor_disabled"),areaChoices:tt,systemChoices:D,onChange:W=>{e.groups.setAreaIlluminance(b,{entity_id:W})}})}
                        ${ue!=="disabled"?q({descId:`area-${b}-lux-cal-desc`,label:e.t("presence_sys.ambient_range_label"),labelHtml:t`<span class="row-label row-label-inline">
                                <span>${e.t("presence_sys.ambient_range_label")}</span>
                                <span class="chip ${ft?"chip-primary":""}">
                                  ${e.t(ft?"presence_sys.ambient_calibrated_chip":"presence_sys.ambient_default_range_chip")}
                                </span>
                              </span>`,description:`${Ba} ${e.t(ue==="average"?"presence_sys.ambient_calibration_average_desc":"presence_sys.ambient_calibration_desc")}`,stacked:!0,control:t`<div class="stack">
                                <div class="lux-bounds-row">
                                  ${Aa(e,{areaId:b,areaName:F,label:e.t("presence_sys.ambient_dark_lux",{unit:pe}),errKey:nt,siblingErrKey:st,luxErrId:it,currentVal:Re,min:O.illuminance_dark_lux_min,max:O.illuminance_dark_lux_max,violatesCrossBound:W=>W>=Oe,onSave:W=>{e.groups.setAreaIlluminance(b,{dark_lux:W})}})}
                                  ${Aa(e,{areaId:b,areaName:F,label:e.t("presence_sys.ambient_bright_lux",{unit:pe}),errKey:st,siblingErrKey:nt,luxErrId:it,currentVal:Oe,min:O.illuminance_bright_lux_min,max:O.illuminance_bright_lux_max,violatesCrossBound:W=>W<=Re,onSave:W=>{e.groups.setAreaIlluminance(b,{bright_lux:W})}})}
                                  <button type="button" ?disabled=${e.groups.isCalibratingIlluminance(b)} class="btn btn-secondary btn-compact" @click=${()=>{e.groups.calibrateAreaIlluminance(b)}}>
                                    ${e.t(e.groups.isCalibratingIlluminance(b)?"presence_sys.calibrating_lux":"presence_sys.calibrate_lux_btn")}
                                  </button>
                                </div>
                                ${kt?t`<span id=${it} class="field-error-text">${kt}</span>`:l}
                              </div>`}):l}`:l}

                  ${fe&&at>1?t`<h4 class="subsection-title">${e.t("presence_sys.subsection_climate")}</h4>`:l}
                  ${fe?t`${bt(e,{id:`area-${b}-temp-sensor`,descId:`area-${b}-temp-sensor-desc`,label:e.t("presence_sys.climate_temp_sensor"),description:e.t("presence_sys.climate_temp_desc"),ariaLabel:e.t("presence_sys.climate_temp_aria",{area:F}),currentVal:Je,autoLabel:St&&Je==="auto"?e.t("presence_sys.climate_sensor_auto",{sensor:St}):e.t("presence_sys.climate_sensor_auto_none"),disabledOptionLabel:e.t("presence_sys.climate_temp_disabled"),areaChoices:($?.climate_temperature_choices||[]).map(c),systemChoices:z,onChange:W=>{e.groups.setAreaClimate(b,{temperature_entity:W})}})}
                        ${bt(e,{id:`area-${b}-hum-sensor`,descId:`area-${b}-hum-sensor-desc`,label:e.t("presence_sys.climate_humidity_sensor"),description:e.t("presence_sys.climate_humidity_desc"),ariaLabel:e.t("presence_sys.climate_humidity_aria",{area:F}),currentVal:et,autoLabel:wt&&et==="auto"?e.t("presence_sys.climate_sensor_auto",{sensor:wt}):e.t("presence_sys.climate_sensor_auto_none"),disabledOptionLabel:e.t("presence_sys.climate_humidity_disabled"),areaChoices:($?.climate_humidity_choices||[]).map(c),systemChoices:J,onChange:W=>{e.groups.setAreaClimate(b,{humidity_entity:W})}})}`:l}
                </div>`})():l}
        </details>
      </div>`};return V({id:"card-area-presence",handoffActive:e.isHandoffTarget("card-area-presence"),title:e.t("card.area_presence_sensors"),subtitle:e.t("presence_sys.area_card_subtitle"),headerActions:Q?t`<button type="button" ?disabled=${!e.can("presence.write")||e.groups.isCalibratingIlluminance()} class="btn btn-secondary btn-compact" @click=${()=>{e.groups.calibrateAreaIlluminance()}}>
            ${e.t(e.groups.calibratingAllIlluminance?"presence_sys.calibrating_lux":"presence_sys.calibrate_all_lux")}
          </button>`:l,body:t`<div id="area-presence-grid-box" class="stack">
        ${te.length?le(te,b=>b.areaId,ne):v.length===0?t`<p class="empty-state">${e.t("presence_sys.empty_areas")}</p>`:l}
        ${v.length>0?t`<details
              id="other-areas-presence-drawer"
              ?open=${e.otherAreasPresenceOpen}
              @toggle=${b=>{if(b.target!==b.currentTarget)return;let F=b.currentTarget.open;e.otherAreasPresenceOpen!==F&&(e.otherAreasPresenceOpen=F,e.host.requestUpdate())}}
              class="sub-collapsible"
            >
              <summary>${e.t("presence_sys.other_areas_drawer",{count:v.length})}</summary>
              ${e.otherAreasPresenceOpen?t`<div class="card-content stack">${le(v,b=>b.areaId,ne)}</div>`:l}
            </details>`:l}
      </div>`})};return t`<section id="view-area_tracking">
    <div class="columns">
      <div class="column">
        ${mt([y,_,i.length>0,a?.ble_proxy_count,a?.catalog?.illuminance_sensors,u,R,e.otherAreasPresenceOpen,n,k,M,e.localeOverlay,A],N)}
      </div>

      <div class="column">
        ${V({id:"card-ble-calibration",title:e.t("card.ble_calibration"),subtitle:e.t("presence_sys.calibration_subtitle"),headerActions:i.length>0?t`<button type="button" id="btn-toggle-ble-stream" aria-pressed=${String(e.bleLiveStreamActive)} @click=${()=>e.groups.toggleBleLiveStream(!e.bleLiveStreamActive)} class="btn btn-secondary btn-compact">
                ${e.t(e.bleLiveStreamActive?"presence_sys.pause_stream":"presence_sys.resume_stream")}
              </button>`:l,footerActions:i.length===0?t`<button type="button" @click=${()=>e.openDiscoveredDevices("card-discovered-ble")} class="btn btn-secondary">${e.t("presence_sys.open_discovered")}</button>`:l,contentClass:"stack",body:i.length===0?t`<p class="empty-state">${e.t("presence_sys.empty_ble_devices")}</p>`:t`<div id="ble-calibrate-target-box" class="calibrate-target-box${e.bleCalibrateHandoffActive?" handoff-active":""}">
                  ${e.bleCalibrateHandoffActive?t`<div id="ble-calibrate-handoff-banner" class="calibrate-handoff-banner">
                        <span>${e.t("presence_sys.handoff_ready",{area:U,device:w?.title||e.t("presence_sys.your_device")})}</span>
                        <button type="button" @click=${()=>{e.bleCalibrateHandoffActive=!1,e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("action.dismiss")}</button>
                      </div>`:l}

                  ${q({forId:"ble-survey-device-picker",label:e.t("presence_sys.carried_device"),description:e.t("presence_sys.carried_device_desc"),control:t`<select
                      id="ble-survey-device-picker"
                      .value=${S(w?.subentry_id||"")}
                      @change=${d=>e.groups.selectBleSurveyDevice(d.currentTarget.value)}
                    >
                      ${i.map(d=>t`<option value=${d.subentry_id} .selected=${S(d.subentry_id===w?.subentry_id)}>${d.title} (${d.active_area_name||e.t("common.unassigned")})</option>`)}
                    </select>`})}

                  ${m?t`<div id="ble-calibration-signal-alert" class="alert">
                        <div class="alert-body">
                          <span>${e.t("presence_sys.live_signal_active")}<strong>${w?.active_area_name||e.t("common.unassigned")}</strong>${e.t("presence_sys.packets_observed",{count:K(g,e.hass,0)})}</span>
                        </div>
                      </div>`:(()=>{let d=an(e,w,a?.ble_proxy_count!==void 0?Number(a.ble_proxy_count):1);return t`<div id="ble-calibration-signal-alert" class="alert${d.isWarning?" alert-warning":""}">
                          <div class="alert-body"><span>${d.message}</span></div>
                        </div>`})()}

                  ${q({forId:"ble-calibrate-area-select",label:e.t("presence_sys.standing_in_area"),description:G,stacked:!0,control:t`<div class="input-action-row">
                      <select
                        id="ble-calibrate-area-select"
                        .value=${S(x)}
                        @change=${d=>e.groups.selectBleCalibrateArea(d.currentTarget.value)}
                      >
                        ${f.length?f.map(d=>{let L=I.get(d.area_id),C=L?.spot_count??(L?.has_signature?1:0),c=L?.has_signature?C>1?e.t("presence_sys.suffix_spots",{spots:K(C,e.hass,0)}):e.t("presence_sys.suffix_saved"):L&&!L.has_ble_proxy?e.t("presence_sys.suffix_no_proxy"):"";return t`<option value=${d.area_id} .selected=${S(d.area_id===x)}>${d.area_name}${c}</option>`}):t`<option value="" .selected=${S(!x)}>${e.t("presence_sys.no_ha_areas_option")}</option>`}
                      </select>
                      <button
                        id="btn-capture-area-signature"
                        type="button"
                        ?disabled=${!e.can("presence.write")||!w||!x||e.isCommandPending("capture_ble_area_signature")}
                        @click=${()=>{e.groups.captureBleAreaSignature(x)}}
                        class="btn btn-primary"
                      >
                        ${e.t(E?.has_signature?"presence_sys.add_spot_btn":"presence_sys.calibrate_area_btn")}
                      </button>
                    </div>`})}
                </div>

                <h3 class="subsection-title">${e.t("presence_sys.nearby_proxies")}</h3>
                ${r.length?le(r,(d,L)=>`${d.area_id}::${d.scanner_source||L}`,d=>{let L=d.scanner_source||"",C=d.scanner_name||L||e.t("sys_overview.ble_proxy"),c=`--signal-pct:${Wt(d.effective_rssi)}%`,D=Number(d.offset_db||0),z=`${D>=0?"+":""}${K(D,e.hass,1)} dB`,J=d.effective_rssi!==null&&d.effective_rssi!==void 0?`${K(d.effective_rssi,e.hass,0)} dBm`:e.t("signal.no_reading"),ee=d.distance_m!==null&&d.distance_m!==void 0?` \u2022 ~${ot(d.distance_m,e.hass)}`:"",te=d.age_seconds!==null&&d.age_seconds!==void 0?` \u2022 ${Ft(d.age_seconds,e.hass)}${d.is_fresh===!1?e.t("presence_sys.stale_suffix"):""}`:"",v=d.packet_rate_hz!==null&&d.packet_rate_hz!==void 0&&Number.isFinite(Number(d.packet_rate_hz))&&Number(d.packet_rate_hz)>0,Q=v?e.t("presence_sys.rate_suffix",{rate:K(Number(d.packet_rate_hz),e.hass,1)}):"",se=!!d.is_fresh&&v&&(d.packet_count??0)>=2&&Number(d.packet_rate_hz)<.25,ne=Math.abs(D)>=.1?e.t("presence_sys.trim_suffix",{offset:z}):"",b=!!L&&e.openProxyTrims.has(L),F=e.can("presence.write");return t`<div class="signal-row ${d.is_winner?"winner":""}">
                          <div class="signal-row-head">
                            <span class="signal-row-title">
                              <span class="row-label">${d.area_name||e.t("presence_sys.unassigned_proxy")}</span>
                              <span class="chip">${C}</span>
                              ${d.area_name?l:t`<button type="button" @click=${()=>e.openHaPage("/config/devices/dashboard")} class="btn btn-text btn-compact">${e.t("presence_sys.assign_area_in_ha")}</button>`}
                              ${se?t`<span class="chip chip-warning">${e.t("presence_sys.low_rate_chip")}</span>`:l}
                              ${d.is_winner?t`<span class="chip chip-primary">${e.t("presence_sys.active_winner")}</span>`:l}
                            </span>
                            <span class="signal-meta">${J}${ee}${te}${Q}${ne}</span>
                          </div>
                          <div class="signal-track" aria-hidden="true"><div class="signal-fill" style=${c}></div></div>
                          ${L?t`<details
                                ?open=${b}
                                @toggle=${$=>{let j=$.currentTarget.open;e.openProxyTrims.has(L)!==j&&(j?e.openProxyTrims.add(L):e.openProxyTrims.delete(L),e.host.requestUpdate())}}
                                class="sub-collapsible proxy-trim-details"
                              >
                                <summary>${e.t("presence_sys.antenna_trim")}</summary>
                                ${b?t`<div class="proxy-trim-body">
                                      <span class="help-text">${e.t("presence_sys.antenna_trim_help",{raw:d.raw_rssi!==null&&d.raw_rssi!==void 0?`${K(d.raw_rssi,e.hass,0)} dBm`:e.t("common.unknown"),offset:z})}</span>
                                      <div class="input-action-row">
                                        <button type="button" ?disabled=${!F} aria-label=${e.t("presence_sys.minus_one_db_aria",{proxy:C})} @click=${()=>{e.groups.setBleScannerOffset(L,D-1)}} class="btn btn-secondary btn-compact">${e.t("presence_sys.minus_one_db")}</button>
                                        <button type="button" ?disabled=${!F} aria-label=${e.t("presence_sys.plus_one_db_aria",{proxy:C})} @click=${()=>{e.groups.setBleScannerOffset(L,D+1)}} class="btn btn-secondary btn-compact">${e.t("presence_sys.plus_one_db")}</button>
                                        <button type="button" ?disabled=${!F} aria-label=${e.t("presence_sys.reset_trim_aria",{proxy:C})} @click=${()=>{e.groups.setBleScannerOffset(L,0)}} class="btn btn-text btn-compact">${e.t("action.reset")}</button>
                                      </div>
                                    </div>`:l}
                              </details>`:l}
                        </div>`}):t`<p class="empty-state">${e.t("presence_sys.empty_survey")}</p>`}`})}

        ${mt([e.advancedBleOpen,o?.ble_away_timeout_s,o?.ble_max_radius_m,o?.ble_max_velocity_mps,o?.ble_attenuation,p,e.localeOverlay],()=>{let d=Number(o?.ble_max_radius_m??12),L=Number(o?.ble_max_velocity_mps??3.5),C=[{id:"sys-ble_away_timeout_s",key:"ble_away_timeout_s",label:e.t("presence_sys.away_timeout"),description:e.t("presence_sys.away_timeout_desc"),displayVal:Number(o?.ble_away_timeout_s??180),min:O.ble_away_timeout_min_s,max:O.ble_away_timeout_max_s,step:"15",parse:c=>{let D=Math.max(O.ble_away_timeout_min_s,Math.min(O.ble_away_timeout_max_s,Math.round(c)));return{wire:D,disp:D}}},{id:"sys-ble_max_radius_m",key:"ble_max_radius_m",label:e.t(p?"presence_sys.max_radius_ft":"presence_sys.max_radius"),description:e.t(p?"presence_sys.max_radius_ft_desc":"presence_sys.max_radius_desc"),displayVal:p?Math.round(d*de*10)/10:d,min:p?Math.round(O.ble_max_radius_min_m*de*10)/10:O.ble_max_radius_min_m,max:p?Math.round(O.ble_max_radius_max_m*de):O.ble_max_radius_max_m,step:p?"1":"0.5",parse:c=>{let D=Math.max(O.ble_max_radius_min_m,Math.min(O.ble_max_radius_max_m,Math.round((p?c/de:c)*100)/100));return{wire:D,disp:p?Math.round(D*de*10)/10:D}}},{id:"sys-ble_max_velocity_mps",key:"ble_max_velocity_mps",label:e.t(p?"presence_sys.max_speed_fps":"presence_sys.max_speed"),description:e.t(p?"presence_sys.max_speed_fps_desc":"presence_sys.max_speed_desc"),displayVal:p?Math.round(L*de*10)/10:L,min:p?Math.round(O.ble_max_velocity_min_mps*de*10)/10:O.ble_max_velocity_min_mps,max:p?Math.round(O.ble_max_velocity_max_mps*de):O.ble_max_velocity_max_mps,step:"0.5",parse:c=>{let D=Math.max(O.ble_max_velocity_min_mps,Math.min(O.ble_max_velocity_max_mps,Math.round((p?c/de:c)*100)/100));return{wire:D,disp:p?Math.round(D*de*10)/10:D}}},{id:"sys-ble_attenuation",key:"ble_attenuation",label:e.t("presence_sys.attenuation"),description:e.t("presence_sys.attenuation_desc"),displayVal:Number(o?.ble_attenuation??2.2),min:O.ble_attenuation_min,max:O.ble_attenuation_max,step:"0.1",parse:c=>{let D=Math.max(O.ble_attenuation_min,Math.min(O.ble_attenuation_max,Math.round(c*100)/100));return{wire:D,disp:D}}}];return t`<details
              id="card-advanced-ble-settings"
              ?open=${e.advancedBleOpen}
              @toggle=${c=>{let D=c.currentTarget.open;e.advancedBleOpen!==D&&(e.advancedBleOpen=D,e.host.requestUpdate())}}
              class="card"
            >
              <summary class="card-header">
                <span class="card-heading">
                  <span class="card-title">${e.t("card.advanced_ble")}</span>
                  <span class="card-subtitle">${e.t("presence_sys.advanced_subtitle")}</span>
                </span>
              </summary>
              ${e.advancedBleOpen?t`<div class="card-content settings-list">
                    ${C.map(c=>q({forId:c.id,label:c.label,description:c.description,control:t`<input
                          type="number"
                          id=${c.id}
                          min=${String(c.min)}
                          max=${String(c.max)}
                          step=${c.step}
                          .value=${Y(String(c.displayVal))}
                          @change=${D=>{let z=D.currentTarget,J=Number(z.value);if(!Number.isFinite(J)){z.value=String(c.displayVal);return}let{wire:ee,disp:te}=c.parse(J);z.value=String(te),e.entity.stageSystemSetting(c.key,ee,c.id)}}
                        />`}))}
                  </div>`:l}
            </details>`})}
      </div>
    </div>
  </section>`}var yt=class extends _a{static styles=[na,pa,la,aa,ua,Fe,ea];bleDeltaUnsub=null;onStoreBound(a){this.bleDeltaUnsub?.(),this.bleDeltaUnsub=null,!(!a||!this.isConnected)&&(this.bleDeltaUnsub=a.subscribeBleSurveyDelta(()=>this.requestUpdate()))}disconnectedCallback(){this.bleDeltaUnsub?.(),this.bleDeltaUnsub=null,super.disconnectedCallback()}firstUpdated(){this.store?.pendingScrollCardId&&this.store.host.requestUpdate()}render(){return this.store?nn(this.store):l}};typeof customElements<"u"&&!customElements.get("latter-system-presence-view")&&customElements.define("latter-system-presence-view",yt);function Ea(e){let a=e.state?.system_config,o=e.state?.catalog||{},h=a?.remotes_list||[],p=a?.volume_overrides||[],y=a?.remote_groups||[],_=o.areas||[],i=Qt(o),w=o.volume_targets||o.remotes||[],r=h.filter(Boolean),g=e.can("system.write"),I=f=>oe((o.remotes||[]).find(x=>x.id===f)?.name,f);return t`<section id="view-remotes">
    <div class="columns">
      <div class="column">
        ${V({title:e.t("card.remote_controls"),subtitle:e.t("remotes.controls_subtitle"),headerActions:t`<button type="button" ?disabled=${!g||h.length>=re.remotes_list} @click=${()=>e.entity.addStringListRow("remotes_list","",re.remotes_list)} class="btn btn-secondary btn-compact">${e.t("remotes.add_remote")}</button>`,body:Ee({id:"remotes-list",items:h,choices:o.remotes,disabled:!g,emptyOptionLabel:e.t("remotes.choose_remote"),emptyStateText:e.t("remotes.empty_remotes"),selectAriaLabel:e.t("remotes.remote_aria"),removeAriaLabel:e.t("remotes.remove_remote"),slotLabel:f=>f===0?e.t("remotes.slot_primary"):e.t("remotes.slot_n",{index:f+1}),onReorder:(f,x)=>e.entity.reorderStringListRows("remotes_list",f,x),onChange:(f,x)=>e.entity.updateStringListRow("remotes_list",f,x),onRemove:f=>e.entity.removeStringListRow("remotes_list",f)})})}

        ${V({id:"card-volume-overrides",title:e.t("card.volume_overrides"),subtitle:e.t("remotes.overrides_subtitle"),headerActions:t`<button type="button" ?disabled=${!g||p.length>=O.volume_overrides_max} @click=${()=>e.entity.addVolumeOverrideRow()} class="btn btn-secondary btn-compact">${e.t("remotes.add_override")}</button>`,body:t`<div id="volume-overrides-list" class="stack">
            ${p.length?p.map((f,x)=>t`<div class="list-row">
                    <div class="list-row-main">
                      <div class="stacked-field">
                        <span class="field-label">${e.t("remotes.when_playing_on")}</span>
                        <select
                          aria-label=${e.t("remotes.speaker_aria")}
                          ?disabled=${!g}
                          .value=${S(f.speaker)}
                          @change=${E=>e.entity.updateVolumeOverrideRow(x,"speaker",E.currentTarget.value)}
                        >
                          ${Ae(i,f.speaker,e.t("remotes.choose_speaker"))}
                        </select>
                      </div>
                      <div class="stacked-field">
                        <span class="field-label">${e.t("remotes.change_volume_on")}</span>
                        <select
                          aria-label=${e.t("remotes.volume_target_aria")}
                          ?disabled=${!g}
                          .value=${S(f.target)}
                          @change=${E=>e.entity.updateVolumeOverrideRow(x,"target",E.currentTarget.value)}
                        >
                          ${Ae(w,f.target,e.t("remotes.choose_volume_target"))}
                        </select>
                      </div>
                    </div>
                    ${ce(e.t("remotes.remove_override_aria"),()=>e.entity.removeVolumeOverrideRow(x),!g)}
                  </div>`):t`<p class="empty-state">${e.t("remotes.empty_overrides")}</p>`}
          </div>`})}
      </div>

      <div class="column">
        ${V({id:"card-remote-groups",handoffActive:e.isHandoffTarget("card-remote-groups"),title:e.t("card.remote_groups"),subtitle:e.t("remotes.groups_subtitle"),headerActions:t`<button type="button" ?disabled=${!g||y.length>=O.remote_groups_max} @click=${()=>e.entity.addRemoteGroupRow()} class="btn btn-secondary btn-compact">${e.t("remotes.add_group")}</button>`,body:t`<div id="remote-groups-list" class="stack">
            ${y.length?le(y,f=>f.id,(f,x)=>{let E=Array.isArray(f.remotes)?f.remotes:[],U=E.filter(m=>r.includes(m)).concat(r.filter(m=>!E.includes(m))),H=`rg-name-${f.id}`,P=`rg-area-${f.id}`,G=!f.area_id||_.some(m=>m.id===f.area_id);return t`<div class="list-block">
                      <div class="list-row-head">
                        <div class="list-row-main">
                          <div class="stacked-field">
                            <label for=${H}>${e.t("remotes.group_name")}</label>
                            <input
                              type="text"
                              id=${H}
                              ?disabled=${!g}
                              maxlength=${String(O.remote_group_name_max_len)}
                              placeholder=${e.t("remotes.group_name_placeholder")}
                              .value=${Y(f.name||"")}
                              @change=${m=>e.entity.updateRemoteGroupField(f.id,"name",m.currentTarget.value)}
                            />
                          </div>
                          <div class="stacked-field">
                            <label for=${P}>${e.t("remotes.loads_in_area")}</label>
                            <select
                              id=${P}
                              ?disabled=${!g}
                              aria-label=${e.t("remotes.area_aria")}
                              .value=${S(f.area_id||"")}
                              @change=${m=>e.entity.updateRemoteGroupField(f.id,"area_id",m.currentTarget.value)}
                            >
                              <option value="" .selected=${S(!f.area_id)}>${e.t("remotes.no_area_option")}</option>
                              ${!G&&f.area_id?t`<option value=${f.area_id} .selected=${S(!0)} disabled>${e.t("common.missing_suffix",{id:f.area_id})}</option>`:l}
                              ${_.map(m=>t`<option value=${m.id} .selected=${S(m.id===f.area_id)}>${m.name}</option>`)}
                            </select>
                          </div>
                        </div>
                        ${ce(e.t("remotes.delete_group_aria",{name:f.name||f.id}),()=>e.entity.removeRemoteGroupRow(f.id),!g)}
                      </div>
                      <div class="stacked-field">
                        <span id=${`rg-remotes-${x}`} class="field-label">${e.t("remotes.group_remotes_label")}</span>
                        <div role="group" aria-labelledby=${`rg-remotes-${x}`} class="pill-list">
                          ${U.length?U.map(m=>{let T=E.indexOf(m),M=T>=0,u=I(m),R=M?T===0?e.t("remotes.primary_badge",{name:u}):e.t("remotes.numbered_badge",{index:T+1,name:u}):e.t("remotes.add_badge",{name:u});return t`<span class="pill ${M?"enabled":""}">
                                  <button type="button" ?disabled=${!g} aria-pressed=${M?"true":"false"} @click=${()=>e.entity.toggleRemoteInGroup(f.id,m)} class="pill-toggle">${R}</button>
                                </span>`}):t`<span class="help-text">${e.t("remotes.add_remotes_first")}</span>`}
                        </div>
                      </div>
                    </div>`}):t`<p class="empty-state">${e.t("remotes.empty_groups")}</p>`}
          </div>`})}
      </div>
    </div>
  </section>`}var sn="M12,1L3,5V11C3,16.55 6.84,21.74 12,23C17.16,21.74 21,16.55 21,11V5L12,1M12,7C13.4,7 14.8,8.1 14.8,9.5V11C15.4,11 16,11.6 16,12.3V15.8C16,16.4 15.4,17 14.7,17H9.2C8.6,17 8,16.4 8,15.7V12.2C8,11.6 8.6,11 9.2,11V9.5C9.2,8.1 10.6,7 12,7M12,8.2C11.2,8.2 10.5,8.7 10.5,9.5V11H13.5V9.5C13.5,8.7 12.8,8.2 12,8.2Z",ln="M15,13V5A3,3 0 0,0 9,5V13A5,5 0 1,0 15,13M12,4A1,1 0 0,1 13,5V8H11V5A1,1 0 0,1 12,4Z",on="M12,17A2,2 0 0,0 14,15C14,13.89 13.1,13 12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V10C4,8.89 4.9,8 6,8H7V6A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,3A3,3 0 0,0 9,6V8H15V6A3,3 0 0,0 12,3Z",cn="M19,20H17V11H7V20H5V9L12,5L19,9V20M8,12H16V14H8V12M8,15H16V17H8V15M16,18V20H8V18H16Z",rn="M12,2A10,10 0 0,1 22,12A10,10 0 0,1 12,22A10,10 0 0,1 2,12A10,10 0 0,1 12,2M12,4A8,8 0 0,0 4,12C4,13.38 4.35,14.68 4.97,15.81L18.81,7.82C17.34,5.53 14.84,4 12,4M19.56,9.5L5.72,17.5C7.19,19.62 9.45,21 12,21A8,8 0 0,0 20,13C20,11.75 19.84,10.58 19.56,9.5M12,11A2,2 0 0,1 14,13A2,2 0 0,1 12,15A2,2 0 0,1 10,13A2,2 0 0,1 12,11Z",dn="M12,8H4A2,2 0 0,0 2,10V14A2,2 0 0,0 4,16H5V20A1,1 0 0,0 6,21H8A1,1 0 0,0 9,20V16H12L17,20V4L12,8M21.5,12C21.5,13.71 20.54,15.26 19,16V8C20.53,8.75 21.5,10.3 21.5,12Z",pn="M20,2H4A2,2 0 0,0 2,4V22L6,18H20A2,2 0 0,0 22,16V4A2,2 0 0,0 20,2M6,9H18V11H6M14,14H6V12H14M18,8H6V6H18",un={scene:"shared.area_domain_scene",light:"shared.area_domain_light",cover:"shared.area_domain_cover",fan:"shared.area_domain_fan",switch:"shared.area_domain_switch",input_boolean:"shared.area_domain_switch",climate:"shared.area_domain_climate",media_player:"shared.area_domain_media_player"},_n={rtsp:"shared.cam_cap_rtsp",mjpeg:"shared.cam_cap_mjpeg",snapshot:"shared.cam_cap_snapshot"};function La(e,a){let o=new Map;return e.map(h=>{let p=h?`${a}:${h}`:`${a}:__empty__`,y=(o.get(p)||0)+1;return o.set(p,y),y===1?p:`${p}#${y}`})}function ke(e,a){let o=String(a||"").trim();return o&&e?e.find(h=>h.id===o):void 0}function Ia(e,a){let o=un[a];return o?e.t(o):a}function Ma(e){let a=e.state?.system_config,o=e.state?.catalog||{},h=a?.camera_entities||[],p=a?.calendar_entities||[],y=(a?.custom_colors||[]).filter(n=>Te(n.hex)),_=e.can("system.write"),i=e.can("privacy.shielded"),w=[{key:"alarm_entities",titleKey:"shared.security_alarms",addKey:"shared.add_alarm",emptyKey:"shared.choose_alarm",ariaKey:"shared.alarm_aria",removeKey:"shared.remove_alarm",icon:sn,items:a?.alarm_entities||[],choices:o.alarms},{key:"thermostat_entities",titleKey:"shared.thermostat_zones",addKey:"shared.add_zone",emptyKey:"shared.choose_thermostat",ariaKey:"shared.thermostat_aria",removeKey:"shared.remove_thermostat",icon:ln,items:a?.thermostat_entities||[],choices:o.climates},{key:"lock_entities",titleKey:"shared.door_locks",addKey:"shared.add_lock",emptyKey:"shared.choose_lock",ariaKey:"shared.lock_aria",removeKey:"shared.remove_lock",icon:on,items:a?.lock_entities||[],choices:o.locks},{key:"garage_entities",titleKey:"shared.garage_doors",addKey:"shared.add_garage",emptyKey:"shared.choose_garage",ariaKey:"shared.garage_aria",removeKey:"shared.remove_garage",icon:cn,items:a?.garage_entities||[],choices:o.garages},{key:"vacuum_entities",titleKey:"shared.robot_vacuums",addKey:"shared.add_vacuum",emptyKey:"shared.choose_vacuum",ariaKey:"shared.vacuum_aria",removeKey:"shared.remove_vacuum",icon:rn,items:a?.vacuum_entities||[],choices:o.vacuums}],r={key:"broadcast_speakers",titleKey:"shared.broadcast_speakers",addKey:"shared.add_speaker",emptyKey:"shared.choose_speaker",ariaKey:"shared.speaker_aria",removeKey:"shared.remove_speaker",icon:dn,items:a?.broadcast_speakers||[],choices:o.ma_speakers},g=(n,k,A,N,d,L)=>t`<div class="hub-domain-head">
    <span class="hub-domain-title">
      ${he(n)}
      <span>${k}</span>
      ${A>0?t`<span class="chip chip-primary">${K(A,e.hass,0)}</span>`:t`<span class="hub-domain-empty">${e.t("common.none_configured")}</span>`}
    </span>
    <button type="button" ?disabled=${d} @click=${L} class="btn btn-secondary btn-compact">${N}</button>
  </div>`,I=n=>{let k=e.t(n.titleKey),A=e.t(n.ariaKey),N=re[n.key],d=n.items.filter(C=>!!String(C||"").trim()).length,L=n.items.length?La(n.items,"ent"):[];return t`<div id="hub-domain-${n.key}" class="hub-domain-box">
      ${g(n.icon,k,d,e.t(n.addKey),!_||n.items.length>=N,()=>e.entity.addStringListRow(n.key,"",N))}
      ${n.items.length?qe({id:`hub-list-${n.key}`,ariaLabel:k,items:n.items,overlay:e.localeOverlay,getKey:(C,c)=>L[c]??`ent:${c}`,getLabel:(C,c)=>ke(n.choices,C)?.name||C||`${A} ${c+1}`,canMoveItem:()=>_,onReorder:(C,c)=>e.entity.reorderStringListRows(n.key,C,c),renderContent:(C,c)=>{let D=ke(n.choices,C);return t`<div class="hub-slot-row">
                <select
                  aria-label=${A}
                  ?disabled=${!_}
                  .value=${S(C)}
                  @change=${z=>e.entity.updateStringListRow(n.key,c,z.currentTarget.value)}
                >
                  ${Ae(n.choices,C,e.t(n.emptyKey))}
                </select>
                ${D?.area_name?t`<span class="hub-slot-meta"><span class="chip">${D.area_name}</span></span>`:l}
              </div>`},renderActions:(C,c)=>ce(e.t(n.removeKey),()=>e.entity.removeStringListRow(n.key,c),!_)}):l}
    </div>`},f=n=>{let k=e.t(n.titleKey),A=e.t(n.ariaKey),N=re[n.key],d=n.items.filter(C=>!!String(C||"").trim()).length,L=n.items.length?La(n.items,n.prefix):[];return t`<div id="hub-domain-${n.key}" class="hub-domain-box">
      ${g(pn,k,d,e.t("shared.add_phrase"),!_||n.items.length>=N,()=>e.entity.addStringListRow(n.key,"",N))}
      ${n.items.length?qe({id:`hub-list-${n.key}`,ariaLabel:k,items:n.items,overlay:e.localeOverlay,getKey:(C,c)=>L[c]??`${n.prefix}:${c}`,getLabel:(C,c)=>C||`${A} ${c+1}`,canMoveItem:()=>_,onReorder:(C,c)=>e.entity.reorderStringListRows(n.key,C,c),renderContent:(C,c)=>t`<div class="hub-slot-row">
              <input
                type="text"
                ?disabled=${!_}
                maxlength=${String(n.maxBytes)}
                aria-label=${`${A} ${c+1}`}
                placeholder=${e.t(n.placeholderKey)}
                .value=${Y(C)}
                @change=${D=>e.entity.updateStringListRow(n.key,c,D.currentTarget.value)}
              />
            </div>`,renderActions:(C,c)=>ce(e.t(n.removeKey),()=>e.entity.removeStringListRow(n.key,c),!_)}):l}
    </div>`},x=(n,k,A,N,d)=>{let L=String(a?.[n]||""),C=`cfg-${n}`;return ge({id:C,label:k,description:d,disabled:!_,value:L,choices:A,emptyOptionLabel:N,onChange:c=>e.entity.stageSystemSetting(n,c,C)})},E=a?.area_pinned_entities||{},U=o.area_entities||{},H=(o.areas||[]).filter(n=>(U[n.id]?.length||0)>0||(E[n.id]?.length||0)>0),P=H.some(n=>n.id===e.selectedPinnedAreaId)?e.selectedPinnedAreaId:H[0]?.id||"",G=P?U[P]||[]:[],m=new Map(G.map(n=>[n.id,n])),T=P?E[P]||[]:[],M=new Set(T),u=G.filter(n=>!M.has(n.id)),R=u.some(n=>n.id===e.pendingPinnedAreaEntityId)?e.pendingPinnedAreaEntityId:"";return t`<section id="view-shared_entities">
    <div class="columns">
      <div class="column">
        ${V({id:"card-whole-home",handoffActive:e.isHandoffTarget("card-whole-home"),title:e.t("card.home_hub_weather"),subtitle:e.t("shared.home_hub_subtitle"),contentClass:"stack",body:t`<div class="settings-list">
              ${x("weather_entity",e.t("shared.weather_label"),o.weathers,e.t("common.none_option"))}
            </div>
            ${w.map(I)}`})}

        ${V({id:"card-voice-broadcasts",handoffActive:e.isHandoffTarget("card-voice-broadcasts"),title:e.t("card.voice_broadcasts"),subtitle:e.t("shared.voice_broadcasts_subtitle"),contentClass:"stack",body:t`<div class="settings-list">
              ${x("tts_entity",e.t("shared.tts_engine_label"),o.tts_engines,e.t("shared.tts_engine_auto"),e.t("shared.tts_engine_desc"))}
            </div>
            ${I(r)}
            ${f({key:"broadcast_phrases",prefix:"phrase",items:a?.broadcast_phrases||[],maxBytes:Ce.broadcast_phrase_max_bytes,titleKey:"shared.broadcast_phrases",ariaKey:"shared.phrase_aria",placeholderKey:"shared.phrase_placeholder",removeKey:"shared.remove_phrase"})}`})}

        ${V({id:"card-calendars",handoffActive:e.isHandoffTarget("card-calendars"),title:e.t("card.calendars"),subtitle:e.t("shared.calendars_subtitle"),headerActions:t`<button type="button" ?disabled=${!_||p.length>=re.calendar_entities} @click=${()=>e.entity.addStringListRow("calendar_entities","",re.calendar_entities)} class="btn btn-secondary btn-compact">${e.t("shared.add_calendar")}</button>`,body:Ee({id:"calendars-list",items:p,choices:o.calendars,disabled:!_,emptyOptionLabel:e.t("shared.choose_calendar"),emptyStateText:e.t("shared.empty_calendars"),selectAriaLabel:e.t("shared.calendar_aria"),removeAriaLabel:e.t("shared.remove_calendar"),onReorder:(n,k)=>e.entity.reorderStringListRows("calendar_entities",n,k),onChange:(n,k)=>e.entity.updateStringListRow("calendar_entities",n,k),onRemove:n=>e.entity.removeStringListRow("calendar_entities",n)})})}
      </div>

      <div class="column">
        ${V({id:"card-cameras-doorbell",handoffActive:e.isHandoffTarget("card-cameras-doorbell"),title:e.t("card.cameras_doorbell"),subtitle:e.t("shared.cameras_subtitle"),headerActions:t`<button type="button" ?disabled=${!_||h.length>=re.camera_entities} @click=${()=>e.entity.addStringListRow("camera_entities","",re.camera_entities)} class="btn btn-secondary btn-compact">${e.t("shared.add_camera")}</button>`,contentClass:"stack",body:t`<div class="settings-list">
              ${ge({id:"cfg-doorbell_noise_reduction",label:e.t("shared.doorbell_filter_label"),description:e.t("shared.doorbell_filter_desc"),disabled:!_,value:a?.doorbell_noise_reduction||"strong",rawOptions:[{value:"strong",label:e.t("shared.filter_strong")},{value:"light",label:e.t("shared.filter_light")},{value:"off",label:e.t("shared.filter_off")}],onChange:n=>e.entity.stageSystemSetting("doorbell_noise_reduction",n,"cfg-doorbell_noise_reduction")})}
            </div>

            ${Ee({id:"cameras-list",items:h,choices:o.cameras,disabled:!_,emptyOptionLabel:e.t("shared.choose_camera"),emptyStateText:e.t("shared.empty_cameras"),selectAriaLabel:e.t("shared.camera_aria"),removeAriaLabel:e.t("shared.remove_camera"),stacked:!0,slotLabel:n=>n===0?e.t("shared.camera_slot_primary"):e.t("shared.camera_slot_n",{index:n+1}),slotMeta:(n,k)=>{let A=We(e,n),N=A.meta,d=[];A.label&&d.push(t`<span class="chip chip-primary">${e.t("shared.cam_cap_label",{label:A.label})}</span>`);let L=_n[String(N?.stream_kind||"").trim().toLowerCase()];if(L&&d.push(t`<span class="chip">${e.t(L)}</span>`),N?.is_doorbell&&d.push(t`<span class="chip chip-primary">${e.t("shared.cam_cap_doorbell")}</span>`),A.showListen&&d.push(t`<span class="chip">${e.t("shared.cam_cap_listen")}</span>`),A.showTalk&&d.push(t`<span class="chip">${e.t("shared.cam_cap_talk")}</span>`),A.showReply&&d.push(t`<span class="chip">${e.t("shared.cam_cap_reply")}</span>`),A.unlockEntity){let c=ke(o.locks,A.unlockEntity)||ke(o.garages,A.unlockEntity);d.push(t`<span class="chip">${e.t("shared.cam_cap_unlock",{entity:oe(c?.name,A.unlockEntity)})}</span>`)}let C=k===0?t`<span class="help-text">${e.t("shared.camera_primary_hint")}</span>`:l;return!d.length&&C===l?l:t`${d.length?t`<span class="hub-slot-meta">${d}</span>`:l}${C}`},extraActions:n=>{let A=(n?We(e,n):null)?.label||oe(ke(o.cameras,n)?.name,n);return t`<button
                    type="button"
                    ?disabled=${!n||!_}
                    aria-label=${A?e.t("action.configure_item",{item:A}):l}
                    @click=${()=>ma(e,n)}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("action.configure")}
                  </button>
                  ${i?t`<button
                        type="button"
                        ?disabled=${!n}
                        aria-label=${A?e.t("shared.preview_camera_aria",{camera:A}):l}
                        @click=${()=>{e.entity.previewCamera(n)}}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("shared.preview")}
                      </button>`:l}`},onReorder:(n,k)=>e.entity.reorderStringListRows("camera_entities",n,k),onChange:(n,k)=>e.entity.updateStringListRow("camera_entities",n,k),onRemove:n=>e.entity.removeStringListRow("camera_entities",n)})}

            ${f({key:"doorbell_reply_phrases",prefix:"reply",items:a?.doorbell_reply_phrases||[],maxBytes:Ce.doorbell_reply_phrase_max_bytes,titleKey:"shared.doorbell_reply_phrases",ariaKey:"shared.doorbell_reply_aria",placeholderKey:"shared.doorbell_reply_placeholder",removeKey:"shared.remove_doorbell_phrase"})}

            ${i?e.cameraPreviewUrl?(()=>{let n=e.activeCameraPreviewEntity,A=(n?We(e,n):null)?.label||oe(ke(o.cameras,n)?.name,n);return t`<div id="cam-preview-box" class="cam-preview">
                      <div class="input-action-row">
                        <span class="field-label">${e.t("shared.preview_heading",{entity:A})}</span>
                        <button type="button" @click=${()=>{e.entity.previewCamera(n,!0)}} class="btn btn-secondary btn-compact">${e.t("action.refresh")}</button>
                        <button type="button" @click=${()=>e.entity.closeCameraPreview()} class="btn btn-text btn-compact">${e.t("action.close")}</button>
                      </div>
                      <img id="cam-preview-img" src=${e.cameraPreviewUrl} alt=${e.t("shared.camera_preview_alt")} />
                    </div>`})():l:t`<div role="status" class="alert alert-info">
                  <div class="alert-body">
                    <strong>${e.t("privacy.shield_title")}</strong>
                    <span>${e.t("privacy.shield_camera_desc")}</span>
                  </div>
                </div>`}`,footerActions:t`<button type="button" id="btn-shared-test-door-speaker" @click=${()=>e.openSystemSection("system_tools","card-doorbell-intercom-audio")} class="btn btn-text">${e.t("shared.test_door_speaker_link")}</button>`})}

        ${V({id:"card-area-pinned",handoffActive:e.isHandoffTarget("card-area-pinned"),title:e.t("card.area_pinned"),subtitle:e.t("shared.area_pinned_subtitle"),contentClass:"stack",body:H.length?t`<div class="settings-list">
                  ${ge({id:"sys-area-pinned-select",label:e.t("shared.area_pinned_area_label"),ariaLabel:e.t("shared.area_pinned_select_aria"),value:P,rawOptions:H.map(n=>{let k=(E[n.id]||[]).length;return{value:n.id,label:k>0?e.t("shared.area_pinned_count",{name:n.name,count:K(k,e.hass,0)}):n.name}}),onChange:n=>{e.selectedPinnedAreaId=n,e.pendingPinnedAreaEntityId="",e.host.requestUpdate()}})}
                </div>
                ${T.length?qe({id:"sys-area-pinned-list",ariaLabel:e.t("card.area_pinned"),items:T,overlay:e.localeOverlay,getKey:n=>`area-pin:${P}:${n}`,getLabel:n=>m.get(n)?.name||n,canMoveItem:()=>_,onReorder:(n,k)=>e.entity.reorderAreaPinnedEntities(P,n,k),renderContent:n=>{let k=m.get(n),A=k?.domain||n.split(".",1)[0]||"";return t`<div class="hub-slot-row">
                          <span>${k?.name||n}</span>
                          ${A?t`<span class="hub-slot-meta"><span class="chip">${Ia(e,A)}</span></span>`:l}
                        </div>`},renderActions:(n,k)=>ce(e.t("shared.area_pinned_remove_aria",{name:m.get(n)?.name||n}),()=>e.entity.removeAreaPinnedEntity(P,k),!_)}):t`<p class="empty-state">${e.t("shared.area_pinned_empty")}</p>`}
                ${u.length>0&&T.length<O.area_pinned_entities_max?t`<div class="input-action-row">
                      <select
                        id="sys-area-pinned-add"
                        ?disabled=${!_}
                        aria-label=${e.t("shared.area_pinned_add_aria")}
                        .value=${S(R)}
                        @change=${n=>{e.pendingPinnedAreaEntityId=n.currentTarget.value,e.host.requestUpdate()}}
                      >
                        <option value="" .selected=${S(R==="")}>${e.t("shared.area_pinned_add_placeholder")}</option>
                        ${u.map(n=>t`<option value=${n.id} .selected=${S(n.id===R)}>${`${n.name} (${Ia(e,n.domain)})`}</option>`)}
                      </select>
                      <button
                        type="button"
                        id="btn-area-pinned-add"
                        class="btn btn-secondary btn-compact"
                        ?disabled=${!_||!R}
                        @click=${()=>{P&&R&&e.entity.addAreaPinnedEntity(P,R)}}
                      >
                        ${e.t("shared.area_pinned_add_btn")}
                      </button>
                    </div>`:l}`:t`<p class="empty-state">${e.t("shared.area_pinned_no_areas")}</p>`})}

        ${V({id:"card-custom-colors",handoffActive:e.isHandoffTarget("card-custom-colors"),title:e.t("card.custom_colors"),subtitle:e.t("shared.colors_subtitle"),headerActions:t`<button type="button" ?disabled=${!_||y.length>=O.custom_colors_max} @click=${()=>e.tools.openColorWheelModal("system")} class="btn btn-secondary btn-compact">${e.t("shared.add_color")}</button>`,contentClass:"settings-list",body:t`<div id="sys-custom-colors-list" class="settings-list">
            ${y.length?y.map(n=>{let k=n.hex.toUpperCase(),A=`--swatch-color:${k}`;return q({descId:`custom-color-desc-${k}`,labelHtml:t`<span class="row-label"><span class="swatch" style=${A} aria-hidden="true"></span>${n.name||k}</span>`,description:t`<code>${k}</code>`,control:ce(e.t("shared.delete_color_aria",{name:n.name||k}),()=>e.entity.deleteCustomColor(k),!_)})}):t`<p class="empty-state">${e.t("shared.empty_colors")}</p>`}
          </div>`})}
      </div>
    </div>
  </section>`}var bn="https://github.com/slampton/ha-latter",yn="https://github.com/slampton/ha-latter/issues";function Ra(e){let a=e.state,o=a?.system_devices||[],h=o.filter(c=>c.kind!=="ble_tag"),p=o.length-h.length,y=(a?.system_config?.camera_entities||[]).map(c=>String(c||"").trim()).find(Boolean)||"",_=a?.system_config?.camera_configs||{},i=y?(a?.catalog?.cameras||[]).find(c=>c.id===y):void 0,w=y?String(_[y]?.label||"").trim()||oe(i?.name,y):"",r=!e.can("privacy.shielded"),g=e.can("intercom.test")&&!r,I=e.can("logs.read"),f=e.can("backup.manage"),x=e.can("security.admin"),E=!!(g&&y&&h.length>0),U=y?h.length?e.t("tools_sys.doorbell_desc_ready",{camera:w}):e.t("tools_sys.doorbell_desc_no_dev"):e.t("tools_sys.doorbell_desc_no_cam"),H=e.fieldErrors["ann-title"]||"",P=e.fieldErrors["ann-message"]||"",G=e.fieldErrors["sys-security-pin-input"]||"",m=e.hasSystemSecurityPin,T=e.announceMode==="broadcast",M=T&&e.announceTarget!=="all"&&e.announceTarget!=="occupied_areas"?"all":e.announceTarget,u=c=>{e.announceMode=c,c==="broadcast"&&e.announceTarget!=="all"&&e.announceTarget!=="occupied_areas"&&(e.announceTarget="all"),e.host.requestUpdate()},R=a?.system_info,n=R?.ha_version||e.hass?.config?.version||e.t("common.unknown"),k=R?.integration_version||a?.version||"",A=k?`v${k}`:e.t("common.unknown"),N=R?.supported_protocol_rev?R.min_protocol_rev&&R.min_protocol_rev!==R.supported_protocol_rev?`v${R.min_protocol_rev}\u2013v${R.supported_protocol_rev}`:`v${R.supported_protocol_rev}`:e.t("common.unknown"),d=`rev ${String(R?.studio_rev??94)}`,L=()=>r?t`<div role="status" class="alert alert-info">
          <div class="alert-body">
            <strong>${e.t("privacy.shield_title")}</strong>
            <span>${e.t("privacy.shield_intercom_desc")}</span>
          </div>
        </div>`:l,C=[[e.t("support.ha_version"),n],[e.t("support.integration_version"),A],[e.t("support.protocol_rev"),N],[e.t("support.studio_rev"),d],[e.t("support.managed_devices"),e.t("support.managed_devices_value",{total:o.length,displays:h.length,trackers:p})]];return t`<section id="view-system_tools">
    <div class="columns">
      <div class="column">
        ${V({id:"card-notifications-announcements",title:e.t("card.notifications_announcements"),subtitle:e.t("tools_sys.announce_subtitle"),contentClass:"stack",body:t`${L()}
            <div
              role="radiogroup"
              aria-label=${e.t("tools_sys.announce_mode_aria")}
              @keydown=${c=>Zt(c,["notify","broadcast"],e.announceMode,u,D=>`[data-mode="${D}"]`)}
              class="segmented"
            >
              <button type="button" data-mode="notify" tabindex=${T?"-1":"0"} aria-checked=${String(!T)} @click=${()=>u("notify")} role="radio">${e.t("tools_sys.screen_notification")}</button>
              <button type="button" data-mode="broadcast" tabindex=${T?"0":"-1"} aria-checked=${String(T)} @click=${()=>u("broadcast")} role="radio">${e.t("tools_sys.voice_broadcast")}</button>
            </div>

            <div class="stacked-field">
              <label for="ann-target">${e.t("tools_sys.target_label")}</label>
              <select
                id="ann-target"
                ?disabled=${r}
                .value=${S(M)}
                @change=${c=>{e.announceTarget=c.currentTarget.value||"all",e.host.requestUpdate()}}
              >
                <option value="all" .selected=${S(M==="all")}>
                  ${e.t(T?"tools_sys.all_broadcast_speakers":"tools_sys.all_displays")}
                </option>
                <option value="occupied_areas" .selected=${S(M==="occupied_areas")}>${e.t("tools_sys.occupied_areas_only")}</option>
                ${T?l:h.map(c=>t`<option value=${c.device_slug} .selected=${S(M===c.device_slug)}>${e.t("tools_sys.device_prefix",{title:c.title})}</option>`)}
              </select>
            </div>

            ${T?l:t`<div class="stacked-field">
                    <label for="ann-title">${e.t("tools_sys.notification_title")}</label>
                    <input
                      type="text"
                      id="ann-title"
                      ?disabled=${r}
                      maxlength=${String(O.announce_title_max_len)}
                      aria-invalid=${H?"true":l}
                      aria-describedby=${H?"ann-title-error":l}
                      placeholder=${e.t("tools_sys.notification_title_placeholder")}
                      .value=${Y(e.announceTitle)}
                      @input=${c=>{e.fieldErrors["ann-title"]&&e.clearFieldError("ann-title"),e.announceTitle=c.currentTarget.value}}
                    />
                    ${H?t`<span id="ann-title-error" class="field-error-text">${H}</span>`:l}
                  </div>
                  <div class="list-row-main">
                    <div class="stacked-field">
                      <label for="ann-priority">${e.t("tools_sys.priority")}</label>
                      <select
                        id="ann-priority"
                        ?disabled=${r}
                        .value=${S(e.announcePriority)}
                        @change=${c=>{e.announcePriority=c.currentTarget.value}}
                      >
                        <option value="normal" .selected=${S(e.announcePriority==="normal")}>${e.t("tools_sys.priority_normal")}</option>
                        <option value="warning" .selected=${S(e.announcePriority==="warning")}>${e.t("tools_sys.priority_warning")}</option>
                        <option value="critical" .selected=${S(e.announcePriority==="critical")}>${e.t("tools_sys.priority_critical")}</option>
                      </select>
                    </div>
                    <label class="inline-switch">
                      <input
                        type="checkbox"
                        role="switch"
                        ?disabled=${r}
                        .checked=${S(e.announceIncludeCamera)}
                        @change=${c=>{e.announceIncludeCamera=c.currentTarget.checked}}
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
                ?disabled=${r}
                maxlength=${String(O.announce_message_max_len)}
                aria-invalid=${P?"true":l}
                aria-describedby=${P?"ann-message-error":l}
                placeholder=${e.t("tools_sys.message_placeholder")}
                .value=${Y(e.announceMessage)}
                @input=${c=>{e.fieldErrors["ann-message"]&&e.clearFieldError("ann-message"),e.announceMessage=c.currentTarget.value}}
              ></textarea>
              ${P?t`<span id="ann-message-error" class="field-error-text">${P}</span>`:l}
            </div>

            <div class="input-action-row">
              <button
                type="button"
                id="btn-send-announcement"
                ?disabled=${!g||e.isCommandPending("send_announcement")}
                @click=${()=>{e.tools.sendAnnouncement()}}
                class="btn btn-primary"
              >
                ${e.t("tools_sys.send_now")}
              </button>
              ${T?t`<button type="button" id="btn-configure-broadcast-speakers" @click=${()=>e.openSystemSection("shared_entities","card-voice-broadcasts")} class="btn btn-text">${e.t("tools_sys.configure_broadcast_speakers")}</button>`:l}
            </div>`})}

        ${V({id:"card-doorbell-intercom-audio",handoffActive:e.isHandoffTarget("card-doorbell-intercom-audio"),title:e.t("card.doorbell_intercom_audio"),subtitle:e.t("tools_sys.doorbell_subtitle"),contentClass:"stack",body:t`${L()}
            <div class="settings-list">
              ${q({label:e.t("tools_sys.source_device"),forId:"doorbell-test-device",description:e.t("tools_sys.source_device_desc"),control:t`<select
                  id="doorbell-test-device"
                  ?disabled=${!E}
                  .value=${S(e.doorbellTestSubentryId)}
                  @change=${c=>{e.doorbellTestSubentryId=c.currentTarget.value,e.host.requestUpdate()}}
                >
                  ${h.length?h.map(c=>t`<option value=${c.subentry_id} .selected=${S(c.subentry_id===e.doorbellTestSubentryId)}>${c.title}</option>`):t`<option value="" .selected=${S(!e.doorbellTestSubentryId)}>${e.t("tools_sys.no_latter_devices")}</option>`}
                </select>`})}
              ${q({id:"row-doorbell-test-reply",label:e.t("tools_sys.test_door_reply"),forId:"doorbell-test-reply",description:U,stacked:!0,control:t`<div class="input-action-row">
                  <input
                    type="text"
                    id="doorbell-test-reply"
                    maxlength=${String(O.doorbell_test_reply_max_len)}
                    placeholder=${e.t("tools_sys.doorbell_reply_placeholder")}
                    ?disabled=${!E}
                    .value=${Y(e.doorbellTestReply)}
                    @input=${c=>{e.doorbellTestReply=c.currentTarget.value}}
                  />
                  <button
                    type="button"
                    id="btn-play-door-speaker"
                    ?disabled=${!E||e.isCommandPending("test_doorbell_speaker")}
                    @click=${()=>{e.entity.testDoorbellSpeaker()}}
                    class="btn btn-primary btn-compact"
                  >
                    ${e.t("tools_sys.play_door_speaker")}
                  </button>
                  ${y?l:t`<button type="button" @click=${()=>e.openSystemSection("shared_entities","card-cameras-doorbell")} class="btn btn-text btn-compact">${e.t("action.open_shared_entities")}</button>`}
                </div>`})}
            </div>`})}

        ${I?t`<details
              id="card-system-logs"
              ?open=${e.logsOpen}
              @toggle=${c=>{e.tools.onToggleLogsDetails(c.currentTarget.open),e.host.requestUpdate()}}
              class="card"
            >
              <summary class="card-header">
                <span class="card-heading"><span class="card-title">${e.t("card.system_device_logs")}</span></span>
              </summary>
              ${e.logsOpen?t`<div class="card-content stack">
                    <div class="input-action-row">
                      <select
                        aria-label=${e.t("tools_sys.logs_filter_aria")}
                        .value=${S(e.logFilter)}
                        @change=${c=>{e.logFilter=c.currentTarget.value||"all",e.host.requestUpdate()}}
                      >
                        <option value="all" .selected=${S(e.logFilter==="all")}>${e.t("tools_sys.logs_all")}</option>
                        <option value="latter" .selected=${S(e.logFilter==="latter")}>${e.t("tools_sys.logs_studio")}</option>
                        <option value="errors" .selected=${S(e.logFilter==="errors")}>${e.t("tools_sys.logs_errors")}</option>
                        ${o.map(c=>t`<option value=${`device:${c.device_slug}`} .selected=${S(e.logFilter===`device:${c.device_slug}`)}>${e.t("tools_sys.device_prefix",{title:c.title})}</option>`)}
                      </select>
                      <button type="button" @click=${()=>{e.refreshLogsOnly()}} class="btn btn-secondary btn-compact">${e.t("tools_sys.refresh_logs")}</button>
                      <button type="button" @click=${()=>{e.tools.copyLogsToClipboard()}} class="btn btn-secondary btn-compact">${e.t("tools_sys.copy_logs")}</button>
                      <button type="button" id="btn-clear-internal-logs" ?disabled=${!x} @click=${()=>{e.tools.clearInternalLogs()}} class="btn btn-text btn-compact">${e.t("tools_sys.clear_logs")}</button>
                      <button type="button" @click=${()=>e.openHaPage("/config/logs")} class="btn btn-text btn-compact">${e.t("action.open_ha_logs")}</button>
                    </div>
                    <pre tabindex="0" role="region" aria-label=${e.t("tools_sys.logs_output_aria")} class="log-output">${e.tools.formatVisibleLogs()}</pre>
                  </div>`:l}
            </details>`:l}
      </div>

      <div class="column">
        ${V({id:"card-backup-restore",handoffActive:e.isHandoffTarget("card-backup-restore"),title:e.t("card.backup_restore"),subtitle:e.t("tools_sys.backup_subtitle"),contentClass:"stack",body:t`<div class="stacked-field">
              <label for="bkp-scope-select">${e.t("tools_sys.export_scope")}</label>
              <div class="input-action-row">
                <select
                  id="bkp-scope-select"
                  .value=${S(e.backupExportScope)}
                  @change=${c=>{e.backupExportScope=c.currentTarget.value,e.host.requestUpdate()}}
                >
                  <option value="system" .selected=${S(e.backupExportScope==="system")}>${e.t("tools_sys.entire_system")}</option>
                  ${o.map(c=>t`<option value=${`device:${c.subentry_id}`} .selected=${S(e.backupExportScope===`device:${c.subentry_id}`)}>${e.t("tools_sys.device_prefix",{title:c.title})}</option>`)}
                </select>
                <button type="button" id="btn-download-backup" ?disabled=${!f} @click=${()=>{e.tools.exportBackup()}} class="btn btn-secondary">${e.t("action.download_backup")}</button>
              </div>
            </div>

            <div class="stacked-field">
              <label for="input-restore-backup">${e.t("tools_sys.restore_from_backup")}</label>
              <input
                type="file"
                id="input-restore-backup"
                accept=".json,application/json"
                @change=${c=>{let D=c.currentTarget;e.selectedBackupFile=D.files?.[0]??null,e.host.requestUpdate()}}
              />
            </div>

            <div class="stacked-field">
              <label for="bkp-restore-device">${e.t("tools_sys.target_device_restore")}</label>
              <select
                id="bkp-restore-device"
                .value=${S(e.backupRestoreSubentryId)}
                @change=${c=>{e.backupRestoreSubentryId=c.currentTarget.value,e.host.requestUpdate()}}
              >
                <option value="" .selected=${S(!e.backupRestoreSubentryId)}>${e.t("tools_sys.auto_system_backup")}</option>
                ${o.map(c=>t`<option value=${c.subentry_id} .selected=${S(c.subentry_id===e.backupRestoreSubentryId)}>${c.title}</option>`)}
              </select>
            </div>

            <div class="input-action-row">
              <button type="button" id="btn-restore-backup" ?disabled=${!f||!e.selectedBackupFile} @click=${()=>{e.tools.requestRestoreFromUploadedFile()}} class="btn btn-primary">${e.t("action.restore_backup")}</button>
            </div>`})}

        ${V({id:"card-perimeter-security",handoffActive:e.isHandoffTarget("card-perimeter-security"),title:e.t("card.perimeter_security_signing"),subtitle:e.t("tools_sys.security_signing_subtitle"),contentClass:"settings-list",body:t`${q({forId:"sys-security-pin-input",label:e.t("tools_sys.system_pin_label"),description:e.t("tools_sys.system_pin_desc"),stacked:!0,control:t`<div class="input-action-row">
                <span id="sys-security-pin-status" class="chip ${m?"chip-success":""}">
                  ${e.t(m?"status.pin_configured":"status.pin_not_set")}
                </span>
                <input
                  type=${e.showSystemPin?"text":"password"}
                  id="sys-security-pin-input"
                  inputmode="numeric"
                  pattern="[0-9]*"
                  maxlength=${String(Ce.pin_max_digits)}
                  autocomplete="new-password"
                  aria-invalid=${G?"true":l}
                  aria-describedby=${G?"sys-security-pin-error":l}
                  placeholder=${e.t(m?"tools_sys.pin_replace_placeholder":"tools_sys.pin_digits_placeholder")}
                  .value=${Y(e.systemPinDraft)}
                  @input=${c=>{e.fieldErrors["sys-security-pin-input"]&&e.clearFieldError("sys-security-pin-input"),e.systemPinDraft=c.currentTarget.value,e.host.requestUpdate()}}
                />
                <button
                  type="button"
                  id="btn-toggle-sys-pin"
                  aria-pressed=${String(e.showSystemPin)}
                  aria-label=${e.t(e.showSystemPin?"action.hide_pin":"action.show_pin")}
                  @click=${()=>{e.showSystemPin=!e.showSystemPin,e.host.requestUpdate()}}
                  class="btn btn-secondary btn-compact pin-toggle-btn"
                >
                  ${e.t(e.showSystemPin?"action.hide_pin":"action.show_pin")}
                </button>
                <button type="button" id="btn-save-security-pin" ?disabled=${!x||e.pinBusy||!e.systemPinDraft.trim()} @click=${()=>{e.tools.saveSecurityPin("system")}} class="btn btn-primary btn-compact">${e.t("tools_sys.save_pin")}</button>
                ${m?t`<button type="button" id="btn-clear-security-pin" ?disabled=${!x||e.pinBusy} @click=${()=>e.tools.requestClearSecurityPin("system")} class="btn btn-danger btn-compact">${e.t("tools_sys.clear_pin")}</button>`:l}
              </div>
              ${G?t`<span id="sys-security-pin-error" class="field-error-text">${G}</span>`:l}`})}
            ${q({label:e.t("tools_sys.signing_key_label"),description:e.t("tools_sys.signing_key_desc"),control:t`<button type="button" id="btn-rotate-signing-key" ?disabled=${!x} @click=${()=>e.tools.requestRotateSigningKey()} class="btn btn-secondary btn-compact">${e.t("tools_sys.rotate_signing_key")}</button>`})}`})}

        ${V({id:"card-support-diagnostics",handoffActive:e.isHandoffTarget("card-support-diagnostics"),title:e.t("card.support_diagnostics"),subtitle:e.t("card.support_subtitle"),contentClass:"stack",footerActions:t`<a href=${bn} target="_blank" rel="noopener noreferrer" class="btn btn-text">${e.t("support.documentation")}${rt(e.t("shell.opens_new_tab"))}</a>
            <a href=${yn} target="_blank" rel="noopener noreferrer" class="btn btn-text">${e.t("support.report_issue")}${rt(e.t("shell.opens_new_tab"))}</a>`,body:t`<div class="kv-list">${C.map(([c,D])=>t`<div class="kv-row"><span>${c}</span><strong>${D}</strong></div>`)}</div>
            <div class="input-action-row">
              <button type="button" id="btn-download-system-diagnostics" @click=${()=>{e.tools.downloadSystemDiagnostics()}} class="btn btn-primary">${e.t("support.download_system_diagnostics")}</button>
              <button type="button" id="btn-copy-system-info" @click=${()=>{e.tools.copySystemInfoSummary()}} class="btn btn-secondary">${e.t("support.copy_summary")}</button>
            </div>`})}
      </div>
    </div>
  </section>`}function js(e,a){switch(Jt(a),ta(a.host,"data",Fe),e){case"system_shared":return Ma(a);case"system_photos":return Ta(a);case"system_remotes":return Ea(a);case"system_groups":return Sa(a);case"system_presence":return t`<latter-system-presence-view .store=${a}></latter-system-presence-view>`;case"system_tools":return Ra(a);default:return xa(a)}}export{js as renderSystemBundleView};
/*! Bundled license information:

lit-html/directives/guard.js:
  (**
   * @license
   * Copyright 2018 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)
*/
