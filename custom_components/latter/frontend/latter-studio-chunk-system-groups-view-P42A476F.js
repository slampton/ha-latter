// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as me,b as be,c as ge,d as he,e as ye,f as ve,g as V,h as fe,i as $e,j as Se,l as we}from"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{b as P,c as B,d as K,e as D}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import"./latter-studio-chunk-chunk-QZFC6OT2.js";import"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as c,d as p,i as S,j as R,k as re,q as _e}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{A as te,C as ae,Ca as C,G as ne,H as ie,Ha as x,I as se,Ia as de,J as ce,L as le,La as H,M as F,Ua as pe,Xa as ue,c as M,i as N,j as Y,k as j,l as z,m as J,sa as O,t as Q,u as X,ua as oe,w as Z,y as ee}from"./latter-studio-chunk-chunk-PO635SOY.js";var ke=[{id:"display",labelKey:"batch.cat_display"},{id:"interface",labelKey:"batch.cat_interface"},{id:"audio",labelKey:"batch.cat_audio"},{id:"power",labelKey:"batch.cat_power"},{id:"presence",labelKey:"batch.cat_presence"},{id:"system",labelKey:"batch.cat_system"}],Ae={brightness:"batch.sub_brightness",screensaver:"batch.sub_screensaver",colors_wallpapers:"batch.sub_colors_wallpapers",voice_visuals:"batch.sub_voice_visuals",home_screen:"batch.sub_home_screen",clock_time:"batch.sub_clock_time",calendar:"batch.sub_calendar",music:"batch.sub_music",cameras:"batch.sub_cameras",weather_sky:"batch.sub_weather_sky",apps_launchers:"batch.sub_apps_launchers",voice_assistant:"batch.sub_voice_assistant",wake_word_sensitivity:"batch.sub_wake_word_sensitivity",sound_playback:"batch.sub_sound_playback",sleep_wake:"batch.sub_sleep_wake",dnd_notifications:"batch.sub_dnd_notifications",bedtime:"batch.sub_bedtime",area_tracking:"batch.sub_area_tracking",security:"batch.sub_security"};function Ee(e,n,a){let l=n.pref_key||"",t=O[l];if(!t||e.batchDraft.has(l))return!0;let u=a.find(r=>r.pref_key===t.sensKey);if(!u)return!1;let s=e.groups.getEffectiveBatchValue(u);return s.staged||!s.mixed?s.value==="Custom":e.groups.filteredControlTargets(u).some(r=>String(r.state)==="Custom")}function Ce(e,n,a,l){if(n==="wallpaper_cycle_minutes"||n==="screensaver_cycle_minutes"){let s=Number(a);if(Number.isFinite(s))return ce(r=>e.t(r),s,l[a]||e.t("dev_display.rot_custom_minutes",{minutes:C(s,e.hass,0)}))}if(n==="device_remote_group"){if(a==="area_auto"||a==="")return e.t("groups.remote_match_area");if(a==="all")return e.t("groups.remote_all_system");if(a.startsWith("group:")){let s=a.slice(6),r=(e.state?.system_config?.remote_groups||[]).find(_=>_.id===s);return r?e.t("groups.remote_group_prefix",{name:r.name}):l[a]||e.t("dialogs.remote_missing_group",{id:s})}}let t=n?e.tPrefOption(n,a):a,u=t!==a?t:l[a]||t;return n?pe(n,a,u):u}function Re(e,n,a){let l=e.groups.filteredControlTargets(n);if(!l.length)return p;let t=n.pref_key||"";if(t in O&&!Ee(e,n,a))return p;let u=e.groups.getEffectiveBatchValue(n),{value:s,mixed:r,staged:_}=u,y=t==="day_brightness"||t==="night_brightness"?a.find(w=>w.pref_key==="auto_brightness_mode"):void 0,i=y?e.groups.getEffectiveBatchValue(y):null,b=!!(i&&(i.staged||!i.mixed)&&i.value==="Ambient Light"),m=b&&t==="day_brightness"?e.t("dev_display.bright_brightness_label"):b&&t==="night_brightness"?e.t("dev_display.dark_brightness_label"):t?e.tPrefLabel(t,x(n.name)):x(n.name),h=x(n.section_title||n.section),v=l.length===1?e.t("batch.row_meta_one",{section:h}):e.t("batch.row_meta_many",{section:h,count:C(l.length,e.hass,0)}),E=t==="screensaver_brightness"?` \u2022 ${e.t("batch.screensaver_auto_brightness_hint")}`:"",d=r?`${v}${E} \u2022 ${e.t("batch.mixed_hint")}`:`${v}${E}`,T=n.option_labels||{},L=_?c`<span class="chip chip-primary">${e.t("batch.staged_badge")}</span>`:r?c`<span class="chip chip-warning">${e.t("batch.mixed_badge")}</span>`:p,G;if(n.domain==="select"&&(t==="wallpaper_source"||t==="screensaver_photo_source")){let w=t==="screensaver_photo_source",g=new Set,f=[{id:"__off__",name:T[""]||e.t("groups.pool_off")}];for(let k of n.options||[])!k||g.has(k)||(g.add(k),f.push({id:k,name:Ce(e,t,k,T)}));if(s&&!g.has(s)){g.add(s);let k=e.photoKnownMetaCache.get(s);f.push({id:s,name:k?.name||s})}let I=r&&!_?"":s||"__off__",$=e.can("groups.write");G=c`<div class="input-action-row">
      ${L}
      ${me({id:`batch-ctrl-${t}`,value:I,options:f,ariaLabel:m,placeholder:r&&!_?e.t("batch.mixed_badge"):T[""]||e.t("groups.pool_off"),allowClear:!1,disabled:!$,maxResults:80,host:e.host,overlay:e.localeOverlay,onChange:k=>{e.groups.stageBatchSetting(t,k==="__off__"?"":k)}})}
      <button
        type="button"
        ?disabled=${!$}
        @click=${()=>e.entity.openPhotoPickerModal(w?"batch_screensaver":"batch_wallpaper",{singleOnly:!0,batchKey:t,initialSelectedIds:s?[s]:[]})}
        class="btn btn-secondary btn-compact"
      >
        ${e.t("photo_picker.choose_photo_btn")}
      </button>
    </div>`}else if(n.domain==="select"||n.domain==="switch"||n.domain==="number"){let w=we({store:e,fc:n,prefKey:t,label:m,curState:s,mixed:r,staged:_,statusBadge:L,formatOptionLabel:g=>Ce(e,t,g,T)});if(!w)return p;G=w}else if(n.domain==="color"){let w=e.can("groups.write"),g=H(s)?s.toUpperCase():"#3898FF";G=c`${L}
      <div class="color-inline-group">
        <input
          type="color"
          aria-label=${m}
          ?disabled=${!w}
          .value=${S(g)}
          @change=${f=>e.groups.stageBatchColor(n,f.currentTarget.value)}
        />
        <input
          type="text"
          maxlength="7"
          placeholder=${r&&!_?e.t("batch.mixed_badge"):"#RRGGBB"}
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          aria-label=${e.t("dialogs.cw_hex_aria")}
          ?disabled=${!w}
          .value=${R(r&&!_?"":g)}
          @change=${f=>{let I=f.currentTarget,$=I.value.trim().toUpperCase();H($)?(I.value=$,e.groups.stageBatchColor(n,$)):I.value=r&&!_?"":g}}
        />
      </div>`}else if(n.domain==="pills"&&n.options&&n.options.length){let w=e.groups.getEffectiveBatchPillStates(n),g=w.some($=>$.staged),f=w.some($=>$.state==="mixed"),I=g?c`<span class="chip chip-primary">${e.t("batch.staged_badge")}</span>`:f?c`<span class="chip chip-warning">${e.t("batch.mixed_badge")}</span>`:p;G=c`<div role="group" aria-label=${m} class="pill-list">
      ${I}
      ${w.map($=>{let k=$.state==="on",A=$.state==="mixed",U=A?e.t("batch.mixed_pill_suffix",{label:$.label}):$.label;return c`<span class="pill ${k?"enabled":""}">
          <button
            type="button"
            aria-pressed=${A?"mixed":k?"true":"false"}
            ?disabled=${!e.can("groups.write")}
            @click=${()=>e.groups.stageBatchPillToggle(n,$.token)}
            class="pill-toggle"
          >
            ${U}
          </button>
        </span>`})}
    </div>`}else G=c`${L}
      <span class="chip">${r?e.t("batch.mixed_badge"):s}</span>`;return B({label:m,description:d,stacked:n.domain==="pills",control:G})}function Te(e,n,a){let l=[],t=new Map;for(let u of n){let s=Re(e,u,a);if(s===p)continue;let r=String(u.subgroup||"").trim(),_=t.get(r);_||(_={subgroup:r,rows:[]},t.set(r,_),l.push(_)),_.rows.push(s)}return l.map(u=>{let s=u.subgroup?Ae[u.subgroup]:void 0;return c`<div class="settings-list">
      ${s?c`<h3 class="subsection-title">${e.t(s)}</h3>`:p}
      ${u.rows}
    </div>`})}function q(e,n,a,l,t,u,s){if(l<=1){e.groups.applyBatchCopyFromDevice(n,u);return}let _=a.find(y=>y.subentry_id===n)?.title||n;e.openConfirm({kind:"batch_copy_list",title:e.t("batch.confirm_push_list_title",{listLabel:s,target:t}),consequence:e.t("batch.confirm_push_list_body",{listLabel:s,device:_}),confirmLabel:e.t("batch.confirm_push_list_confirm"),danger:!1,blastRadiusCount:l,onConfirm:async()=>{await e.groups.applyBatchCopyFromDevice(n,u)}})}function Ge(e,n,a,l){let u=new Set(["all","online","roaming","stationary","group:custom",...n.map(d=>`group:${d.id}`)]).has(e.batchTargetFilter||"all")&&e.batchTargetFilter||"all",s=e.batchCategoryFilter||"all",r=u==="all"?e.t("batch.all_latter_devices"):u==="online"?e.t("batch.online_devices"):u==="roaming"?e.t("batch.roaming_devices"):u==="stationary"?e.t("batch.stationary_devices"):u==="group:custom"?e.t("common.custom"):n.find(d=>`group:${d.id}`===u)?.name||u.replace(/^group:/,""),_=e.groups.matchingBatchDevices(),y=new Set(a.map(d=>d.subentry_id)),i=y.has(e.batchCopySourceSubentryId)?e.batchCopySourceSubentryId:y.has(e.activeSubentryId)?e.activeSubentryId:a[0]?.subentry_id||"",b=e.groups.batchDraftCount,m=e.groups.hasBatchDraft,h=e.groups.previewBatchDetachmentCount(),v=_.length===1?e.t("batch.apply_to_one"):e.t("batch.apply_to_n",{count:C(_.length,e.hass,0)}),E=()=>!a.length||!_.length?p:c`<div class="settings-list">
      <h3 class="subsection-title">${e.t("batch.copy_lists_title")}</h3>
      ${B({forId:"batch-copy-source",label:e.t("batch.template_device"),description:e.t("batch.template_device_desc",{target:r}),control:c`<select
          id="batch-copy-source"
          .value=${S(i)}
          @change=${d=>{e.batchCopySourceSubentryId=d.currentTarget.value,e.host.requestUpdate()}}
        >
          ${a.map(d=>c`<option value=${d.subentry_id} .selected=${S(d.subentry_id===i)}>
                ${d.title}
              </option>`)}
        </select>`})}
      <div class="input-action-row">
        <button
          type="button"
          ?disabled=${!e.can("groups.write")}
          @click=${()=>q(e,i,a,_.length,r,["dock_items"],e.t("card.app_dock"))}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("batch.push_dock")}
        </button>
        <button
          type="button"
          ?disabled=${!e.can("groups.write")}
          @click=${()=>q(e,i,a,_.length,r,["pinned_items","pinned_page_titles"],e.t("dialogs.pinned_label"))}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("batch.push_pinned")}
        </button>
        <button
          type="button"
          ?disabled=${!e.can("groups.write")}
          @click=${()=>q(e,i,a,_.length,r,["world_clocks"],e.t("dialogs.world_clocks_label"))}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("batch.push_clocks")}
        </button>
      </div>
    </div>`;return P({id:"card-batch-controls",title:e.t("batch.title"),subtitle:e.t("batch.subtitle"),headerActions:c`${m?c`<span class="chip chip-primary">
            ${e.t("batch.staged_count",{count:C(b,e.hass,0)})}
          </span>`:p}
      <select
        id="batch-target-filter"
        aria-label=${e.t("batch.target_filter_aria")}
        .value=${S(u)}
        @change=${d=>e.groups.setBatchTargetFilter(d.currentTarget.value||"all")}
      >
        <option value="all" .selected=${S(u==="all")}>
          ${e.t("batch.all_latter_devices")}
        </option>
        <option value="online" .selected=${S(u==="online")}>
          ${e.t("batch.online_devices")}
        </option>
        <option value="roaming" .selected=${S(u==="roaming")}>
          ${e.t("batch.roaming_devices")}
        </option>
        <option value="stationary" .selected=${S(u==="stationary")}>
          ${e.t("batch.stationary_devices")}
        </option>
        ${n.map(d=>c`<option
              value=${`group:${d.id}`}
              .selected=${S(u===`group:${d.id}`)}
            >
              ${d.name}
            </option>`)}
        <option value="group:custom" .selected=${S(u==="group:custom")}>
          ${e.t("common.custom")}
        </option>
      </select>
      <select
        id="batch-cat-filter"
        aria-label=${e.t("batch.category_filter_aria")}
        .value=${S(s)}
        @change=${d=>{e.batchCategoryFilter=d.currentTarget.value||"all",e.host.requestUpdate()}}
      >
        <option value="all" .selected=${S(s==="all")}>
          ${e.t("batch.all_categories")}
        </option>
        ${ke.map(d=>c`<option value=${d.id} .selected=${S(s===d.id)}>
              ${e.t(d.labelKey)}
            </option>`)}
      </select>`,contentClass:"stack",body:_.length?c`<div class="help-text">
            ${e.t("batch.target_summary",{count:C(_.length,e.hass,0),names:_.map(d=>d.title).join(", ")})}
          </div>

          ${m&&h>0?c`<div role="status" class="alert alert-warning">
                <div class="alert-body">
                  <span>
                    ${h===1?e.t("batch.detachment_note_one"):e.t("batch.detachment_note_many",{count:C(h,e.hass,0)})}
                  </span>
                </div>
              </div>`:p}

          <div id="system-controls-list" class="stack">
            ${s==="all"?ke.map(d=>{let T=l.filter(g=>g.section===d.id),L=T.some(g=>e.groups.filteredControlTargets(g).length>0&&(!(g.pref_key&&g.pref_key in O)||Ee(e,g,l))),G=d.id==="interface"&&a.length>0&&_.length>0;if(!L&&!G)return p;let w=e.openBatchCategories.has(d.id);return c`<details
                    ?open=${w}
                    @toggle=${g=>{if(g.target!==g.currentTarget)return;let f=g.currentTarget.open;e.openBatchCategories.has(d.id)!==f&&(f?e.openBatchCategories.add(d.id):e.openBatchCategories.delete(d.id),e.host.requestUpdate())}}
                    class="sub-collapsible"
                  >
                    <summary>${e.t(d.labelKey)}</summary>
                    ${w?(()=>{let g=Te(e,T,l),f=d.id==="interface"?E():p;return c`<div class="card-content stack">
                            ${g}
                            ${f}
                          </div>`})():p}
                  </details>`}):(()=>{let d=l.filter(G=>G.section===s),T=Te(e,d,l),L=s==="interface"?E():p;return!T.length&&L===p?c`<p class="empty-state">${e.t("batch.empty_category")}</p>`:c`${T}
                  ${L}`})()}
          </div>`:c`<p class="empty-state">
          ${u==="all"?e.t("batch.empty_all"):e.t("batch.empty_target",{target:r})}
        </p>`,footerActions:_.length?c`<button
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
            ${v}
          </button>`:p})}var De=["tap_to_wake","pickup_to_wake","battery_screen_timeout","docked_idle_timeout","battery_hibernate_timeout","screensaver_mode","wake_word_mode","ble_beacon_mode"],Oe=["show_clock_seconds","clock_show_weather","clock_show_alarm","show_utc_clock"],xe=["music_default_tab","album_art_style","music_overlay_style","music_auto_open","album_sort_order","artist_album_sort_order","podcast_sort_order"],Pe=["camera_framing","camera_carousel_interval","camera_stream_mode","camera_hud_timeout","camera_doorbell_popup"];function Le(e,n,a,l,t,u,s){let _=t.find(y=>y.subentry_id===l)?.title||l;e.openConfirm({kind:"copy_group_baseline",title:e.t("groups.confirm_copy_title",{group:n.name}),consequence:s?e.t("groups.confirm_copy_list_body",{listLabel:s,device:_,group:n.name}):e.t("groups.confirm_copy_body",{group:n.name,device:_}),confirmLabel:e.t("groups.confirm_copy_confirm"),danger:!1,blastRadiusCount:a>0?a:null,onConfirm:async()=>{await e.groups.copyDeviceToGroupBaseline(n.id,l,u)}})}function Ue(e,n,a){let l=n.device_config||{};return c`<details class="sub-collapsible" open>
    <summary>${e.t("groups.section_power_wake")}</summary>
    <div class="card-content settings-list">
      ${De.map(t=>a.renderSpecSelect(t,l[t]))}
    </div>
  </details>`}function Me(e,n,a){if(!n.include_display)return p;let l=n.id,t=n.device_config||{},u=String(t.accent_color||"Steel Blue"),s=String(t.screensaver_style??"Clock Face"),r=[String(t.wallpaper_source||"").trim(),String(t.screensaver_photo_source||"").trim()].filter(i=>!!i&&!e.photoKnownMetaCache.has(i));r.length>0&&e.ws.hass&&queueMicrotask(()=>{e.entity.resolvePhotoMetaByIds(r)});let _=F((i,b)=>e.t(i,b),ie).map(i=>({value:String(i.value),label:i.label})),y=F((i,b)=>e.t(i,b),se).map(i=>({value:String(i.value),label:i.label}));return c`<details class="sub-collapsible">
    <summary>${e.t("groups.section_display")}</summary>
    <div class="card-content settings-list">
      ${V(e,n,"group_wallpaper")}
      ${a.renderLabeledSelect("wallpaper_cycle_minutes",t.wallpaper_cycle_minutes,_,"0",!0)}
      ${a.renderSpecSelect("wallpaper_scrim",t.wallpaper_scrim)}
      ${a.renderSpecSelect("screensaver_style",t.screensaver_style)}
      ${s==="Clock Face"?a.renderSpecSelect("screensaver_clock_face",t.screensaver_clock_face):p}
      ${fe(e,n)}
      ${s==="Photo Frame"?c`${V(e,n,"group_screensaver")}
            ${a.renderLabeledSelect("screensaver_cycle_minutes",t.screensaver_cycle_minutes,y,"5",!0)}
            ${D({label:e.tPrefLabel("screensaver_shuffle"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("screensaver_shuffle"),group:n.name}),disabled:!a.canWriteGroups,checked:!!t.screensaver_shuffle,onChange:i=>{e.groups.updateGroupBaseline(l,{screensaver_shuffle:i})}})}
            ${a.renderSpecSwitch("screensaver_photo_clock",t.screensaver_photo_clock)}`:p}
      ${s==="Camera View"?$e(e,n,a.caps):p}
      ${a.renderSpecSelect("accent_color",t.accent_color)}
      ${u==="Custom"?Se(e,n):p}
      ${a.renderSpecSelect("glass_style",t.glass_style)}
      ${a.renderSpecSelect("va_visual_profile",t.va_visual_profile)}
    </div>
  </details>`}function Fe(e,n,a){if(!n.include_interface)return p;let l=n.id,t=n.device_config||{},u=ne.map(o=>({value:String(o),label:e.t("dev_display.cal_days",{days:C(o,e.hass,0)})})),s=e.state?.system_config?.remote_groups||[],r=[{value:"area_auto",label:e.t("groups.remote_match_area")},...s.map(o=>({value:`group:${o.id}`,label:e.t("groups.remote_group_prefix",{name:o.name})})),{value:"all",label:e.t("groups.remote_all_system")}],_=Array.isArray(t.dock_items)?t.dock_items.length:Q.length,y=Array.isArray(t.pinned_items)?t.pinned_items.length:0,i=typeof t.world_clocks=="string"?t.world_clocks.trim():"",b=i?i.split(";").filter(Boolean).length:0,m=Array.isArray(t.broadcast_speaker_entities)?t.broadcast_speaker_entities.length:0,h=Array.isArray(t.camera_visible_entities)?t.camera_visible_entities.length:0,v=t.home_screen_enabled!==!1,E=t.weather_background!==!1,d=t.activity_card!==!1,T=e.state?.system_config?.camera_entities||[],L=e.state?.system_config?.camera_configs||{},G=new Map((e.state?.catalog?.cameras||[]).map(o=>[o.id,o])),w=o=>String(L[o]?.label||"").trim()||de(G.get(o)?.name,o),g=String(t.camera_pinned_entity||"").trim(),f=T.includes(g)?g:"",I=f?w(f):"",$=e.entity.getPrefSpec("camera_default_view"),k=$?.options||[],A=typeof t.camera_default_view=="string"&&k.includes(t.camera_default_view)?t.camera_default_view:String($?.default??k[0]??"Grid"),U=A==="Pinned"&&!f?"Grid":A,Be=[{descId:`grp-${l}-dock-desc`,label:e.t("card.app_dock"),description:_===1?e.t("groups.dock_baseline_desc_one"):e.t("groups.dock_baseline_desc_many",{count:C(_,e.hass,0)}),buttonLabel:e.t("groups.copy_dock"),keys:["dock_items"]},{descId:`grp-${l}-pinned-desc`,label:e.t("dialogs.pinned_label"),description:y===1?e.t("groups.pinned_baseline_desc_one"):e.t("groups.pinned_baseline_desc_many",{count:C(y,e.hass,0)}),buttonLabel:e.t("groups.copy_pinned"),keys:["pinned_items","pinned_page_titles"]},{descId:`grp-${l}-clocks-desc`,label:e.t("dialogs.world_clocks_label"),description:b===1?e.t("groups.clocks_baseline_desc_one"):e.t("groups.clocks_baseline_desc_many",{count:C(b,e.hass,0)}),buttonLabel:e.t("groups.copy_clocks"),keys:["world_clocks"]},{descId:`grp-${l}-speakers-desc`,label:e.t("dialogs.broadcast_speakers_label"),description:m===0?e.t("groups.speakers_baseline_desc_all"):m===1?e.t("groups.speakers_baseline_desc_one"):e.t("groups.speakers_baseline_desc_many",{count:C(m,e.hass,0)}),buttonLabel:e.t("groups.copy_speakers"),keys:["broadcast_speaker_entities"]},{descId:`grp-${l}-cameras-desc`,label:e.t("dialogs.app_cameras"),description:h===0?e.t("groups.cameras_baseline_desc_all"):h===1?e.t("groups.cameras_baseline_desc_one"):e.t("groups.cameras_baseline_desc_many",{count:C(h,e.hass,0)}),buttonLabel:e.t("groups.copy_cameras"),keys:["camera_visible_entities","camera_carousel_entities","camera_pinned_entity"]}];return c`<details class="sub-collapsible">
    <summary>${e.t("groups.section_interface")}</summary>
    <div class="card-content settings-list">
      <h4 class="subsection-title">${e.t("batch.sub_home_screen")}</h4>
      ${a.renderSpecSwitch("home_screen_enabled",t.home_screen_enabled)}
      ${a.renderSpecSelect("start_screen",t.start_screen,v?void 0:["Home"])}
      ${v?a.renderSpecSelect("return_to_home_timeout",t.return_to_home_timeout):p}
      ${v?c`${a.renderSpecSwitch("home_show_time",t.home_show_time)}
            ${t.home_show_time!==!1?a.renderSpecSelect("home_clock_tap_action",t.home_clock_tap_action):p}
            ${a.renderSpecSwitch("home_show_date",t.home_show_date)}
            ${t.home_show_date!==!1?a.renderSpecSelect("home_date_tap_action",t.home_date_tap_action):p}
            ${a.renderSpecSwitch("home_show_weather",t.home_show_weather)}
            ${t.home_show_weather!==!1?a.renderSpecSelect("home_weather_tap_action",t.home_weather_tap_action):p}
            ${a.renderSpecSwitch("home_show_battery",t.home_show_battery)}
            ${a.renderSpecSwitch("wake_greeting",t.wake_greeting)}
            ${a.renderSpecSwitch("weather_background",t.weather_background)}`:p}
      ${a.renderSpecSwitch("weather_app_background",t.weather_app_background)}
      ${v&&E?c`${a.renderSpecSwitch("home_sun",t.home_sun)}
            ${a.renderSpecSwitch("home_moon",t.home_moon)}`:p}
      ${v?c`${D({label:e.tPrefLabel("activity_card"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("activity_card"),group:n.name}),disabled:!a.canWriteGroups,checked:d,onChange:o=>{e.groups.updateGroupBaseline(l,{activity_card:o})}})}
            ${d?a.renderPills("activity_sources",t.activity_sources,N,X,0):p}`:p}

      <h4 class="subsection-title">${e.t("batch.sub_clock_time")}</h4>
      ${a.renderSpecSelect("time_format",t.time_format)}
      ${a.renderSpecSelect("clock_face",t.clock_face)}
      ${Oe.map(o=>a.renderSpecSwitch(o,t[o]))}

      <h4 class="subsection-title">${e.t("batch.sub_apps_launchers")}</h4>
      ${a.renderPills("home_categories",t.home_categories,j,ee,1)}
      ${a.renderPills("area_categories",t.area_categories,Y,Z,1)}
      ${a.renderSpecSelect("nav_bar_overflow",t.nav_bar_overflow)}
      ${a.renderPills("tools_items",t.tools_items,z,te,1)}
      ${a.renderPills("games_items",t.games_items,J,ae,1)}
      ${a.renderLabeledSelect("device_remote_group",t.device_remote_group,r,"area_auto")}

      <h4 class="subsection-title">${e.t("batch.sub_calendar")}</h4>
      ${a.renderSpecSelect("calendar_default_tab",t.calendar_default_tab)}
      ${a.renderLabeledSelect("calendar_lookahead_days",ue(t.calendar_lookahead_days??30),u,"30",!0)}
      ${a.renderSpecSelect("calendar_week_start",t.calendar_week_start)}

      <h4 class="subsection-title">${e.t("batch.sub_music")}</h4>
      ${xe.map(o=>a.renderSpecSelect(o,t[o]))}

      <h4 class="subsection-title">${e.t("batch.sub_cameras")}</h4>
      ${T.length>0?K({label:e.tPrefLabel("camera_pinned_entity"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("camera_pinned_entity"),group:n.name}),disabled:!a.canWriteGroups,value:f,rawOptions:[{value:"",label:e.t("dialogs.camera_pinned_none")},...T.map(o=>({value:o,label:w(o)}))],onChange:o=>{e.groups.updateGroupBaseline(l,o?{camera_pinned_entity:o}:t.camera_default_view==="Pinned"?{camera_pinned_entity:"",camera_default_view:"Grid"}:{camera_pinned_entity:""})}}):p}
      ${K({label:e.tPrefLabel("camera_default_view",$?.label),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("camera_default_view",$?.label),group:n.name}),disabled:!a.canWriteGroups,value:U,rawOptions:k.map(o=>({value:o,disabled:o==="Pinned"&&!f,label:o==="Pinned"&&f?e.t("dialogs.camera_default_pinned_option",{camera:I}):e.tPrefOption("camera_default_view",o)})),onChange:o=>{e.groups.updateGroupBaseline(l,{camera_default_view:o})}})}
      ${Pe.map(o=>a.renderSpecSelect(o,t[o]))}

      <h4 class="subsection-title">${e.t("batch.sub_security")}</h4>
      ${a.renderLabeledSelect("security_pin_policy",String(t.security_pin_policy||"auto"),le((o,W)=>e.t(o,W)).map(o=>({value:o.value,label:e.tPrefOption("security_pin_policy",o.value)||o.label})),"auto")}
      ${a.renderSpecSelect("settings_access_policy",t.settings_access_policy)}

      ${a.hasLatterDevices?c`<h4 class="subsection-title">${e.t("batch.copy_lists_title")}</h4>
            ${Be.map(o=>B({descId:o.descId,label:o.label,description:o.description,control:c`<button
                  type="button"
                  ?disabled=${!a.canWriteGroups}
                  @click=${()=>a.requestCopyKeys(o.keys,o.label)}
                  class="btn btn-secondary btn-compact"
                >
                  ${o.buttonLabel}
                </button>`}))}`:p}
    </div>
  </details>`}function Ie(e,n,a,l){let t=n.id,u=e.openGroupIds.has(t);return c`<details
    ?open=${u}
    @toggle=${s=>{if(s.target!==s.currentTarget)return;let r=s.currentTarget.open;e.openGroupIds.has(t)!==r&&(r?e.openGroupIds.add(t):e.openGroupIds.delete(t),e.host.requestUpdate())}}
    class="sub-collapsible"
  >
    <summary>${e.t("groups.baseline_settings")}</summary>
    ${u?(()=>{let s=be(n,a),r=e.can("groups.write"),_=!!n.include_display,y=!!n.include_interface,i=e.groupCopySourceDrafts.get(t)||e.activeSubentryId||l[0]?.subentry_id||"",b={caps:s,canWriteGroups:r,hasLatterDevices:l.length>0,renderSpecSelect:(m,h,v)=>ge(e,n,m,h,s,v),renderSpecSwitch:(m,h,v=!0)=>he(e,n,m,h,s,v),renderLabeledSelect:(m,h,v,E,d=!1)=>ye(e,n,m,h,v,E,d),renderPills:(m,h,v,E,d)=>ve(e,n,m,h,v,E,d,s),requestCopyKeys:(m,h)=>Le(e,n,a.length,i,l,m,h)};return c`<div class="card-content stack">
            <div class="settings-list">
              ${D({descId:`grp-${t}-include-display-desc`,label:e.t("groups.include_display"),description:e.t("groups.include_display_desc"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.include_display"),group:n.name}),disabled:!r,checked:_,onChange:m=>{e.groups.updateGroupScope(t,{include_display:m})}})}
              ${D({descId:`grp-${t}-include-interface-desc`,label:e.t("groups.include_interface"),description:e.t("groups.include_interface_desc"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.include_interface"),group:n.name}),disabled:!r,checked:y,onChange:m=>{e.groups.updateGroupScope(t,{include_interface:m})}})}
            </div>

            ${l.length?c`<div class="settings-list">
                  <h4 class="subsection-title">${e.t("groups.copy_from_device")}</h4>
                  ${B({descId:`grp-${t}-copy-source-desc`,label:e.t("groups.source_device"),description:e.t("groups.source_device_desc"),control:c`<select
                        aria-label=${e.t("groups.copy_into_aria",{name:n.name})}
                        ?disabled=${!r}
                        .value=${S(i)}
                        @change=${m=>{e.groupCopySourceDrafts.set(t,m.currentTarget.value),e.host.requestUpdate()}}
                      >
                        ${l.map(m=>c`<option value=${m.subentry_id} .selected=${S(m.subentry_id===i)}>
                              ${m.title}
                            </option>`)}
                      </select>
                      <button
                        type="button"
                        ?disabled=${!r}
                        @click=${()=>Le(e,n,a.length,i,l)}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("groups.copy_settings")}
                      </button>`})}
                </div>`:p}

            ${Ue(e,n,b)}
            ${Me(e,n,b)}
            ${Fe(e,n,b)}
          </div>`})():p}
  </details>`}function lt(e){let n=e.state,l=(n?.system_devices||[]).filter(i=>i.kind!=="ble_tag"),t=n?.device_groups||[],u=n?.system_controls||[],s=new Map,r=[];for(let i of l){let b=i.device_group;if(!b||b==="custom")r.push(i);else{let m=s.get(b);m||(m=[],s.set(b,m)),m.push(i)}}let _=e.fieldErrors["new-group-name"]||"",y=e.can("groups.write");return c`<section id="view-system_sync">
    <div class="columns">
      <div class="column">
        ${P({id:"card-device-groups",title:e.t("groups.card_title"),subtitle:e.t("groups.card_subtitle"),headerActions:e.newGroupFormOpen?p:c`<button
                type="button"
                id="btn-open-create-group"
                ?disabled=${!y}
                @click=${()=>e.groups.toggleNewGroupForm(!0)}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("groups.create_group")}
              </button>`,contentClass:"stack",body:c`${e.newGroupFormOpen?c`<div id="create-group-form" class="list-block">
                  <div class="list-row-main">
                    <div class="stacked-field">
                      <label for="new-group-name">${e.t("groups.group_name")}</label>
                      <input
                        type="text"
                        id="new-group-name"
                        maxlength=${String(M.device_group_name_max_len)}
                        required
                        aria-invalid=${_?"true":p}
                        aria-describedby=${_?"new-group-name-error":p}
                        placeholder=${e.t("groups.group_name_placeholder")}
                        .value=${R(e.newGroupName)}
                        @input=${i=>{e.fieldErrors["new-group-name"]&&e.clearFieldError("new-group-name"),e.newGroupName=i.currentTarget.value}}
                      />
                      ${_?c`<span id="new-group-name-error" class="field-error-text">
                            ${_}
                          </span>`:p}
                    </div>
                    <div class="stacked-field">
                      <label for="new-group-desc">
                        ${e.t("groups.description_optional")}
                      </label>
                      <input
                        type="text"
                        id="new-group-desc"
                        maxlength=${String(M.device_group_desc_max_len)}
                        placeholder=${e.t("groups.description_placeholder")}
                        .value=${R(e.newGroupDesc)}
                        @input=${i=>{e.newGroupDesc=i.currentTarget.value}}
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
                      .value=${S(e.newGroupSourceSubentryId)}
                      @change=${i=>{e.newGroupSourceSubentryId=i.currentTarget.value}}
                    >
                      <option value="" .selected=${S(!e.newGroupSourceSubentryId)}>
                        ${e.t("groups.start_from_defaults")}
                      </option>
                      ${l.map(i=>c`<option
                            value=${i.subentry_id}
                            .selected=${S(i.subentry_id===e.newGroupSourceSubentryId)}
                          >
                            ${e.t("groups.copy_from_prefix",{title:i.title})}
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
                      ?disabled=${!y||e.isCommandPending("create_device_group")}
                      @click=${()=>{e.groups.createDeviceGroup()}}
                      class="btn btn-primary"
                    >
                      ${e.t("groups.create_group")}
                    </button>
                  </div>
                </div>`:p}

            <div id="device-groups-list" class="stack">
              ${t.length?re(t,i=>i.id,i=>{let b=s.get(i.id)||[],m=oe.has(i.id)||!!i.builtin,h=[i.description||"",b.length?e.t("groups.devices_list_meta",{names:b.map(d=>d.title).join(", ")}):e.t("groups.no_devices_assigned")].filter(Boolean),v=`group-box-${i.id}`,E=e.isHandoffTarget(v);return c`<div
                        id=${v}
                        class="area-presence-box${E?" handoff-active":""}"
                      >
                        <div class="area-box-head">
                          <div class="area-box-heading">
                            <h3 class="area-box-title">${i.name}</h3>
                            <span class="chip ${b.length?"chip-primary":""}">
                              ${b.length===1?e.t("groups.members_one"):e.t("groups.members_many",{count:C(b.length,e.hass,0)})}
                            </span>
                            ${i.include_display?c`<span class="chip">
                                  ${e.t("groups.scope_display_chip")}
                                </span>`:p}
                            ${i.include_interface?c`<span class="chip">
                                  ${e.t("groups.scope_interface_chip")}
                                </span>`:p}
                          </div>
                          <div class="area-box-actions">
                            ${b.length?c`<button
                                  type="button"
                                  aria-label=${e.t("groups.view_devices_aria",{name:i.name})}
                                  @click=${()=>e.openDevicesWithCategory(`group:${i.id}`)}
                                  class="btn btn-text btn-compact"
                                >
                                  ${e.t("groups.view_devices")}
                                </button>`:p}
                            ${m?c`<button
                                  type="button"
                                  id="btn-reset-group-${i.id}"
                                  ?disabled=${!y}
                                  aria-label=${e.t("groups.reset_preset_aria",{name:i.name})}
                                  @click=${()=>e.groups.requestResetDeviceGroup(i.id,i.name,b.length)}
                                  class="btn btn-text btn-compact"
                                >
                                  ${e.t("groups.reset_preset")}
                                </button>`:_e(e.t("groups.delete_group_aria",{name:i.name}),()=>e.groups.requestDeleteDeviceGroup(i.id,i.name,b.length),!y)}
                          </div>
                        </div>

                        <div class="area-box-meta">${h.join(" \u2022 ")}</div>

                        ${Ie(e,i,b,l)}
                      </div>`}):c`<p class="empty-state">${e.t("groups.empty_groups")}</p>`}

              <div
                id="group-box-custom"
                class="area-presence-box${e.isHandoffTarget("group-box-custom")?" handoff-active":""}"
              >
                <div class="area-box-head">
                  <div class="area-box-heading">
                    <h3 class="area-box-title">${e.t("groups.custom_summary_title")}</h3>
                    <span class="chip ${r.length?"chip-primary":""}">
                      ${r.length===1?e.t("groups.members_one"):e.t("groups.members_many",{count:C(r.length,e.hass,0)})}
                    </span>
                  </div>
                  <div class="area-box-actions">
                    ${r.length>0?c`<button
                          type="button"
                          id="btn-view-custom-devices"
                          aria-label=${e.t("groups.view_devices_aria",{name:e.t("common.custom")})}
                          @click=${()=>e.openDevicesWithCategory("group:custom")}
                          class="btn btn-text btn-compact"
                        >
                          ${e.t("groups.view_devices")}
                        </button>`:p}
                  </div>
                </div>
                <div class="area-box-meta">${e.t("groups.custom_summary_desc")}</div>
              </div>
            </div>`})}
      </div>

      <div class="column">
        ${Ge(e,t,l,u)}
      </div>
    </div>
  </section>`}export{lt as renderSystemGroupsView};
