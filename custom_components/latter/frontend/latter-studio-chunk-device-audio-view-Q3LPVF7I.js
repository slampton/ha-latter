// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{p,r as j,t as C}from"./latter-studio-chunk-chunk-SXOGTIS3.js";import{b as v,c as U,d as $,e as D,g as P}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as t,d,i as S}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Sa as F,Ta as G,c as k,pa as H}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";function we(e){let s=e.state,c=s?.config||{},q=s?.capabilities||{},u=s?.live||{},_=e.can("devices.write"),f=e.entity.getPref("wake_word_mode"),W=f?String(f.value)==="disabled":!1,I=e.entity.getPref("wake_screen_on_assist"),L=e.entity.getSectionItems("voice"),J=L.filter(a=>{if(a.domain==="assist_satellite"||a.domain==="timer_list")return!1;let i=a.key||a.entity_id&&a.entity_id.split(".").pop()||"";return!(W&&(a.key==="wake_word"||a.key==="wake_word_n"||i.endsWith("_wake_word")||i.endsWith("_wake_word_n")))}),R=a=>a.trim().toLowerCase().replace(/[\s_-]+/g,"_"),M=new Set;for(let a of L){let i=a.key||a.entity_id&&a.entity_id.split(".").pop()||"";if(a.key==="wake_word"||a.key==="wake_word_n"||i.endsWith("_wake_word")||i.endsWith("_wake_word_n")){let n=String(a.state??"").trim(),o=n.toLowerCase();n&&o!=="no wake word"&&o!=="none"&&o!=="unknown"&&o!=="unavailable"&&M.add(R(n))}}let K=W?[]:H.flatMap(a=>{let i=e.entity.getPref(a.sensKey);if(!i)return[];let n=e.entity.getPref(a.cutoffKey),o=String(i.value??"slightly_sensitive"),de=i.options||[],x=e.tPrefLabel(a.sensKey,i.label),le=M.has(R(a.wakeWordName)),m=`cfg-${a.sensKey}`,V=[U({forId:m,label:x,labelHtml:t`<label for=${m} class="row-label row-label-inline">
              <span>${x}</span>
              ${le?t`<span class="chip chip-primary">${e.t("dev_audio.ww_active_chip")}</span>`:d}
            </label>`,control:t`<select
              id=${m}
              ?disabled=${!_}
              .value=${S(o)}
              @change=${l=>e.entity.stageDeviceSetting(a.sensKey,l.currentTarget.value,m)}
            >
              ${de.map(l=>t`<option value=${l} .selected=${S(l===o)}>
                  ${G(a.sensKey,l,e.tPrefOption(a.sensKey,l))}
                </option>`)}
            </select>`})];if(o==="custom"&&n){let l=n.min??77,oe=n.max??254,ce=n.step??1,A=Number(n.value),_e=Number.isFinite(A)?A:l,N=e.tPrefLabel(a.cutoffKey,n.label),z=`cfg-${a.cutoffKey}`;V.push(P({id:z,label:N,ariaLabel:N,description:e.t("dev_audio.ww_cutoff_desc"),disabled:!_,value:_e,min:l,max:oe,step:ce,formatValue:F,hass:e.hass,onCommit:re=>e.entity.stageDeviceSetting(a.cutoffKey,re,z)}))}return V}),O=e.entity.getPrefs(["alert_volume","volume_step_size","game_sound_effects"]),Q=a=>{if(a==="alert_volume")return e.t("dev_audio.alert_volume_desc");if(a==="volume_step_size")return e.t("dev_audio.local_volume_step_desc");if(a==="game_sound_effects")return e.t("dev_audio.game_sfx_desc")},E=e.entity.isDevicePrefManagedByGroup("wake_word_mode"),X=!!(c.ble_beacon_enabled??e.entity.getPref("ble_beacon_enabled")?.value)&&q.is_roaming_device!==!1,Y=Number(c.area_follow_dwell_s??10),y=String(c.ma_player_entity||"").trim(),B=String(u.resolved_ma_player||"").trim(),Z=String(u.ma_link_source||"").trim(),w=u.ma_link_matched===!1,ee=Z==="manual",g=s?.catalog?.ma_players,ae=!!((w||ee)&&(g&&g.length>0||B||y||w)),te=w?e.t("dev_audio.ma_player_unmatched_desc"):e.t("dev_audio.ma_player_manual_desc",{entity:B||y}),r=String(u.local_speaker||s?.speaker_volume?.entity_id||"").trim(),b=s?.catalog?.ma_speakers||[],T=b;if(r){let a=b.find(n=>n.id===r),i=b.filter(n=>n.id!==r);T=a?[a,...i]:[{id:r,name:r},...i]}let ne=String(c.default_speaker||"").trim()||r,ie=((s?.system_devices||[]).find(a=>a.subentry_id===e.activeSubentryId)||(s?.system_devices||[]).find(a=>a.is_current))?.is_online===!1,h=s?.speaker_volume?ie?{...s.speaker_volume,state:"unavailable"}:s.speaker_volume:null,se=!!h||O.length>0;return t`<section id="view-audio_voice">
    ${j(e)}

    <div class="columns">
      <div class="column">
        ${v({heading:t`<h2 class="card-title">${e.t("dev_audio.card_voice_wake")}</h2>`,headerActions:E?t`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:E})}
              </span>`:d,contentClass:"settings-list",body:t`${f?p(e,f,void 0,e.t("dev_audio.wake_word_mode_desc")):d}
            ${J.map(a=>C(e,a))}
            ${I?p(e,I,void 0,e.t("dev_audio.wake_screen_on_assist_desc")):d}
            ${X?t`${D({rowId:"row-sync-device-area",id:"cfg-sync_device_area",label:e.tPrefLabel("sync_device_area"),description:e.t("dev_audio.vfm_desc"),disabled:!_,checked:!!c.sync_device_area,onChange:a=>e.entity.stageDeviceSetting("sync_device_area",a,"cfg-sync_device_area")})}
                  ${c.sync_device_area?P({rowId:"row-area-follow-dwell",id:"cfg-area_follow_dwell_s",label:e.t("dev_audio.vfm_delay_label"),ariaLabel:e.t("dev_audio.vfm_delay_label"),description:e.t("dev_audio.vfm_delay_desc"),disabled:!_,value:Y,min:k.area_follow_dwell_min_s,max:k.area_follow_dwell_max_s,step:1,unit:"s",hass:e.hass,onCommit:a=>e.entity.stageDeviceSetting("area_follow_dwell_s",a||10,"cfg-area_follow_dwell_s")}):d}`:d}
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
          </h2>`,contentClass:"settings-list",body:t`${$({id:"cfg-default_speaker",label:e.t("dev_audio.default_speaker_label"),description:e.t("dev_audio.default_speaker_desc"),disabled:!_,value:ne,choices:T,includeEmptyOption:!r,emptyOptionLabel:e.t("dev_audio.default_speaker_area_auto"),onChange:a=>e.entity.stageDeviceSetting("default_speaker",a,"cfg-default_speaker")})}
            ${ae?$({rowId:"row-ma-player-entity",id:"cfg-ma_player_entity",label:e.t("dev_audio.ma_player_label"),description:te,descId:"desc-ma-player-entity",disabled:!_,value:y,choices:g,emptyOptionLabel:e.t("dev_audio.ma_player_auto"),onChange:a=>e.entity.stageDeviceSetting("ma_player_entity",a,"cfg-ma_player_entity")}):d}
            ${D({id:"cfg-area_handoff",label:e.tPrefLabel("area_handoff"),description:e.t("dev_audio.area_handoff_desc"),disabled:!_,checked:!!c.area_handoff,onChange:a=>e.entity.stageDeviceSetting("area_handoff",a,"cfg-area_handoff")})}`})}
        ${se?v({id:"card-device-sound",heading:t`<h2 class="card-title">
                ${e.t("dev_audio.card_device_sound")}
              </h2>`,contentClass:"settings-list",body:t`${h?C(e,h,e.t("dev_audio.speaker_volume_desc")):d}
                ${O.map(a=>p(e,a,void 0,Q(a.key)))}`}):d}
      </div>
    </div>
  </section>`}export{we as renderDeviceAudioView};
