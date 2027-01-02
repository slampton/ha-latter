// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as _a,b as Ye,c as ma}from"./latter-studio-chunk-chunk-3R77ZBD5.js";import{a as pa,b as ua}from"./latter-studio-chunk-chunk-4KMEUV6G.js";import{$ as ut,K as Jt,M as qe,N as ta,O as na,P as sa,T as je,V as Le,X as oa,Y as We,Z as Ie,_ as ke,aa as ca,ba as ra,ca as da,m as Qt,s as dt,t as Xt}from"./latter-studio-chunk-chunk-KVG4CMS2.js";import{$a as Ee,A as Ot,Ca as V,Cb as ea,Da as Ue,Db as aa,E as Bt,Ea as ot,Eb as q,F as Pt,Fa as Ft,Fb as z,G as Ht,Ga as qt,Gb as fe,H as Kt,Ha as Ge,Hb as pt,I as Nt,Ia as pe,Ja as jt,Jb as ia,Ka as Wt,La as Ae,Mb as la,O as t,P as lt,Q as s,S as Vt,T as Ut,Ta as Yt,U as f,V as Z,W as de,Wa as zt,Xa as Fe,a as xe,ab as $e,b as R,bb as ue,cb as ct,db as Zt,eb as rt,f as Ct,g as xt,h as Tt,ha as Pe,i as At,ia as Te,j as Et,ja as He,ka as Ke,la as Ne,lb as _e,r as Lt,s as It,u as Rt,ua as Ve,va as Gt,w as Mt,y as Dt,ya as ve}from"./latter-studio-chunk-chunk-MH6ISX6C.js";var ba=[{id:"display",labelKey:"batch.cat_display"},{id:"interface",labelKey:"batch.cat_interface"},{id:"audio",labelKey:"batch.cat_audio"},{id:"power",labelKey:"batch.cat_power"},{id:"presence",labelKey:"batch.cat_presence"},{id:"system",labelKey:"batch.cat_system"}],Ka={brightness:"batch.sub_brightness",screensaver:"batch.sub_screensaver",colors_wallpapers:"batch.sub_colors_wallpapers",voice_visuals:"batch.sub_voice_visuals",home_screen:"batch.sub_home_screen",clock_time:"batch.sub_clock_time",calendar:"batch.sub_calendar",music:"batch.sub_music",cameras:"batch.sub_cameras",weather_sky:"batch.sub_weather_sky",apps_launchers:"batch.sub_apps_launchers",voice_assistant:"batch.sub_voice_assistant",wake_word_sensitivity:"batch.sub_wake_word_sensitivity",sound_playback:"batch.sub_sound_playback",sleep_wake:"batch.sub_sleep_wake",dnd_notifications:"batch.sub_dnd_notifications",bedtime:"batch.sub_bedtime",area_tracking:"batch.sub_area_tracking",security:"batch.sub_security"};function ga(e,a,c){let h=a.pref_key||"",p=Ve[h];if(!p||e.batchDraft.has(h))return!0;let y=c.find(l=>l.pref_key===p.sensKey);if(!y)return!1;let _=e.groups.getEffectiveBatchValue(y);return _.staged||!_.mixed?_.value==="custom":e.groups.filteredControlTargets(y).some(l=>String(l.state)==="custom")}function ya(e,a,c,h){if(a==="wallpaper_cycle_minutes"||a==="screensaver_cycle_minutes"){let _=Number(c);if(Number.isFinite(_))return Ht(l=>e.t(l),_,h[c]||e.t("dev_display.rot_custom_minutes",{minutes:V(_,e.hass,0)}))}if(a==="device_remote_group"){if(c==="area_auto"||c==="")return e.t("groups.remote_match_area");if(c==="all")return e.t("groups.remote_all_system");if(c.startsWith("group:")){let _=c.slice(6),l=(e.state?.system_config?.remote_groups||[]).find(k=>k.id===_);return l?e.t("groups.remote_group_prefix",{name:l.name}):h[c]||e.t("dialogs.remote_missing_group",{id:_})}}let p=a?e.tPrefOption(a,c):c,y=p!==c?p:h[c]||p;return a?Yt(a,c,y):y}function Na(e,a,c){let h=e.groups.filteredControlTargets(a);if(!h.length)return s;let p=a.pref_key||"";if(p in Ve&&!ga(e,a,c))return s;let{value:y,mixed:_,staged:l}=e.groups.getEffectiveBatchValue(a),k=p==="day_brightness"||p==="night_brightness"?c.find(b=>b.pref_key==="auto_brightness_mode"):void 0,r=k?e.groups.getEffectiveBatchValue(k):null,T=!!(r&&(r.staged||!r.mixed)&&r.value==="ambient_light"),$=T&&p==="day_brightness"?e.t("dev_display.bright_brightness_label"):T&&p==="night_brightness"?e.t("dev_display.dark_brightness_label"):p?e.tPrefLabel(p,Ge(a.name)):Ge(a.name),S=Ge(a.section_title||a.section),A=h.length===1?e.t("batch.row_meta_one",{section:S}):e.t("batch.row_meta_many",{section:S,count:V(h.length,e.hass,0)}),L=p==="screensaver_brightness"?` \u2022 ${e.t("batch.screensaver_auto_brightness_hint")}`:"",G=`${A}${L}${_?` \u2022 ${e.t("batch.mixed_hint")}`:""}`,K=a.option_labels||{},B=e.can("groups.write"),F=l?t`<span class="chip chip-primary">${e.t("batch.staged_badge")}</span>`:_?t`<span class="chip chip-warning">${e.t("batch.mixed_badge")}</span>`:s;if(a.domain==="select"&&(p==="wallpaper_source"||p==="screensaver_photo_source")){let b=p==="screensaver_photo_source",D=new Set,M=[{id:"__off__",name:K[""]||e.t("groups.pool_off")}];for(let u of a.options||[])!u||D.has(u)||(D.add(u),M.push({id:u,name:ya(e,p,u,K)}));return y&&!D.has(y)&&(D.add(y),M.push({id:y,name:e.photoKnownMetaCache.get(y)?.name||y})),z({label:$,description:G,control:t`<div class="input-action-row">
        ${F}
        ${sa({id:`batch-ctrl-${p}`,value:_&&!l?"":y||"__off__",options:M,ariaLabel:$,placeholder:_&&!l?e.t("batch.mixed_badge"):K[""]||e.t("groups.pool_off"),allowClear:!1,disabled:!B,maxResults:80,host:e.host,overlay:e.localeOverlay,onChange:u=>e.groups.stageBatchSetting(p,u==="__off__"?"":u)})}
        <button
          type="button"
          ?disabled=${!B}
          @click=${()=>e.entity.openPhotoPickerModal(b?"batch_screensaver":"batch_wallpaper",{singleOnly:!0,batchKey:p,initialSelectedIds:y?[y]:[]})}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("photo_picker.choose_photo_btn")}
        </button>
      </div>`})}if(a.domain==="select"||a.domain==="switch"||a.domain==="number")return We(e,p,{label:$,description:G,binding:{kind:"batch",control:a,curState:y,mixed:_,staged:l,statusBadge:F,formatOptionLabel:b=>ya(e,p,b,K)}});if(a.domain==="color"){let b=Ae(y)?y.toUpperCase():"#3898FF";return z({label:$,description:G,control:t`${F}
        <div class="color-inline-group">
          <input
            type="color"
            aria-label=${$}
            ?disabled=${!B}
            .value=${f(b)}
            @change=${D=>e.groups.stageBatchColor(a,D.currentTarget.value)}
          />
          <input
            type="text"
            maxlength="7"
            placeholder=${_&&!l?e.t("batch.mixed_badge"):"#RRGGBB"}
            spellcheck="false"
            autocorrect="off"
            autocapitalize="none"
            aria-label=${e.t("dialogs.cw_hex_aria")}
            ?disabled=${!B}
            .value=${Z(_&&!l?"":b)}
            @change=${D=>{let M=D.currentTarget,u=M.value.trim().toUpperCase();Ae(u)?(M.value=u,e.groups.stageBatchColor(a,u)):M.value=_&&!l?"":b}}
          />
        </div>`})}if(a.domain==="pills"&&a.options?.length){let b=e.groups.getEffectiveBatchPillStates(a),D=b.some(M=>M.staged)?t`<span class="chip chip-primary">${e.t("batch.staged_badge")}</span>`:b.some(M=>M.state==="mixed")?t`<span class="chip chip-warning">${e.t("batch.mixed_badge")}</span>`:s;return z({label:$,description:G,stacked:!0,control:t`<div role="group" aria-label=${$} class="pill-list">
        ${D}
        ${b.map(M=>{let u=M.state==="on",P=M.state==="mixed";return t`<span class="pill ${u?"enabled":""}">
            <button
              type="button"
              aria-pressed=${P?"mixed":u?"true":"false"}
              ?disabled=${!B}
              @click=${()=>e.groups.stageBatchPillToggle(a,M.token)}
              class="pill-toggle"
            >
              ${P?e.t("batch.mixed_pill_suffix",{label:M.label}):M.label}
            </button>
          </span>`})}
      </div>`})}return z({label:$,description:G,control:t`${F}<span class="chip">${_?e.t("batch.mixed_badge"):y}</span>`})}function ha(e,a,c){let h=[],p=new Map;for(let y of a){let _=Na(e,y,c);if(_===s)continue;let l=String(y.subgroup||"").trim(),k=p.get(l);k||(k={subgroup:l,rows:[]},p.set(l,k),h.push(k)),k.rows.push(_)}return h.map(y=>{let _=y.subgroup?Ka[y.subgroup]:void 0;return t`<div class="settings-list">
      ${_?t`<h3 class="subsection-title">${e.t(_)}</h3>`:s}
      ${y.rows}
    </div>`})}function va(e,a,c,h=e.groups.getBatchControls()){let y=[...[{value:"all",label:e.t("batch.all_latter_devices")},{value:"online",label:e.t("batch.online_devices")},{value:"roaming",label:e.t("batch.roaming_devices")},{value:"stationary",label:e.t("batch.stationary_devices")}],...a.map(b=>({value:`group:${b.id}`,label:b.name})),{value:"group:custom",label:e.t("common.custom")}],_=y.some(b=>b.value===(e.batchTargetFilter||"all"))&&e.batchTargetFilter||"all",l=e.batchCategoryFilter||"all",k=y.find(b=>b.value===_)?.label||_.replace(/^group:/,""),r=e.groups.matchingBatchDevices(),T=new Set(c.map(b=>b.subentry_id)),$=T.has(e.batchCopySourceSubentryId)?e.batchCopySourceSubentryId:T.has(e.activeSubentryId)?e.activeSubentryId:c[0]?.subentry_id||"",S=e.groups.batchDraftCount,A=e.groups.hasBatchDraft,L=e.groups.previewBatchDetachmentCount(),G=e.can("groups.write"),K=r.length===1?e.t("batch.apply_to_one"):e.t("batch.apply_to_n",{count:V(r.length,e.hass,0)}),B=[{btnKey:"batch.push_dock",labelKey:"card.app_dock",keys:["dock_items"]},{btnKey:"batch.push_pinned",labelKey:"dialogs.pinned_label",keys:["pinned_items","pinned_page_titles"]},{btnKey:"batch.push_clocks",labelKey:"dialogs.world_clocks_label",keys:["world_clocks"]}],F=()=>!c.length||!r.length?s:t`<div class="settings-list">
          <h3 class="subsection-title">${e.t("batch.copy_lists_title")}</h3>
          ${z({forId:"batch-copy-source",label:e.t("batch.template_device"),description:e.t("batch.template_device_desc",{target:k}),control:t`<select
              id="batch-copy-source"
              .value=${f($)}
              @change=${b=>{e.batchCopySourceSubentryId=b.currentTarget.value,e.host.requestUpdate()}}
            >
              ${c.map(b=>t`<option value=${b.subentry_id} .selected=${f(b.subentry_id===$)}>${b.title}</option>`)}
            </select>`})}
          <div class="input-action-row">
            ${B.map(b=>t`<button
                type="button"
                ?disabled=${!G}
                @click=${()=>{let D=e.t(b.labelKey);if(r.length<=1){e.groups.applyBatchCopyFromDevice($,b.keys);return}let M=c.find(u=>u.subentry_id===$)?.title||$;e.openConfirm({kind:"batch_copy_list",title:e.t("batch.confirm_push_list_title",{listLabel:D,target:k}),consequence:e.t("batch.confirm_push_list_body",{listLabel:D,device:M}),confirmLabel:e.t("batch.confirm_push_list_confirm"),danger:!1,blastRadiusCount:r.length,onConfirm:async()=>{await e.groups.applyBatchCopyFromDevice($,b.keys)}})}}
                class="btn btn-secondary btn-compact"
              >
                ${e.t(b.btnKey)}
              </button>`)}
          </div>
        </div>`;return q({id:"card-batch-controls",title:e.t("batch.title"),subtitle:e.t("batch.subtitle"),headerActions:t`${A?t`<span class="chip chip-primary">${e.t("batch.staged_count",{count:V(S,e.hass,0)})}</span>`:s}
      <select
        id="batch-target-filter"
        aria-label=${e.t("batch.target_filter_aria")}
        .value=${f(_)}
        @change=${b=>e.groups.setBatchTargetFilter(b.currentTarget.value||"all")}
      >
        ${y.map(b=>t`<option value=${b.value} .selected=${f(_===b.value)}>${b.label}</option>`)}
      </select>
      <select
        id="batch-cat-filter"
        aria-label=${e.t("batch.category_filter_aria")}
        .value=${f(l)}
        @change=${b=>{e.batchCategoryFilter=b.currentTarget.value||"all",e.host.requestUpdate()}}
      >
        <option value="all" .selected=${f(l==="all")}>${e.t("batch.all_categories")}</option>
        ${ba.map(b=>t`<option value=${b.id} .selected=${f(l===b.id)}>${e.t(b.labelKey)}</option>`)}
      </select>`,contentClass:"stack",body:r.length?t`<div class="help-text">
            ${e.t("batch.target_summary",{count:V(r.length,e.hass,0),names:r.map(b=>b.title).join(", ")})}
          </div>
          ${A&&L>0?t`<div role="status" class="alert alert-warning">
                <div class="alert-body">
                  <span>${L===1?e.t("batch.detachment_note_one"):e.t("batch.detachment_note_many",{count:V(L,e.hass,0)})}</span>
                </div>
              </div>`:s}
          <div id="system-controls-list" class="stack">
            ${l==="all"?ba.map(b=>{let D=h.filter(n=>n.section===b.id),M=D.some(n=>e.groups.filteredControlTargets(n).length>0&&(!(n.pref_key&&n.pref_key in Ve)||ga(e,n,h))),u=b.id==="interface"&&c.length>0&&r.length>0;if(!M&&!u)return s;let P=e.openBatchCategories.has(b.id);return t`<details
                    ?open=${P}
                    @toggle=${n=>{if(n.target!==n.currentTarget)return;let C=n.currentTarget.open;e.openBatchCategories.has(b.id)!==C&&(C?e.openBatchCategories.add(b.id):e.openBatchCategories.delete(b.id),e.host.requestUpdate())}}
                    class="sub-collapsible"
                  >
                    <summary>${e.t(b.labelKey)}</summary>
                    ${P?t`<div class="card-content stack">
                          ${ha(e,D,h)}
                          ${b.id==="interface"?F():s}
                        </div>`:s}
                  </details>`}):(()=>{let b=ha(e,h.filter(M=>M.section===l),h),D=l==="interface"?F():s;return!b.length&&D===s?t`<p class="empty-state">${e.t("batch.empty_category")}</p>`:t`${b}${D}`})()}
          </div>`:t`<p class="empty-state">${_==="all"?e.t("batch.empty_all"):e.t("batch.empty_target",{target:k})}</p>`,footerActions:r.length?t`<button type="button" id="btn-batch-reset" ?disabled=${!A||e.groups.batchBusy} @click=${()=>e.groups.resetBatchDraft()} class="btn btn-secondary">${e.t("batch.reset_staged")}</button>
          <button type="button" id="btn-batch-apply" ?disabled=${!A||e.groups.batchBusy||!G} @click=${()=>e.groups.requestApplyBatchDraft()} class="btn btn-primary">${K}</button>`:s})}var Va=["tap_to_wake","pickup_to_wake","battery_screen_timeout","docked_screen_timeout","battery_hibernate_timeout","wake_word_mode","ble_beacon_mode"],Ua=["time_format","clock_face","show_clock_seconds","clock_show_weather","clock_show_alarm","show_utc_clock"],Ga=["music_default_tab","album_art_style","music_overlay_style","music_auto_open","album_sort_order","artist_album_sort_order","podcast_sort_order"],Fa=["camera_framing","camera_carousel_interval","camera_stream_mode","camera_hud_timeout","camera_doorbell_popup"];function $a(e,a,c,h,p,y,_){let l=p.find(k=>k.subentry_id===h)?.title||h;e.openConfirm({kind:"copy_group_baseline",title:e.t("groups.confirm_copy_title",{group:a.name}),consequence:_?e.t("groups.confirm_copy_list_body",{listLabel:_,device:l,group:a.name}):e.t("groups.confirm_copy_body",{group:a.name,device:l}),confirmLabel:e.t("groups.confirm_copy_confirm"),danger:!1,blastRadiusCount:c>0?c:null,onConfirm:async()=>{await e.groups.copyDeviceToGroupBaseline(a.id,h,y)}})}function fa(e,a,c,h){let p=a.id,y=e.openGroupIds.has(p);return t`<details
    ?open=${y}
    @toggle=${_=>{if(_.target!==_.currentTarget)return;let l=_.currentTarget.open;e.openGroupIds.has(p)!==l&&(l?e.openGroupIds.add(p):e.openGroupIds.delete(p),e.host.requestUpdate())}}
    class="sub-collapsible"
  >
    <summary>${e.t("groups.baseline_settings")}</summary>
    ${y?(()=>{let _=oa(a,c),l=a.device_config||{},k=e.can("groups.write"),r=e.groupCopySourceDrafts.get(p)||e.activeSubentryId||h[0]?.subentry_id||"",T=_.has_battery===!1,$=(v,Q=l[v],m,U=!0)=>{let g=T&&v==="screensaver_mode"&&Q==="docked_only"?"always":Q,o=T&&v==="screensaver_mode"?["docked_only"]:m,W=T&&v==="screensaver_mode"?oe=>oe==="always"?e.t("dev_display.screensaver_mode_enabled"):e.tPrefOption("screensaver_mode",oe):void 0;return We(e,v,{label:T&&v==="docked_screen_timeout"?e.t("dev_power.screen_off_timeout_label"):void 0,binding:{kind:"group",group:a,caps:_,currentVal:g,excludeOptions:o,optionLabel:W,extraGate:U}})},S=a.include_display?[String(l.wallpaper_source||"").trim(),String(l.screensaver_photo_source||"").trim()].filter(v=>!!v&&!e.photoKnownMetaCache.has(v)):[];S.length>0&&e.ws.hass&&queueMicrotask(()=>{e.entity.resolvePhotoMetaByIds(S)});let A=v=>Nt((Q,m)=>e.t(Q,m),v).map(Q=>({value:String(Q.value),label:Q.label})),L=String(l.screensaver_mode??"docked_only")==="never",G=String(l.screensaver_style??"clock_face"),K=l.home_screen_enabled!==!1,B=l.weather_background!==!1,F=l.activity_card!==!1,b=e.state?.system_config?.remote_groups||[],D=[{value:"area_auto",label:e.t("groups.remote_match_area")},...b.map(v=>({value:`group:${v.id}`,label:e.t("groups.remote_group_prefix",{name:v.name})})),{value:"all",label:e.t("groups.remote_all_system")}],M=e.state?.system_config?.camera_entities||[],u=e.state?.system_config?.camera_configs||{},P=new Map((e.state?.catalog?.cameras||[]).map(v=>[v.id,v])),n=v=>String(u[v]?.label||"").trim()||pe(P.get(v)?.name,v),C=String(l.camera_pinned_entity||"").trim(),x=M.includes(C)?C:"",N=e.entity.getPrefSpec("camera_default_view"),d=N?.options||[],I=typeof l.camera_default_view=="string"&&d.includes(l.camera_default_view)?l.camera_default_view:String(N?.default??d[0]??"grid"),E=I==="pinned"&&!x?"grid":I,w=Array.isArray(l.dock_items)?l.dock_items.length:Lt.length,H=Array.isArray(l.pinned_items)?l.pinned_items.length:0,Y=typeof l.world_clocks=="string"?l.world_clocks.trim():"",ee=Y?Y.split(";").filter(Boolean).length:0,ae=Array.isArray(l.broadcast_speaker_entities)?l.broadcast_speaker_entities.length:0,j=Array.isArray(l.camera_visible_entities)?l.camera_visible_entities.length:0,J=v=>V(v,e.hass,0),le=[{descId:`grp-${p}-dock-desc`,label:e.t("card.app_dock"),description:w===1?e.t("groups.dock_baseline_desc_one"):e.t("groups.dock_baseline_desc_many",{count:J(w)}),buttonLabel:e.t("groups.copy_dock"),keys:["dock_items"]},{descId:`grp-${p}-pinned-desc`,label:e.t("dialogs.pinned_label"),description:H===1?e.t("groups.pinned_baseline_desc_one"):e.t("groups.pinned_baseline_desc_many",{count:J(H)}),buttonLabel:e.t("groups.copy_pinned"),keys:["pinned_items","pinned_page_titles"]},{descId:`grp-${p}-clocks-desc`,label:e.t("dialogs.world_clocks_label"),description:ee===1?e.t("groups.clocks_baseline_desc_one"):e.t("groups.clocks_baseline_desc_many",{count:J(ee)}),buttonLabel:e.t("groups.copy_clocks"),keys:["world_clocks"]},{descId:`grp-${p}-speakers-desc`,label:e.t("dialogs.broadcast_speakers_label"),description:ae===0?e.t("groups.speakers_baseline_desc_all"):ae===1?e.t("groups.speakers_baseline_desc_one"):e.t("groups.speakers_baseline_desc_many",{count:J(ae)}),buttonLabel:e.t("groups.copy_speakers"),keys:["broadcast_speaker_entities"]},{descId:`grp-${p}-cameras-desc`,label:e.t("dialogs.app_cameras"),description:j===0?e.t("groups.cameras_baseline_desc_all"):j===1?e.t("groups.cameras_baseline_desc_one"):e.t("groups.cameras_baseline_desc_many",{count:J(j)}),buttonLabel:e.t("groups.copy_cameras"),keys:["camera_visible_entities","camera_carousel_entities","camera_pinned_entity"]}];return t`<div class="card-content stack">
            <div class="settings-list">
              ${pt({descId:`grp-${p}-include-display-desc`,label:e.t("groups.include_display"),description:e.t("groups.include_display_desc"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.include_display"),group:a.name}),disabled:!k,checked:!!a.include_display,onChange:v=>{e.groups.updateGroupScope(p,{include_display:v})}})}
              ${pt({descId:`grp-${p}-include-interface-desc`,label:e.t("groups.include_interface"),description:e.t("groups.include_interface_desc"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.include_interface"),group:a.name}),disabled:!k,checked:!!a.include_interface,onChange:v=>{e.groups.updateGroupScope(p,{include_interface:v})}})}
            </div>

            ${h.length?t`<div class="settings-list">
                  <h4 class="subsection-title">${e.t("groups.copy_from_device")}</h4>
                  ${z({descId:`grp-${p}-copy-source-desc`,label:e.t("groups.source_device"),description:e.t("groups.source_device_desc"),control:t`<select
                        aria-label=${e.t("groups.copy_into_aria",{name:a.name})}
                        ?disabled=${!k}
                        .value=${f(r)}
                        @change=${v=>{e.groupCopySourceDrafts.set(p,v.currentTarget.value),e.host.requestUpdate()}}
                      >
                        ${h.map(v=>t`<option value=${v.subentry_id} .selected=${f(v.subentry_id===r)}>${v.title}</option>`)}
                      </select>
                      <button
                        type="button"
                        ?disabled=${!k}
                        @click=${()=>$a(e,a,c.length,r,h)}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("groups.copy_settings")}
                      </button>`})}
                </div>`:s}

            <details class="sub-collapsible" open>
              <summary>${e.t("groups.section_power_wake")}</summary>
              <div class="card-content settings-list">${Va.map(v=>$(v))}</div>
            </details>

            ${a.include_display?t`<details class="sub-collapsible">
                  <summary>${e.t("groups.section_display")}</summary>
                  <div class="card-content settings-list">
                    ${ut(e,a,"group_wallpaper")}
                    ${Ie(e,a,"wallpaper_cycle_minutes",l.wallpaper_cycle_minutes,A(Bt),"0",!0)}
                    ${$("wallpaper_scrim")}
                    ${$("screensaver_mode")}
                    ${$("screensaver_timeout",l.screensaver_timeout,void 0,!L)}
                    ${$("screensaver_style",l.screensaver_style,void 0,!L)}
                    ${$("screensaver_clock_face",l.screensaver_clock_face,void 0,!L&&G==="clock_face")}
                    ${L?s:ca(e,a)}
                    ${!L&&G==="photo_frame"?t`${ut(e,a,"group_screensaver")}
                          ${Ie(e,a,"screensaver_cycle_minutes",l.screensaver_cycle_minutes,A(Pt),"5",!0)}
                          ${$("screensaver_shuffle",!!l.screensaver_shuffle)}
                          ${$("screensaver_photo_clock")}`:s}
                    ${!L&&G==="camera_view"?ra(e,a,_):s}
                    ${$("accent_color")}
                    ${String(l.accent_color||"steel_blue")==="custom"?da(e,a):s}
                    ${$("glass_style")}
                    ${$("va_visual_profile")}
                  </div>
                </details>`:s}

            ${a.include_interface?t`<details class="sub-collapsible">
                  <summary>${e.t("groups.section_interface")}</summary>
                  <div class="card-content settings-list">
                    <h4 class="subsection-title">${e.t("batch.sub_home_screen")}</h4>
                    ${$("home_screen_enabled")}
                    ${$("start_screen",l.start_screen,K?void 0:["home"])}
                    ${$("return_to_home_timeout",l.return_to_home_timeout,void 0,K)}
                    ${K?t`${$("home_show_time")}
                          ${$("home_clock_tap_action",l.home_clock_tap_action,void 0,l.home_show_time!==!1)}
                          ${$("home_show_date")}
                          ${$("home_date_tap_action",l.home_date_tap_action,void 0,l.home_show_date!==!1)}
                          ${$("home_show_weather")}
                          ${$("home_weather_tap_action",l.home_weather_tap_action,void 0,l.home_show_weather!==!1)}
                          ${$("home_show_battery")}
                          ${$("wake_greeting")}
                          ${$("weather_background")}`:s}
                    ${$("weather_app_background")}
                    ${K&&B?t`${$("home_sun")}${$("home_moon")}`:s}
                    ${K?t`${$("activity_card",F)}
                          ${F?ke(e,a,"activity_sources",l.activity_sources,Ct,It,0,_):s}`:s}

                    <h4 class="subsection-title">${e.t("batch.sub_clock_time")}</h4>
                    ${Ua.map(v=>$(v))}

                    <h4 class="subsection-title">${e.t("batch.sub_apps_launchers")}</h4>
                    ${ke(e,a,"home_categories",l.home_categories,Tt,Mt,1,_)}
                    ${ke(e,a,"area_categories",l.area_categories,xt,Rt,1,_)}
                    ${$("nav_bar_overflow")}
                    ${ke(e,a,"tools_items",l.tools_items,At,Dt,1,_)}
                    ${ke(e,a,"games_items",l.games_items,Et,Ot,1,_)}
                    ${Ie(e,a,"device_remote_group",l.device_remote_group,D,"area_auto")}

                    <h4 class="subsection-title">${e.t("batch.sub_calendar")}</h4>
                    ${["calendar_default_tab","calendar_lookahead_days","calendar_week_start"].map(v=>$(v))}

                    <h4 class="subsection-title">${e.t("batch.sub_music")}</h4>
                    ${Ga.map(v=>$(v))}

                    <h4 class="subsection-title">${e.t("batch.sub_cameras")}</h4>
                    ${M.length>0?fe({label:e.tPrefLabel("camera_pinned_entity"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("camera_pinned_entity"),group:a.name}),disabled:!k,value:x,rawOptions:[{value:"",label:e.t("dialogs.camera_pinned_none")},...M.map(v=>({value:v,label:n(v)}))],onChange:v=>{e.groups.updateGroupBaseline(p,v?{camera_pinned_entity:v}:l.camera_default_view==="pinned"?{camera_pinned_entity:"",camera_default_view:"grid"}:{camera_pinned_entity:""})}}):s}
                    ${fe({label:e.tPrefLabel("camera_default_view",N?.label),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("camera_default_view",N?.label),group:a.name}),disabled:!k,value:E,rawOptions:d.map(v=>({value:v,disabled:v==="pinned"&&!x,label:v==="pinned"&&x?e.t("dialogs.camera_default_pinned_option",{camera:n(x)}):e.tPrefOption("camera_default_view",v)})),onChange:v=>{e.groups.updateGroupBaseline(p,{camera_default_view:v})}})}
                    ${Fa.map(v=>$(v))}

                    <h4 class="subsection-title">${e.t("batch.sub_security")}</h4>
                    ${Ie(e,a,"security_pin_policy",String(l.security_pin_policy||"auto"),Kt((v,Q)=>e.t(v,Q)).map(v=>({value:v.value,label:e.tPrefOption("security_pin_policy",v.value)||v.label})),"auto")}
                    ${$("settings_access_policy")}

                    ${h.length?t`<h4 class="subsection-title">${e.t("batch.copy_lists_title")}</h4>
                          ${le.map(v=>z({descId:v.descId,label:v.label,description:v.description,control:t`<button
                                type="button"
                                ?disabled=${!k}
                                @click=${()=>$a(e,a,c.length,r,h,v.keys,v.label)}
                                class="btn btn-secondary btn-compact"
                              >
                                ${v.buttonLabel}
                              </button>`}))}`:s}
                  </div>
                </details>`:s}
          </div>`})():s}
  </details>`}function Sa(e){let a=e.state,c=(a?.system_devices||[]).filter(r=>r.kind!=="ble_tag"),h=a?.device_groups||[],p=new Map,y=[];for(let r of c)if(!r.device_group||r.device_group==="custom")y.push(r);else{let T=p.get(r.device_group)||[];T.push(r),p.set(r.device_group,T)}let _=e.fieldErrors["new-group-name"]||"",l=e.can("groups.write"),k=r=>t`<span class="chip ${r?"chip-primary":""}">
      ${r===1?e.t("groups.members_one"):e.t("groups.members_many",{count:V(r,e.hass,0)})}
    </span>`;return t`<section id="view-system_sync">
    <div class="columns">
      <div class="column">
        ${q({id:"card-device-groups",title:e.t("groups.card_title"),subtitle:e.t("groups.card_subtitle"),headerActions:e.newGroupFormOpen?s:t`<button type="button" id="btn-open-create-group" ?disabled=${!l} @click=${()=>e.groups.toggleNewGroupForm(!0)} class="btn btn-secondary btn-compact">${e.t("groups.create_group")}</button>`,contentClass:"stack",body:t`${e.newGroupFormOpen?t`<div id="create-group-form" class="list-block">
                  <div class="list-row-main">
                    <div class="stacked-field">
                      <label for="new-group-name">${e.t("groups.group_name")}</label>
                      <input
                        type="text"
                        id="new-group-name"
                        maxlength=${String(R.device_group_name_max_len)}
                        required
                        aria-invalid=${_?"true":s}
                        aria-describedby=${_?"new-group-name-error":s}
                        placeholder=${e.t("groups.group_name_placeholder")}
                        .value=${Z(e.newGroupName)}
                        @input=${r=>{e.fieldErrors["new-group-name"]&&e.clearFieldError("new-group-name"),e.newGroupName=r.currentTarget.value}}
                      />
                      ${_?t`<span id="new-group-name-error" class="field-error-text">${_}</span>`:s}
                    </div>
                    <div class="stacked-field">
                      <label for="new-group-desc">${e.t("groups.description_optional")}</label>
                      <input
                        type="text"
                        id="new-group-desc"
                        maxlength=${String(R.device_group_desc_max_len)}
                        placeholder=${e.t("groups.description_placeholder")}
                        .value=${Z(e.newGroupDesc)}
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
                      .value=${f(e.newGroupSourceSubentryId)}
                      @change=${r=>{e.newGroupSourceSubentryId=r.currentTarget.value}}
                    >
                      <option value="" .selected=${f(!e.newGroupSourceSubentryId)}>${e.t("groups.start_from_defaults")}</option>
                      ${c.map(r=>t`<option value=${r.subentry_id} .selected=${f(r.subentry_id===e.newGroupSourceSubentryId)}>${e.t("groups.copy_from_prefix",{title:r.title})}</option>`)}
                    </select>
                    <button type="button" id="btn-cancel-create-group" @click=${()=>e.groups.toggleNewGroupForm(!1)} class="btn btn-secondary">${e.t("action.cancel")}</button>
                    <button type="button" id="btn-create-device-group" ?disabled=${!l||e.isCommandPending("create_device_group")} @click=${()=>{e.groups.createDeviceGroup()}} class="btn btn-primary">${e.t("groups.create_group")}</button>
                  </div>
                </div>`:s}

            <div id="device-groups-list" class="stack">
              ${h.length?de(h,r=>r.id,r=>{let T=p.get(r.id)||[],$=Gt.has(r.id)||!!r.builtin,S=[r.description||"",T.length?e.t("groups.devices_list_meta",{names:T.map(L=>L.title).join(", ")}):e.t("groups.no_devices_assigned")].filter(Boolean),A=`group-box-${r.id}`;return t`<div id=${A} class="area-presence-box${e.isHandoffTarget(A)?" handoff-active":""}">
                        <div class="area-box-head">
                          <div class="area-box-heading">
                            <h3 class="area-box-title">${r.name}</h3>
                            ${k(T.length)}
                            ${r.include_display?t`<span class="chip">${e.t("groups.scope_display_chip")}</span>`:s}
                            ${r.include_interface?t`<span class="chip">${e.t("groups.scope_interface_chip")}</span>`:s}
                          </div>
                          <div class="area-box-actions">
                            ${T.length?t`<button type="button" aria-label=${e.t("groups.view_devices_aria",{name:r.name})} @click=${()=>e.openDevicesWithCategory(`group:${r.id}`)} class="btn btn-text btn-compact">${e.t("groups.view_devices")}</button>`:s}
                            ${$?t`<button type="button" id="btn-reset-group-${r.id}" ?disabled=${!l} aria-label=${e.t("groups.reset_preset_aria",{name:r.name})} @click=${()=>e.groups.requestResetDeviceGroup(r.id,r.name,T.length)} class="btn btn-text btn-compact">${e.t("groups.reset_preset")}</button>`:ue(e.t("groups.delete_group_aria",{name:r.name}),()=>e.groups.requestDeleteDeviceGroup(r.id,r.name,T.length),!l)}
                          </div>
                        </div>
                        <div class="area-box-meta">${S.join(" \u2022 ")}</div>
                        ${fa(e,r,T,c)}
                      </div>`}):t`<p class="empty-state">${e.t("groups.empty_groups")}</p>`}

              <div id="group-box-custom" class="area-presence-box${e.isHandoffTarget("group-box-custom")?" handoff-active":""}">
                <div class="area-box-head">
                  <div class="area-box-heading">
                    <h3 class="area-box-title">${e.t("groups.custom_summary_title")}</h3>
                    ${k(y.length)}
                  </div>
                  <div class="area-box-actions">
                    ${y.length>0?t`<button type="button" id="btn-view-custom-devices" aria-label=${e.t("groups.view_devices_aria",{name:e.t("common.custom")})} @click=${()=>e.openDevicesWithCategory("group:custom")} class="btn btn-text btn-compact">${e.t("groups.view_devices")}</button>`:s}
                  </div>
                </div>
                <div class="area-box-meta">${e.t("groups.custom_summary_desc")}</div>
              </div>
            </div>`})}
      </div>

      <div class="column">
        ${va(e,h,c,e.groups.getBatchControls())}
      </div>
    </div>
  </section>`}var qa="M4,6H20V16H4M20,18A2,2 0 0,0 22,16V6C22,4.89 21.1,4 20,4H4C2.89,4 2,4.89 2,6V16A2,2 0 0,0 4,18H0V20H24V18H20Z",ja="M12,6.5A2.5,2.5 0 0,1 14.5,9A2.5,2.5 0 0,1 12,11.5A2.5,2.5 0 0,1 9.5,9A2.5,2.5 0 0,1 12,6.5M12,2A7,7 0 0,1 19,9C19,14.25 12,22 12,22C12,22 5,14.25 5,9A7,7 0 0,1 12,2M12,4A5,5 0 0,0 7,9C7,10 7,12 12,18.71C17,12 17,10 17,9A5,5 0 0,0 12,4Z",Wa="M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12C22,10.84 21.79,9.69 21.39,8.61L19.79,10.21C19.93,10.8 20,11.4 20,12A8,8 0 0,1 12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4C12.6,4 13.2,4.07 13.79,4.21L15.4,2.6C14.31,2.21 13.16,2 12,2M19,2A2,2 0 0,0 17,4A2,2 0 0,0 19,6A2,2 0 0,0 21,4A2,2 0 0,0 19,2M12,6A6,6 0 0,0 6,12A6,6 0 0,0 12,18A6,6 0 0,0 18,12H16A4,4 0 0,1 12,16A4,4 0 0,1 8,12A4,4 0 0,1 12,8V6M12,10A2,2 0 0,0 10,12A2,2 0 0,0 12,14A2,2 0 0,0 14,12A2,2 0 0,0 12,10Z",Ya="M17,17H7V7H17M21,11V9H19V7C19,5.89 18.1,5 17,5H15V3H13V5H11V3H9V5H7C5.89,5 5,5.89 5,7V9H3V11H5V13H3V15H5V17A2,2 0 0,0 7,19H9V21H11V19H13V21H15V19H17A2,2 0 0,0 19,17V15H21V13H19V11M15,15H9V9H15V15Z",Ze=e=>!e.is_online&&e.kind!=="ble_tag"&&String(e.status_label||"").trim().toLowerCase()==="sleeping",ka=e=>!e.is_online&&e.kind==="ble_tag"&&(e.status_code==="away"||String(e.status_label||"").trim().toLowerCase()==="away"),Ca=e=>!e.is_online&&e.kind==="ble_tag"&&(e.status_code==="scanning"||String(e.status_label||"").trim().toLowerCase()==="scanning"),_t=e=>e.kind!=="ble_tag"&&!!e.has_battery&&!e.is_charging&&e.battery_level!==null&&e.battery_level!==void 0&&Number.isFinite(Number(e.battery_level))&&Number(e.battery_level)<=20,ze=e=>e.is_online||Ze(e),wa=e=>e.is_online?0:Ze(e)?1:Ca(e)?2:ka(e)?3:4,za=e=>_t(e)?"status-dot update":e.is_online?"status-dot online":"status-dot";function xa(e){let a=e.state,c=a?.system_devices||[],h=a?.issues||[],p=a?.discovered_latter_devices||[],y=a?.live?.area_presence_grid||[],_=a?.ble_area_signatures||[],l=i=>V(i,e.hass,0),k=c.length,r=c.filter(i=>i.is_online).length,T=c.filter(Ze).length,$=c.filter(ka).length,S=c.filter(Ca).length,A=Math.max(0,k-r-T-$-S),L=c.filter(_t).length,G=c.filter(i=>i.kind!=="ble_tag").length,K=c.filter(i=>i.kind==="ble_tag"&&i.ble_category==="phone").length,B=c.filter(i=>i.kind==="ble_tag"&&i.ble_category!=="phone").length,F=c.filter(i=>i.ble_tracked||i.kind==="ble_tag").length,b=c.filter(i=>!!i.assigned_person).length,D=Math.max(c.filter(i=>i.status_code==="update"||i.status_label==="Update available").length,Number(a?.update_check?.available||0)),M=!!(a?.update_check&&a.update_check.checked>0),u=a?.version?`v${String(a.version).replace(/^v/i,"")}`:e.t("common.unknown"),P=Number(a?.ble_proxy_count??0),n=h.some(i=>i.severity==="error"||i.severity==="critical"),C="chip",x="status-dot",N=e.t("sys_overview.no_devices");h.length>0?(C=n?"chip chip-error":"chip chip-warning",x="status-dot update",N=h.length===1?e.t("sys_overview.issues_one"):e.t("sys_overview.issues_many",{count:l(h.length)})):k>0&&D>0?(C="chip chip-warning",x="status-dot update",N=D===1?e.t("sys_overview.updates_one"):e.t("sys_overview.updates_many",{count:l(D)})):k>0&&A===k?N=e.t("status.offline"):k>0&&A>0?(C="chip chip-warning",x="status-dot update",N=e.t("sys_overview.offline_count",{count:l(A)})):k>0&&L>0?(C="chip chip-warning",x="status-dot update",N=e.t("sys_overview.low_battery_count",{count:l(L)})):k>0&&(C="chip chip-success",x="status-dot online",N=e.t(r===k?"sys_overview.all_online":"sys_overview.healthy"));let I=`--signal-pct:${k>0?Math.round(r/k*100):0}%`,E=[];if(k===0)E.push(e.t("sys_overview.ready_to_onboard"));else{let i=A>0||T>0||$>0||S>0;A>0&&E.push(e.t("sys_overview.offline_count",{count:l(A)})),L>0&&E.push(e.t("sys_overview.low_battery_count",{count:l(L)})),T>0&&E.push(e.t("sys_overview.sleeping_count",{count:l(T)})),$>0&&E.push(e.t("sys_overview.away_count",{count:l($)})),S>0&&E.push(e.t("sys_overview.scanning_count",{count:l(S)})),i||(E.push(G===1?e.t("sys_overview.displays_one"):e.t("sys_overview.displays_many",{count:l(G)})),K>0&&E.push(K===1?e.t("sys_overview.phones_one"):e.t("sys_overview.phones_many",{count:l(K)})),B>0&&E.push(B===1?e.t("sys_overview.ble_tags_one"):e.t("sys_overview.ble_tags_many",{count:l(B)})))}let w=new Map(_.filter(i=>i.area_id).map(i=>[i.area_id,i])),H=new Map(y.filter(i=>i.area_id).map(i=>[i.area_id,i])),Y=new Map((a?.catalog?.persons||[]).filter(i=>i.id).map(i=>[i.id,i.name||i.id])),ee=new Map((a?.catalog?.areas||[]).filter(i=>i.id).map(i=>[i.id,i.name])),ae=new Map,j=new Map;for(let i of c){if(!i.area_id)continue;let O=i.has_assigned_area?ae:ze(i)?j:null;if(O){let ie=O.get(i.area_id)||[];ie.push(i),O.set(i.area_id,ie)}}let J=new Set,le=[];for(let i of[...y.map(O=>O.area_id),..._.map(O=>O.area_id),...ee.keys()])i&&!J.has(i)&&(J.add(i),le.push(i));let v=le.map(i=>{let O=H.get(i),ie=w.get(i);return{areaId:i,areaName:O?.area_name||ie?.area_name||ee.get(i)||i,isOccupied:!!O?.is_occupied,occupants:O?.occupant_names||[],stationedDevices:ae.get(i)||[],roamingDevicesHere:j.get(i)||[],activeSensorCount:(O?.active_sensors||[]).length}}),Q=v.length,m=v.filter(i=>i.isOccupied).toSorted((i,O)=>ve(i.areaName,O.areaName,e.hass)),U=v.filter(i=>!i.isOccupied).toSorted((i,O)=>i.stationedDevices.length>0!=O.stationedDevices.length>0?i.stationedDevices.length>0?-1:1:ve(i.areaName,O.areaName,e.hass)),g=c.filter(i=>!i.has_assigned_area&&(i.is_roaming||i.kind==="ble_tag")).toSorted((i,O)=>wa(i)-wa(O)||ve(i.title||"",O.title||"",e.hass)),o=g.filter(ze).length,W=g.length>6,oe=W?g.filter(ze):g,re=W?g.filter(i=>!ze(i)):[],te=p.slice(0,3).map(i=>i.title||i.node_name).join(", ")+(p.length>3?"\u2026":""),Re=i=>{let O=[],ie=new Set;for(let ce of[...i.occupants,...i.roamingDevicesHere.map(se=>se.title)]){let se=ce.trim();se&&!ie.has(se.toLowerCase())&&(ie.add(se.toLowerCase()),O.push(se))}!O.length&&i.activeSensorCount>0&&O.push(i.activeSensorCount===1?e.t("sys_overview.active_sensors_one"):e.t("sys_overview.active_sensors_many",{count:l(i.activeSensorCount)})),O.length||O.push(e.t("sys_overview.occupied"));let be=[...i.roamingDevicesHere,...i.stationedDevices];return t`<details id=${`overview-area-${i.areaId}`} class="overview-box">
      <summary>
        <span class="overview-box-head">
          <span class="overview-box-title"><span class="status-dot online" aria-hidden="true"></span><span>${i.areaName}</span></span>
          <span class="overview-box-end"><span class="overview-box-summary">${O.join(" \u2022 ")}</span><span class="overview-box-chevron" aria-hidden="true">▾</span></span>
        </span>
      </summary>
      <div class="overview-box-body">
        <div class="kv-list">
          ${i.occupants.length>0?t`<div class="kv-row"><span class="kv-label">${e.t("sys_overview.people_label")}</span><span class="kv-value">${i.occupants.join(", ")}</span></div>`:s}
          ${be.length>0?t`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.devices_here_label")}</span>
                <span class="overview-box-links">
                  ${be.map(ce=>t`<button type="button" @click=${()=>{e.switchSystemDevice(ce.subentry_id)}} class="btn btn-text btn-compact">${ce.title}</button>`)}
                </span>
              </div>`:s}
          ${i.activeSensorCount>0?t`<div class="kv-row">
                <span class="kv-label">${e.t("sys_overview.sensors_label")}</span>
                <span class="kv-value">${i.activeSensorCount===1?e.t("sys_overview.active_sensors_one"):e.t("sys_overview.active_sensors_many",{count:l(i.activeSensorCount)})}</span>
              </div>`:s}
        </div>
        <div class="overview-box-actions">
          <button type="button" @click=${()=>e.openSystemSection("area_tracking",`area-box-${i.areaId}`)} class="btn btn-text btn-compact">${e.t("sys_overview.open_in_areas")}</button>
        </div>
      </div>
    </details>`},Me=i=>{let O=i.active_area_name||(i.area_id?i.area_label:""),ie=i.status_label||e.t(i.is_online?"status.online":"status.offline"),be=i.is_online&&O?O:Ze(i)&&O?`${O} \u2022 ${e.t("status.sleeping")}`:ie,ce=i.assigned_person?Y.get(i.assigned_person)||i.assigned_person:"",se=[];return i.has_battery&&i.battery_level!==null&&i.battery_level!==void 0&&Number.isFinite(Number(i.battery_level))&&(se.push(Ue(Number(i.battery_level),e.hass)),i.is_charging?se.push(e.t("status.charging")):_t(i)&&se.push(e.t("sys_overview.low_battery_tag"))),t`<details id=${`overview-roaming-${i.subentry_id}`} class="overview-box">
      <summary>
        <span class="overview-box-head">
          <span class="overview-box-title"><span class=${za(i)} aria-hidden="true"></span><span>${i.title}</span></span>
          <span class="overview-box-end"><span class="overview-box-summary">${be}</span><span class="overview-box-chevron" aria-hidden="true">▾</span></span>
        </span>
      </summary>
      <div class="overview-box-body">
        <div class="kv-list">
          <div class="kv-row"><span class="kv-label">${e.t("devices.col_status")}</span><span class="kv-value">${ie}</span></div>
          <div class="kv-row"><span class="kv-label">${e.t("devices.col_area")}</span><span class="kv-value">${O||e.t("common.unknown")}</span></div>
          ${ce?t`<div class="kv-row"><span class="kv-label">${e.t("sys_overview.person_label")}</span><span class="kv-value">${ce}</span></div>`:s}
          ${se.length>0?t`<div class="kv-row"><span class="kv-label">${e.t("sys_overview.battery_label")}</span><span class="kv-value">${se.join(" \u2022 ")}</span></div>`:s}
          ${i.model_label?t`<div class="kv-row"><span class="kv-label">${e.t("devices.col_model")}</span><span class="kv-value">${i.model_label}</span></div>`:s}
        </div>
        <div class="overview-box-actions">
          <button type="button" @click=${()=>{e.switchSystemDevice(i.subentry_id)}} class="btn btn-secondary btn-compact">${e.t("sys_overview.open_device")}</button>
        </div>
      </div>
    </details>`};return t`<section id="view-system_overview" class="stack">
    ${h.length?t`<div id="sys-issues-banner" role="region" aria-labelledby="sys-issues-heading" class="alert ${n?"alert-error":"alert-warning"}">
          <div class="alert-body">
            <h2 id="sys-issues-heading" class="row-label">${e.t("status.needs_attention")}</h2>
            <ul class="alert-list">
              ${h.map(i=>t`<li>
                  <strong>${i.device_title||e.t("shell.title")}:</strong> ${jt(i,e.hass)}
                  ${i.subentry_id?t`<button type="button" @click=${()=>{e.switchSystemDevice(String(i.subentry_id))}} class="btn btn-text btn-compact">${e.t("sys_overview.open_device")}</button>`:s}
                </li>`)}
            </ul>
          </div>
          <button type="button" @click=${()=>e.openHaPage("/config/repairs")} class="btn btn-secondary btn-compact">${e.t("action.open_repairs")}</button>
        </div>`:s}

    ${p.length?t`<div id="sys-discovered-banner" class="alert">
          <div class="alert-body">
            <strong>${e.t("sys_overview.discovered_banner_title")}</strong>
            <p class="row-description">
              ${p.length===1?e.t("sys_overview.discovered_banner_one",{names:te}):e.t("sys_overview.discovered_banner_many",{count:l(p.length),names:te})}
            </p>
          </div>
          <button type="button" @click=${()=>e.openDiscoveredDevices("card-discovered-latter")} class="btn btn-secondary btn-compact">${e.t("sys_overview.open_discovered")}</button>
        </div>`:s}

    ${q({id:"card-system-status",title:e.t("card.status"),headerActions:t`<button type="button" @click=${()=>e.openHaPage("/config/repairs")} class="btn btn-text btn-compact">${e.t("action.open_repairs")}</button>
        <button type="button" ?disabled=${!e.can("devices.operate")||e.isCommandPending("check_system_updates")} @click=${()=>{e.tools.checkSystemUpdates()}} class="btn btn-text btn-compact">${e.t("sys_overview.check_fw_updates")}</button>
        <span id="sys-status-chip" class=${C}><span class=${x} aria-hidden="true"></span>${N}</span>`,contentClass:"stack",body:t`<div class="status-tiles">
        <button type="button" id="sys-tile-devices" @click=${()=>e.openDevicesWithCategory("all")} class="status-tile">
          <span class="status-tile-head">${$e(qa)}<span>${e.t("sys_overview.tile_devices")}</span></span>
          <strong class="status-tile-value">
            ${k>0?e.t("sys_overview.online_ratio",{online:l(r),total:l(k)}):e.t("sys_overview.zero_devices")}
          </strong>
          <span class="status-tile-meta">${E.join(" \u2022 ")}</span>
          ${k>0?t`<span class="signal-track" aria-hidden="true"><span class="signal-fill${A>0&&r===0?" low":""}" style=${I}></span></span>`:s}
        </button>

        <button type="button" id="sys-tile-areas" @click=${()=>e.openSystemSection("area_tracking")} class="status-tile">
          <span class="status-tile-head">${$e(ja)}<span>${e.t("sys_overview.tile_areas")}</span></span>
          <strong class="status-tile-value">${Q>0?e.t("sys_overview.occupied_count",{count:l(m.length)}):e.t("common.unknown")}</strong>
          <span class="status-tile-meta">
            ${Q>0?e.t("sys_overview.areas_proxies_meta",{areas:Q===1?e.t("sys_overview.areas_one"):e.t("sys_overview.areas_many",{count:l(Q)}),proxies:P===1?e.t("sys_overview.proxies_one"):e.t("sys_overview.proxies_many",{count:l(P)})}):e.t("sys_overview.no_areas")}
          </span>
        </button>

        <button
          type="button"
          id="sys-tile-roaming"
          @click=${()=>e.openDevicesWithCategory(b>0?"assigned_person":F>0?"ble_tracked":"roaming")}
          class="status-tile"
        >
          <span class="status-tile-head">${$e(Wa)}<span>${e.t("sys_overview.tile_people_roaming")}</span></span>
          <strong class="status-tile-value">
            ${b===1?e.t("sys_overview.people_assigned_one"):e.t("sys_overview.people_assigned_many",{count:l(b)})}
          </strong>
          <span class="status-tile-meta">${e.t("sys_overview.ble_tracked_meta",{count:l(F)})}</span>
        </button>

        <button
          type="button"
          id="sys-tile-release"
          @click=${()=>D>0?e.openDevicesWithCategory("updates"):e.openSystemSection("system_tools","card-support-diagnostics")}
          class="status-tile"
        >
          <span class="status-tile-head">${$e(Ya)}<span>${e.t("sys_overview.tile_release")}</span></span>
          <strong class="status-tile-value">${u}</strong>
          <span class="status-tile-meta">
            ${D>0?D===1?e.t("sys_overview.fw_updates_one"):e.t("sys_overview.fw_updates_many",{count:l(D)}):e.t(M?"status.up_to_date":"sys_overview.release_not_checked")}
          </span>
        </button>
      </div>`})}

    <div class="columns">
      <div class="column">
        ${q({id:"card-occupied-areas",title:e.t("card.occupied_areas"),contentClass:"stack",body:t`${m.length>0?m.map(Re):Q>0?t`<p class="empty-state">${e.t("sys_overview.all_areas_clear")}</p>`:t`<div class="stack">
                    <p class="empty-state">${e.t("sys_overview.empty_deployment")}</p>
                    <div class="input-action-row">
                      <button type="button" @click=${()=>e.openDiscoveredDevices()} class="btn btn-secondary btn-compact">${e.t("devices.open_discovered")}</button>
                      <button type="button" @click=${()=>e.openSystemSection("area_tracking")} class="btn btn-text btn-compact">${e.t("view.area_tracking")}</button>
                    </div>
                  </div>`}
            ${U.length>0?t`<details id="overview-clear-areas-drawer" class="sub-collapsible">
                  <summary>${e.t("sys_overview.clear_areas_drawer",{count:l(U.length)})}</summary>
                  <div class="card-content kv-list">
                    ${U.map(i=>t`<div class="kv-row">
                        <span class="kv-label">${i.areaName}</span>
                        ${i.stationedDevices.length>0?t`<span class="overview-box-links">
                              ${i.stationedDevices.map(O=>t`<button type="button" @click=${()=>{e.switchSystemDevice(O.subentry_id)}} class="btn btn-text btn-compact">${O.title}</button>`)}
                            </span>`:t`<span class="kv-value">${e.t("sys_overview.area_clear")}</span>`}
                      </div>`)}
                  </div>
                </details>`:s}`})}
      </div>

      <div class="column">
        ${q({id:"card-roaming-devices",title:e.t("card.roaming_devices"),headerActions:g.length>0?t`<span class="chip ${o>0?"chip-primary":""}">
                  ${e.t("sys_overview.roaming_home_ratio",{home:l(o),total:l(g.length)})}
                </span>`:s,contentClass:"stack",body:t`${g.length>0?t`${oe.map(Me)}
                  ${re.length>0?t`<details id="overview-roaming-away-drawer" class="sub-collapsible">
                        <summary>${e.t("sys_overview.roaming_away_drawer",{count:l(re.length)})}</summary>
                        <div class="card-content stack">${re.map(Me)}</div>
                      </details>`:s}`:t`<div class="stack">
                  <p class="empty-state">${e.t("sys_overview.no_roaming_devices")}</p>
                  <div class="input-action-row">
                    <button type="button" @click=${()=>e.tools.openAddBleModal()} class="btn btn-secondary btn-compact">${e.t("action.add_ble_tag")}</button>
                    <button type="button" @click=${()=>e.openDiscoveredDevices()} class="btn btn-text btn-compact">${e.t("devices.open_discovered")}</button>
                  </div>
                </div>`}`})}
      </div>
    </div>
  </section>`}var Za="M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z",Qa="M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",Xa=120,Qe=new WeakMap;function Ja(e){let a=Qe.get(e);a&&(a.timer!==null&&clearTimeout(a.timer),a.timer=null,a.committedQuery=e.photosSearch),e.cancelTransientTimer("photos_search")}function en(e,a){let c=Qe.get(e);c||(c={timer:null,committedQuery:e.photosSearch},Qe.set(e,c)),e.photosSearch=a,e.photosPage=1,e.cancelTransientTimer("photos_search"),c.timer!==null&&clearTimeout(c.timer),c.timer=setTimeout(()=>{c.timer=null,c.committedQuery=e.photosSearch,e.cancelTransientTimer("photos_search"),e.host.isConnected!==!1&&e.entity.loadPhotosPage(!0)},Xa),e.registerTransientTimer("photos_search",()=>Ja(e))}function Ta(e){let a=e.state,c=a?.photo_collections||[],h=new Map(c.map(u=>[u.id,u.name])),y=new Set([Te,He,Ke,Ne]).has(e.photosFilterCollection)||c.some(u=>u.id===e.photosFilterCollection)?e.photosFilterCollection:Te,_=Qe.get(e),l=_&&_.timer!==null?_.committedQuery:e.photosSearch;_&&_.timer===null&&(_.committedQuery=e.photosSearch);let k=`${y}|${l.trim()}|${Math.max(1,e.photosPage||1)}|${a?.wallpaper_token??0}`;e.ws.hass&&!e.photosPageLoading&&!e.photosPageError&&e.photosPageQueryKey!==k&&(!_||_.timer===null)&&queueMicrotask(()=>{e.currentScope==="system"&&e.currentViewId==="photos"&&e.entity.loadPhotosPage()});let r=e.photosPageData,T=r?.counts||a?.photo_library_counts||{},$=r?.items||[],S=r?.total??$.length,A=Math.max(1,r?.total_pages??Math.ceil(S/Pe)),L=Math.min(Math.max(1,r?.page??(e.photosPage||1)),A),G=(L-1)*Pe,K=u=>V(u,e.hass,0),B=e.photosSelectedIds.size,F=0;for(let u of e.photosSelectedIds){let P=e.photoKnownMetaCache.get(u);(P?dt(P):u.startsWith("photo:"))&&(F+=1)}let b=u=>{e.photosFilterCollection=u,e.photosPage=1,e.entity.loadPhotosPage(!0)},D=[{id:Te,label:e.t("photos.filter_all"),count:Number(T[Te]??0)},{id:He,label:e.t("photos.filter_defaults"),count:Number(T[He]??0)},{id:Ke,label:e.t("photos.filter_my_photos"),count:Number(T[Ke]??0)},{id:Ne,label:e.t("photos.filter_uncategorized"),count:Number(T[Ne]??0)}],M=e.can("photos.write");return t`<section id="view-photos" class="stack">
    ${q({id:"card-photo-library",handoffActive:e.isHandoffTarget("card-photo-library"),title:e.t("card.photo_library"),subtitle:e.t("photos.subtitle"),headerActions:t`<button type="button" id="btn-photos-upload" ?disabled=${!M} @click=${()=>e.entity.openPhotoUploadModal()} class="btn ${e.photosNewCollectionOpen?"btn-secondary":"btn-primary"} btn-compact">${e.t("photos.upload_btn")}</button>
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
                maxlength=${String(R.photo_collection_name_max_len)}
                aria-label=${e.t("photos.new_collection_btn")}
                placeholder=${e.t("photos.new_collection_placeholder")}
                .value=${Z(e.photosNewCollectionName)}
                @input=${u=>{e.photosNewCollectionName=u.currentTarget.value}}
                @keydown=${u=>{ct(u)?(u.preventDefault(),e.entity.createPhotoCollection(e.photosNewCollectionName)):u.key==="Escape"&&(e.photosNewCollectionOpen=!1,e.photosNewCollectionName="",e.host.requestUpdate())}}
              />
              <button type="button" id="btn-create-collection-submit" ?disabled=${e.isCommandPending("create_photo_collection")} @click=${()=>{e.entity.createPhotoCollection(e.photosNewCollectionName)}} class="btn btn-primary btn-compact">${e.t("photos.create_collection")}</button>
              <button type="button" @click=${()=>{e.photosNewCollectionOpen=!1,e.photosNewCollectionName="",e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("action.cancel")}</button>
            </div>`:s}

        <div id="photos-collection-strip" class="collection-strip" role="group" aria-label=${e.t("photo_edit.collections_label")}>
          ${D.map(u=>{let P=y===u.id;return t`<div class="collection-chip-wrap ${P?"active":""}">
              <button type="button" data-collection-filter=${u.id} aria-pressed=${P?"true":"false"} @click=${()=>b(u.id)} class="collection-chip-btn">
                <span>${u.label}</span><span>(${K(u.count)})</span>
              </button>
            </div>`})}

          ${c.map(u=>{let P=y===u.id;return e.photosRenamingCollectionId===u.id?t`<div class="input-action-row">
                <input
                  type="text"
                  id="input-rename-collection"
                  maxlength=${String(R.photo_collection_name_max_len)}
                  aria-label=${e.t("photos.rename_collection_aria",{name:u.name})}
                  placeholder=${e.t("photos.rename_collection_placeholder")}
                  .value=${Z(e.photosRenamingCollectionName)}
                  @input=${n=>{e.photosRenamingCollectionName=n.currentTarget.value}}
                  @keydown=${n=>{ct(n)?(n.preventDefault(),e.entity.renamePhotoCollection(u.id,e.photosRenamingCollectionName)):n.key==="Escape"&&(e.photosRenamingCollectionId="",e.photosRenamingCollectionName="",e.host.requestUpdate())}}
                />
                <button type="button" ?disabled=${e.isCommandPending(`rename_photo_collection:${u.id}`)} @click=${()=>{e.entity.renamePhotoCollection(u.id,e.photosRenamingCollectionName)}} class="btn btn-secondary btn-compact">${e.t("action.save")}</button>
                <button type="button" @click=${()=>{e.photosRenamingCollectionId="",e.photosRenamingCollectionName="",e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("action.cancel")}</button>
              </div>`:t`<div class="collection-chip-wrap ${P?"active":""}">
              <button type="button" data-collection-filter=${u.id} aria-pressed=${P?"true":"false"} @click=${()=>b(u.id)} class="collection-chip-btn">
                <span>${u.name}</span><span>(${K(u.count)})</span>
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
              .value=${Z(e.photosSearch)}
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
                  ${B===1?e.t("photos.selected_count_one"):e.t("photos.selected_count_many",{count:K(B)})}
                </span>
                <button type="button" id="btn-photos-select-page" @click=${()=>{for(let u of $)e.photosSelectedIds.add(u.id);e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("photos.select_all_page")}</button>
                ${B>0?t`<button type="button" id="btn-photos-clear-selection" @click=${()=>{e.photosSelectedIds.clear(),e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("photos.clear_selection")}</button>`:s}
              </div>
              <div class="photo-toolbar-end">
                ${c.length>0?t`<select
                        id="select-bulk-collection"
                        aria-label=${e.t("photos.bulk_collection_aria")}
                        .value=${f(e.photosBulkTargetCollectionId)}
                        @change=${u=>{e.photosBulkTargetCollectionId=u.currentTarget.value,e.host.requestUpdate()}}
                      >
                        <option value="" .selected=${f(!e.photosBulkTargetCollectionId)}>${e.t("photos.bulk_choose_collection")}</option>
                        ${c.map(u=>t`<option value=${u.id} .selected=${f(e.photosBulkTargetCollectionId===u.id)}>${u.name}</option>`)}
                      </select>
                      <button type="button" id="btn-bulk-add-collection" ?disabled=${B===0||!e.photosBulkTargetCollectionId||e.isCommandPending("bulk_update_photos")} @click=${()=>{e.entity.bulkUpdatePhotos({addCollection:e.photosBulkTargetCollectionId})}} class="btn btn-secondary btn-compact">${e.t("photos.bulk_add_to_collection")}</button>
                      <button type="button" id="btn-bulk-remove-collection" ?disabled=${B===0||!e.photosBulkTargetCollectionId||e.isCommandPending("bulk_update_photos")} @click=${()=>{e.entity.bulkUpdatePhotos({removeCollection:e.photosBulkTargetCollectionId})}} class="btn btn-secondary btn-compact">${e.t("photos.bulk_remove_from_collection")}</button>`:s}
                <button
                  type="button"
                  id="btn-bulk-delete-photos"
                  ?disabled=${F===0}
                  aria-describedby=${B>0&&F===0?"photos-delete-defaults-hint":s}
                  @click=${()=>e.entity.requestBulkDeletePhotos()}
                  class="btn btn-danger btn-compact"
                >
                  ${e.t("photos.bulk_delete_btn")}
                </button>
              </div>
              ${B>0&&F===0?t`<span id="photos-delete-defaults-hint" class="row-description">${e.t("photos.delete_defaults_hint")}</span>`:s}
            </div>`:s}

        ${e.photosPageError?t`<div role="alert" class="alert alert-error">
              <div class="alert-body"><span>${e.photosPageError}</span></div>
              <button type="button" @click=${()=>{e.entity.loadPhotosPage(!0)}} class="btn btn-secondary btn-compact">${e.t("shell.retry")}</button>
            </div>`:s}

        <div id="photos-grid" class="photo-grid">
          ${e.photosPageLoading&&$.length===0?t`<p class="loading-state">${e.t("shell.loading")}</p>`:$.length===0?t`<p class="empty-state">${e.t("photos.empty_library")}</p>`:de($,u=>u.id,u=>{let P=e.photosSelectedIds.has(u.id),n=Xt(u),C=dt(u),x=(u.collections||[]).map(I=>h.get(I)).filter(I=>!!I),N=n?e.t("photos.badge_dynamic"):C?u.source_kind==="media_import"?e.t("photos.badge_media"):"":e.t("photos.badge_default"),d=e.t(e.photosSelectMode?"photos.select_photo_aria":"photos.edit_photo_aria",{name:u.name||u.id});return t`<div data-photo-id=${u.id} class="photo-tile ${P?"selected":""}">
                      <button
                        type="button"
                        aria-label=${N?`${d}, ${N}`:d}
                        aria-pressed=${e.photosSelectMode?P?"true":"false":s}
                        @click=${()=>{if(!e.photosSelectMode){e.entity.openPhotoEditModal(u);return}e.photosSelectedIds.has(u.id)?e.photosSelectedIds.delete(u.id):e.photosSelectedIds.add(u.id),e.host.requestUpdate()}}
                        class="photo-tile-thumb-btn"
                      >
                        ${e.photosSelectMode?t`<span class="photo-tile-check-badge" aria-hidden="true">${P?"\u2713":""}</span>`:s}
                        ${u.thumb_url?t`<img src=${u.thumb_url} alt="" loading="lazy" decoding="async" width="180" height="180" class="photo-tile-img" />`:s}
                        ${N?t`<span class="photo-tile-badge">${N}</span>`:s}
                      </button>
                      <div class="photo-tile-meta">
                        <span class="photo-tile-name">${u.name||u.id}</span>
                        ${x.length>0?t`<div class="photo-tile-sub">
                              ${x.slice(0,2).map(I=>t`<span class="chip">${I}</span>`)}
                              ${x.length>2?t`<span class="chip">+${x.length-2}</span>`:s}
                            </div>`:s}
                      </div>
                    </div>`})}
        </div>

        ${S>Pe?t`<nav aria-label=${e.t("common.pagination_nav_aria")} class="photo-pagination">
              <span class="row-description">
                ${e.t("photos.page_status",{start:K(G+1),end:K(Math.min(G+$.length,S)),total:K(S)})}
              </span>
              <div class="photo-toolbar-end">
                <button type="button" id="btn-photos-prev-page" ?disabled=${L<=1||e.photosPageLoading} @click=${()=>{e.photosPage=Math.max(1,L-1),e.entity.loadPhotosPage(!0)}} class="btn btn-secondary btn-compact">${e.t("photos.prev_page")}</button>
                <button type="button" id="btn-photos-next-page" ?disabled=${L>=A||e.photosPageLoading} @click=${()=>{e.photosPage=Math.min(A,L+1),e.entity.loadPhotosPage(!0)}} class="btn btn-secondary btn-compact">${e.t("photos.next_page")}</button>
              </div>
            </nav>`:s}`})}
  </section>`}var tn={},mt=Vt(class extends Ut{constructor(){super(...arguments),this.ot=tn}render(e,a){return a()}update(e,[a,c]){if(Array.isArray(a)){if(Array.isArray(this.ot)&&this.ot.length===a.length&&a.every((h,p)=>h===this.ot[p]))return lt}else if(this.ot===a)return lt;return this.ot=Array.isArray(a)?Array.from(a):a,this.render(a,c)}});var me=3.28084;function an(e,a,c){let h=a?.title||e.t("presence_sys.this_device"),p=k=>({message:k,isWarning:!0});if(!e.bleLiveStreamActive)return{message:e.t("presence_sys.quiet_stream_paused",{device:h}),isWarning:!1};if(c<=0)return p(e.t("presence_sys.quiet_no_proxies"));if(a?.kind==="ble_tag"){let k=String(a.ble_transmitter_state||"").trim();return k&&k.toLowerCase()!=="transmitting"?p(e.t("presence_sys.quiet_companion_off",{device:h,state:k})):a.ble_transmitter_low_power?p(e.t("presence_sys.quiet_companion_low_power",{device:h})):p(e.t(a.ble_category==="phone"?"presence_sys.quiet_phone_general":"presence_sys.quiet_tag_general",{device:h}))}if(a&&a.is_online===!1)return p(e.t(a.status_label==="Sleeping"?"presence_sys.quiet_sleeping":"presence_sys.quiet_offline",{device:h}));let y=String(a?.ble_beacon_mode||"").trim(),_=!!(a?.has_battery&&a.is_roaming),l=!!(a&&(a.is_usb_connected||a.is_charging));return l&&_&&y!=="always"?p(e.t("presence_sys.quiet_plugged_in",{device:h,mode:e.tPrefOption("ble_beacon_mode",y||"handheld_only")})):!l&&_&&a?.display_power_state===2&&(y==="handheld_only"||y==="handheld_screen_off")?p(e.t(y==="handheld_only"?"presence_sys.quiet_screen_off_handheld":"presence_sys.quiet_screen_off_burst",{device:h,mode:e.tPrefOption("ble_beacon_mode",y)})):p(e.t(_&&y!=="always"?"presence_sys.quiet_roaming_general":"presence_sys.quiet_always_on_general",{device:h}))}function bt(e,a){let c=new Set(a.areaChoices.map(r=>r.entity_id)),h=a.systemChoices.filter(r=>r.entity_id&&!c.has(r.entity_id)),p=[...a.areaChoices,...h],y=new Map;for(let r of p){let T=String(r.name||"").trim();T&&y.set(T,(y.get(T)||0)+1)}let _=(r,T)=>{let $=String(r.name||r.entity_id),S=T&&r.area_name?`${r.area_name} \u2014 `:"",A=(y.get($.trim())||0)>1?` (${r.entity_id})`:"",L=r.available===!1?` (${e.t("presence_sys.ambient_sensor_unavailable")})`:r.reading?` (${r.reading})`:"";return`${S}${$}${A}${L}`},l=a.currentVal,k=l!=="auto"&&l!=="average"&&l!=="disabled"&&!p.some(r=>r.entity_id===l);return z({descId:a.descId,label:a.label,description:a.description,control:t`<select
      id=${a.id||s}
      aria-label=${a.ariaLabel}
      .value=${f(l)}
      @change=${r=>a.onChange(r.currentTarget.value)}
    >
      <option value="auto" .selected=${f(l==="auto")}>${a.autoLabel}</option>
      ${a.averageLabel?t`<option value="average" .selected=${f(l==="average")}>${a.averageLabel}</option>`:s}
      ${a.areaChoices.length>0?t`<optgroup label=${e.t("presence_sys.ambient_group_area")}>
            ${a.areaChoices.map(r=>t`<option value=${r.entity_id} .selected=${f(l===r.entity_id)}>${_(r,!1)}</option>`)}
          </optgroup>`:s}
      ${h.length>0?t`<optgroup label=${e.t("presence_sys.ambient_group_other")}>
            ${h.map(r=>t`<option value=${r.entity_id} .selected=${f(l===r.entity_id)}>${_(r,!0)}</option>`)}
          </optgroup>`:s}
      ${k?t`<option value=${l} .selected=${f(!0)}>${e.t("common.missing_suffix",{id:l})}</option>`:s}
      <option value="disabled" .selected=${f(l==="disabled")}>${a.disabledOptionLabel}</option>
    </select>`})}function Aa(e,a){let c=e.fieldErrors[a.errKey]||"";return t`<label class="lux-bound-field">
    <span>${a.label}</span>
    <input
      type="number"
      class="lux-number-input"
      min=${String(a.min)}
      max=${String(a.max)}
      step="0.1"
      aria-label=${`${a.label} (${a.areaName})`}
      aria-invalid=${c?"true":s}
      aria-describedby=${c?a.luxErrId:s}
      .value=${Z(String(a.currentVal))}
      @input=${()=>{e.fieldErrors[a.errKey]&&e.clearFieldError(a.errKey)}}
      @change=${h=>{let p=h.currentTarget,y=Number(p.value);if(!Number.isFinite(y)||y<a.min||y>a.max){p.value=String(a.currentVal),e.setFieldError(a.errKey,e.t("presence_sys.lux_bounds_error"));return}if(a.violatesCrossBound(y)){p.value=String(a.currentVal),e.setFieldError(a.errKey,e.t("presence_sys.lux_bounds_error")),e.showToast(e.t("presence_sys.lux_bounds_error"),!0);return}e.clearFieldError(a.errKey),e.clearFieldError(a.siblingErrKey),a.onSave(y)}}
    />
  </label>`}function nn(e){let a=e.state,c=a?.system_config,h=String(e.hass?.config?.unit_system?.length||"").toLowerCase(),p=h==="mi"||h==="ft",y=a?.live?.area_presence_grid||[],_=a?.ble_area_signatures||[],l=(a?.system_devices||[]).filter(d=>d.ble_tracked||d.kind==="ble_tag"),k=e.groups.getActiveSurveyDevice()||l[0],r=k?.ble_survey_rows||[],T=k?.ble_packets_seen??0,$=new Map(_.filter(d=>d.area_id).map(d=>[d.area_id,d])),S=_.length?_.map(d=>({area_id:d.area_id,area_name:d.area_name})):(a?.catalog?.areas||[]).map(d=>({area_id:d.id,area_name:d.name})),A=e.bleCalibrateAreaId&&S.some(d=>d.area_id===e.bleCalibrateAreaId)?e.bleCalibrateAreaId:S[0]?.area_id||"",L=$.get(A),G=L?.area_name||S.find(d=>d.area_id===A)?.area_name||e.t("presence_sys.this_area"),K=L?.spot_count??(L?.has_signature?1:0),B=L?.max_spots??R.ble_signature_spots_max,F=S.length?L?.has_signature?e.t("presence_sys.cal_desc_add_spot",{spots:V(K,e.hass,0),max:V(B,e.hass,0),count:V(L.scanner_count,e.hass,0),area:G}):L&&!L.has_ble_proxy?e.t("presence_sys.cal_desc_proxyless",{area:G}):e.t("presence_sys.cal_desc_new",{area:G}):e.t("presence_sys.cal_desc_no_areas"),b=r.some(d=>!!d.is_fresh&&d.effective_rssi!==null&&d.effective_rssi!==void 0),D=y.some(d=>!$.has(d.area_id)),M=D?Array.from(new Set(r.map(d=>d.area_id).filter(Boolean))).sort().join(","):"",u=e.groups.calibratingAllIlluminance?"*":e.groups.calibratingIlluminanceAreas.size>0?Array.from(e.groups.calibratingIlluminanceAreas).sort().join(","):"",P=e.openFusionAreas.size>0?Array.from(e.openFusionAreas).sort().join(","):"",n=e.handoffTargetIds.size>0?Array.from(e.handoffTargetIds).sort().join(","):"",C=Object.entries(e.fieldErrors).filter(([d])=>d.startsWith("lux-")).map(([d,I])=>`${d}=${I}`).sort().join("|"),x=`${h}|${e.hass?.locale?.language||""}|${e.hass?.locale?.number_format||""}|${e.hass?.locale?.date_format||""}|${e.hass?.locale?.time_format||""}|${e.hass?.config?.time_zone||""}`,N=()=>{let d=[{val:"weighted",label:e.t("presence_sys.mode_weighted")},{val:"any_or",label:e.t("presence_sys.mode_any_or")},{val:"ble_only",label:e.t("presence_sys.mode_ble_only")},{val:"ble_and_sensor",label:e.t("presence_sys.mode_both")},{val:"sensor_only",label:e.t("presence_sys.mode_sensor_only")}],I=l.length>0||Number(a?.ble_proxy_count??0)>0||_.some(m=>m.has_ble_proxy||m.has_signature),E=m=>({entity_id:m.entity_id,name:m.name,available:m.available,area_name:m.area_name,reading:m.lux_display?`${m.lux_display} ${m.unit||"lx"}`:void 0}),w=m=>({entity_id:m.entity_id,name:m.name,available:m.available,area_name:m.area_name,reading:m.value_display}),H=(a?.catalog?.illuminance_sensors||[]).map(E),Y=(a?.catalog?.temperature_sensors||[]).map(w),ee=(a?.catalog?.humidity_sensors||[]).map(w),ae=new Map(y.filter(m=>m.area_id).map(m=>[m.area_id,m])),j=y.map(m=>({areaId:m.area_id,areaName:m.area_name,row:m,sig:$.get(m.area_id)})),J=[];for(let m of _)ae.has(m.area_id)||(m.has_ble_proxy||m.has_signature?j:J).push({areaId:m.area_id,areaName:m.area_name,sig:m});j.sort((m,U)=>ve(m.areaName,U.areaName,e.hass)),J.sort((m,U)=>ve(m.areaName,U.areaName,e.hass));let le=j.some(({row:m})=>{let U=String(m?.illuminance_entity||"auto");return U!=="disabled"&&((m?.illuminance_sensor_choices?.length||0)>0||U!=="auto")}),v=D?new Set(r.map(m=>m.area_id).filter(Boolean)):null,Q=({areaId:m,areaName:U,row:g,sig:o})=>{let W=!!g?.is_occupied,oe=g?.confidence_pct!==null&&g?.confidence_pct!==void 0&&Number.isFinite(Number(g.confidence_pct))?Ue(Number(g.confidence_pct),e.hass):e.t("common.unknown"),re=String(g?.floor_name||g?.floor_id||o?.floor_id||"").trim(),te=g?.has_ble_proxy!==void 0?!!g.has_ble_proxy:o?!!o.has_ble_proxy:!!(g?.winning_rssi!==null&&g?.winning_rssi!==void 0||v?.has(m)),Re=te||!!o?.has_signature||(g?.available_sensors?.length||0)>0||(g?.fusion_sensors?.length||0)>0||W,Me=(g?.illuminance_sensor_choices?.length||0)>0||!!(g?.illuminance_entity&&g.illuminance_entity!=="auto"&&g.illuminance_entity!=="disabled"),i=[];if(!Re&&Me)i.push(e.t("presence_sys.ambient_light_only_meta")),g?.illuminance_resolved_name&&i.push(g.illuminance_resolved_name);else{let ne=g?.occupant_names||[];if(i.push(ne.length?ne.join(", "):e.t(W?"presence_sys.occupied_sensor":"presence_sys.empty")),g?.winning_rssi!==null&&g?.winning_rssi!==void 0){let he=g.closest_distance_m!==null&&g.closest_distance_m!==void 0?` (~${ot(g.closest_distance_m,e.hass)})`:"";i.push(e.t("presence_sys.ble_dbm",{rssi:V(g.winning_rssi,e.hass,0),distance:he}))}g?.match_method==="signature"&&i.push(e.t("presence_sys.signature_match")),g?.active_sensors?.length?i.push(g.active_sensors.length===1?e.t("presence_sys.active_sensors_one"):e.t("presence_sys.active_sensors_many",{count:g.active_sensors.length})):g?.available_sensors?.length&&i.push(g.available_sensors.length===1?e.t("presence_sys.clear_sensors_one"):e.t("presence_sys.clear_sensors_many",{count:g.available_sensors.length})),g?.unavailable_sensors?.length&&i.push(g.unavailable_sensors.length===1?e.t("presence_sys.unavailable_sensors_one"):e.t("presence_sys.unavailable_sensors_many",{count:g.unavailable_sensors.length})),o?.has_signature&&o.captured_at?i.push(e.t("presence_sys.calibrated_meta",{when:qt(o.captured_at,e.hass),samples:V(o.sample_count,e.hass,0)})):l.length>0&&!te&&!o?.has_signature&&i.push(e.t("presence_sys.calibrate_hint"))}let O=g?.fusion_mode||"weighted",ie=String(g?.illuminance_lux_display||""),be=String(g?.illuminance_unit||"lx"),ce=g?.illuminance_ambient_pct!==null&&g?.illuminance_ambient_pct!==void 0?Number(g.illuminance_ambient_pct):null,se=`area-box-${m}`,ht=e.openFusionAreas.has(m),Xe=Re||I,gt=!te&&!o?.has_signature&&(O==="ble_only"||O==="ble_and_sensor"),ye=String(g?.illuminance_entity||"auto"),Je=String(g?.climate_temperature_entity||"auto"),et=String(g?.climate_humidity_entity||"auto"),vt=[String(g?.climate_temperature_display||""),String(g?.climate_humidity_display||"")].filter(Boolean).join(" \xB7 "),ge=(g?.illuminance_sensor_choices?.length||0)>0||ye!=="auto"||H.length>0,Se=(g?.climate_temperature_choices?.length||0)>0||(g?.climate_humidity_choices?.length||0)>0||Je!=="auto"||et!=="auto"||Y.length>0||ee.length>0,we=Xe||!ge&&!Se,Da=e.t(we&&ge&&Se?"presence_sys.area_sensors_drawer":we&&ge?"presence_sys.occupancy_and_ambient_drawer":ge?"presence_sys.ambient_only_drawer":Se&&!we?"presence_sys.climate_only_drawer":"presence_sys.sensor_threshold_drawer");return t`<div id=${se} class="area-presence-box${e.isHandoffTarget(se)?" handoff-active":""}">
        <div class="area-box-head">
          <h3 id=${`area-box-title-${m}`} class="area-box-title">${U}</h3>
          <div class="area-box-actions">
            ${o?.has_signature?t`<button type="button" ?disabled=${!e.can("presence.write")} aria-label=${e.t("presence_sys.clear_signature_aria",{area:U})} @click=${()=>e.groups.requestClearBleAreaSignature(m,U)} class="btn btn-text btn-compact">${e.t("presence_sys.clear_signature")}</button>`:s}
            ${l.length>0?t`<button type="button" aria-describedby=${`area-box-title-${m}`} @click=${()=>e.groups.selectBleCalibrateArea(m,!0)} class="btn btn-secondary btn-compact">${e.t("presence_sys.calibrate")}</button>`:s}
          </div>
        </div>

        <div class="area-box-badges">
          ${Xe?W?t`<span class="chip chip-success">${e.t("presence_sys.occupied_chip",{confidence:oe})}</span>`:t`<span class="chip">${e.t("presence_sys.clear_chip")}</span>`:s}
          ${re?t`<span class="chip">${re}</span>`:s}
          ${o?.has_signature?t`<span class="chip chip-primary">${(o.spot_count??1)>1?e.t("presence_sys.signature_spots_proxies",{spots:V(o.spot_count??1,e.hass,0),proxies:V(o.scanner_count,e.hass,0)}):o.scanner_count===1?e.t("presence_sys.signature_proxies_one"):e.t("presence_sys.signature_proxies_many",{count:V(o.scanner_count,e.hass,0)})}</span>`:te?t`<span class="chip">${e.t("sys_overview.ble_proxy")}</span>`:I?t`<span class="chip chip-warning">${e.t("sys_overview.no_ble_proxy")}</span>`:s}
          ${ie&&ce!==null&&Number.isFinite(ce)?t`<span class="chip">${e.t("presence_sys.lux_chip",{lux:ie,unit:be,level:V(ce,e.hass,0)})}</span>`:s}
          ${vt?t`<span class="chip">${vt}</span>`:s}
        </div>

        <div class="area-box-meta">${i.join(" \u2022 ")}</div>

        ${Xe?z({label:e.t("presence_sys.presence_mode"),descId:gt?`area-${m}-mode-desc`:void 0,description:gt?e.t("presence_sys.sensor_only_mode_warning"):void 0,control:t`<select
                aria-label=${e.t("presence_sys.presence_mode_aria",{area:U})}
                ?disabled=${!e.can("presence.write")}
                .value=${f(O)}
                @change=${ne=>{e.groups.setAreaFusion(m,{mode:ne.currentTarget.value})}}
              >
                ${d.map(ne=>t`<option value=${ne.val} .selected=${f(ne.val===O)}>${ne.label}</option>`)}
              </select>`}):s}

        <details
          ?open=${ht}
          @toggle=${ne=>{let he=ne.currentTarget.open;e.openFusionAreas.has(m)!==he&&(he?e.openFusionAreas.add(m):e.openFusionAreas.delete(m),e.host.requestUpdate())}}
          class="sub-collapsible"
        >
          <summary>${Da}</summary>
          ${ht?(()=>{let ne=g?.fusion_sensors||[],he=g?.fusion_sensor_choices??[],tt=(g?.illuminance_sensor_choices||[]).map(E),$t=String(g?.illuminance_resolved_name||g?.illuminance_resolved_entity||""),De=Number(g?.illuminance_dark_lux??.5),Oe=Number(g?.illuminance_bright_lux??40),ft=!!g?.illuminance_calibrated,Oa=zt(De,Oe),Ba=e.t("presence_sys.ambient_curve_summary",{dark:Fe(De,e.hass),mid:Fe(Oa,e.hass),bright:Fe(Oe,e.hass),unit:be}),at=Number(we)+Number(ge)+Number(Se),St=String(g?.climate_temperature_resolved_name||g?.climate_temperature_resolved_entity||""),wt=String(g?.climate_humidity_resolved_name||g?.climate_humidity_resolved_entity||""),nt=`lux-dark-${m}`,st=`lux-bright-${m}`,kt=e.fieldErrors[nt]||e.fieldErrors[st]||"",it=`lux-err-${m}`;return t`<div class="card-content settings-list">
                  ${we&&at>1?t`<h4 class="subsection-title">${e.t("presence_sys.subsection_occupancy")}</h4>`:s}
                  ${we?t`${ia({id:`fusion-threshold-${m}`,label:e.t("presence_sys.occupied_at"),ariaLabel:e.t("presence_sys.occupied_at"),description:e.t(O==="weighted"?"presence_sys.occupied_at_weighted_desc":"presence_sys.occupied_at_other_desc"),value:Number(g?.fusion_threshold_pct??50),min:R.fusion_threshold_min_pct,max:R.fusion_threshold_max_pct,step:5,unit:"%",disabled:O!=="weighted",hass:e.hass,onCommit:X=>{e.groups.setAreaFusion(m,{threshold_pct:X})}})}
                        ${z({descId:`area-${m}-sensors-desc`,label:e.t("presence_sys.sensors_that_count"),description:ne.length?e.t("presence_sys.sensors_selected_desc",{selected:ne.length,total:he.length}):e.t("presence_sys.sensors_all_desc"),stacked:!0,control:he.length?t`<div role="group" aria-label=${e.t("presence_sys.sensors_group_aria",{area:U})} class="pill-list">
                                ${he.map(X=>{let Be=ne.includes(X.entity_id),Pa=Be?ne.filter(Ha=>Ha!==X.entity_id):ne.concat([X.entity_id]);return t`<span class="pill ${Be?"enabled":""}">
                                    <button type="button" aria-pressed=${String(Be)} title=${X.entity_id} @click=${()=>{e.groups.setAreaFusion(m,{sensors:Pa})}} class="pill-toggle">${Be?"\u2713 ":""}${X.name}</button>
                                  </span>`})}
                              </div>`:t`<p class="empty-state">${e.t("presence_sys.no_area_sensors")}</p>`})}`:s}

                  ${ge&&at>1?t`<h4 class="subsection-title">${e.t("presence_sys.subsection_ambient_light")}</h4>`:s}
                  ${ge?t`${bt(e,{descId:`area-${m}-lux-sensor-desc`,label:e.t("presence_sys.ambient_sensor"),description:e.t(ye==="disabled"?"presence_sys.ambient_sensor_disabled_desc":ye==="average"?"presence_sys.ambient_sensor_average_desc":"presence_sys.ambient_sensor_desc"),ariaLabel:e.t("presence_sys.ambient_sensor_aria",{area:U}),currentVal:ye,autoLabel:$t&&ye==="auto"?e.t("presence_sys.ambient_sensor_auto",{sensor:$t}):e.t("presence_sys.ambient_sensor_auto_none"),averageLabel:tt.length>=2||ye==="average"?e.t("presence_sys.ambient_sensor_average",{count:tt.length}):void 0,disabledOptionLabel:e.t("presence_sys.ambient_sensor_disabled"),areaChoices:tt,systemChoices:H,onChange:X=>{e.groups.setAreaIlluminance(m,{entity_id:X})}})}
                        ${ye!=="disabled"?z({descId:`area-${m}-lux-cal-desc`,label:e.t("presence_sys.ambient_range_label"),labelHtml:t`<span class="row-label row-label-inline">
                                <span>${e.t("presence_sys.ambient_range_label")}</span>
                                <span class="chip ${ft?"chip-primary":""}">
                                  ${e.t(ft?"presence_sys.ambient_calibrated_chip":"presence_sys.ambient_default_range_chip")}
                                </span>
                              </span>`,description:`${Ba} ${e.t(ye==="average"?"presence_sys.ambient_calibration_average_desc":"presence_sys.ambient_calibration_desc")}`,stacked:!0,control:t`<div class="stack">
                                <div class="lux-bounds-row">
                                  ${Aa(e,{areaId:m,areaName:U,label:e.t("presence_sys.ambient_dark_lux",{unit:be}),errKey:nt,siblingErrKey:st,luxErrId:it,currentVal:De,min:R.illuminance_dark_lux_min,max:R.illuminance_dark_lux_max,violatesCrossBound:X=>X>=Oe,onSave:X=>{e.groups.setAreaIlluminance(m,{dark_lux:X})}})}
                                  ${Aa(e,{areaId:m,areaName:U,label:e.t("presence_sys.ambient_bright_lux",{unit:be}),errKey:st,siblingErrKey:nt,luxErrId:it,currentVal:Oe,min:R.illuminance_bright_lux_min,max:R.illuminance_bright_lux_max,violatesCrossBound:X=>X<=De,onSave:X=>{e.groups.setAreaIlluminance(m,{bright_lux:X})}})}
                                  <button type="button" ?disabled=${e.groups.isCalibratingIlluminance(m)} class="btn btn-secondary btn-compact" @click=${()=>{e.groups.calibrateAreaIlluminance(m)}}>
                                    ${e.t(e.groups.isCalibratingIlluminance(m)?"presence_sys.calibrating_lux":"presence_sys.calibrate_lux_btn")}
                                  </button>
                                </div>
                                ${kt?t`<span id=${it} class="field-error-text">${kt}</span>`:s}
                              </div>`}):s}`:s}

                  ${Se&&at>1?t`<h4 class="subsection-title">${e.t("presence_sys.subsection_climate")}</h4>`:s}
                  ${Se?t`${bt(e,{id:`area-${m}-temp-sensor`,descId:`area-${m}-temp-sensor-desc`,label:e.t("presence_sys.climate_temp_sensor"),description:e.t("presence_sys.climate_temp_desc"),ariaLabel:e.t("presence_sys.climate_temp_aria",{area:U}),currentVal:Je,autoLabel:St&&Je==="auto"?e.t("presence_sys.climate_sensor_auto",{sensor:St}):e.t("presence_sys.climate_sensor_auto_none"),disabledOptionLabel:e.t("presence_sys.climate_temp_disabled"),areaChoices:(g?.climate_temperature_choices||[]).map(w),systemChoices:Y,onChange:X=>{e.groups.setAreaClimate(m,{temperature_entity:X})}})}
                        ${bt(e,{id:`area-${m}-hum-sensor`,descId:`area-${m}-hum-sensor-desc`,label:e.t("presence_sys.climate_humidity_sensor"),description:e.t("presence_sys.climate_humidity_desc"),ariaLabel:e.t("presence_sys.climate_humidity_aria",{area:U}),currentVal:et,autoLabel:wt&&et==="auto"?e.t("presence_sys.climate_sensor_auto",{sensor:wt}):e.t("presence_sys.climate_sensor_auto_none"),disabledOptionLabel:e.t("presence_sys.climate_humidity_disabled"),areaChoices:(g?.climate_humidity_choices||[]).map(w),systemChoices:ee,onChange:X=>{e.groups.setAreaClimate(m,{humidity_entity:X})}})}`:s}
                </div>`})():s}
        </details>
      </div>`};return q({id:"card-area-presence",handoffActive:e.isHandoffTarget("card-area-presence"),title:e.t("card.area_presence_sensors"),subtitle:e.t("presence_sys.area_card_subtitle"),headerActions:le?t`<button type="button" ?disabled=${!e.can("presence.write")||e.groups.isCalibratingIlluminance()} class="btn btn-secondary btn-compact" @click=${()=>{e.groups.calibrateAreaIlluminance()}}>
            ${e.t(e.groups.calibratingAllIlluminance?"presence_sys.calibrating_lux":"presence_sys.calibrate_all_lux")}
          </button>`:s,body:t`<div id="area-presence-grid-box" class="stack">
        ${j.length?de(j,m=>m.areaId,Q):J.length===0?t`<p class="empty-state">${e.t("presence_sys.empty_areas")}</p>`:s}
        ${J.length>0?t`<details
              id="other-areas-presence-drawer"
              ?open=${e.otherAreasPresenceOpen}
              @toggle=${m=>{if(m.target!==m.currentTarget)return;let U=m.currentTarget.open;e.otherAreasPresenceOpen!==U&&(e.otherAreasPresenceOpen=U,e.host.requestUpdate())}}
              class="sub-collapsible"
            >
              <summary>${e.t("presence_sys.other_areas_drawer",{count:J.length})}</summary>
              ${e.otherAreasPresenceOpen?t`<div class="card-content stack">${de(J,m=>m.areaId,Q)}</div>`:s}
            </details>`:s}
      </div>`})};return t`<section id="view-area_tracking">
    <div class="columns">
      <div class="column">
        ${mt([y,_,l.length>0,a?.ble_proxy_count,a?.catalog?.illuminance_sensors,u,P,e.otherAreasPresenceOpen,n,C,M,e.localeOverlay,x],N)}
      </div>

      <div class="column">
        ${q({id:"card-ble-calibration",title:e.t("card.ble_calibration"),subtitle:e.t("presence_sys.calibration_subtitle"),headerActions:l.length>0?t`<button type="button" id="btn-toggle-ble-stream" aria-pressed=${String(e.bleLiveStreamActive)} @click=${()=>e.groups.toggleBleLiveStream(!e.bleLiveStreamActive)} class="btn btn-secondary btn-compact">
                ${e.t(e.bleLiveStreamActive?"presence_sys.pause_stream":"presence_sys.resume_stream")}
              </button>`:s,footerActions:l.length===0?t`<button type="button" @click=${()=>e.openDiscoveredDevices("card-discovered-ble")} class="btn btn-secondary">${e.t("presence_sys.open_discovered")}</button>`:s,contentClass:"stack",body:l.length===0?t`<p class="empty-state">${e.t("presence_sys.empty_ble_devices")}</p>`:t`<div id="ble-calibrate-target-box" class="calibrate-target-box${e.bleCalibrateHandoffActive?" handoff-active":""}">
                  ${e.bleCalibrateHandoffActive?t`<div id="ble-calibrate-handoff-banner" class="calibrate-handoff-banner">
                        <span>${e.t("presence_sys.handoff_ready",{area:G,device:k?.title||e.t("presence_sys.your_device")})}</span>
                        <button type="button" @click=${()=>{e.bleCalibrateHandoffActive=!1,e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("action.dismiss")}</button>
                      </div>`:s}

                  ${z({forId:"ble-survey-device-picker",label:e.t("presence_sys.carried_device"),description:e.t("presence_sys.carried_device_desc"),control:t`<select
                      id="ble-survey-device-picker"
                      .value=${f(k?.subentry_id||"")}
                      @change=${d=>e.groups.selectBleSurveyDevice(d.currentTarget.value)}
                    >
                      ${l.map(d=>t`<option value=${d.subentry_id} .selected=${f(d.subentry_id===k?.subentry_id)}>${d.title} (${d.active_area_name||e.t("common.unassigned")})</option>`)}
                    </select>`})}

                  ${b?t`<div id="ble-calibration-signal-alert" class="alert">
                        <div class="alert-body">
                          <span>${e.t("presence_sys.live_signal_active")}<strong>${k?.active_area_name||e.t("common.unassigned")}</strong>${e.t("presence_sys.packets_observed",{count:V(T,e.hass,0)})}</span>
                        </div>
                      </div>`:(()=>{let d=an(e,k,a?.ble_proxy_count!==void 0?Number(a.ble_proxy_count):1);return t`<div id="ble-calibration-signal-alert" class="alert${d.isWarning?" alert-warning":""}">
                          <div class="alert-body"><span>${d.message}</span></div>
                        </div>`})()}

                  ${z({forId:"ble-calibrate-area-select",label:e.t("presence_sys.standing_in_area"),description:F,stacked:!0,control:t`<div class="input-action-row">
                      <select
                        id="ble-calibrate-area-select"
                        .value=${f(A)}
                        @change=${d=>e.groups.selectBleCalibrateArea(d.currentTarget.value)}
                      >
                        ${S.length?S.map(d=>{let I=$.get(d.area_id),E=I?.spot_count??(I?.has_signature?1:0),w=I?.has_signature?E>1?e.t("presence_sys.suffix_spots",{spots:V(E,e.hass,0)}):e.t("presence_sys.suffix_saved"):I&&!I.has_ble_proxy?e.t("presence_sys.suffix_no_proxy"):"";return t`<option value=${d.area_id} .selected=${f(d.area_id===A)}>${d.area_name}${w}</option>`}):t`<option value="" .selected=${f(!A)}>${e.t("presence_sys.no_ha_areas_option")}</option>`}
                      </select>
                      <button
                        id="btn-capture-area-signature"
                        type="button"
                        ?disabled=${!e.can("presence.write")||!k||!A||e.isCommandPending("capture_ble_area_signature")}
                        @click=${()=>{e.groups.captureBleAreaSignature(A)}}
                        class="btn btn-primary"
                      >
                        ${e.t(L?.has_signature?"presence_sys.add_spot_btn":"presence_sys.calibrate_area_btn")}
                      </button>
                    </div>`})}
                </div>

                <h3 class="subsection-title">${e.t("presence_sys.nearby_proxies")}</h3>
                ${r.length?de(r,(d,I)=>`${d.area_id}::${d.scanner_source||I}`,d=>{let I=d.scanner_source||"",E=d.scanner_name||I||e.t("sys_overview.ble_proxy"),w=`--signal-pct:${Wt(d.effective_rssi)}%`,H=Number(d.offset_db||0),Y=`${H>=0?"+":""}${V(H,e.hass,1)} dB`,ee=d.effective_rssi!==null&&d.effective_rssi!==void 0?`${V(d.effective_rssi,e.hass,0)} dBm`:e.t("signal.no_reading"),ae=d.distance_m!==null&&d.distance_m!==void 0?` \u2022 ~${ot(d.distance_m,e.hass)}`:"",j=d.age_seconds!==null&&d.age_seconds!==void 0?` \u2022 ${Ft(d.age_seconds,e.hass)}${d.is_fresh===!1?e.t("presence_sys.stale_suffix"):""}`:"",J=d.packet_rate_hz!==null&&d.packet_rate_hz!==void 0&&Number.isFinite(Number(d.packet_rate_hz))&&Number(d.packet_rate_hz)>0,le=J?e.t("presence_sys.rate_suffix",{rate:V(Number(d.packet_rate_hz),e.hass,1)}):"",v=!!d.is_fresh&&J&&(d.packet_count??0)>=2&&Number(d.packet_rate_hz)<.25,Q=Math.abs(H)>=.1?e.t("presence_sys.trim_suffix",{offset:Y}):"",m=!!I&&e.openProxyTrims.has(I),U=e.can("presence.write");return t`<div class="signal-row ${d.is_winner?"winner":""}">
                          <div class="signal-row-head">
                            <span class="signal-row-title">
                              <span class="row-label">${d.area_name||e.t("presence_sys.unassigned_proxy")}</span>
                              <span class="chip">${E}</span>
                              ${d.area_name?s:t`<button type="button" @click=${()=>e.openHaPage("/config/devices/dashboard")} class="btn btn-text btn-compact">${e.t("presence_sys.assign_area_in_ha")}</button>`}
                              ${v?t`<span class="chip chip-warning">${e.t("presence_sys.low_rate_chip")}</span>`:s}
                              ${d.is_winner?t`<span class="chip chip-primary">${e.t("presence_sys.active_winner")}</span>`:s}
                            </span>
                            <span class="signal-meta">${ee}${ae}${j}${le}${Q}</span>
                          </div>
                          <div class="signal-track" aria-hidden="true"><div class="signal-fill" style=${w}></div></div>
                          ${I?t`<details
                                ?open=${m}
                                @toggle=${g=>{let o=g.currentTarget.open;e.openProxyTrims.has(I)!==o&&(o?e.openProxyTrims.add(I):e.openProxyTrims.delete(I),e.host.requestUpdate())}}
                                class="sub-collapsible proxy-trim-details"
                              >
                                <summary>${e.t("presence_sys.antenna_trim")}</summary>
                                ${m?t`<div class="proxy-trim-body">
                                      <span class="help-text">${e.t("presence_sys.antenna_trim_help",{raw:d.raw_rssi!==null&&d.raw_rssi!==void 0?`${V(d.raw_rssi,e.hass,0)} dBm`:e.t("common.unknown"),offset:Y})}</span>
                                      <div class="input-action-row">
                                        <button type="button" ?disabled=${!U} aria-label=${e.t("presence_sys.minus_one_db_aria",{proxy:E})} @click=${()=>{e.groups.setBleScannerOffset(I,H-1)}} class="btn btn-secondary btn-compact">${e.t("presence_sys.minus_one_db")}</button>
                                        <button type="button" ?disabled=${!U} aria-label=${e.t("presence_sys.plus_one_db_aria",{proxy:E})} @click=${()=>{e.groups.setBleScannerOffset(I,H+1)}} class="btn btn-secondary btn-compact">${e.t("presence_sys.plus_one_db")}</button>
                                        <button type="button" ?disabled=${!U} aria-label=${e.t("presence_sys.reset_trim_aria",{proxy:E})} @click=${()=>{e.groups.setBleScannerOffset(I,0)}} class="btn btn-text btn-compact">${e.t("action.reset")}</button>
                                      </div>
                                    </div>`:s}
                              </details>`:s}
                        </div>`}):t`<p class="empty-state">${e.t("presence_sys.empty_survey")}</p>`}`})}

        ${mt([e.advancedBleOpen,c?.ble_away_timeout_s,c?.ble_max_radius_m,c?.ble_max_velocity_mps,c?.ble_attenuation,p,e.localeOverlay],()=>{let d=Number(c?.ble_max_radius_m??12),I=Number(c?.ble_max_velocity_mps??3.5),E=[{id:"sys-ble_away_timeout_s",key:"ble_away_timeout_s",label:e.t("presence_sys.away_timeout"),description:e.t("presence_sys.away_timeout_desc"),displayVal:Number(c?.ble_away_timeout_s??180),min:R.ble_away_timeout_min_s,max:R.ble_away_timeout_max_s,step:"15",parse:w=>{let H=Math.max(R.ble_away_timeout_min_s,Math.min(R.ble_away_timeout_max_s,Math.round(w)));return{wire:H,disp:H}}},{id:"sys-ble_max_radius_m",key:"ble_max_radius_m",label:e.t(p?"presence_sys.max_radius_ft":"presence_sys.max_radius"),description:e.t(p?"presence_sys.max_radius_ft_desc":"presence_sys.max_radius_desc"),displayVal:p?Math.round(d*me*10)/10:d,min:p?Math.round(R.ble_max_radius_min_m*me*10)/10:R.ble_max_radius_min_m,max:p?Math.round(R.ble_max_radius_max_m*me):R.ble_max_radius_max_m,step:p?"1":"0.5",parse:w=>{let H=Math.max(R.ble_max_radius_min_m,Math.min(R.ble_max_radius_max_m,Math.round((p?w/me:w)*100)/100));return{wire:H,disp:p?Math.round(H*me*10)/10:H}}},{id:"sys-ble_max_velocity_mps",key:"ble_max_velocity_mps",label:e.t(p?"presence_sys.max_speed_fps":"presence_sys.max_speed"),description:e.t(p?"presence_sys.max_speed_fps_desc":"presence_sys.max_speed_desc"),displayVal:p?Math.round(I*me*10)/10:I,min:p?Math.round(R.ble_max_velocity_min_mps*me*10)/10:R.ble_max_velocity_min_mps,max:p?Math.round(R.ble_max_velocity_max_mps*me):R.ble_max_velocity_max_mps,step:"0.5",parse:w=>{let H=Math.max(R.ble_max_velocity_min_mps,Math.min(R.ble_max_velocity_max_mps,Math.round((p?w/me:w)*100)/100));return{wire:H,disp:p?Math.round(H*me*10)/10:H}}},{id:"sys-ble_attenuation",key:"ble_attenuation",label:e.t("presence_sys.attenuation"),description:e.t("presence_sys.attenuation_desc"),displayVal:Number(c?.ble_attenuation??2.2),min:R.ble_attenuation_min,max:R.ble_attenuation_max,step:"0.1",parse:w=>{let H=Math.max(R.ble_attenuation_min,Math.min(R.ble_attenuation_max,Math.round(w*100)/100));return{wire:H,disp:H}}}];return t`<details
              id="card-advanced-ble-settings"
              ?open=${e.advancedBleOpen}
              @toggle=${w=>{let H=w.currentTarget.open;e.advancedBleOpen!==H&&(e.advancedBleOpen=H,e.host.requestUpdate())}}
              class="card"
            >
              <summary class="card-header">
                <span class="card-heading">
                  <span class="card-title">${e.t("card.advanced_ble")}</span>
                  <span class="card-subtitle">${e.t("presence_sys.advanced_subtitle")}</span>
                </span>
              </summary>
              ${e.advancedBleOpen?t`<div class="card-content settings-list">
                    ${E.map(w=>z({forId:w.id,label:w.label,description:w.description,control:t`<input
                          type="number"
                          id=${w.id}
                          min=${String(w.min)}
                          max=${String(w.max)}
                          step=${w.step}
                          .value=${Z(String(w.displayVal))}
                          @change=${H=>{let Y=H.currentTarget,ee=Number(Y.value);if(!Number.isFinite(ee)){Y.value=String(w.displayVal);return}let{wire:ae,disp:j}=w.parse(ee);Y.value=String(j),e.entity.stageSystemSetting(w.key,ae,w.id)}}
                        />`}))}
                  </div>`:s}
            </details>`})}
      </div>
    </div>
  </section>`}var yt=class extends _a{static styles=[na,pa,la,aa,ua,qe,ea];bleDeltaUnsub=null;onStoreBound(a){this.bleDeltaUnsub?.(),this.bleDeltaUnsub=null,!(!a||!this.isConnected)&&(this.bleDeltaUnsub=a.subscribeBleSurveyDelta(()=>this.requestUpdate()))}disconnectedCallback(){this.bleDeltaUnsub?.(),this.bleDeltaUnsub=null,super.disconnectedCallback()}firstUpdated(){this.store?.pendingScrollCardId&&this.store.host.requestUpdate()}render(){return this.store?nn(this.store):s}};typeof customElements<"u"&&!customElements.get("latter-system-presence-view")&&customElements.define("latter-system-presence-view",yt);function Ea(e){let a=e.state?.system_config,c=e.state?.catalog||{},h=a?.remotes_list||[],p=a?.volume_overrides||[],y=a?.remote_groups||[],_=c.areas||[],l=Qt(c),k=c.volume_targets||c.remotes||[],r=h.filter(Boolean),T=e.can("system.write"),$=S=>pe((c.remotes||[]).find(A=>A.id===S)?.name,S);return t`<section id="view-remotes">
    <div class="columns">
      <div class="column">
        ${q({title:e.t("card.remote_controls"),subtitle:e.t("remotes.controls_subtitle"),headerActions:t`<button type="button" ?disabled=${!T||h.length>=_e.remotes_list} @click=${()=>e.entity.addStringListRow("remotes_list","",_e.remotes_list)} class="btn btn-secondary btn-compact">${e.t("remotes.add_remote")}</button>`,body:Le({id:"remotes-list",items:h,choices:c.remotes,disabled:!T,emptyOptionLabel:e.t("remotes.choose_remote"),emptyStateText:e.t("remotes.empty_remotes"),selectAriaLabel:e.t("remotes.remote_aria"),removeAriaLabel:e.t("remotes.remove_remote"),slotLabel:S=>S===0?e.t("remotes.slot_primary"):e.t("remotes.slot_n",{index:S+1}),onReorder:(S,A)=>e.entity.reorderStringListRows("remotes_list",S,A),onChange:(S,A)=>e.entity.updateStringListRow("remotes_list",S,A),onRemove:S=>e.entity.removeStringListRow("remotes_list",S)})})}

        ${q({id:"card-volume-overrides",title:e.t("card.volume_overrides"),subtitle:e.t("remotes.overrides_subtitle"),headerActions:t`<button type="button" ?disabled=${!T||p.length>=R.volume_overrides_max} @click=${()=>e.entity.addVolumeOverrideRow()} class="btn btn-secondary btn-compact">${e.t("remotes.add_override")}</button>`,body:t`<div id="volume-overrides-list" class="stack">
            ${p.length?p.map((S,A)=>t`<div class="list-row">
                    <div class="list-row-main">
                      <div class="stacked-field">
                        <span class="field-label">${e.t("remotes.when_playing_on")}</span>
                        <select
                          aria-label=${e.t("remotes.speaker_aria")}
                          ?disabled=${!T}
                          .value=${f(S.speaker)}
                          @change=${L=>e.entity.updateVolumeOverrideRow(A,"speaker",L.currentTarget.value)}
                        >
                          ${Ee(l,S.speaker,e.t("remotes.choose_speaker"))}
                        </select>
                      </div>
                      <div class="stacked-field">
                        <span class="field-label">${e.t("remotes.change_volume_on")}</span>
                        <select
                          aria-label=${e.t("remotes.volume_target_aria")}
                          ?disabled=${!T}
                          .value=${f(S.target)}
                          @change=${L=>e.entity.updateVolumeOverrideRow(A,"target",L.currentTarget.value)}
                        >
                          ${Ee(k,S.target,e.t("remotes.choose_volume_target"))}
                        </select>
                      </div>
                    </div>
                    ${ue(e.t("remotes.remove_override_aria"),()=>e.entity.removeVolumeOverrideRow(A),!T)}
                  </div>`):t`<p class="empty-state">${e.t("remotes.empty_overrides")}</p>`}
          </div>`})}
      </div>

      <div class="column">
        ${q({id:"card-remote-groups",handoffActive:e.isHandoffTarget("card-remote-groups"),title:e.t("card.remote_groups"),subtitle:e.t("remotes.groups_subtitle"),headerActions:t`<button type="button" ?disabled=${!T||y.length>=R.remote_groups_max} @click=${()=>e.entity.addRemoteGroupRow()} class="btn btn-secondary btn-compact">${e.t("remotes.add_group")}</button>`,body:t`<div id="remote-groups-list" class="stack">
            ${y.length?de(y,S=>S.id,(S,A)=>{let L=Array.isArray(S.remotes)?S.remotes:[],G=L.filter(b=>r.includes(b)).concat(r.filter(b=>!L.includes(b))),K=`rg-name-${S.id}`,B=`rg-area-${S.id}`,F=!S.area_id||_.some(b=>b.id===S.area_id);return t`<div class="list-block">
                      <div class="list-row-head">
                        <div class="list-row-main">
                          <div class="stacked-field">
                            <label for=${K}>${e.t("remotes.group_name")}</label>
                            <input
                              type="text"
                              id=${K}
                              ?disabled=${!T}
                              maxlength=${String(R.remote_group_name_max_len)}
                              placeholder=${e.t("remotes.group_name_placeholder")}
                              .value=${Z(S.name||"")}
                              @change=${b=>e.entity.updateRemoteGroupField(S.id,"name",b.currentTarget.value)}
                            />
                          </div>
                          <div class="stacked-field">
                            <label for=${B}>${e.t("remotes.loads_in_area")}</label>
                            <select
                              id=${B}
                              ?disabled=${!T}
                              aria-label=${e.t("remotes.area_aria")}
                              .value=${f(S.area_id||"")}
                              @change=${b=>e.entity.updateRemoteGroupField(S.id,"area_id",b.currentTarget.value)}
                            >
                              <option value="" .selected=${f(!S.area_id)}>${e.t("remotes.no_area_option")}</option>
                              ${!F&&S.area_id?t`<option value=${S.area_id} .selected=${f(!0)} disabled>${e.t("common.missing_suffix",{id:S.area_id})}</option>`:s}
                              ${_.map(b=>t`<option value=${b.id} .selected=${f(b.id===S.area_id)}>${b.name}</option>`)}
                            </select>
                          </div>
                        </div>
                        ${ue(e.t("remotes.delete_group_aria",{name:S.name||S.id}),()=>e.entity.removeRemoteGroupRow(S.id),!T)}
                      </div>
                      <div class="stacked-field">
                        <span id=${`rg-remotes-${A}`} class="field-label">${e.t("remotes.group_remotes_label")}</span>
                        <div role="group" aria-labelledby=${`rg-remotes-${A}`} class="pill-list">
                          ${G.length?G.map(b=>{let D=L.indexOf(b),M=D>=0,u=$(b),P=M?D===0?e.t("remotes.primary_badge",{name:u}):e.t("remotes.numbered_badge",{index:D+1,name:u}):e.t("remotes.add_badge",{name:u});return t`<span class="pill ${M?"enabled":""}">
                                  <button type="button" ?disabled=${!T} aria-pressed=${M?"true":"false"} @click=${()=>e.entity.toggleRemoteInGroup(S.id,b)} class="pill-toggle">${P}</button>
                                </span>`}):t`<span class="help-text">${e.t("remotes.add_remotes_first")}</span>`}
                        </div>
                      </div>
                    </div>`}):t`<p class="empty-state">${e.t("remotes.empty_groups")}</p>`}
          </div>`})}
      </div>
    </div>
  </section>`}var sn="M12,1L3,5V11C3,16.55 6.84,21.74 12,23C17.16,21.74 21,16.55 21,11V5L12,1M12,7C13.4,7 14.8,8.1 14.8,9.5V11C15.4,11 16,11.6 16,12.3V15.8C16,16.4 15.4,17 14.7,17H9.2C8.6,17 8,16.4 8,15.7V12.2C8,11.6 8.6,11 9.2,11V9.5C9.2,8.1 10.6,7 12,7M12,8.2C11.2,8.2 10.5,8.7 10.5,9.5V11H13.5V9.5C13.5,8.7 12.8,8.2 12,8.2Z",ln="M15,13V5A3,3 0 0,0 9,5V13A5,5 0 1,0 15,13M12,4A1,1 0 0,1 13,5V8H11V5A1,1 0 0,1 12,4Z",on="M12,17A2,2 0 0,0 14,15C14,13.89 13.1,13 12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V10C4,8.89 4.9,8 6,8H7V6A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,3A3,3 0 0,0 9,6V8H15V6A3,3 0 0,0 12,3Z",cn="M19,20H17V11H7V20H5V9L12,5L19,9V20M8,12H16V14H8V12M8,15H16V17H8V15M16,18V20H8V18H16Z",rn="M12,2A10,10 0 0,1 22,12A10,10 0 0,1 12,22A10,10 0 0,1 2,12A10,10 0 0,1 12,2M12,4A8,8 0 0,0 4,12C4,13.38 4.35,14.68 4.97,15.81L18.81,7.82C17.34,5.53 14.84,4 12,4M19.56,9.5L5.72,17.5C7.19,19.62 9.45,21 12,21A8,8 0 0,0 20,13C20,11.75 19.84,10.58 19.56,9.5M12,11A2,2 0 0,1 14,13A2,2 0 0,1 12,15A2,2 0 0,1 10,13A2,2 0 0,1 12,11Z",dn="M12,8H4A2,2 0 0,0 2,10V14A2,2 0 0,0 4,16H5V20A1,1 0 0,0 6,21H8A1,1 0 0,0 9,20V16H12L17,20V4L12,8M21.5,12C21.5,13.71 20.54,15.26 19,16V8C20.53,8.75 21.5,10.3 21.5,12Z",pn="M20,2H4A2,2 0 0,0 2,4V22L6,18H20A2,2 0 0,0 22,16V4A2,2 0 0,0 20,2M6,9H18V11H6M14,14H6V12H14M18,8H6V6H18",un={scene:"shared.area_domain_scene",light:"shared.area_domain_light",cover:"shared.area_domain_cover",fan:"shared.area_domain_fan",switch:"shared.area_domain_switch",input_boolean:"shared.area_domain_switch",climate:"shared.area_domain_climate",media_player:"shared.area_domain_media_player"},_n={rtsp:"shared.cam_cap_rtsp",mjpeg:"shared.cam_cap_mjpeg",snapshot:"shared.cam_cap_snapshot"};function La(e,a){let c=new Map;return e.map(h=>{let p=h?`${a}:${h}`:`${a}:__empty__`,y=(c.get(p)||0)+1;return c.set(p,y),y===1?p:`${p}#${y}`})}function Ce(e,a){let c=String(a||"").trim();return c&&e?e.find(h=>h.id===c):void 0}function Ia(e,a){let c=un[a];return c?e.t(c):a}function Ra(e){let a=e.state?.system_config,c=e.state?.catalog||{},h=a?.camera_entities||[],p=a?.calendar_entities||[],y=(a?.custom_colors||[]).filter(n=>Ae(n.hex)),_=e.can("system.write"),l=e.can("privacy.shielded"),k=[{key:"alarm_entities",titleKey:"shared.security_alarms",addKey:"shared.add_alarm",emptyKey:"shared.choose_alarm",ariaKey:"shared.alarm_aria",removeKey:"shared.remove_alarm",icon:sn,items:a?.alarm_entities||[],choices:c.alarms},{key:"thermostat_entities",titleKey:"shared.thermostat_zones",addKey:"shared.add_zone",emptyKey:"shared.choose_thermostat",ariaKey:"shared.thermostat_aria",removeKey:"shared.remove_thermostat",icon:ln,items:a?.thermostat_entities||[],choices:c.climates},{key:"lock_entities",titleKey:"shared.door_locks",addKey:"shared.add_lock",emptyKey:"shared.choose_lock",ariaKey:"shared.lock_aria",removeKey:"shared.remove_lock",icon:on,items:a?.lock_entities||[],choices:c.locks},{key:"garage_entities",titleKey:"shared.garage_doors",addKey:"shared.add_garage",emptyKey:"shared.choose_garage",ariaKey:"shared.garage_aria",removeKey:"shared.remove_garage",icon:cn,items:a?.garage_entities||[],choices:c.garages},{key:"vacuum_entities",titleKey:"shared.robot_vacuums",addKey:"shared.add_vacuum",emptyKey:"shared.choose_vacuum",ariaKey:"shared.vacuum_aria",removeKey:"shared.remove_vacuum",icon:rn,items:a?.vacuum_entities||[],choices:c.vacuums}],r={key:"broadcast_speakers",titleKey:"shared.broadcast_speakers",addKey:"shared.add_speaker",emptyKey:"shared.choose_speaker",ariaKey:"shared.speaker_aria",removeKey:"shared.remove_speaker",icon:dn,items:a?.broadcast_speakers||[],choices:c.ma_speakers},T=(n,C,x,N,d,I)=>t`<div class="hub-domain-head">
    <span class="hub-domain-title">
      ${$e(n)}
      <span>${C}</span>
      ${x>0?t`<span class="chip chip-primary">${V(x,e.hass,0)}</span>`:t`<span class="hub-domain-empty">${e.t("common.none_configured")}</span>`}
    </span>
    <button type="button" ?disabled=${d} @click=${I} class="btn btn-secondary btn-compact">${N}</button>
  </div>`,$=n=>{let C=e.t(n.titleKey),x=e.t(n.ariaKey),N=_e[n.key],d=n.items.filter(E=>!!String(E||"").trim()).length,I=n.items.length?La(n.items,"ent"):[];return t`<div id="hub-domain-${n.key}" class="hub-domain-box">
      ${T(n.icon,C,d,e.t(n.addKey),!_||n.items.length>=N,()=>e.entity.addStringListRow(n.key,"",N))}
      ${n.items.length?je({id:`hub-list-${n.key}`,ariaLabel:C,items:n.items,overlay:e.localeOverlay,getKey:(E,w)=>I[w]??`ent:${w}`,getLabel:(E,w)=>Ce(n.choices,E)?.name||E||`${x} ${w+1}`,canMoveItem:()=>_,onReorder:(E,w)=>e.entity.reorderStringListRows(n.key,E,w),renderContent:(E,w)=>{let H=Ce(n.choices,E);return t`<div class="hub-slot-row">
                <select
                  aria-label=${x}
                  ?disabled=${!_}
                  .value=${f(E)}
                  @change=${Y=>e.entity.updateStringListRow(n.key,w,Y.currentTarget.value)}
                >
                  ${Ee(n.choices,E,e.t(n.emptyKey))}
                </select>
                ${H?.area_name?t`<span class="hub-slot-meta"><span class="chip">${H.area_name}</span></span>`:s}
              </div>`},renderActions:(E,w)=>ue(e.t(n.removeKey),()=>e.entity.removeStringListRow(n.key,w),!_)}):s}
    </div>`},S=n=>{let C=e.t(n.titleKey),x=e.t(n.ariaKey),N=_e[n.key],d=n.items.filter(E=>!!String(E||"").trim()).length,I=n.items.length?La(n.items,n.prefix):[];return t`<div id="hub-domain-${n.key}" class="hub-domain-box">
      ${T(pn,C,d,e.t("shared.add_phrase"),!_||n.items.length>=N,()=>e.entity.addStringListRow(n.key,"",N))}
      ${n.items.length?je({id:`hub-list-${n.key}`,ariaLabel:C,items:n.items,overlay:e.localeOverlay,getKey:(E,w)=>I[w]??`${n.prefix}:${w}`,getLabel:(E,w)=>E||`${x} ${w+1}`,canMoveItem:()=>_,onReorder:(E,w)=>e.entity.reorderStringListRows(n.key,E,w),renderContent:(E,w)=>t`<div class="hub-slot-row">
              <input
                type="text"
                ?disabled=${!_}
                maxlength=${String(n.maxBytes)}
                aria-label=${`${x} ${w+1}`}
                placeholder=${e.t(n.placeholderKey)}
                .value=${Z(E)}
                @change=${H=>e.entity.updateStringListRow(n.key,w,H.currentTarget.value)}
              />
            </div>`,renderActions:(E,w)=>ue(e.t(n.removeKey),()=>e.entity.removeStringListRow(n.key,w),!_)}):s}
    </div>`},A=(n,C,x,N,d)=>{let I=String(a?.[n]||""),E=`cfg-${n}`;return fe({id:E,label:C,description:d,disabled:!_,value:I,choices:x,emptyOptionLabel:N,onChange:w=>e.entity.stageSystemSetting(n,w,E)})},L=a?.area_pinned_entities||{},G=c.area_entities||{},K=(c.areas||[]).filter(n=>(G[n.id]?.length||0)>0||(L[n.id]?.length||0)>0),B=K.some(n=>n.id===e.selectedPinnedAreaId)?e.selectedPinnedAreaId:K[0]?.id||"",F=B?G[B]||[]:[],b=new Map(F.map(n=>[n.id,n])),D=B?L[B]||[]:[],M=new Set(D),u=F.filter(n=>!M.has(n.id)),P=u.some(n=>n.id===e.pendingPinnedAreaEntityId)?e.pendingPinnedAreaEntityId:"";return t`<section id="view-shared_entities">
    <div class="columns">
      <div class="column">
        ${q({id:"card-whole-home",handoffActive:e.isHandoffTarget("card-whole-home"),title:e.t("card.home_hub_weather"),subtitle:e.t("shared.home_hub_subtitle"),contentClass:"stack",body:t`<div class="settings-list">
              ${A("weather_entity",e.t("shared.weather_label"),c.weathers,e.t("common.none_option"))}
            </div>
            ${k.map($)}`})}

        ${q({id:"card-voice-broadcasts",handoffActive:e.isHandoffTarget("card-voice-broadcasts"),title:e.t("card.voice_broadcasts"),subtitle:e.t("shared.voice_broadcasts_subtitle"),contentClass:"stack",body:t`<div class="settings-list">
              ${A("tts_entity",e.t("shared.tts_engine_label"),c.tts_engines,e.t("shared.tts_engine_auto"),e.t("shared.tts_engine_desc"))}
            </div>
            ${$(r)}
            ${S({key:"broadcast_phrases",prefix:"phrase",items:a?.broadcast_phrases||[],maxBytes:xe.broadcast_phrase_max_bytes,titleKey:"shared.broadcast_phrases",ariaKey:"shared.phrase_aria",placeholderKey:"shared.phrase_placeholder",removeKey:"shared.remove_phrase"})}`})}

        ${q({id:"card-calendars",handoffActive:e.isHandoffTarget("card-calendars"),title:e.t("card.calendars"),subtitle:e.t("shared.calendars_subtitle"),headerActions:t`<button type="button" ?disabled=${!_||p.length>=_e.calendar_entities} @click=${()=>e.entity.addStringListRow("calendar_entities","",_e.calendar_entities)} class="btn btn-secondary btn-compact">${e.t("shared.add_calendar")}</button>`,body:Le({id:"calendars-list",items:p,choices:c.calendars,disabled:!_,emptyOptionLabel:e.t("shared.choose_calendar"),emptyStateText:e.t("shared.empty_calendars"),selectAriaLabel:e.t("shared.calendar_aria"),removeAriaLabel:e.t("shared.remove_calendar"),onReorder:(n,C)=>e.entity.reorderStringListRows("calendar_entities",n,C),onChange:(n,C)=>e.entity.updateStringListRow("calendar_entities",n,C),onRemove:n=>e.entity.removeStringListRow("calendar_entities",n)})})}
      </div>

      <div class="column">
        ${q({id:"card-cameras-doorbell",handoffActive:e.isHandoffTarget("card-cameras-doorbell"),title:e.t("card.cameras_doorbell"),subtitle:e.t("shared.cameras_subtitle"),headerActions:t`<button type="button" ?disabled=${!_||h.length>=_e.camera_entities} @click=${()=>e.entity.addStringListRow("camera_entities","",_e.camera_entities)} class="btn btn-secondary btn-compact">${e.t("shared.add_camera")}</button>`,contentClass:"stack",body:t`<div class="settings-list">
              ${fe({id:"cfg-doorbell_noise_reduction",label:e.t("shared.doorbell_filter_label"),description:e.t("shared.doorbell_filter_desc"),disabled:!_,value:a?.doorbell_noise_reduction||"strong",rawOptions:[{value:"strong",label:e.t("shared.filter_strong")},{value:"light",label:e.t("shared.filter_light")},{value:"off",label:e.t("shared.filter_off")}],onChange:n=>e.entity.stageSystemSetting("doorbell_noise_reduction",n,"cfg-doorbell_noise_reduction")})}
            </div>

            ${Le({id:"cameras-list",items:h,choices:c.cameras,disabled:!_,emptyOptionLabel:e.t("shared.choose_camera"),emptyStateText:e.t("shared.empty_cameras"),selectAriaLabel:e.t("shared.camera_aria"),removeAriaLabel:e.t("shared.remove_camera"),stacked:!0,slotLabel:n=>n===0?e.t("shared.camera_slot_primary"):e.t("shared.camera_slot_n",{index:n+1}),slotMeta:(n,C)=>{let x=Ye(e,n),N=x.meta,d=[];x.label&&d.push(t`<span class="chip chip-primary">${e.t("shared.cam_cap_label",{label:x.label})}</span>`);let I=_n[String(N?.stream_kind||"").trim().toLowerCase()];if(I&&d.push(t`<span class="chip">${e.t(I)}</span>`),N?.is_doorbell&&d.push(t`<span class="chip chip-primary">${e.t("shared.cam_cap_doorbell")}</span>`),x.showListen&&d.push(t`<span class="chip">${e.t("shared.cam_cap_listen")}</span>`),x.showTalk&&d.push(t`<span class="chip">${e.t("shared.cam_cap_talk")}</span>`),x.showReply&&d.push(t`<span class="chip">${e.t("shared.cam_cap_reply")}</span>`),x.unlockEntity){let w=Ce(c.locks,x.unlockEntity)||Ce(c.garages,x.unlockEntity);d.push(t`<span class="chip">${e.t("shared.cam_cap_unlock",{entity:pe(w?.name,x.unlockEntity)})}</span>`)}let E=C===0?t`<span class="help-text">${e.t("shared.camera_primary_hint")}</span>`:s;return!d.length&&E===s?s:t`${d.length?t`<span class="hub-slot-meta">${d}</span>`:s}${E}`},extraActions:n=>{let x=(n?Ye(e,n):null)?.label||pe(Ce(c.cameras,n)?.name,n);return t`<button
                    type="button"
                    ?disabled=${!n||!_}
                    aria-label=${x?e.t("action.configure_item",{item:x}):s}
                    @click=${()=>ma(e,n)}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("action.configure")}
                  </button>
                  ${l?t`<button
                        type="button"
                        ?disabled=${!n}
                        aria-label=${x?e.t("shared.preview_camera_aria",{camera:x}):s}
                        @click=${()=>{e.entity.previewCamera(n)}}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("shared.preview")}
                      </button>`:s}`},onReorder:(n,C)=>e.entity.reorderStringListRows("camera_entities",n,C),onChange:(n,C)=>e.entity.updateStringListRow("camera_entities",n,C),onRemove:n=>e.entity.removeStringListRow("camera_entities",n)})}

            ${S({key:"doorbell_reply_phrases",prefix:"reply",items:a?.doorbell_reply_phrases||[],maxBytes:xe.doorbell_reply_phrase_max_bytes,titleKey:"shared.doorbell_reply_phrases",ariaKey:"shared.doorbell_reply_aria",placeholderKey:"shared.doorbell_reply_placeholder",removeKey:"shared.remove_doorbell_phrase"})}

            ${l?e.cameraPreviewUrl?(()=>{let n=e.activeCameraPreviewEntity,x=(n?Ye(e,n):null)?.label||pe(Ce(c.cameras,n)?.name,n);return t`<div id="cam-preview-box" class="cam-preview">
                      <div class="input-action-row">
                        <span class="field-label">${e.t("shared.preview_heading",{entity:x})}</span>
                        <button type="button" @click=${()=>{e.entity.previewCamera(n,!0)}} class="btn btn-secondary btn-compact">${e.t("action.refresh")}</button>
                        <button type="button" @click=${()=>e.entity.closeCameraPreview()} class="btn btn-text btn-compact">${e.t("action.close")}</button>
                      </div>
                      <img id="cam-preview-img" src=${e.cameraPreviewUrl} alt=${e.t("shared.camera_preview_alt")} />
                    </div>`})():s:t`<div role="status" class="alert alert-info">
                  <div class="alert-body">
                    <strong>${e.t("privacy.shield_title")}</strong>
                    <span>${e.t("privacy.shield_camera_desc")}</span>
                  </div>
                </div>`}`,footerActions:t`<button type="button" id="btn-shared-test-door-speaker" @click=${()=>e.openSystemSection("system_tools","card-doorbell-intercom-audio")} class="btn btn-text">${e.t("shared.test_door_speaker_link")}</button>`})}

        ${q({id:"card-area-pinned",handoffActive:e.isHandoffTarget("card-area-pinned"),title:e.t("card.area_pinned"),subtitle:e.t("shared.area_pinned_subtitle"),contentClass:"stack",body:K.length?t`<div class="settings-list">
                  ${fe({id:"sys-area-pinned-select",label:e.t("shared.area_pinned_area_label"),ariaLabel:e.t("shared.area_pinned_select_aria"),value:B,rawOptions:K.map(n=>{let C=(L[n.id]||[]).length;return{value:n.id,label:C>0?e.t("shared.area_pinned_count",{name:n.name,count:V(C,e.hass,0)}):n.name}}),onChange:n=>{e.selectedPinnedAreaId=n,e.pendingPinnedAreaEntityId="",e.host.requestUpdate()}})}
                </div>
                ${D.length?je({id:"sys-area-pinned-list",ariaLabel:e.t("card.area_pinned"),items:D,overlay:e.localeOverlay,getKey:n=>`area-pin:${B}:${n}`,getLabel:n=>b.get(n)?.name||n,canMoveItem:()=>_,onReorder:(n,C)=>e.entity.reorderAreaPinnedEntities(B,n,C),renderContent:n=>{let C=b.get(n),x=C?.domain||n.split(".",1)[0]||"";return t`<div class="hub-slot-row">
                          <span>${C?.name||n}</span>
                          ${x?t`<span class="hub-slot-meta"><span class="chip">${Ia(e,x)}</span></span>`:s}
                        </div>`},renderActions:(n,C)=>ue(e.t("shared.area_pinned_remove_aria",{name:b.get(n)?.name||n}),()=>e.entity.removeAreaPinnedEntity(B,C),!_)}):t`<p class="empty-state">${e.t("shared.area_pinned_empty")}</p>`}
                ${u.length>0&&D.length<R.area_pinned_entities_max?t`<div class="input-action-row">
                      <select
                        id="sys-area-pinned-add"
                        ?disabled=${!_}
                        aria-label=${e.t("shared.area_pinned_add_aria")}
                        .value=${f(P)}
                        @change=${n=>{e.pendingPinnedAreaEntityId=n.currentTarget.value,e.host.requestUpdate()}}
                      >
                        <option value="" .selected=${f(P==="")}>${e.t("shared.area_pinned_add_placeholder")}</option>
                        ${u.map(n=>t`<option value=${n.id} .selected=${f(n.id===P)}>${`${n.name} (${Ia(e,n.domain)})`}</option>`)}
                      </select>
                      <button
                        type="button"
                        id="btn-area-pinned-add"
                        class="btn btn-secondary btn-compact"
                        ?disabled=${!_||!P}
                        @click=${()=>{B&&P&&e.entity.addAreaPinnedEntity(B,P)}}
                      >
                        ${e.t("shared.area_pinned_add_btn")}
                      </button>
                    </div>`:s}`:t`<p class="empty-state">${e.t("shared.area_pinned_no_areas")}</p>`})}

        ${q({id:"card-custom-colors",handoffActive:e.isHandoffTarget("card-custom-colors"),title:e.t("card.custom_colors"),subtitle:e.t("shared.colors_subtitle"),headerActions:t`<button type="button" ?disabled=${!_||y.length>=R.custom_colors_max} @click=${()=>e.tools.openColorWheelModal("system")} class="btn btn-secondary btn-compact">${e.t("shared.add_color")}</button>`,contentClass:"settings-list",body:t`<div id="sys-custom-colors-list" class="settings-list">
            ${y.length?y.map(n=>{let C=n.hex.toUpperCase(),x=`--swatch-color:${C}`;return z({descId:`custom-color-desc-${C}`,labelHtml:t`<span class="row-label"><span class="swatch" style=${x} aria-hidden="true"></span>${n.name||C}</span>`,description:t`<code>${C}</code>`,control:ue(e.t("shared.delete_color_aria",{name:n.name||C}),()=>e.entity.deleteCustomColor(C),!_)})}):t`<p class="empty-state">${e.t("shared.empty_colors")}</p>`}
          </div>`})}
      </div>
    </div>
  </section>`}var bn="https://github.com/slampton/ha-latter",yn="https://github.com/slampton/ha-latter/issues";function Ma(e){let a=e.state,c=a?.system_devices||[],h=c.filter(o=>o.kind!=="ble_tag"),p=c.length-h.length,y=(a?.system_config?.camera_entities||[]).map(o=>String(o||"").trim()).find(Boolean)||"",_=a?.system_config?.camera_configs||{},l=y?(a?.catalog?.cameras||[]).find(o=>o.id===y):void 0,k=y?String(_[y]?.label||"").trim()||pe(l?.name,y):"",r=!e.can("privacy.shielded"),T=e.can("intercom.test")&&!r,$=e.can("logs.read"),S=e.can("backup.manage"),A=e.can("security.admin"),L=!!(T&&y&&h.length>0),G=y?h.length?e.t("tools_sys.doorbell_desc_ready",{camera:k}):e.t("tools_sys.doorbell_desc_no_dev"):e.t("tools_sys.doorbell_desc_no_cam"),K=e.fieldErrors["ann-title"]||"",B=e.fieldErrors["ann-message"]||"",F=e.fieldErrors["sys-security-pin-input"]||"",b=e.fieldErrors["sys-lan-media-base-url"]||"",D=e.fieldErrors["rbac-user-id-input"]||"",M=e.hasSystemSecurityPin,u=!a?.session||a.session.role==="admin",P=A&&u,n=a?.system_config?.studio_role_bindings||[],C=a?.catalog?.ha_users||[],x=a?.catalog?.areas||[],N=new Map(C.map(o=>[o.id,o.name])),d=new Map(x.map(o=>[o.id,o.name])),I=C.filter(o=>!n.some(W=>W.user_id===o.id)),E=o=>o==="msp_admin"?e.t("tools_sys.rbac_role_site_operator"):o==="guest"?e.t("tools_sys.rbac_role_guest"):e.t("tools_sys.rbac_role_member"),w=o=>{e.entity.stageSystemSetting("studio_role_bindings",o,"rbac-user-id-input",0),e.entity.flushSystemSettings()},H=()=>{let o=e.rbacUserIdDraft.trim();if(!o){e.setFieldError("rbac-user-id-input",e.t("tools_sys.rbac_user_required"));return}if(n.some(te=>te.user_id===o)){e.setFieldError("rbac-user-id-input",e.t("tools_sys.rbac_user_duplicate"));return}e.clearFieldError("rbac-user-id-input");let W=new Set(x.map(te=>te.id)),oe=Array.from(e.rbacAreaScopeDraft).filter(te=>W.has(te)),re={user_id:o,role:e.rbacRoleDraft,site_scope:e.scopeContext.site_id||"primary",area_scope:oe};e.rbacUserIdDraft="",e.rbacAreaScopeDraft.clear(),w([...n,re]),e.host.requestUpdate()},Y=e.announceMode==="broadcast",ee=Y&&e.announceTarget!=="all"&&e.announceTarget!=="occupied_areas"?"all":e.announceTarget,ae=o=>{e.announceMode=o,o==="broadcast"&&e.announceTarget!=="all"&&e.announceTarget!=="occupied_areas"&&(e.announceTarget="all"),e.host.requestUpdate()},j=a?.system_info,J=j?.ha_version||e.hass?.config?.version||e.t("common.unknown"),le=j?.integration_version||a?.version||"",v=le?`v${le}`:e.t("common.unknown"),Q=j?.supported_protocol_rev?j.min_protocol_rev&&j.min_protocol_rev!==j.supported_protocol_rev?`v${j.min_protocol_rev}\u2013v${j.supported_protocol_rev}`:`v${j.supported_protocol_rev}`:e.t("common.unknown"),m=`rev ${String(j?.studio_rev??97)}`,U=()=>r?t`<div role="status" class="alert alert-info">
          <div class="alert-body">
            <strong>${e.t("privacy.shield_title")}</strong>
            <span>${e.t("privacy.shield_intercom_desc")}</span>
          </div>
        </div>`:s,g=[[e.t("support.ha_version"),J],[e.t("support.integration_version"),v],[e.t("support.protocol_rev"),Q],[e.t("support.studio_rev"),m],[e.t("support.managed_devices"),e.t("support.managed_devices_value",{total:c.length,displays:h.length,trackers:p})]];return t`<section id="view-system_tools">
    <div class="columns">
      <div class="column">
        ${q({id:"card-notifications-announcements",title:e.t("card.notifications_announcements"),subtitle:e.t("tools_sys.announce_subtitle"),contentClass:"stack",body:t`${U()}
            <div
              role="radiogroup"
              aria-label=${e.t("tools_sys.announce_mode_aria")}
              @keydown=${o=>Zt(o,["notify","broadcast"],e.announceMode,ae,W=>`[data-mode="${W}"]`)}
              class="segmented"
            >
              <button type="button" data-mode="notify" tabindex=${Y?"-1":"0"} aria-checked=${String(!Y)} @click=${()=>ae("notify")} role="radio">${e.t("tools_sys.screen_notification")}</button>
              <button type="button" data-mode="broadcast" tabindex=${Y?"0":"-1"} aria-checked=${String(Y)} @click=${()=>ae("broadcast")} role="radio">${e.t("tools_sys.voice_broadcast")}</button>
            </div>

            <div class="stacked-field">
              <label for="ann-target">${e.t("tools_sys.target_label")}</label>
              <select
                id="ann-target"
                ?disabled=${r}
                .value=${f(ee)}
                @change=${o=>{e.announceTarget=o.currentTarget.value||"all",e.host.requestUpdate()}}
              >
                <option value="all" .selected=${f(ee==="all")}>
                  ${e.t(Y?"tools_sys.all_broadcast_speakers":"tools_sys.all_displays")}
                </option>
                <option value="occupied_areas" .selected=${f(ee==="occupied_areas")}>${e.t("tools_sys.occupied_areas_only")}</option>
                ${Y?s:h.map(o=>t`<option value=${o.device_slug} .selected=${f(ee===o.device_slug)}>${e.t("tools_sys.device_prefix",{title:o.title})}</option>`)}
              </select>
            </div>

            ${Y?s:t`<div class="stacked-field">
                    <label for="ann-title">${e.t("tools_sys.notification_title")}</label>
                    <input
                      type="text"
                      id="ann-title"
                      ?disabled=${r}
                      maxlength=${String(R.announce_title_max_len)}
                      aria-invalid=${K?"true":s}
                      aria-describedby=${K?"ann-title-error":s}
                      placeholder=${e.t("tools_sys.notification_title_placeholder")}
                      .value=${Z(e.announceTitle)}
                      @input=${o=>{e.fieldErrors["ann-title"]&&e.clearFieldError("ann-title"),e.announceTitle=o.currentTarget.value}}
                    />
                    ${K?t`<span id="ann-title-error" class="field-error-text">${K}</span>`:s}
                  </div>
                  <div class="list-row-main">
                    <div class="stacked-field">
                      <label for="ann-priority">${e.t("tools_sys.priority")}</label>
                      <select
                        id="ann-priority"
                        ?disabled=${r}
                        .value=${f(e.announcePriority)}
                        @change=${o=>{e.announcePriority=o.currentTarget.value}}
                      >
                        <option value="normal" .selected=${f(e.announcePriority==="normal")}>${e.t("tools_sys.priority_normal")}</option>
                        <option value="warning" .selected=${f(e.announcePriority==="warning")}>${e.t("tools_sys.priority_warning")}</option>
                        <option value="critical" .selected=${f(e.announcePriority==="critical")}>${e.t("tools_sys.priority_critical")}</option>
                      </select>
                    </div>
                    <label class="inline-switch">
                      <input
                        type="checkbox"
                        role="switch"
                        ?disabled=${r}
                        .checked=${f(e.announceIncludeCamera)}
                        @change=${o=>{e.announceIncludeCamera=o.currentTarget.checked}}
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
                maxlength=${String(R.announce_message_max_len)}
                aria-invalid=${B?"true":s}
                aria-describedby=${B?"ann-message-error":s}
                placeholder=${e.t("tools_sys.message_placeholder")}
                .value=${Z(e.announceMessage)}
                @input=${o=>{e.fieldErrors["ann-message"]&&e.clearFieldError("ann-message"),e.announceMessage=o.currentTarget.value}}
              ></textarea>
              ${B?t`<span id="ann-message-error" class="field-error-text">${B}</span>`:s}
            </div>

            <div class="input-action-row">
              <button
                type="button"
                id="btn-send-announcement"
                ?disabled=${!T||e.isCommandPending("send_announcement")}
                @click=${()=>{e.tools.sendAnnouncement()}}
                class="btn btn-primary"
              >
                ${e.t("tools_sys.send_now")}
              </button>
              ${Y?t`<button type="button" id="btn-configure-broadcast-speakers" @click=${()=>e.openSystemSection("shared_entities","card-voice-broadcasts")} class="btn btn-text">${e.t("tools_sys.configure_broadcast_speakers")}</button>`:s}
            </div>`})}

        ${q({id:"card-doorbell-intercom-audio",handoffActive:e.isHandoffTarget("card-doorbell-intercom-audio"),title:e.t("card.doorbell_intercom_audio"),subtitle:e.t("tools_sys.doorbell_subtitle"),contentClass:"stack",body:t`${U()}
            <div class="settings-list">
              ${z({label:e.t("tools_sys.source_device"),forId:"doorbell-test-device",description:e.t("tools_sys.source_device_desc"),control:t`<select
                  id="doorbell-test-device"
                  ?disabled=${!L}
                  .value=${f(e.doorbellTestSubentryId)}
                  @change=${o=>{e.doorbellTestSubentryId=o.currentTarget.value,e.host.requestUpdate()}}
                >
                  ${h.length?h.map(o=>t`<option value=${o.subentry_id} .selected=${f(o.subentry_id===e.doorbellTestSubentryId)}>${o.title}</option>`):t`<option value="" .selected=${f(!e.doorbellTestSubentryId)}>${e.t("tools_sys.no_latter_devices")}</option>`}
                </select>`})}
              ${z({id:"row-doorbell-test-reply",label:e.t("tools_sys.test_door_reply"),forId:"doorbell-test-reply",description:G,stacked:!0,control:t`<div class="input-action-row">
                  <input
                    type="text"
                    id="doorbell-test-reply"
                    maxlength=${String(R.doorbell_test_reply_max_len)}
                    placeholder=${e.t("tools_sys.doorbell_reply_placeholder")}
                    ?disabled=${!L}
                    .value=${Z(e.doorbellTestReply)}
                    @input=${o=>{e.doorbellTestReply=o.currentTarget.value}}
                  />
                  <button
                    type="button"
                    id="btn-play-door-speaker"
                    ?disabled=${!L||e.isCommandPending("test_doorbell_speaker")}
                    @click=${()=>{e.entity.testDoorbellSpeaker()}}
                    class="btn btn-primary btn-compact"
                  >
                    ${e.t("tools_sys.play_door_speaker")}
                  </button>
                  ${y?s:t`<button type="button" @click=${()=>e.openSystemSection("shared_entities","card-cameras-doorbell")} class="btn btn-text btn-compact">${e.t("action.open_shared_entities")}</button>`}
                </div>`})}
            </div>`})}

        ${$?t`<details
              id="card-system-logs"
              ?open=${e.logsOpen}
              @toggle=${o=>{e.tools.onToggleLogsDetails(o.currentTarget.open),e.host.requestUpdate()}}
              class="card"
            >
              <summary class="card-header">
                <span class="card-heading"><span class="card-title">${e.t("card.system_device_logs")}</span></span>
              </summary>
              ${e.logsOpen?t`<div class="card-content stack">
                    <div class="input-action-row">
                      <select
                        aria-label=${e.t("tools_sys.logs_filter_aria")}
                        .value=${f(e.logFilter)}
                        @change=${o=>{e.logFilter=o.currentTarget.value||"all",e.host.requestUpdate()}}
                      >
                        <option value="all" .selected=${f(e.logFilter==="all")}>${e.t("tools_sys.logs_all")}</option>
                        <option value="latter" .selected=${f(e.logFilter==="latter")}>${e.t("tools_sys.logs_studio")}</option>
                        <option value="errors" .selected=${f(e.logFilter==="errors")}>${e.t("tools_sys.logs_errors")}</option>
                        ${c.map(o=>t`<option value=${`device:${o.device_slug}`} .selected=${f(e.logFilter===`device:${o.device_slug}`)}>${e.t("tools_sys.device_prefix",{title:o.title})}</option>`)}
                      </select>
                      <button type="button" @click=${()=>{e.refreshLogsOnly()}} class="btn btn-secondary btn-compact">${e.t("tools_sys.refresh_logs")}</button>
                      <button type="button" @click=${()=>{e.tools.copyLogsToClipboard()}} class="btn btn-secondary btn-compact">${e.t("tools_sys.copy_logs")}</button>
                      <button type="button" id="btn-clear-internal-logs" ?disabled=${!A} @click=${()=>{e.tools.clearInternalLogs()}} class="btn btn-text btn-compact">${e.t("tools_sys.clear_logs")}</button>
                      <button type="button" @click=${()=>e.openHaPage("/config/logs")} class="btn btn-text btn-compact">${e.t("action.open_ha_logs")}</button>
                    </div>
                    <pre tabindex="0" role="region" aria-label=${e.t("tools_sys.logs_output_aria")} class="log-output">${e.tools.formatVisibleLogs()}</pre>
                  </div>`:s}
            </details>`:s}
      </div>

      <div class="column">
        ${q({id:"card-backup-restore",handoffActive:e.isHandoffTarget("card-backup-restore"),title:e.t("card.backup_restore"),subtitle:e.t("tools_sys.backup_subtitle"),contentClass:"stack",body:t`<div class="stacked-field">
              <label for="bkp-scope-select">${e.t("tools_sys.export_scope")}</label>
              <div class="input-action-row">
                <select
                  id="bkp-scope-select"
                  .value=${f(e.backupExportScope)}
                  @change=${o=>{e.backupExportScope=o.currentTarget.value,e.host.requestUpdate()}}
                >
                  <option value="system" .selected=${f(e.backupExportScope==="system")}>${e.t("tools_sys.entire_system")}</option>
                  ${c.map(o=>t`<option value=${`device:${o.subentry_id}`} .selected=${f(e.backupExportScope===`device:${o.subentry_id}`)}>${e.t("tools_sys.device_prefix",{title:o.title})}</option>`)}
                </select>
                <button type="button" id="btn-download-backup" ?disabled=${!S} @click=${()=>{e.tools.exportBackup()}} class="btn btn-secondary">${e.t("action.download_backup")}</button>
              </div>
            </div>

            <div class="stacked-field">
              <label for="input-restore-backup">${e.t("tools_sys.restore_from_backup")}</label>
              <input
                type="file"
                id="input-restore-backup"
                accept=".json,application/json"
                @change=${o=>{let W=o.currentTarget;e.selectedBackupFile=W.files?.[0]??null,e.host.requestUpdate()}}
              />
            </div>

            <div class="stacked-field">
              <label for="bkp-restore-device">${e.t("tools_sys.target_device_restore")}</label>
              <select
                id="bkp-restore-device"
                .value=${f(e.backupRestoreSubentryId)}
                @change=${o=>{e.backupRestoreSubentryId=o.currentTarget.value,e.host.requestUpdate()}}
              >
                <option value="" .selected=${f(!e.backupRestoreSubentryId)}>${e.t("tools_sys.auto_system_backup")}</option>
                ${c.map(o=>t`<option value=${o.subentry_id} .selected=${f(o.subentry_id===e.backupRestoreSubentryId)}>${o.title}</option>`)}
              </select>
            </div>

            <div class="input-action-row">
              <button type="button" id="btn-restore-backup" ?disabled=${!S||!e.selectedBackupFile} @click=${()=>{e.tools.requestRestoreFromUploadedFile()}} class="btn btn-primary">${e.t("action.restore_backup")}</button>
            </div>`})}

        ${q({id:"card-perimeter-security",handoffActive:e.isHandoffTarget("card-perimeter-security"),title:e.t("card.perimeter_security_signing"),subtitle:e.t("tools_sys.security_signing_subtitle"),contentClass:"settings-list",body:t`${z({forId:"sys-security-pin-input",label:e.t("tools_sys.system_pin_label"),description:e.t("tools_sys.system_pin_desc"),stacked:!0,control:t`<div class="input-action-row">
                <span id="sys-security-pin-status" class="chip ${M?"chip-success":""}">
                  ${e.t(M?"status.pin_configured":"status.pin_not_set")}
                </span>
                <input
                  type=${e.showSystemPin?"text":"password"}
                  id="sys-security-pin-input"
                  inputmode="numeric"
                  pattern="[0-9]*"
                  maxlength=${String(xe.pin_max_digits)}
                  autocomplete="new-password"
                  aria-invalid=${F?"true":s}
                  aria-describedby=${F?"sys-security-pin-error":s}
                  placeholder=${e.t(M?"tools_sys.pin_replace_placeholder":"tools_sys.pin_digits_placeholder")}
                  .value=${Z(e.systemPinDraft)}
                  @input=${o=>{e.fieldErrors["sys-security-pin-input"]&&e.clearFieldError("sys-security-pin-input"),e.systemPinDraft=o.currentTarget.value,e.host.requestUpdate()}}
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
                <button type="button" id="btn-save-security-pin" ?disabled=${!A||e.pinBusy||!e.systemPinDraft.trim()} @click=${()=>{e.tools.saveSecurityPin("system")}} class="btn btn-primary btn-compact">${e.t("tools_sys.save_pin")}</button>
                ${M?t`<button type="button" id="btn-clear-security-pin" ?disabled=${!A||e.pinBusy} @click=${()=>e.tools.requestClearSecurityPin("system")} class="btn btn-danger btn-compact">${e.t("tools_sys.clear_pin")}</button>`:s}
              </div>
              ${F?t`<span id="sys-security-pin-error" class="field-error-text">${F}</span>`:s}`})}
            ${z({label:e.t("tools_sys.signing_key_label"),description:e.t("tools_sys.signing_key_desc"),control:t`<button type="button" id="btn-rotate-signing-key" ?disabled=${!A} @click=${()=>e.tools.requestRotateSigningKey()} class="btn btn-secondary btn-compact">${e.t("tools_sys.rotate_signing_key")}</button>`})}
            ${z({forId:"sys-lan-media-base-url",label:e.t("tools_sys.lan_base_url_label"),description:e.t("tools_sys.lan_base_url_desc"),stacked:!0,control:t`<div class="input-action-row">
                <input
                  type="url"
                  id="sys-lan-media-base-url"
                  ?disabled=${!P}
                  maxlength=${String(R.lan_media_base_url_max_len)}
                  aria-invalid=${b?"true":s}
                  aria-describedby=${b?"sys-lan-media-base-url-error":s}
                  placeholder=${e.t("tools_sys.lan_base_url_placeholder")}
                  .value=${Z(a?.system_config?.lan_media_base_url||"")}
                  @input=${()=>{e.fieldErrors["sys-lan-media-base-url"]&&e.clearFieldError("sys-lan-media-base-url")}}
                  @change=${o=>{let W=o.currentTarget.value.trim();e.entity.stageSystemSetting("lan_media_base_url",W,"sys-lan-media-base-url")}}
                />
              </div>
              ${b?t`<span id="sys-lan-media-base-url-error" class="field-error-text">${b}</span>`:s}`})}
            ${u?z({forId:"rbac-user-id-input",label:e.t("tools_sys.rbac_label"),description:e.t("tools_sys.rbac_desc"),stacked:!0,control:t`<div id="rbac-bindings-section" class="stack">
                    ${n.length>0?t`<div id="rbac-bindings-list" class="stack">
                          ${n.map(o=>{let W=N.get(o.user_id),oe=W&&W!==o.user_id?`${W} (${o.user_id})`:o.user_id,re=o.area_scope?.length?o.area_scope.map(te=>d.get(te)||te).join(", "):e.t("tools_sys.rbac_all_areas");return t`<div class="input-action-row" data-user-id=${o.user_id}>
                              <strong>${oe}</strong>
                              <span class="chip chip-primary">${E(o.role)}</span>
                              <span class="chip">${re}</span>
                              <button
                                type="button"
                                ?disabled=${!P}
                                aria-label=${e.t("action.remove_item",{item:oe})}
                                @click=${()=>w(n.filter(te=>te.user_id!==o.user_id))}
                                class="btn btn-text btn-compact"
                              >
                                ${e.t("action.delete")}
                              </button>
                            </div>`})}
                        </div>`:t`<div id="rbac-bindings-empty" class="empty-state">
                          ${e.t("tools_sys.rbac_empty")}
                        </div>`}
                    <div class="input-action-row">
                      ${I.length>0?t`<select
                            id="rbac-user-select"
                            aria-label=${e.t("tools_sys.rbac_user_select_aria")}
                            ?disabled=${!P||n.length>=R.studio_role_bindings_max}
                            .value=${f(I.some(o=>o.id===e.rbacUserIdDraft)?e.rbacUserIdDraft:"")}
                            @change=${o=>{e.rbacUserIdDraft=o.currentTarget.value,e.fieldErrors["rbac-user-id-input"]&&e.clearFieldError("rbac-user-id-input"),e.host.requestUpdate()}}
                          >
                            <option
                              value=""
                              .selected=${f(!I.some(o=>o.id===e.rbacUserIdDraft))}
                            >
                              ${e.t("tools_sys.rbac_choose_ha_user")}
                            </option>
                            ${I.map(o=>t`<option
                                value=${o.id}
                                .selected=${f(o.id===e.rbacUserIdDraft)}
                              >
                                ${o.name} (${o.id})
                              </option>`)}
                          </select>`:s}
                      <input
                        type="text"
                        id="rbac-user-id-input"
                        ?disabled=${!P||n.length>=R.studio_role_bindings_max}
                        maxlength=${String(R.studio_user_id_max_len)}
                        aria-label=${e.t("tools_sys.rbac_user_id_label")}
                        aria-invalid=${D?"true":s}
                        aria-describedby=${D?"rbac-user-id-error":s}
                        placeholder=${e.t("tools_sys.rbac_user_id_placeholder")}
                        .value=${Z(e.rbacUserIdDraft)}
                        @input=${o=>{e.fieldErrors["rbac-user-id-input"]&&e.clearFieldError("rbac-user-id-input"),e.rbacUserIdDraft=o.currentTarget.value,e.host.requestUpdate()}}
                      />
                      <select
                        id="rbac-role-select"
                        aria-label=${e.t("tools_sys.rbac_role_label")}
                        ?disabled=${!P||n.length>=R.studio_role_bindings_max}
                        .value=${f(e.rbacRoleDraft)}
                        @change=${o=>{e.rbacRoleDraft=o.currentTarget.value,e.host.requestUpdate()}}
                      >
                        <option value="member" .selected=${f(e.rbacRoleDraft==="member")}>
                          ${e.t("tools_sys.rbac_role_member")}
                        </option>
                        <option value="guest" .selected=${f(e.rbacRoleDraft==="guest")}>
                          ${e.t("tools_sys.rbac_role_guest")}
                        </option>
                        <option
                          value="msp_admin"
                          .selected=${f(e.rbacRoleDraft==="msp_admin")}
                        >
                          ${e.t("tools_sys.rbac_role_site_operator")}
                        </option>
                      </select>
                      <button
                        type="button"
                        ?disabled=${!P||n.length>=R.studio_role_bindings_max||!e.rbacUserIdDraft.trim()}
                        id="btn-add-role-binding"
                        @click=${H}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("tools_sys.rbac_add_btn")}
                      </button>
                    </div>
                    ${x.length>0?t`<div
                          role="group"
                          aria-label=${e.t("tools_sys.rbac_area_scope_label")}
                          class="input-action-row"
                        >
                          ${x.map(o=>{let W=e.rbacAreaScopeDraft.has(o.id);return t`<button
                              type="button"
                              aria-pressed=${String(W)}
                              ?disabled=${!P||n.length>=R.studio_role_bindings_max}
                              @click=${()=>{e.rbacAreaScopeDraft.has(o.id)?e.rbacAreaScopeDraft.delete(o.id):e.rbacAreaScopeDraft.add(o.id),e.host.requestUpdate()}}
                              class="btn btn-compact ${W?"btn-primary":"btn-secondary"}"
                            >
                              ${o.name}
                            </button>`})}
                        </div>`:s}
                    ${D?t`<span id="rbac-user-id-error" class="field-error-text">${D}</span>`:s}
                  </div>`}):s}`})}

        ${q({id:"card-support-diagnostics",handoffActive:e.isHandoffTarget("card-support-diagnostics"),title:e.t("card.support_diagnostics"),subtitle:e.t("card.support_subtitle"),contentClass:"stack",footerActions:t`<a href=${bn} target="_blank" rel="noopener noreferrer" class="btn btn-text">${e.t("support.documentation")}${rt(e.t("shell.opens_new_tab"))}</a>
            <a href=${yn} target="_blank" rel="noopener noreferrer" class="btn btn-text">${e.t("support.report_issue")}${rt(e.t("shell.opens_new_tab"))}</a>`,body:t`<div class="kv-list">${g.map(([o,W])=>t`<div class="kv-row"><span>${o}</span><strong>${W}</strong></div>`)}</div>
            <div class="input-action-row">
              <button type="button" id="btn-download-system-diagnostics" @click=${()=>{e.tools.downloadSystemDiagnostics()}} class="btn btn-primary">${e.t("support.download_system_diagnostics")}</button>
              <button type="button" id="btn-copy-system-info" @click=${()=>{e.tools.copySystemInfoSummary()}} class="btn btn-secondary">${e.t("support.copy_summary")}</button>
            </div>`})}
      </div>
    </div>
  </section>`}function js(e,a){switch(Jt(a),ta(a.host,"data",qe),e){case"system_shared":return Ra(a);case"system_photos":return Ta(a);case"system_remotes":return Ea(a);case"system_groups":return Sa(a);case"system_presence":return t`<latter-system-presence-view .store=${a}></latter-system-presence-view>`;case"system_tools":return Ma(a);default:return xa(a)}}export{js as renderSystemBundleView};
/*! Bundled license information:

lit-html/directives/guard.js:
  (**
   * @license
   * Copyright 2018 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)
*/
