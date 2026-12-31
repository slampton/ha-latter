// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{p,r as j,t as P}from"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{b as v,c as U,d as $,e as D,g as C}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import"./latter-studio-chunk-chunk-QZFC6OT2.js";import"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as t,d,i as S}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ta as F,Ua as G,c as b,qa as H}from"./latter-studio-chunk-chunk-PO635SOY.js";function ye(e){let s=e.state,c=s?.config||{},q=s?.capabilities||{},u=s?.live||{},_=e.can("devices.write"),f=e.entity.getPref("wake_word_mode"),W=f?String(f.value)==="Disabled":!1,I=e.entity.getPref("wake_screen_on_assist"),L=e.entity.getSectionItems("voice"),J=L.filter(a=>{if(a.domain==="assist_satellite"||a.domain==="timer_list")return!1;let n=a.key||a.entity_id&&a.entity_id.split(".").pop()||"";return!(W&&(a.key==="wake_word"||a.key==="wake_word_n"||n.endsWith("_wake_word")||n.endsWith("_wake_word_n")))}),R=a=>a.trim().toLowerCase().replace(/[\s_-]+/g,"_"),M=new Set;for(let a of L){let n=a.key||a.entity_id&&a.entity_id.split(".").pop()||"";if(a.key==="wake_word"||a.key==="wake_word_n"||n.endsWith("_wake_word")||n.endsWith("_wake_word_n")){let i=String(a.state??"").trim(),l=i.toLowerCase();i&&l!=="no wake word"&&l!=="none"&&l!=="unknown"&&l!=="unavailable"&&M.add(R(i))}}let K=W?[]:H.flatMap(a=>{let n=e.entity.getPref(a.sensKey);if(!n)return[];let i=e.entity.getPref(a.cutoffKey),l=String(n.value??"Slightly sensitive"),de=n.options||[],B=e.tPrefLabel(a.sensKey,n.label),oe=M.has(R(a.wakeWordName)),m=`cfg-${a.sensKey}`,V=[U({forId:m,label:B,labelHtml:t`<label for=${m} class="row-label row-label-inline">
              <span>${B}</span>
              ${oe?t`<span class="chip chip-primary">${e.t("dev_audio.ww_active_chip")}</span>`:d}
            </label>`,control:t`<select
              id=${m}
              ?disabled=${!_}
              .value=${S(l)}
              @change=${o=>e.entity.stageDeviceSetting(a.sensKey,o.currentTarget.value,m)}
            >
              ${de.map(o=>t`<option value=${o} .selected=${S(o===l)}>
                  ${G(a.sensKey,o,e.tPrefOption(a.sensKey,o))}
                </option>`)}
            </select>`})];if(l==="Custom"&&i){let o=i.min??77,le=i.max??254,ce=i.step??1,A=Number(i.value),_e=Number.isFinite(A)?A:o,N=e.tPrefLabel(a.cutoffKey,i.label),z=`cfg-${a.cutoffKey}`;V.push(C({id:z,label:N,ariaLabel:N,description:e.t("dev_audio.ww_cutoff_desc"),disabled:!_,value:_e,min:o,max:le,step:ce,formatValue:F,hass:e.hass,onCommit:re=>e.entity.stageDeviceSetting(a.cutoffKey,re,z)}))}return V}),O=e.entity.getPrefs(["alert_volume","volume_step_size","game_sound_effects"]),Q=a=>{if(a==="alert_volume")return e.t("dev_audio.alert_volume_desc");if(a==="volume_step_size")return e.t("dev_audio.local_volume_step_desc");if(a==="game_sound_effects")return e.t("dev_audio.game_sfx_desc")},T=e.entity.isDevicePrefManagedByGroup("wake_word_mode"),X=!!c.native_ble_tracking&&q.is_roaming_device!==!1,Y=Number(c.area_follow_dwell_s??10),y=String(c.ma_player_entity||"").trim(),E=String(u.resolved_ma_player||"").trim(),Z=String(u.ma_link_source||"").trim(),w=u.ma_link_matched===!1,ee=Z==="manual",g=s?.catalog?.ma_players,ae=!!((w||ee)&&(g&&g.length>0||E||y||w)),te=w?e.t("dev_audio.ma_player_unmatched_desc"):e.t("dev_audio.ma_player_manual_desc",{entity:E||y}),r=String(u.local_speaker||s?.speaker_volume?.entity_id||"").trim(),h=s?.catalog?.ma_speakers||[],x=h;if(r){let a=h.find(i=>i.id===r),n=h.filter(i=>i.id!==r);x=a?[a,...n]:[{id:r,name:r},...n]}let ie=String(c.default_speaker||"").trim()||r,ne=((s?.system_devices||[]).find(a=>a.subentry_id===e.activeSubentryId)||(s?.system_devices||[]).find(a=>a.is_current))?.is_online===!1,k=s?.speaker_volume?ne?{...s.speaker_volume,state:"unavailable"}:s.speaker_volume:null,se=!!k||O.length>0;return t`<section id="view-audio_voice">
    ${j(e)}

    <div class="columns">
      <div class="column">
        ${v({heading:t`<h2 class="card-title">${e.t("dev_audio.card_voice_wake")}</h2>`,headerActions:T?t`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:T})}
              </span>`:d,contentClass:"settings-list",body:t`${f?p(e,f,void 0,e.t("dev_audio.wake_word_mode_desc")):d}
            ${J.map(a=>P(e,a))}
            ${I?p(e,I,void 0,e.t("dev_audio.wake_screen_on_assist_desc")):d}
            ${X?t`${D({rowId:"row-sync-device-area",id:"cfg-sync_device_area",label:e.tPrefLabel("sync_device_area"),description:e.t("dev_audio.vfm_desc"),disabled:!_,checked:!!c.sync_device_area,onChange:a=>e.entity.stageDeviceSetting("sync_device_area",a,"cfg-sync_device_area")})}
                  ${c.sync_device_area?C({rowId:"row-area-follow-dwell",id:"cfg-area_follow_dwell_s",label:e.t("dev_audio.vfm_delay_label"),ariaLabel:e.t("dev_audio.vfm_delay_label"),description:e.t("dev_audio.vfm_delay_desc"),disabled:!_,value:Y,min:b.area_follow_dwell_min_s,max:b.area_follow_dwell_max_s,step:1,unit:"s",hass:e.hass,onCommit:a=>e.entity.stageDeviceSetting("area_follow_dwell_s",a||10,"cfg-area_follow_dwell_s")}):d}`:d}
            ${K.length?t`<details class="sub-collapsible">
                  <summary>${e.t("dev_audio.ww_sensitivity_summary")}</summary>
                  <div class="card-content settings-list">
                    <p class="help-text">${e.t("dev_audio.ww_sensitivity_hint")}</p>
                    ${K}
                  </div>
                </details>`:d}`})}
      </div>

      <div class="column">
        ${v({id:"card-music-playback",handoffActive:e.isHandoffTarget("card-music-playback"),heading:t`<h2 class="card-title">
            ${e.t("dev_audio.card_music_playback")}
          </h2>`,contentClass:"settings-list",body:t`${$({id:"cfg-default_speaker",label:e.t("dev_audio.default_speaker_label"),description:e.t("dev_audio.default_speaker_desc"),disabled:!_,value:ie,choices:x,includeEmptyOption:!r,emptyOptionLabel:e.t("dev_audio.default_speaker_area_auto"),onChange:a=>e.entity.stageDeviceSetting("default_speaker",a,"cfg-default_speaker")})}
            ${ae?$({rowId:"row-ma-player-entity",id:"cfg-ma_player_entity",label:e.t("dev_audio.ma_player_label"),description:te,descId:"desc-ma-player-entity",disabled:!_,value:y,choices:g,emptyOptionLabel:e.t("dev_audio.ma_player_auto"),onChange:a=>e.entity.stageDeviceSetting("ma_player_entity",a,"cfg-ma_player_entity")}):d}
            ${D({id:"cfg-area_handoff",label:e.tPrefLabel("area_handoff"),description:e.t("dev_audio.area_handoff_desc"),disabled:!_,checked:!!c.area_handoff,onChange:a=>e.entity.stageDeviceSetting("area_handoff",a,"cfg-area_handoff")})}`})}
        ${se?v({id:"card-device-sound",heading:t`<h2 class="card-title">
                ${e.t("dev_audio.card_device_sound")}
              </h2>`,contentClass:"settings-list",body:t`${k?P(e,k,e.t("dev_audio.speaker_volume_desc")):d}
                ${O.map(a=>p(e,a,void 0,Q(a.key)))}`}):d}
      </div>
    </div>
  </section>`}export{ye as renderDeviceAudioView};
