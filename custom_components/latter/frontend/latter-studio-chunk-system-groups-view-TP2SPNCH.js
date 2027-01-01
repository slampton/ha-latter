// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as ue,b as _e,c as me,d as be,e as ge,f as he,g as V,h as ye,i as ve,j as fe,l as $e}from"./latter-studio-chunk-chunk-SXOGTIS3.js";import{b as P,c as B,d as K,e as x}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as s,d,i as v,j as R,k as re,q as de}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{A as te,Ba as C,C as ae,Ga as O,H as ne,Ha as oe,I as ie,J as ce,K as se,Ka as H,L as F,Ta as pe,c as M,i as N,j as Y,k as j,l as z,m as J,ra as D,t as Q,ta as le,u as X,w as Z,y as ee}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var Se=[{id:"display",labelKey:"batch.cat_display"},{id:"interface",labelKey:"batch.cat_interface"},{id:"audio",labelKey:"batch.cat_audio"},{id:"power",labelKey:"batch.cat_power"},{id:"presence",labelKey:"batch.cat_presence"},{id:"system",labelKey:"batch.cat_system"}],Le={brightness:"batch.sub_brightness",screensaver:"batch.sub_screensaver",colors_wallpapers:"batch.sub_colors_wallpapers",voice_visuals:"batch.sub_voice_visuals",home_screen:"batch.sub_home_screen",clock_time:"batch.sub_clock_time",calendar:"batch.sub_calendar",music:"batch.sub_music",cameras:"batch.sub_cameras",weather_sky:"batch.sub_weather_sky",apps_launchers:"batch.sub_apps_launchers",voice_assistant:"batch.sub_voice_assistant",wake_word_sensitivity:"batch.sub_wake_word_sensitivity",sound_playback:"batch.sub_sound_playback",sleep_wake:"batch.sub_sleep_wake",dnd_notifications:"batch.sub_dnd_notifications",bedtime:"batch.sub_bedtime",area_tracking:"batch.sub_area_tracking",security:"batch.sub_security"};function Ce(e,n,a){let r=n.pref_key||"",t=D[r];if(!t||e.batchDraft.has(r))return!0;let u=a.find(l=>l.pref_key===t.sensKey);if(!u)return!1;let c=e.groups.getEffectiveBatchValue(u);return c.staged||!c.mixed?c.value==="custom":e.groups.filteredControlTargets(u).some(l=>String(l.state)==="custom")}function we(e,n,a,r){if(n==="wallpaper_cycle_minutes"||n==="screensaver_cycle_minutes"){let c=Number(a);if(Number.isFinite(c))return ce(l=>e.t(l),c,r[a]||e.t("dev_display.rot_custom_minutes",{minutes:C(c,e.hass,0)}))}if(n==="device_remote_group"){if(a==="area_auto"||a==="")return e.t("groups.remote_match_area");if(a==="all")return e.t("groups.remote_all_system");if(a.startsWith("group:")){let c=a.slice(6),l=(e.state?.system_config?.remote_groups||[]).find(_=>_.id===c);return l?e.t("groups.remote_group_prefix",{name:l.name}):r[a]||e.t("dialogs.remote_missing_group",{id:c})}}let t=n?e.tPrefOption(n,a):a,u=t!==a?t:r[a]||t;return n?pe(n,a,u):u}function Ie(e,n,a){let r=e.groups.filteredControlTargets(n);if(!r.length)return d;let t=n.pref_key||"";if(t in D&&!Ce(e,n,a))return d;let u=e.groups.getEffectiveBatchValue(n),{value:c,mixed:l,staged:_}=u,y=t==="day_brightness"||t==="night_brightness"?a.find($=>$.pref_key==="auto_brightness_mode"):void 0,i=y?e.groups.getEffectiveBatchValue(y):null,g=!!(i&&(i.staged||!i.mixed)&&i.value==="ambient_light"),m=g&&t==="day_brightness"?e.t("dev_display.bright_brightness_label"):g&&t==="night_brightness"?e.t("dev_display.dark_brightness_label"):t?e.tPrefLabel(t,O(n.name)):O(n.name),h=O(n.section_title||n.section),S=r.length===1?e.t("batch.row_meta_one",{section:h}):e.t("batch.row_meta_many",{section:h,count:C(r.length,e.hass,0)}),T=t==="screensaver_brightness"?` \u2022 ${e.t("batch.screensaver_auto_brightness_hint")}`:"",o=l?`${S}${T} \u2022 ${e.t("batch.mixed_hint")}`:`${S}${T}`,L=n.option_labels||{},I=_?s`<span class="chip chip-primary">${e.t("batch.staged_badge")}</span>`:l?s`<span class="chip chip-warning">${e.t("batch.mixed_badge")}</span>`:d,E;if(n.domain==="select"&&(t==="wallpaper_source"||t==="screensaver_photo_source")){let $=t==="screensaver_photo_source",b=new Set,w=[{id:"__off__",name:L[""]||e.t("groups.pool_off")}];for(let k of n.options||[])!k||b.has(k)||(b.add(k),w.push({id:k,name:we(e,t,k,L)}));if(c&&!b.has(c)){b.add(c);let k=e.photoKnownMetaCache.get(c);w.push({id:c,name:k?.name||c})}let G=l&&!_?"":c||"__off__",f=e.can("groups.write");E=s`<div class="input-action-row">
      ${I}
      ${ue({id:`batch-ctrl-${t}`,value:G,options:w,ariaLabel:m,placeholder:l&&!_?e.t("batch.mixed_badge"):L[""]||e.t("groups.pool_off"),allowClear:!1,disabled:!f,maxResults:80,host:e.host,overlay:e.localeOverlay,onChange:k=>{e.groups.stageBatchSetting(t,k==="__off__"?"":k)}})}
      <button
        type="button"
        ?disabled=${!f}
        @click=${()=>e.entity.openPhotoPickerModal($?"batch_screensaver":"batch_wallpaper",{singleOnly:!0,batchKey:t,initialSelectedIds:c?[c]:[]})}
        class="btn btn-secondary btn-compact"
      >
        ${e.t("photo_picker.choose_photo_btn")}
      </button>
    </div>`}else if(n.domain==="select"||n.domain==="switch"||n.domain==="number"){let $=$e({store:e,fc:n,prefKey:t,label:m,curState:c,mixed:l,staged:_,statusBadge:I,formatOptionLabel:b=>we(e,t,b,L)});if(!$)return d;E=$}else if(n.domain==="color"){let $=e.can("groups.write"),b=H(c)?c.toUpperCase():"#3898FF";E=s`${I}
      <div class="color-inline-group">
        <input
          type="color"
          aria-label=${m}
          ?disabled=${!$}
          .value=${v(b)}
          @change=${w=>e.groups.stageBatchColor(n,w.currentTarget.value)}
        />
        <input
          type="text"
          maxlength="7"
          placeholder=${l&&!_?e.t("batch.mixed_badge"):"#RRGGBB"}
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          aria-label=${e.t("dialogs.cw_hex_aria")}
          ?disabled=${!$}
          .value=${R(l&&!_?"":b)}
          @change=${w=>{let G=w.currentTarget,f=G.value.trim().toUpperCase();H(f)?(G.value=f,e.groups.stageBatchColor(n,f)):G.value=l&&!_?"":b}}
        />
      </div>`}else if(n.domain==="pills"&&n.options&&n.options.length){let $=e.groups.getEffectiveBatchPillStates(n),b=$.some(f=>f.staged),w=$.some(f=>f.state==="mixed"),G=b?s`<span class="chip chip-primary">${e.t("batch.staged_badge")}</span>`:w?s`<span class="chip chip-warning">${e.t("batch.mixed_badge")}</span>`:d;E=s`<div role="group" aria-label=${m} class="pill-list">
      ${G}
      ${$.map(f=>{let k=f.state==="on",A=f.state==="mixed",U=A?e.t("batch.mixed_pill_suffix",{label:f.label}):f.label;return s`<span class="pill ${k?"enabled":""}">
          <button
            type="button"
            aria-pressed=${A?"mixed":k?"true":"false"}
            ?disabled=${!e.can("groups.write")}
            @click=${()=>e.groups.stageBatchPillToggle(n,f.token)}
            class="pill-toggle"
          >
            ${U}
          </button>
        </span>`})}
    </div>`}else E=s`${I}
      <span class="chip">${l?e.t("batch.mixed_badge"):c}</span>`;return B({label:m,description:o,stacked:n.domain==="pills",control:E})}function ke(e,n,a){let r=[],t=new Map;for(let u of n){let c=Ie(e,u,a);if(c===d)continue;let l=String(u.subgroup||"").trim(),_=t.get(l);_||(_={subgroup:l,rows:[]},t.set(l,_),r.push(_)),_.rows.push(c)}return r.map(u=>{let c=u.subgroup?Le[u.subgroup]:void 0;return s`<div class="settings-list">
      ${c?s`<h3 class="subsection-title">${e.t(c)}</h3>`:d}
      ${u.rows}
    </div>`})}function q(e,n,a,r,t,u,c){if(r<=1){e.groups.applyBatchCopyFromDevice(n,u);return}let _=a.find(y=>y.subentry_id===n)?.title||n;e.openConfirm({kind:"batch_copy_list",title:e.t("batch.confirm_push_list_title",{listLabel:c,target:t}),consequence:e.t("batch.confirm_push_list_body",{listLabel:c,device:_}),confirmLabel:e.t("batch.confirm_push_list_confirm"),danger:!1,blastRadiusCount:r,onConfirm:async()=>{await e.groups.applyBatchCopyFromDevice(n,u)}})}function Te(e,n,a,r){let u=new Set(["all","online","roaming","stationary","group:custom",...n.map(o=>`group:${o.id}`)]).has(e.batchTargetFilter||"all")&&e.batchTargetFilter||"all",c=e.batchCategoryFilter||"all",l=u==="all"?e.t("batch.all_latter_devices"):u==="online"?e.t("batch.online_devices"):u==="roaming"?e.t("batch.roaming_devices"):u==="stationary"?e.t("batch.stationary_devices"):u==="group:custom"?e.t("common.custom"):n.find(o=>`group:${o.id}`===u)?.name||u.replace(/^group:/,""),_=e.groups.matchingBatchDevices(),y=new Set(a.map(o=>o.subentry_id)),i=y.has(e.batchCopySourceSubentryId)?e.batchCopySourceSubentryId:y.has(e.activeSubentryId)?e.activeSubentryId:a[0]?.subentry_id||"",g=e.groups.batchDraftCount,m=e.groups.hasBatchDraft,h=e.groups.previewBatchDetachmentCount(),S=_.length===1?e.t("batch.apply_to_one"):e.t("batch.apply_to_n",{count:C(_.length,e.hass,0)}),T=()=>!a.length||!_.length?d:s`<div class="settings-list">
      <h3 class="subsection-title">${e.t("batch.copy_lists_title")}</h3>
      ${B({forId:"batch-copy-source",label:e.t("batch.template_device"),description:e.t("batch.template_device_desc",{target:l}),control:s`<select
          id="batch-copy-source"
          .value=${v(i)}
          @change=${o=>{e.batchCopySourceSubentryId=o.currentTarget.value,e.host.requestUpdate()}}
        >
          ${a.map(o=>s`<option value=${o.subentry_id} .selected=${v(o.subentry_id===i)}>
                ${o.title}
              </option>`)}
        </select>`})}
      <div class="input-action-row">
        <button
          type="button"
          ?disabled=${!e.can("groups.write")}
          @click=${()=>q(e,i,a,_.length,l,["dock_items"],e.t("card.app_dock"))}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("batch.push_dock")}
        </button>
        <button
          type="button"
          ?disabled=${!e.can("groups.write")}
          @click=${()=>q(e,i,a,_.length,l,["pinned_items","pinned_page_titles"],e.t("dialogs.pinned_label"))}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("batch.push_pinned")}
        </button>
        <button
          type="button"
          ?disabled=${!e.can("groups.write")}
          @click=${()=>q(e,i,a,_.length,l,["world_clocks"],e.t("dialogs.world_clocks_label"))}
          class="btn btn-secondary btn-compact"
        >
          ${e.t("batch.push_clocks")}
        </button>
      </div>
    </div>`;return P({id:"card-batch-controls",title:e.t("batch.title"),subtitle:e.t("batch.subtitle"),headerActions:s`${m?s`<span class="chip chip-primary">
            ${e.t("batch.staged_count",{count:C(g,e.hass,0)})}
          </span>`:d}
      <select
        id="batch-target-filter"
        aria-label=${e.t("batch.target_filter_aria")}
        .value=${v(u)}
        @change=${o=>e.groups.setBatchTargetFilter(o.currentTarget.value||"all")}
      >
        <option value="all" .selected=${v(u==="all")}>
          ${e.t("batch.all_latter_devices")}
        </option>
        <option value="online" .selected=${v(u==="online")}>
          ${e.t("batch.online_devices")}
        </option>
        <option value="roaming" .selected=${v(u==="roaming")}>
          ${e.t("batch.roaming_devices")}
        </option>
        <option value="stationary" .selected=${v(u==="stationary")}>
          ${e.t("batch.stationary_devices")}
        </option>
        ${n.map(o=>s`<option
              value=${`group:${o.id}`}
              .selected=${v(u===`group:${o.id}`)}
            >
              ${o.name}
            </option>`)}
        <option value="group:custom" .selected=${v(u==="group:custom")}>
          ${e.t("common.custom")}
        </option>
      </select>
      <select
        id="batch-cat-filter"
        aria-label=${e.t("batch.category_filter_aria")}
        .value=${v(c)}
        @change=${o=>{e.batchCategoryFilter=o.currentTarget.value||"all",e.host.requestUpdate()}}
      >
        <option value="all" .selected=${v(c==="all")}>
          ${e.t("batch.all_categories")}
        </option>
        ${Se.map(o=>s`<option value=${o.id} .selected=${v(c===o.id)}>
              ${e.t(o.labelKey)}
            </option>`)}
      </select>`,contentClass:"stack",body:_.length?s`<div class="help-text">
            ${e.t("batch.target_summary",{count:C(_.length,e.hass,0),names:_.map(o=>o.title).join(", ")})}
          </div>

          ${m&&h>0?s`<div role="status" class="alert alert-warning">
                <div class="alert-body">
                  <span>
                    ${h===1?e.t("batch.detachment_note_one"):e.t("batch.detachment_note_many",{count:C(h,e.hass,0)})}
                  </span>
                </div>
              </div>`:d}

          <div id="system-controls-list" class="stack">
            ${c==="all"?Se.map(o=>{let L=r.filter(b=>b.section===o.id),I=L.some(b=>e.groups.filteredControlTargets(b).length>0&&(!(b.pref_key&&b.pref_key in D)||Ce(e,b,r))),E=o.id==="interface"&&a.length>0&&_.length>0;if(!I&&!E)return d;let $=e.openBatchCategories.has(o.id);return s`<details
                    ?open=${$}
                    @toggle=${b=>{if(b.target!==b.currentTarget)return;let w=b.currentTarget.open;e.openBatchCategories.has(o.id)!==w&&(w?e.openBatchCategories.add(o.id):e.openBatchCategories.delete(o.id),e.host.requestUpdate())}}
                    class="sub-collapsible"
                  >
                    <summary>${e.t(o.labelKey)}</summary>
                    ${$?(()=>{let b=ke(e,L,r),w=o.id==="interface"?T():d;return s`<div class="card-content stack">
                            ${b}
                            ${w}
                          </div>`})():d}
                  </details>`}):(()=>{let o=r.filter(E=>E.section===c),L=ke(e,o,r),I=c==="interface"?T():d;return!L.length&&I===d?s`<p class="empty-state">${e.t("batch.empty_category")}</p>`:s`${L}
                  ${I}`})()}
          </div>`:s`<p class="empty-state">
          ${u==="all"?e.t("batch.empty_all"):e.t("batch.empty_target",{target:l})}
        </p>`,footerActions:_.length?s`<button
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
            ${S}
          </button>`:d})}var Be=["tap_to_wake","pickup_to_wake","battery_screen_timeout","docked_idle_timeout","battery_hibernate_timeout","screensaver_mode","wake_word_mode","ble_beacon_mode"],Re=["show_clock_seconds","clock_show_weather","clock_show_alarm","show_utc_clock"],xe=["music_default_tab","album_art_style","music_overlay_style","music_auto_open","album_sort_order","artist_album_sort_order","podcast_sort_order"],Ae=["camera_framing","camera_carousel_interval","camera_stream_mode","camera_hud_timeout","camera_doorbell_popup"];function Ee(e,n,a,r,t,u,c){let _=t.find(y=>y.subentry_id===r)?.title||r;e.openConfirm({kind:"copy_group_baseline",title:e.t("groups.confirm_copy_title",{group:n.name}),consequence:c?e.t("groups.confirm_copy_list_body",{listLabel:c,device:_,group:n.name}):e.t("groups.confirm_copy_body",{group:n.name,device:_}),confirmLabel:e.t("groups.confirm_copy_confirm"),danger:!1,blastRadiusCount:a>0?a:null,onConfirm:async()=>{await e.groups.copyDeviceToGroupBaseline(n.id,r,u)}})}function De(e,n,a){let r=n.device_config||{};return s`<details class="sub-collapsible" open>
    <summary>${e.t("groups.section_power_wake")}</summary>
    <div class="card-content settings-list">
      ${Be.map(t=>a.renderSpecSelect(t,r[t]))}
    </div>
  </details>`}function Oe(e,n,a){if(!n.include_display)return d;let r=n.id,t=n.device_config||{},u=String(t.accent_color||"steel_blue"),c=String(t.screensaver_style??"clock_face"),l=[String(t.wallpaper_source||"").trim(),String(t.screensaver_photo_source||"").trim()].filter(i=>!!i&&!e.photoKnownMetaCache.has(i));l.length>0&&e.ws.hass&&queueMicrotask(()=>{e.entity.resolvePhotoMetaByIds(l)});let _=F((i,g)=>e.t(i,g),ne).map(i=>({value:String(i.value),label:i.label})),y=F((i,g)=>e.t(i,g),ie).map(i=>({value:String(i.value),label:i.label}));return s`<details class="sub-collapsible">
    <summary>${e.t("groups.section_display")}</summary>
    <div class="card-content settings-list">
      ${V(e,n,"group_wallpaper")}
      ${a.renderLabeledSelect("wallpaper_cycle_minutes",t.wallpaper_cycle_minutes,_,"0",!0)}
      ${a.renderSpecSelect("wallpaper_scrim",t.wallpaper_scrim)}
      ${a.renderSpecSelect("screensaver_style",t.screensaver_style)}
      ${c==="clock_face"?a.renderSpecSelect("screensaver_clock_face",t.screensaver_clock_face):d}
      ${ye(e,n)}
      ${c==="photo_frame"?s`${V(e,n,"group_screensaver")}
            ${a.renderLabeledSelect("screensaver_cycle_minutes",t.screensaver_cycle_minutes,y,"5",!0)}
            ${x({label:e.tPrefLabel("screensaver_shuffle"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("screensaver_shuffle"),group:n.name}),disabled:!a.canWriteGroups,checked:!!t.screensaver_shuffle,onChange:i=>{e.groups.updateGroupBaseline(r,{screensaver_shuffle:i})}})}
            ${a.renderSpecSwitch("screensaver_photo_clock",t.screensaver_photo_clock)}`:d}
      ${c==="camera_view"?ve(e,n,a.caps):d}
      ${a.renderSpecSelect("accent_color",t.accent_color)}
      ${u==="custom"?fe(e,n):d}
      ${a.renderSpecSelect("glass_style",t.glass_style)}
      ${a.renderSpecSelect("va_visual_profile",t.va_visual_profile)}
    </div>
  </details>`}function Pe(e,n,a){if(!n.include_interface)return d;let r=n.id,t=n.device_config||{},u=e.state?.system_config?.remote_groups||[],c=[{value:"area_auto",label:e.t("groups.remote_match_area")},...u.map(p=>({value:`group:${p.id}`,label:e.t("groups.remote_group_prefix",{name:p.name})})),{value:"all",label:e.t("groups.remote_all_system")}],l=Array.isArray(t.dock_items)?t.dock_items.length:Q.length,_=Array.isArray(t.pinned_items)?t.pinned_items.length:0,y=typeof t.world_clocks=="string"?t.world_clocks.trim():"",i=y?y.split(";").filter(Boolean).length:0,g=Array.isArray(t.broadcast_speaker_entities)?t.broadcast_speaker_entities.length:0,m=Array.isArray(t.camera_visible_entities)?t.camera_visible_entities.length:0,h=t.home_screen_enabled!==!1,S=t.weather_background!==!1,T=t.activity_card!==!1,o=e.state?.system_config?.camera_entities||[],L=e.state?.system_config?.camera_configs||{},I=new Map((e.state?.catalog?.cameras||[]).map(p=>[p.id,p])),E=p=>String(L[p]?.label||"").trim()||oe(I.get(p)?.name,p),$=String(t.camera_pinned_entity||"").trim(),b=o.includes($)?$:"",w=b?E(b):"",G=e.entity.getPrefSpec("camera_default_view"),f=G?.options||[],k=typeof t.camera_default_view=="string"&&f.includes(t.camera_default_view)?t.camera_default_view:String(G?.default??f[0]??"grid"),A=k==="pinned"&&!b?"grid":k,U=[{descId:`grp-${r}-dock-desc`,label:e.t("card.app_dock"),description:l===1?e.t("groups.dock_baseline_desc_one"):e.t("groups.dock_baseline_desc_many",{count:C(l,e.hass,0)}),buttonLabel:e.t("groups.copy_dock"),keys:["dock_items"]},{descId:`grp-${r}-pinned-desc`,label:e.t("dialogs.pinned_label"),description:_===1?e.t("groups.pinned_baseline_desc_one"):e.t("groups.pinned_baseline_desc_many",{count:C(_,e.hass,0)}),buttonLabel:e.t("groups.copy_pinned"),keys:["pinned_items","pinned_page_titles"]},{descId:`grp-${r}-clocks-desc`,label:e.t("dialogs.world_clocks_label"),description:i===1?e.t("groups.clocks_baseline_desc_one"):e.t("groups.clocks_baseline_desc_many",{count:C(i,e.hass,0)}),buttonLabel:e.t("groups.copy_clocks"),keys:["world_clocks"]},{descId:`grp-${r}-speakers-desc`,label:e.t("dialogs.broadcast_speakers_label"),description:g===0?e.t("groups.speakers_baseline_desc_all"):g===1?e.t("groups.speakers_baseline_desc_one"):e.t("groups.speakers_baseline_desc_many",{count:C(g,e.hass,0)}),buttonLabel:e.t("groups.copy_speakers"),keys:["broadcast_speaker_entities"]},{descId:`grp-${r}-cameras-desc`,label:e.t("dialogs.app_cameras"),description:m===0?e.t("groups.cameras_baseline_desc_all"):m===1?e.t("groups.cameras_baseline_desc_one"):e.t("groups.cameras_baseline_desc_many",{count:C(m,e.hass,0)}),buttonLabel:e.t("groups.copy_cameras"),keys:["camera_visible_entities","camera_carousel_entities","camera_pinned_entity"]}];return s`<details class="sub-collapsible">
    <summary>${e.t("groups.section_interface")}</summary>
    <div class="card-content settings-list">
      <h4 class="subsection-title">${e.t("batch.sub_home_screen")}</h4>
      ${a.renderSpecSwitch("home_screen_enabled",t.home_screen_enabled)}
      ${a.renderSpecSelect("start_screen",t.start_screen,h?void 0:["home"])}
      ${h?a.renderSpecSelect("return_to_home_timeout",t.return_to_home_timeout):d}
      ${h?s`${a.renderSpecSwitch("home_show_time",t.home_show_time)}
            ${t.home_show_time!==!1?a.renderSpecSelect("home_clock_tap_action",t.home_clock_tap_action):d}
            ${a.renderSpecSwitch("home_show_date",t.home_show_date)}
            ${t.home_show_date!==!1?a.renderSpecSelect("home_date_tap_action",t.home_date_tap_action):d}
            ${a.renderSpecSwitch("home_show_weather",t.home_show_weather)}
            ${t.home_show_weather!==!1?a.renderSpecSelect("home_weather_tap_action",t.home_weather_tap_action):d}
            ${a.renderSpecSwitch("home_show_battery",t.home_show_battery)}
            ${a.renderSpecSwitch("wake_greeting",t.wake_greeting)}
            ${a.renderSpecSwitch("weather_background",t.weather_background)}`:d}
      ${a.renderSpecSwitch("weather_app_background",t.weather_app_background)}
      ${h&&S?s`${a.renderSpecSwitch("home_sun",t.home_sun)}
            ${a.renderSpecSwitch("home_moon",t.home_moon)}`:d}
      ${h?s`${x({label:e.tPrefLabel("activity_card"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("activity_card"),group:n.name}),disabled:!a.canWriteGroups,checked:T,onChange:p=>{e.groups.updateGroupBaseline(r,{activity_card:p})}})}
            ${T?a.renderPills("activity_sources",t.activity_sources,N,X,0):d}`:d}

      <h4 class="subsection-title">${e.t("batch.sub_clock_time")}</h4>
      ${a.renderSpecSelect("time_format",t.time_format)}
      ${a.renderSpecSelect("clock_face",t.clock_face)}
      ${Re.map(p=>a.renderSpecSwitch(p,t[p]))}

      <h4 class="subsection-title">${e.t("batch.sub_apps_launchers")}</h4>
      ${a.renderPills("home_categories",t.home_categories,j,ee,1)}
      ${a.renderPills("area_categories",t.area_categories,Y,Z,1)}
      ${a.renderSpecSelect("nav_bar_overflow",t.nav_bar_overflow)}
      ${a.renderPills("tools_items",t.tools_items,z,te,1)}
      ${a.renderPills("games_items",t.games_items,J,ae,1)}
      ${a.renderLabeledSelect("device_remote_group",t.device_remote_group,c,"area_auto")}

      <h4 class="subsection-title">${e.t("batch.sub_calendar")}</h4>
      ${a.renderSpecSelect("calendar_default_tab",t.calendar_default_tab)}
      ${a.renderSpecSelect("calendar_lookahead_days",t.calendar_lookahead_days)}
      ${a.renderSpecSelect("calendar_week_start",t.calendar_week_start)}

      <h4 class="subsection-title">${e.t("batch.sub_music")}</h4>
      ${xe.map(p=>a.renderSpecSelect(p,t[p]))}

      <h4 class="subsection-title">${e.t("batch.sub_cameras")}</h4>
      ${o.length>0?K({label:e.tPrefLabel("camera_pinned_entity"),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("camera_pinned_entity"),group:n.name}),disabled:!a.canWriteGroups,value:b,rawOptions:[{value:"",label:e.t("dialogs.camera_pinned_none")},...o.map(p=>({value:p,label:E(p)}))],onChange:p=>{e.groups.updateGroupBaseline(r,p?{camera_pinned_entity:p}:t.camera_default_view==="pinned"?{camera_pinned_entity:"",camera_default_view:"grid"}:{camera_pinned_entity:""})}}):d}
      ${K({label:e.tPrefLabel("camera_default_view",G?.label),ariaLabel:e.t("groups.for_group_aria",{label:e.tPrefLabel("camera_default_view",G?.label),group:n.name}),disabled:!a.canWriteGroups,value:A,rawOptions:f.map(p=>({value:p,disabled:p==="pinned"&&!b,label:p==="pinned"&&b?e.t("dialogs.camera_default_pinned_option",{camera:w}):e.tPrefOption("camera_default_view",p)})),onChange:p=>{e.groups.updateGroupBaseline(r,{camera_default_view:p})}})}
      ${Ae.map(p=>a.renderSpecSelect(p,t[p]))}

      <h4 class="subsection-title">${e.t("batch.sub_security")}</h4>
      ${a.renderLabeledSelect("security_pin_policy",String(t.security_pin_policy||"auto"),se((p,W)=>e.t(p,W)).map(p=>({value:p.value,label:e.tPrefOption("security_pin_policy",p.value)||p.label})),"auto")}
      ${a.renderSpecSelect("settings_access_policy",t.settings_access_policy)}

      ${a.hasLatterDevices?s`<h4 class="subsection-title">${e.t("batch.copy_lists_title")}</h4>
            ${U.map(p=>B({descId:p.descId,label:p.label,description:p.description,control:s`<button
                  type="button"
                  ?disabled=${!a.canWriteGroups}
                  @click=${()=>a.requestCopyKeys(p.keys,p.label)}
                  class="btn btn-secondary btn-compact"
                >
                  ${p.buttonLabel}
                </button>`}))}`:d}
    </div>
  </details>`}function Ge(e,n,a,r){let t=n.id,u=e.openGroupIds.has(t);return s`<details
    ?open=${u}
    @toggle=${c=>{if(c.target!==c.currentTarget)return;let l=c.currentTarget.open;e.openGroupIds.has(t)!==l&&(l?e.openGroupIds.add(t):e.openGroupIds.delete(t),e.host.requestUpdate())}}
    class="sub-collapsible"
  >
    <summary>${e.t("groups.baseline_settings")}</summary>
    ${u?(()=>{let c=_e(n,a),l=e.can("groups.write"),_=!!n.include_display,y=!!n.include_interface,i=e.groupCopySourceDrafts.get(t)||e.activeSubentryId||r[0]?.subentry_id||"",g={caps:c,canWriteGroups:l,hasLatterDevices:r.length>0,renderSpecSelect:(m,h,S)=>me(e,n,m,h,c,S),renderSpecSwitch:(m,h,S=!0)=>be(e,n,m,h,c,S),renderLabeledSelect:(m,h,S,T,o=!1)=>ge(e,n,m,h,S,T,o),renderPills:(m,h,S,T,o)=>he(e,n,m,h,S,T,o,c),requestCopyKeys:(m,h)=>Ee(e,n,a.length,i,r,m,h)};return s`<div class="card-content stack">
            <div class="settings-list">
              ${x({descId:`grp-${t}-include-display-desc`,label:e.t("groups.include_display"),description:e.t("groups.include_display_desc"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.include_display"),group:n.name}),disabled:!l,checked:_,onChange:m=>{e.groups.updateGroupScope(t,{include_display:m})}})}
              ${x({descId:`grp-${t}-include-interface-desc`,label:e.t("groups.include_interface"),description:e.t("groups.include_interface_desc"),ariaLabel:e.t("groups.for_group_aria",{label:e.t("groups.include_interface"),group:n.name}),disabled:!l,checked:y,onChange:m=>{e.groups.updateGroupScope(t,{include_interface:m})}})}
            </div>

            ${r.length?s`<div class="settings-list">
                  <h4 class="subsection-title">${e.t("groups.copy_from_device")}</h4>
                  ${B({descId:`grp-${t}-copy-source-desc`,label:e.t("groups.source_device"),description:e.t("groups.source_device_desc"),control:s`<select
                        aria-label=${e.t("groups.copy_into_aria",{name:n.name})}
                        ?disabled=${!l}
                        .value=${v(i)}
                        @change=${m=>{e.groupCopySourceDrafts.set(t,m.currentTarget.value),e.host.requestUpdate()}}
                      >
                        ${r.map(m=>s`<option value=${m.subentry_id} .selected=${v(m.subentry_id===i)}>
                              ${m.title}
                            </option>`)}
                      </select>
                      <button
                        type="button"
                        ?disabled=${!l}
                        @click=${()=>Ee(e,n,a.length,i,r)}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("groups.copy_settings")}
                      </button>`})}
                </div>`:d}

            ${De(e,n,g)}
            ${Oe(e,n,g)}
            ${Pe(e,n,g)}
          </div>`})():d}
  </details>`}function it(e){let n=e.state,r=(n?.system_devices||[]).filter(i=>i.kind!=="ble_tag"),t=n?.device_groups||[],u=n?.system_controls||[],c=new Map,l=[];for(let i of r){let g=i.device_group;if(!g||g==="custom")l.push(i);else{let m=c.get(g);m||(m=[],c.set(g,m)),m.push(i)}}let _=e.fieldErrors["new-group-name"]||"",y=e.can("groups.write");return s`<section id="view-system_sync">
    <div class="columns">
      <div class="column">
        ${P({id:"card-device-groups",title:e.t("groups.card_title"),subtitle:e.t("groups.card_subtitle"),headerActions:e.newGroupFormOpen?d:s`<button
                type="button"
                id="btn-open-create-group"
                ?disabled=${!y}
                @click=${()=>e.groups.toggleNewGroupForm(!0)}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("groups.create_group")}
              </button>`,contentClass:"stack",body:s`${e.newGroupFormOpen?s`<div id="create-group-form" class="list-block">
                  <div class="list-row-main">
                    <div class="stacked-field">
                      <label for="new-group-name">${e.t("groups.group_name")}</label>
                      <input
                        type="text"
                        id="new-group-name"
                        maxlength=${String(M.device_group_name_max_len)}
                        required
                        aria-invalid=${_?"true":d}
                        aria-describedby=${_?"new-group-name-error":d}
                        placeholder=${e.t("groups.group_name_placeholder")}
                        .value=${R(e.newGroupName)}
                        @input=${i=>{e.fieldErrors["new-group-name"]&&e.clearFieldError("new-group-name"),e.newGroupName=i.currentTarget.value}}
                      />
                      ${_?s`<span id="new-group-name-error" class="field-error-text">
                            ${_}
                          </span>`:d}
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
                      .value=${v(e.newGroupSourceSubentryId)}
                      @change=${i=>{e.newGroupSourceSubentryId=i.currentTarget.value}}
                    >
                      <option value="" .selected=${v(!e.newGroupSourceSubentryId)}>
                        ${e.t("groups.start_from_defaults")}
                      </option>
                      ${r.map(i=>s`<option
                            value=${i.subentry_id}
                            .selected=${v(i.subentry_id===e.newGroupSourceSubentryId)}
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
                </div>`:d}

            <div id="device-groups-list" class="stack">
              ${t.length?re(t,i=>i.id,i=>{let g=c.get(i.id)||[],m=le.has(i.id)||!!i.builtin,h=[i.description||"",g.length?e.t("groups.devices_list_meta",{names:g.map(o=>o.title).join(", ")}):e.t("groups.no_devices_assigned")].filter(Boolean),S=`group-box-${i.id}`,T=e.isHandoffTarget(S);return s`<div
                        id=${S}
                        class="area-presence-box${T?" handoff-active":""}"
                      >
                        <div class="area-box-head">
                          <div class="area-box-heading">
                            <h3 class="area-box-title">${i.name}</h3>
                            <span class="chip ${g.length?"chip-primary":""}">
                              ${g.length===1?e.t("groups.members_one"):e.t("groups.members_many",{count:C(g.length,e.hass,0)})}
                            </span>
                            ${i.include_display?s`<span class="chip">
                                  ${e.t("groups.scope_display_chip")}
                                </span>`:d}
                            ${i.include_interface?s`<span class="chip">
                                  ${e.t("groups.scope_interface_chip")}
                                </span>`:d}
                          </div>
                          <div class="area-box-actions">
                            ${g.length?s`<button
                                  type="button"
                                  aria-label=${e.t("groups.view_devices_aria",{name:i.name})}
                                  @click=${()=>e.openDevicesWithCategory(`group:${i.id}`)}
                                  class="btn btn-text btn-compact"
                                >
                                  ${e.t("groups.view_devices")}
                                </button>`:d}
                            ${m?s`<button
                                  type="button"
                                  id="btn-reset-group-${i.id}"
                                  ?disabled=${!y}
                                  aria-label=${e.t("groups.reset_preset_aria",{name:i.name})}
                                  @click=${()=>e.groups.requestResetDeviceGroup(i.id,i.name,g.length)}
                                  class="btn btn-text btn-compact"
                                >
                                  ${e.t("groups.reset_preset")}
                                </button>`:de(e.t("groups.delete_group_aria",{name:i.name}),()=>e.groups.requestDeleteDeviceGroup(i.id,i.name,g.length),!y)}
                          </div>
                        </div>

                        <div class="area-box-meta">${h.join(" \u2022 ")}</div>

                        ${Ge(e,i,g,r)}
                      </div>`}):s`<p class="empty-state">${e.t("groups.empty_groups")}</p>`}

              <div
                id="group-box-custom"
                class="area-presence-box${e.isHandoffTarget("group-box-custom")?" handoff-active":""}"
              >
                <div class="area-box-head">
                  <div class="area-box-heading">
                    <h3 class="area-box-title">${e.t("groups.custom_summary_title")}</h3>
                    <span class="chip ${l.length?"chip-primary":""}">
                      ${l.length===1?e.t("groups.members_one"):e.t("groups.members_many",{count:C(l.length,e.hass,0)})}
                    </span>
                  </div>
                  <div class="area-box-actions">
                    ${l.length>0?s`<button
                          type="button"
                          id="btn-view-custom-devices"
                          aria-label=${e.t("groups.view_devices_aria",{name:e.t("common.custom")})}
                          @click=${()=>e.openDevicesWithCategory("group:custom")}
                          class="btn btn-text btn-compact"
                        >
                          ${e.t("groups.view_devices")}
                        </button>`:d}
                  </div>
                </div>
                <div class="area-box-meta">${e.t("groups.custom_summary_desc")}</div>
              </div>
            </div>`})}
      </div>

      <div class="column">
        ${Te(e,t,r,u)}
      </div>
    </div>
  </section>`}export{it as renderSystemGroupsView};
