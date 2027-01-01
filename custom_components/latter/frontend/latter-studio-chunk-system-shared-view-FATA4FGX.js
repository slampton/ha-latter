// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as E,b as Z}from"./latter-studio-chunk-chunk-PFN67JDM.js";import{m as M,o as N}from"./latter-studio-chunk-chunk-SXOGTIS3.js";import{b as v,c as w,d as G}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import{o as h}from"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as t,d as m,i as y,j as O,o as R,p as V,q as A}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as k,Ha as H,Ka as B,b as x,c as P}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var J="M12,1L3,5V11C3,16.55 6.84,21.74 12,23C17.16,21.74 21,16.55 21,11V5L12,1M12,7C13.4,7 14.8,8.1 14.8,9.5V11C15.4,11 16,11.6 16,12.3V15.8C16,16.4 15.4,17 14.7,17H9.2C8.6,17 8,16.4 8,15.7V12.2C8,11.6 8.6,11 9.2,11V9.5C9.2,8.1 10.6,7 12,7M12,8.2C11.2,8.2 10.5,8.7 10.5,9.5V11H13.5V9.5C13.5,8.7 12.8,8.2 12,8.2Z",Q="M15,13V5A3,3 0 0,0 9,5V13A5,5 0 1,0 15,13M12,4A1,1 0 0,1 13,5V8H11V5A1,1 0 0,1 12,4Z",Y="M12,17A2,2 0 0,0 14,15C14,13.89 13.1,13 12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17M18,8A2,2 0 0,1 20,10V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V10C4,8.89 4.9,8 6,8H7V6A5,5 0 0,1 12,1A5,5 0 0,1 17,6V8H18M12,3A3,3 0 0,0 9,6V8H15V6A3,3 0 0,0 12,3Z",ee="M19,20H17V11H7V20H5V9L12,5L19,9V20M8,12H16V14H8V12M8,15H16V17H8V15M16,18V20H8V18H16Z",ae="M12,2A10,10 0 0,1 22,12A10,10 0 0,1 12,22A10,10 0 0,1 2,12A10,10 0 0,1 12,2M12,4A8,8 0 0,0 4,12C4,13.38 4.35,14.68 4.97,15.81L18.81,7.82C17.34,5.53 14.84,4 12,4M19.56,9.5L5.72,17.5C7.19,19.62 9.45,21 12,21A8,8 0 0,0 20,13C20,11.75 19.84,10.58 19.56,9.5M12,11A2,2 0 0,1 14,13A2,2 0 0,1 12,15A2,2 0 0,1 10,13A2,2 0 0,1 12,11Z",te="M12,8H4A2,2 0 0,0 2,10V14A2,2 0 0,0 4,16H5V20A1,1 0 0,0 6,21H8A1,1 0 0,0 9,20V16H12L17,20V4L12,8M21.5,12C21.5,13.71 20.54,15.26 19,16V8C20.53,8.75 21.5,10.3 21.5,12Z",D="M20,2H4A2,2 0 0,0 2,4V22L6,18H20A2,2 0 0,0 22,16V4A2,2 0 0,0 20,2M6,9H18V11H6M14,14H6V12H14M18,8H6V6H18";function K(e,b){let d=new Map;return e.map(o=>{let g=o?`${b}:${o}`:`${b}:__empty__`,f=(d.get(g)||0)+1;return d.set(g,f),f===1?g:`${g}#${f}`})}function C(e,b){let d=String(b||"").trim();if(!(!d||!e))return e.find(o=>o.id===d)}function j(e,b){switch(b){case"scene":return e.t("shared.area_domain_scene");case"light":return e.t("shared.area_domain_light");case"cover":return e.t("shared.area_domain_cover");case"fan":return e.t("shared.area_domain_fan");case"switch":case"input_boolean":return e.t("shared.area_domain_switch");case"climate":return e.t("shared.area_domain_climate");case"media_player":return e.t("shared.area_domain_media_player");default:return b}}function de(e){let b=e.state,d=b?.system_config,o=b?.catalog||{},g=d?.camera_entities||[],f=d?.calendar_entities||[],I=(d?.custom_colors||[]).filter(a=>B(a.hex)),q=d?.doorbell_noise_reduction||"strong",c=e.can("system.write"),z=[{value:"strong",label:e.t("shared.filter_strong")},{value:"light",label:e.t("shared.filter_light")},{value:"off",label:e.t("shared.filter_off")}],F=[{key:"weather_entity",label:e.t("shared.weather_label"),choices:o.weathers}],W={key:"broadcast_speakers",title:e.t("shared.broadcast_speakers"),addLabel:e.t("shared.add_speaker"),emptyPlaceholder:e.t("shared.choose_speaker"),selectAriaLabel:e.t("shared.speaker_aria"),removeAriaLabel:e.t("shared.remove_speaker"),icon:te,maxItems:h.broadcast_speakers,items:d?.broadcast_speakers||[],choices:o.ma_speakers},X=[{key:"alarm_entities",title:e.t("shared.security_alarms"),addLabel:e.t("shared.add_alarm"),emptyPlaceholder:e.t("shared.choose_alarm"),selectAriaLabel:e.t("shared.alarm_aria"),removeAriaLabel:e.t("shared.remove_alarm"),icon:J,maxItems:h.alarm_entities,items:d?.alarm_entities||[],choices:o.alarms},{key:"thermostat_entities",title:e.t("shared.thermostat_zones"),addLabel:e.t("shared.add_zone"),emptyPlaceholder:e.t("shared.choose_thermostat"),selectAriaLabel:e.t("shared.thermostat_aria"),removeAriaLabel:e.t("shared.remove_thermostat"),icon:Q,maxItems:h.thermostat_entities,items:d?.thermostat_entities||[],choices:o.climates},{key:"lock_entities",title:e.t("shared.door_locks"),addLabel:e.t("shared.add_lock"),emptyPlaceholder:e.t("shared.choose_lock"),selectAriaLabel:e.t("shared.lock_aria"),removeAriaLabel:e.t("shared.remove_lock"),icon:Y,maxItems:h.lock_entities,items:d?.lock_entities||[],choices:o.locks},{key:"garage_entities",title:e.t("shared.garage_doors"),addLabel:e.t("shared.add_garage"),emptyPlaceholder:e.t("shared.choose_garage"),selectAriaLabel:e.t("shared.garage_aria"),removeAriaLabel:e.t("shared.remove_garage"),icon:ee,maxItems:h.garage_entities,items:d?.garage_entities||[],choices:o.garages},{key:"vacuum_entities",title:e.t("shared.robot_vacuums"),addLabel:e.t("shared.add_vacuum"),emptyPlaceholder:e.t("shared.choose_vacuum"),selectAriaLabel:e.t("shared.vacuum_aria"),removeAriaLabel:e.t("shared.remove_vacuum"),icon:ae,maxItems:h.vacuum_entities,items:d?.vacuum_entities||[],choices:o.vacuums}],U=a=>{let r=a.items.filter(l=>!!String(l||"").trim()).length;return t`<div id="hub-domain-${a.key}" class="hub-domain-box">
      <div class="hub-domain-head">
        <span class="hub-domain-title">
          ${V(a.icon)}
          <span>${a.title}</span>
          ${r>0?t`<span class="chip chip-primary">
                ${k(r,e.hass,0)}
              </span>`:t`<span class="hub-domain-empty">
                ${e.t("common.none_configured")}
              </span>`}
        </span>
        <button
          type="button"
          ?disabled=${!c||a.items.length>=a.maxItems}
          @click=${()=>e.entity.addStringListRow(a.key,"",a.maxItems)}
          class="btn btn-secondary btn-compact"
        >
          ${a.addLabel}
        </button>
      </div>
      ${a.items.length?(()=>{let l=K(a.items,"ent");return M({id:`hub-list-${a.key}`,ariaLabel:a.title,items:a.items,overlay:e.localeOverlay,getKey:(n,s)=>l[s]??`ent:${s}`,getLabel:(n,s)=>C(a.choices,n)?.name||n||`${a.selectAriaLabel} ${s+1}`,canMoveItem:()=>c,onReorder:(n,s)=>e.entity.reorderStringListRows(a.key,n,s),renderContent:(n,s)=>{let p=C(a.choices,n);return t`<div class="hub-slot-row">
                  <select
                    aria-label=${a.selectAriaLabel}
                    ?disabled=${!c}
                    .value=${y(n)}
                    @change=${u=>e.entity.updateStringListRow(a.key,s,u.currentTarget.value)}
                  >
                    ${R(a.choices,n,a.emptyPlaceholder)}
                  </select>
                  ${p?.area_name?t`<span class="hub-slot-meta">
                        <span class="chip">${p.area_name}</span>
                      </span>`:m}
                </div>`},renderActions:(n,s)=>A(a.removeAriaLabel,()=>e.entity.removeStringListRow(a.key,s),!c)})})():m}
    </div>`};return t`<section id="view-shared_entities">
    <div class="columns">
      <div class="column">
        ${v({id:"card-whole-home",handoffActive:e.isHandoffTarget("card-whole-home"),title:e.t("card.home_hub_weather"),subtitle:e.t("shared.home_hub_subtitle"),contentClass:"stack",body:t`<div class="settings-list">
              ${F.map(a=>{let r=String(d?.[a.key]||""),l=`cfg-${a.key}`;return w({label:a.label,forId:l,control:t`<select
                    id=${l}
                    ?disabled=${!c}
                    .value=${y(r)}
                    @change=${n=>e.entity.stageSystemSetting(a.key,n.currentTarget.value,l)}
                  >
                    ${R(a.choices,r,e.t("common.none_option"))}
                  </select>`})})}
            </div>

            ${X.map(U)}`})}

        ${v({id:"card-voice-broadcasts",handoffActive:e.isHandoffTarget("card-voice-broadcasts"),title:e.t("card.voice_broadcasts"),subtitle:e.t("shared.voice_broadcasts_subtitle"),contentClass:"stack",body:t`<div class="settings-list">
              ${(()=>{let a=String(d?.tts_entity||"");return w({label:e.t("shared.tts_engine_label"),description:e.t("shared.tts_engine_desc"),forId:"cfg-tts_entity",control:t`<select
                    id="cfg-tts_entity"
                    ?disabled=${!c}
                    .value=${y(a)}
                    @change=${r=>e.entity.stageSystemSetting("tts_entity",r.currentTarget.value,"cfg-tts_entity")}
                  >
                    ${R(o.tts_engines,a,e.t("shared.tts_engine_auto"))}
                  </select>`})})()}
            </div>

            ${U(W)}

            ${(()=>{let a=d?.broadcast_phrases||[],r=a.filter(l=>!!String(l||"").trim()).length;return t`<div id="hub-domain-broadcast_phrases" class="hub-domain-box">
                <div class="hub-domain-head">
                  <span class="hub-domain-title">
                    ${V(D)}
                    <span>${e.t("shared.broadcast_phrases")}</span>
                    ${r>0?t`<span class="chip chip-primary">
                          ${k(r,e.hass,0)}
                        </span>`:t`<span class="hub-domain-empty">
                          ${e.t("common.none_configured")}
                        </span>`}
                  </span>
                  <button
                    type="button"
                    ?disabled=${!c||a.length>=h.broadcast_phrases}
                    @click=${()=>e.entity.addStringListRow("broadcast_phrases","",h.broadcast_phrases)}
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("shared.add_phrase")}
                  </button>
                </div>
                ${a.length?(()=>{let l=K(a,"phrase");return M({id:"hub-list-broadcast_phrases",ariaLabel:e.t("shared.broadcast_phrases"),items:a,overlay:e.localeOverlay,getKey:(n,s)=>l[s]??`phrase:${s}`,getLabel:(n,s)=>n||`${e.t("shared.phrase_aria")} ${s+1}`,canMoveItem:()=>c,onReorder:(n,s)=>e.entity.reorderStringListRows("broadcast_phrases",n,s),renderContent:(n,s)=>t`<div class="hub-slot-row">
                          <input
                            type="text"
                            ?disabled=${!c}
                            maxlength=${String(x.broadcast_phrase_max_bytes)}
                            aria-label=${`${e.t("shared.phrase_aria")} ${s+1}`}
                            placeholder=${e.t("shared.phrase_placeholder")}
                            .value=${O(n)}
                            @change=${p=>e.entity.updateStringListRow("broadcast_phrases",s,p.currentTarget.value)}
                          />
                        </div>`,renderActions:(n,s)=>A(e.t("shared.remove_phrase"),()=>e.entity.removeStringListRow("broadcast_phrases",s),!c)})})():m}
              </div>`})()}`})}

        ${v({id:"card-calendars",handoffActive:e.isHandoffTarget("card-calendars"),title:e.t("card.calendars"),subtitle:e.t("shared.calendars_subtitle"),headerActions:t`<button
            type="button"
            ?disabled=${!c||f.length>=h.calendar_entities}
            @click=${()=>e.entity.addStringListRow("calendar_entities","",h.calendar_entities)}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("shared.add_calendar")}
          </button>`,body:N({id:"calendars-list",items:f,choices:o.calendars,disabled:!c,emptyOptionLabel:e.t("shared.choose_calendar"),emptyStateText:e.t("shared.empty_calendars"),selectAriaLabel:e.t("shared.calendar_aria"),removeAriaLabel:e.t("shared.remove_calendar"),onReorder:(a,r)=>e.entity.reorderStringListRows("calendar_entities",a,r),onChange:(a,r)=>e.entity.updateStringListRow("calendar_entities",a,r),onRemove:a=>e.entity.removeStringListRow("calendar_entities",a)})})}
      </div>

      <div class="column">
        ${v({id:"card-cameras-doorbell",handoffActive:e.isHandoffTarget("card-cameras-doorbell"),title:e.t("card.cameras_doorbell"),subtitle:e.t("shared.cameras_subtitle"),headerActions:t`<button
            type="button"
            ?disabled=${!c||g.length>=h.camera_entities}
            @click=${()=>e.entity.addStringListRow("camera_entities","",h.camera_entities)}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("shared.add_camera")}
          </button>`,contentClass:"stack",body:t`<div class="settings-list">
              ${G({id:"cfg-doorbell_noise_reduction",label:e.t("shared.doorbell_filter_label"),description:e.t("shared.doorbell_filter_desc"),disabled:!c,value:q,rawOptions:z,onChange:a=>e.entity.stageSystemSetting("doorbell_noise_reduction",a,"cfg-doorbell_noise_reduction")})}
            </div>

            ${N({id:"cameras-list",items:g,choices:o.cameras,disabled:!c,emptyOptionLabel:e.t("shared.choose_camera"),emptyStateText:e.t("shared.empty_cameras"),selectAriaLabel:e.t("shared.camera_aria"),removeAriaLabel:e.t("shared.remove_camera"),stacked:!0,slotLabel:a=>a===0?e.t("shared.camera_slot_primary"):e.t("shared.camera_slot_n",{index:a+1}),slotMeta:(a,r)=>{let l=E(e,a),n=l.meta,s=[];l.label&&s.push(t`<span class="chip chip-primary">
                      ${e.t("shared.cam_cap_label",{label:l.label})}
                    </span>`);let p=String(n?.stream_kind||"").trim().toLowerCase();if(p==="rtsp"?s.push(t`<span class="chip">${e.t("shared.cam_cap_rtsp")}</span>`):p==="mjpeg"?s.push(t`<span class="chip">${e.t("shared.cam_cap_mjpeg")}</span>`):p==="snapshot"&&s.push(t`<span class="chip">${e.t("shared.cam_cap_snapshot")}</span>`),n?.is_doorbell&&s.push(t`<span class="chip chip-primary">${e.t("shared.cam_cap_doorbell")}</span>`),l.showListen&&s.push(t`<span class="chip">${e.t("shared.cam_cap_listen")}</span>`),l.showTalk&&s.push(t`<span class="chip">${e.t("shared.cam_cap_talk")}</span>`),l.showReply&&s.push(t`<span class="chip">${e.t("shared.cam_cap_reply")}</span>`),l.unlockEntity){let T=C(o.locks,l.unlockEntity)||C(o.garages,l.unlockEntity),S=H(T?.name,l.unlockEntity);s.push(t`<span class="chip">
                      ${e.t("shared.cam_cap_unlock",{entity:S})}
                    </span>`)}let u=r===0?t`<span class="help-text">${e.t("shared.camera_primary_hint")}</span>`:m;return s.length===0&&u===m?m:t`${s.length>0?t`<span class="hub-slot-meta">${s}</span>`:m}${u}`},extraActions:a=>{let r=a?E(e,a):null,l=a?C(o.cameras,a):void 0,n=r?.label||H(l?.name,a);return t`<button
                    type="button"
                    ?disabled=${!a||!c}
                    aria-label=${n?e.t("action.configure_item",{item:n}):m}
                    @click=${()=>Z(e,a)}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("action.configure")}
                  </button>
                  <button
                    type="button"
                    ?disabled=${!a}
                    aria-label=${n?e.t("shared.preview_camera_aria",{camera:n}):m}
                    @click=${()=>{e.entity.previewCamera(a)}}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("shared.preview")}
                  </button>`},onReorder:(a,r)=>e.entity.reorderStringListRows("camera_entities",a,r),onChange:(a,r)=>e.entity.updateStringListRow("camera_entities",a,r),onRemove:a=>e.entity.removeStringListRow("camera_entities",a)})}

            ${(()=>{let a=d?.doorbell_reply_phrases||[],r=a.filter(l=>!!String(l||"").trim()).length;return t`<div id="hub-domain-doorbell_reply_phrases" class="hub-domain-box">
                <div class="hub-domain-head">
                  <span class="hub-domain-title">
                    ${V(D)}
                    <span>${e.t("shared.doorbell_reply_phrases")}</span>
                    ${r>0?t`<span class="chip chip-primary">
                          ${k(r,e.hass,0)}
                        </span>`:t`<span class="hub-domain-empty">
                          ${e.t("common.none_configured")}
                        </span>`}
                  </span>
                  <button
                    type="button"
                    ?disabled=${!c||a.length>=h.doorbell_reply_phrases}
                    @click=${()=>e.entity.addStringListRow("doorbell_reply_phrases","",h.doorbell_reply_phrases)}
                    class="btn btn-secondary btn-compact"
                  >
                    ${e.t("shared.add_phrase")}
                  </button>
                </div>
                ${a.length?(()=>{let l=K(a,"reply");return M({id:"hub-list-doorbell_reply_phrases",ariaLabel:e.t("shared.doorbell_reply_phrases"),items:a,overlay:e.localeOverlay,getKey:(n,s)=>l[s]??`reply:${s}`,getLabel:(n,s)=>n||`${e.t("shared.doorbell_reply_aria")} ${s+1}`,canMoveItem:()=>c,onReorder:(n,s)=>e.entity.reorderStringListRows("doorbell_reply_phrases",n,s),renderContent:(n,s)=>t`<div class="hub-slot-row">
                          <input
                            type="text"
                            ?disabled=${!c}
                            maxlength=${String(x.doorbell_reply_phrase_max_bytes)}
                            aria-label=${`${e.t("shared.doorbell_reply_aria")} ${s+1}`}
                            placeholder=${e.t("shared.doorbell_reply_placeholder")}
                            .value=${O(n)}
                            @change=${p=>e.entity.updateStringListRow("doorbell_reply_phrases",s,p.currentTarget.value)}
                          />
                        </div>`,renderActions:(n,s)=>A(e.t("shared.remove_doorbell_phrase"),()=>e.entity.removeStringListRow("doorbell_reply_phrases",s),!c)})})():m}
              </div>`})()}

            ${e.cameraPreviewUrl?(()=>{let a=e.activeCameraPreviewEntity,r=a?E(e,a):null,l=a?C(o.cameras,a):void 0,n=r?.label||H(l?.name,a);return t`<div id="cam-preview-box" class="cam-preview">
                    <div class="input-action-row">
                      <span class="field-label">
                        ${e.t("shared.preview_heading",{entity:n})}
                      </span>
                      <button
                        type="button"
                        @click=${()=>{e.entity.previewCamera(a,!0)}}
                        class="btn btn-secondary btn-compact"
                      >
                        ${e.t("action.refresh")}
                      </button>
                      <button
                        type="button"
                        @click=${()=>e.entity.closeCameraPreview()}
                        class="btn btn-text btn-compact"
                      >
                        ${e.t("action.close")}
                      </button>
                    </div>
                    <img
                      id="cam-preview-img"
                      src=${e.cameraPreviewUrl}
                      alt=${e.t("shared.camera_preview_alt")}
                    />
                  </div>`})():m}`,footerActions:t`<button
            type="button"
            id="btn-shared-test-door-speaker"
            @click=${()=>e.openSystemSection("system_tools","card-doorbell-intercom-audio")}
            class="btn btn-text"
          >
            ${e.t("shared.test_door_speaker_link")}
          </button>`})}

        ${(()=>{let a=d?.area_pinned_entities||{},r=o.area_entities||{},l=(o.areas||[]).filter(i=>{let _=r[i.id],$=a[i.id];return _&&_.length>0||$&&$.length>0}),n=l.some(i=>i.id===e.selectedPinnedAreaId)?e.selectedPinnedAreaId:l[0]?.id||"",s=n?r[n]||[]:[],p=new Map(s.map(i=>[i.id,i])),u=n?a[n]||[]:[],T=new Set(u),S=s.filter(i=>!T.has(i.id)),L=S.some(i=>i.id===e.pendingPinnedAreaEntityId)?e.pendingPinnedAreaEntityId:"";return v({id:"card-area-pinned",handoffActive:e.isHandoffTarget("card-area-pinned"),title:e.t("card.area_pinned"),subtitle:e.t("shared.area_pinned_subtitle"),contentClass:"stack",body:l.length?t`<div class="settings-list">
                    ${w({label:e.t("shared.area_pinned_area_label"),forId:"sys-area-pinned-select",control:t`<select
                        id="sys-area-pinned-select"
                        aria-label=${e.t("shared.area_pinned_select_aria")}
                        .value=${y(n)}
                        @change=${i=>{e.selectedPinnedAreaId=i.currentTarget.value,e.pendingPinnedAreaEntityId="",e.host.requestUpdate()}}
                      >
                        ${l.map(i=>{let _=(a[i.id]||[]).length,$=_>0?e.t("shared.area_pinned_count",{name:i.name,count:k(_,e.hass,0)}):i.name;return t`<option
                            value=${i.id}
                            .selected=${y(i.id===n)}
                          >
                            ${$}
                          </option>`})}
                      </select>`})}
                  </div>
                  ${u.length?M({id:"sys-area-pinned-list",ariaLabel:e.t("card.area_pinned"),items:u,overlay:e.localeOverlay,getKey:i=>`area-pin:${n}:${i}`,getLabel:i=>p.get(i)?.name||i,canMoveItem:()=>c,onReorder:(i,_)=>e.entity.reorderAreaPinnedEntities(n,i,_),renderContent:i=>{let _=p.get(i),$=_?.domain||i.split(".",1)[0]||"";return t`<div class="hub-slot-row">
                            <span>${_?.name||i}</span>
                            ${$?t`<span class="hub-slot-meta">
                                  <span class="chip">${j(e,$)}</span>
                                </span>`:m}
                          </div>`},renderActions:(i,_)=>A(e.t("shared.area_pinned_remove_aria",{name:p.get(i)?.name||i}),()=>e.entity.removeAreaPinnedEntity(n,_),!c)}):t`<p class="empty-state">${e.t("shared.area_pinned_empty")}</p>`}
                  ${S.length>0&&u.length<P.area_pinned_entities_max?t`<div class="input-action-row">
                        <select
                          id="sys-area-pinned-add"
                          ?disabled=${!c}
                          aria-label=${e.t("shared.area_pinned_add_aria")}
                          .value=${y(L)}
                          @change=${i=>{e.pendingPinnedAreaEntityId=i.currentTarget.value,e.host.requestUpdate()}}
                        >
                          <option value="" .selected=${y(L==="")}>
                            ${e.t("shared.area_pinned_add_placeholder")}
                          </option>
                          ${S.map(i=>t`<option
                              value=${i.id}
                              .selected=${y(i.id===L)}
                            >
                              ${`${i.name} (${j(e,i.domain)})`}
                            </option>`)}
                        </select>
                        <button
                          type="button"
                          id="btn-area-pinned-add"
                          class="btn btn-secondary btn-compact"
                          ?disabled=${!c||!L}
                          @click=${()=>{n&&L&&e.entity.addAreaPinnedEntity(n,L)}}
                        >
                          ${e.t("shared.area_pinned_add_btn")}
                        </button>
                      </div>`:m}`:t`<p class="empty-state">${e.t("shared.area_pinned_no_areas")}</p>`})})()}

        ${v({id:"card-custom-colors",handoffActive:e.isHandoffTarget("card-custom-colors"),title:e.t("card.custom_colors"),subtitle:e.t("shared.colors_subtitle"),headerActions:t`<button
            type="button"
            ?disabled=${!c||I.length>=P.custom_colors_max}
            @click=${()=>e.tools.openColorWheelModal("system")}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("shared.add_color")}
          </button>`,contentClass:"settings-list",body:t`<div id="sys-custom-colors-list" class="settings-list">
            ${I.length?I.map(a=>{let r=a.hex.toUpperCase(),l=`--swatch-color:${r}`;return w({descId:`custom-color-desc-${r}`,labelHtml:t`<span class="row-label">
                      <span class="swatch" style=${l} aria-hidden="true"></span>
                      ${a.name||r}
                    </span>`,description:t`<code>${r}</code>`,control:A(e.t("shared.delete_color_aria",{name:a.name||r}),()=>e.entity.deleteCustomColor(r),!c)})}):t`<p class="empty-state">${e.t("shared.empty_colors")}</p>`}
          </div>`})}
      </div>
    </div>
  </section>`}export{de as renderSystemSharedView};
