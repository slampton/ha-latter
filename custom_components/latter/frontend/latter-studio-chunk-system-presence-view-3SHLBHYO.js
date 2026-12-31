// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as yn}from"./latter-studio-chunk-chunk-PQ3RFTSL.js";import{a as bn}from"./latter-studio-chunk-chunk-BSSFV6JE.js";import"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{b as De,c as A,g as pn}from"./latter-studio-chunk-chunk-FH3XYC43.js";import{a as on}from"./latter-studio-chunk-chunk-5E5URMMY.js";import{a as _n,c as un,t as dn,u as mn}from"./latter-studio-chunk-chunk-QZFC6OT2.js";import"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as t,c as ke,d as r,g as nn,h as sn,i as u,j as K,k as he}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ca as v,Da as tn,Ea as Oe,Fa as an,Ga as ln,Ka as rn,Ya as cn,Za as $e,c,xa as Ne}from"./latter-studio-chunk-chunk-PO635SOY.js";var Wn={},Pe=nn(class extends sn{constructor(){super(...arguments),this.ot=Wn}render(e,l){return l()}update(e,[l,f]){if(Array.isArray(l)){if(Array.isArray(this.ot)&&this.ot.length===l.length&&l.every((h,m)=>h===this.ot[m]))return ke}else if(this.ot===l)return ke;return this.ot=Array.isArray(l)?Array.from(l):l,this.render(l,f)}});var P=3.28084;function jn(e){return e?.fusion_sensor_choices??[]}function Kn(e,l,f){let h=l?.title||e.t("presence_sys.this_device");if(!e.bleLiveStreamActive)return{message:e.t("presence_sys.quiet_stream_paused",{device:h}),isWarning:!1};if(f<=0)return{message:e.t("presence_sys.quiet_no_proxies"),isWarning:!0};if(l?.kind==="ble_tag"){let x=String(l.ble_transmitter_state||"").trim();return x&&x.toLowerCase()!=="transmitting"?{message:e.t("presence_sys.quiet_companion_off",{device:h,state:x}),isWarning:!0}:l.ble_transmitter_low_power?{message:e.t("presence_sys.quiet_companion_low_power",{device:h}),isWarning:!0}:l.ble_category==="phone"?{message:e.t("presence_sys.quiet_phone_general",{device:h}),isWarning:!0}:{message:e.t("presence_sys.quiet_tag_general",{device:h}),isWarning:!0}}if(l&&l.is_online===!1)return l.status_label==="Sleeping"?{message:e.t("presence_sys.quiet_sleeping",{device:h}),isWarning:!0}:{message:e.t("presence_sys.quiet_offline",{device:h}),isWarning:!0};let m=String(l?.ble_beacon_mode||"").trim(),R=m==="Always",k=!!(l&&l.has_battery&&l.is_roaming),ve=!!(l&&(l.is_usb_connected||l.is_charging));if(ve&&k&&!R)return{message:e.t("presence_sys.quiet_plugged_in",{device:h,mode:e.tPrefOption("ble_beacon_mode",m||"Handheld Only")}),isWarning:!0};if(!ve&&k&&l?.display_power_state===2){if(m==="Handheld Only")return{message:e.t("presence_sys.quiet_screen_off_handheld",{device:h,mode:e.tPrefOption("ble_beacon_mode",m)}),isWarning:!0};if(m==="Handheld + Screen Off")return{message:e.t("presence_sys.quiet_screen_off_burst",{device:h,mode:e.tPrefOption("ble_beacon_mode",m)}),isWarning:!0}}return k&&!R?{message:e.t("presence_sys.quiet_roaming_general",{device:h}),isWarning:!0}:{message:e.t("presence_sys.quiet_always_on_general",{device:h}),isWarning:!0}}function Yn(e){let l=e.state,f=l?.system_config,h=String(e.hass?.config?.unit_system?.length||"").toLowerCase(),m=h==="mi"||h==="ft",R=l?.live?.area_presence_grid||[],k=l?.ble_area_signatures||[],x=(l?.system_devices||[]).filter(s=>s.ble_tracked||s.kind==="ble_tag"),w=e.groups.getActiveSurveyDevice()||x[0],X=w?.ble_survey_rows||[],gn=w?.ble_packets_seen??0,Z=new Map;for(let s of k)s.area_id&&Z.set(s.area_id,s);let Y=k.length?k.map(s=>({area_id:s.area_id,area_name:s.area_name})):(l?.catalog?.areas||[]).map(s=>({area_id:s.id,area_name:s.name})),I=e.bleCalibrateAreaId&&Y.some(s=>s.area_id===e.bleCalibrateAreaId)?e.bleCalibrateAreaId:Y[0]?.area_id||"",F=Z.get(I),ae=F?.area_name||Y.find(s=>s.area_id===I)?.area_name||e.t("presence_sys.this_area"),hn=F?.spot_count??(F?.has_signature?1:0),$n=F?.max_spots??c.ble_signature_spots_max,vn=Y.length?F?.has_signature?e.t("presence_sys.cal_desc_add_spot",{spots:v(hn,e.hass,0),max:v($n,e.hass,0),count:v(F.scanner_count,e.hass,0),area:ae}):F&&!F.has_ble_proxy?e.t("presence_sys.cal_desc_proxyless",{area:ae}):e.t("presence_sys.cal_desc_new",{area:ae}):e.t("presence_sys.cal_desc_no_areas"),fn=X.some(s=>!!s.is_fresh&&s.effective_rssi!==null&&s.effective_rssi!==void 0),we=R.some(s=>!Z.has(s.area_id)),xn=we?Array.from(new Set(X.map(s=>s.area_id).filter(Boolean))).sort().join(","):"",Sn=e.groups.calibratingAllIlluminance?"*":e.groups.calibratingIlluminanceAreas.size>0?Array.from(e.groups.calibratingIlluminanceAreas).sort().join(","):"",An=e.openFusionAreas.size>0?Array.from(e.openFusionAreas).sort().join(","):"",En=e.handoffTargetIds.size>0?Array.from(e.handoffTargetIds).sort().join(","):"",Cn=Object.entries(e.fieldErrors).filter(([s])=>s.startsWith("lux-")).map(([s,_])=>`${s}=${_}`).sort().join("|"),Tn=`${h}|${e.hass?.locale?.language||""}|${e.hass?.locale?.number_format||""}|${e.hass?.locale?.date_format||""}|${e.hass?.locale?.time_format||""}|${e.hass?.config?.time_zone||""}`,Mn=()=>{let s=[{val:"weighted",label:e.t("presence_sys.mode_weighted")},{val:"any_or",label:e.t("presence_sys.mode_any_or")},{val:"ble_only",label:e.t("presence_sys.mode_ble_only")},{val:"ble_and_sensor",label:e.t("presence_sys.mode_both")},{val:"sensor_only",label:e.t("presence_sys.mode_sensor_only")}],_=x.length>0||Number(l?.ble_proxy_count??0)>0||k.some(a=>a.has_ble_proxy||a.has_signature),N=l?.catalog?.illuminance_sensors||[],E=l?.catalog?.temperature_sensors||[],S=l?.catalog?.humidity_sensors||[],b=new Map;for(let a of R)a.area_id&&b.set(a.area_id,a);let p=[],y=[];for(let a of R)p.push({areaId:a.area_id,areaName:a.area_name,row:a,sig:Z.get(a.area_id)});for(let a of k)if(!b.has(a.area_id)){let d={areaId:a.area_id,areaName:a.area_name,row:void 0,sig:a};a.has_ble_proxy||a.has_signature?p.push(d):y.push(d)}p.sort((a,d)=>Ne(a.areaName,d.areaName,e.hass)),y.sort((a,d)=>Ne(a.areaName,d.areaName,e.hass));let q=p.some(({row:a})=>{let d=String(a?.illuminance_entity||"auto");return d==="disabled"?!1:(a?.illuminance_sensor_choices?.length||0)>0||d!=="auto"}),fe=we?new Set(X.map(a=>a.area_id).filter(Boolean)):null,ie=({areaId:a,areaName:d,row:i,sig:g})=>{let le=!!i?.is_occupied,re=i?.confidence_pct!==null&&i?.confidence_pct!==void 0&&Number.isFinite(Number(i.confidence_pct))?tn(Number(i?.confidence_pct),e.hass):e.t("common.unknown"),ce=String(i?.floor_name||i?.floor_id||g?.floor_id||"").trim(),U=i?.has_ble_proxy!==void 0?!!i.has_ble_proxy:g?!!g.has_ble_proxy:!!(i?.winning_rssi!==null&&i?.winning_rssi!==void 0||fe?.has(a)),xe=U||!!g?.has_signature||(i?.available_sensors?.length||0)>0||(i?.fusion_sensors?.length||0)>0||!!i?.is_occupied,Ln=(i?.illuminance_sensor_choices?.length||0)>0||!!(i?.illuminance_entity&&i.illuminance_entity!=="auto"&&i.illuminance_entity!=="disabled"),Re=i?.occupant_names||[],Bn=Re.length?Re.join(", "):le?e.t("presence_sys.occupied_sensor"):e.t("presence_sys.empty"),M=[];if(!xe&&Ln)M.push(e.t("presence_sys.ambient_light_only_meta")),i?.illuminance_resolved_name&&M.push(i.illuminance_resolved_name);else{if(M.push(Bn),i?.winning_rssi!==null&&i?.winning_rssi!==void 0){let L=i.closest_distance_m!==null&&i.closest_distance_m!==void 0?` (~${Oe(i.closest_distance_m,e.hass)})`:"";M.push(e.t("presence_sys.ble_dbm",{rssi:v(i.winning_rssi,e.hass,0),distance:L}))}i?.match_method==="signature"&&M.push(e.t("presence_sys.signature_match")),i?.active_sensors&&i.active_sensors.length?M.push(i.active_sensors.length===1?e.t("presence_sys.active_sensors_one"):e.t("presence_sys.active_sensors_many",{count:i.active_sensors.length})):i?.available_sensors&&i.available_sensors.length&&M.push(i.available_sensors.length===1?e.t("presence_sys.clear_sensors_one"):e.t("presence_sys.clear_sensors_many",{count:i.available_sensors.length})),i?.unavailable_sensors&&i.unavailable_sensors.length&&M.push(i.unavailable_sensors.length===1?e.t("presence_sys.unavailable_sensors_one"):e.t("presence_sys.unavailable_sensors_many",{count:i.unavailable_sensors.length})),g?.has_signature&&g.captured_at?M.push(e.t("presence_sys.calibrated_meta",{when:ln(g.captured_at,e.hass),samples:v(g.sample_count,e.hass,0)})):x.length>0&&!U&&!g?.has_signature&&M.push(e.t("presence_sys.calibrate_hint"))}let z=i?.fusion_mode||"weighted",Ie=String(i?.illuminance_lux_display||""),_e=String(i?.illuminance_unit||"lx"),Se=i?.illuminance_ambient_pct!==null&&i?.illuminance_ambient_pct!==void 0?Number(i.illuminance_ambient_pct):null,qe=`area-box-${a}`,kn=e.isHandoffTarget(qe),Ue=e.openFusionAreas.has(a),Ae=xe||_,We=!U&&!g?.has_signature&&(z==="ble_only"||z==="ble_and_sensor"),je=String(i?.illuminance_entity||"auto"),C=String(i?.climate_temperature_entity||"auto"),T=String(i?.climate_humidity_entity||"auto"),Ke=String(i?.climate_temperature_display||""),Ye=String(i?.climate_humidity_display||""),ee=(i?.illuminance_sensor_choices?.length||0)>0||je!=="auto"||N.length>0,oe=(i?.climate_temperature_choices?.length||0)>0||(i?.climate_humidity_choices?.length||0)>0||C!=="auto"||T!=="auto"||E.length>0||S.length>0,ue=Ae||!ee&&!oe,Nn=ue&&ee&&oe?e.t("presence_sys.area_sensors_drawer"):ue&&ee?e.t("presence_sys.occupancy_and_ambient_drawer"):ee?e.t("presence_sys.ambient_only_drawer"):oe&&!ue?e.t("presence_sys.climate_only_drawer"):e.t("presence_sys.sensor_threshold_drawer");return t`<div id=${qe} class="area-presence-box${kn?" handoff-active":""}">
        <div class="area-box-head">
          <h3 id=${`area-box-title-${a}`} class="area-box-title">${d}</h3>
          <div class="area-box-actions">
            ${g?.has_signature?t`<button
                  type="button"
                  ?disabled=${!e.can("presence.write")}
                  aria-label=${e.t("presence_sys.clear_signature_aria",{area:d})}
                  @click=${()=>e.groups.requestClearBleAreaSignature(a,d)}
                  class="btn btn-text btn-compact"
                >
                  ${e.t("presence_sys.clear_signature")}
                </button>`:r}
            ${x.length>0?t`<button
                  type="button"
                  aria-describedby=${`area-box-title-${a}`}
                  @click=${()=>e.groups.selectBleCalibrateArea(a,!0)}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("presence_sys.calibrate")}
                </button>`:r}
          </div>
        </div>

        <div class="area-box-badges">
          ${Ae?le?t`<span class="chip chip-success">${e.t("presence_sys.occupied_chip",{confidence:re})}</span>`:t`<span class="chip">${e.t("presence_sys.clear_chip")}</span>`:r}
          ${ce?t`<span class="chip">${ce}</span>`:r}
          ${g?.has_signature?t`<span class="chip chip-primary">${(g.spot_count??1)>1?e.t("presence_sys.signature_spots_proxies",{spots:v(g.spot_count??1,e.hass,0),proxies:v(g.scanner_count,e.hass,0)}):g.scanner_count===1?e.t("presence_sys.signature_proxies_one"):e.t("presence_sys.signature_proxies_many",{count:v(g.scanner_count,e.hass,0)})}</span>`:U?t`<span class="chip">${e.t("sys_overview.ble_proxy")}</span>`:_?t`<span class="chip chip-warning">${e.t("sys_overview.no_ble_proxy")}</span>`:r}
          ${Ie&&Se!==null&&Number.isFinite(Se)?t`<span class="chip"
                >${e.t("presence_sys.lux_chip",{lux:Ie,unit:_e,level:v(Se,e.hass,0)})}</span
              >`:r}
          ${Ke||Ye?t`<span class="chip"
                >${[Ke,Ye].filter(Boolean).join(" \xB7 ")}</span
              >`:r}
        </div>

        <div class="area-box-meta">${M.join(" \u2022 ")}</div>

        ${Ae?A({label:e.t("presence_sys.presence_mode"),descId:We?`area-${a}-mode-desc`:void 0,description:We?e.t("presence_sys.sensor_only_mode_warning"):void 0,control:t`<select
                aria-label=${e.t("presence_sys.presence_mode_aria",{area:d})}
                ?disabled=${!e.can("presence.write")}
                .value=${u(z)}
                @change=${L=>{e.groups.setAreaFusion(a,{mode:L.currentTarget.value})}}
              >
                ${s.map(L=>t`<option value=${L.val} .selected=${u(L.val===z)}>
                      ${L.label}
                    </option>`)}
              </select>`}):r}

        <details
          ?open=${Ue}
          @toggle=${L=>{let H=L.currentTarget.open;e.openFusionAreas.has(a)!==H&&(H?e.openFusionAreas.add(a):e.openFusionAreas.delete(a),e.host.requestUpdate())}}
          class="sub-collapsible"
        >
          <summary>${Nn}</summary>
          ${Ue?(()=>{let L=Number(i?.fusion_threshold_pct??50),H=i?.fusion_sensors||[],pe=jn(i),V=i?.illuminance_sensor_choices||[],On=new Set(V.map(n=>n.entity_id)),Ee=N.filter(n=>n.entity_id&&!On.has(n.entity_id)),ze=[...V,...Ee],Ce=new Map;for(let n of ze){let o=String(n.name||"").trim();o&&Ce.set(o,(Ce.get(o)||0)+1)}let Ve=(n,o)=>{let O=String(n.name||n.entity_id),D=o&&n.area_name?`${n.area_name} \u2014 `:"",J=(Ce.get(O.trim())||0)>1?` (${n.entity_id})`:"",W=n.available===!1?` (${e.t("presence_sys.ambient_sensor_unavailable")})`:n.lux_display?` (${n.lux_display} ${n.unit||"lx"})`:"";return`${D}${O}${J}${W}`},$=je,Qe=String(i?.illuminance_resolved_name||i?.illuminance_resolved_entity||""),Q=Number(i?.illuminance_dark_lux??.5),G=Number(i?.illuminance_bright_lux??40),Ge=!!i?.illuminance_calibrated,Dn=cn(Q,G),Je=e.t("presence_sys.ambient_dark_lux",{unit:_e}),Xe=e.t("presence_sys.ambient_bright_lux",{unit:_e}),Pn=$==="disabled"?e.t("presence_sys.ambient_sensor_disabled_desc"):$==="average"?e.t("presence_sys.ambient_sensor_average_desc"):e.t("presence_sys.ambient_sensor_desc"),Fn=`${e.t("presence_sys.ambient_curve_summary",{dark:$e(Q,e.hass),mid:$e(Dn,e.hass),bright:$e(G,e.hass),unit:_e})} ${e.t($==="average"?"presence_sys.ambient_calibration_average_desc":"presence_sys.ambient_calibration_desc")}`,wn=`fusion-threshold-${a}`,Te=ee,Me=oe,Le=ue,Be=Number(Le)+Number(Te)+Number(Me),Hn=$!=="auto"&&$!=="average"&&$!=="disabled"&&!ze.some(n=>n.entity_id===$),de=(n,o,O)=>{let D=String(n.name||n.entity_id),J=o&&n.area_name?`${n.area_name} \u2014 `:"",W=(O.get(D.trim())||0)>1?` (${n.entity_id})`:"",te=n.available===!1?` (${e.t("presence_sys.ambient_sensor_unavailable")})`:n.value_display?` (${n.value_display})`:"";return`${J}${D}${W}${te}`},ne=i?.climate_temperature_choices||[],Rn=new Set(ne.map(n=>n.entity_id)),me=E.filter(n=>n.entity_id&&!Rn.has(n.entity_id)),be=new Map;for(let n of[...ne,...me]){let o=String(n.name||"").trim();o&&be.set(o,(be.get(o)||0)+1)}let Ze=String(i?.climate_temperature_resolved_name||i?.climate_temperature_resolved_entity||""),In=C!=="auto"&&C!=="disabled"&&![...ne,...me].some(n=>n.entity_id===C),se=i?.climate_humidity_choices||[],qn=new Set(se.map(n=>n.entity_id)),ye=S.filter(n=>n.entity_id&&!qn.has(n.entity_id)),ge=new Map;for(let n of[...se,...ye]){let o=String(n.name||"").trim();o&&ge.set(o,(ge.get(o)||0)+1)}let en=String(i?.climate_humidity_resolved_name||i?.climate_humidity_resolved_entity||""),Un=T!=="auto"&&T!=="disabled"&&![...se,...ye].some(n=>n.entity_id===T);return t`<div class="card-content settings-list">
                  ${Le&&Be>1?t`<h4 class="subsection-title">
                        ${e.t("presence_sys.subsection_occupancy")}
                      </h4>`:r}
                  ${Le?t`${pn({id:wn,label:e.t("presence_sys.occupied_at"),ariaLabel:e.t("presence_sys.occupied_at"),description:z==="weighted"?e.t("presence_sys.occupied_at_weighted_desc"):e.t("presence_sys.occupied_at_other_desc"),value:L,min:c.fusion_threshold_min_pct,max:c.fusion_threshold_max_pct,step:5,unit:"%",disabled:z!=="weighted",hass:e.hass,onCommit:n=>{e.groups.setAreaFusion(a,{threshold_pct:n})}})}
                        ${A({descId:`area-${a}-sensors-desc`,label:e.t("presence_sys.sensors_that_count"),description:H.length?e.t("presence_sys.sensors_selected_desc",{selected:H.length,total:pe.length}):e.t("presence_sys.sensors_all_desc"),stacked:!0,control:pe.length?t`<div
                                role="group"
                                aria-label=${e.t("presence_sys.sensors_group_aria",{area:d})}
                                class="pill-list"
                              >
                                ${pe.map(n=>{let o=H.includes(n.entity_id),O=o?H.filter(D=>D!==n.entity_id):H.concat([n.entity_id]);return t`<span class="pill ${o?"enabled":""}">
                                    <button
                                      type="button"
                                      aria-pressed=${String(o)}
                                      title=${n.entity_id}
                                      @click=${()=>{e.groups.setAreaFusion(a,{sensors:O})}}
                                      class="pill-toggle"
                                    >
                                      ${o?"\u2713 ":""}${n.name}
                                    </button>
                                  </span>`})}
                              </div>`:t`<p class="empty-state">
                                ${e.t("presence_sys.no_area_sensors")}
                              </p>`})}`:r}
                  ${Te&&Be>1?t`<h4 class="subsection-title">
                        ${e.t("presence_sys.subsection_ambient_light")}
                      </h4>`:r}
                  ${Te?t`${A({descId:`area-${a}-lux-sensor-desc`,label:e.t("presence_sys.ambient_sensor"),description:Pn,control:t`<select
                            aria-label=${e.t("presence_sys.ambient_sensor_aria",{area:d})}
                            .value=${u($)}
                            @change=${n=>{e.groups.setAreaIlluminance(a,{entity_id:n.currentTarget.value})}}
                          >
                            <option value="auto" .selected=${u($==="auto")}>
                              ${Qe&&$==="auto"?e.t("presence_sys.ambient_sensor_auto",{sensor:Qe}):e.t("presence_sys.ambient_sensor_auto_none")}
                            </option>
                            ${V.length>=2||$==="average"?t`<option
                                  value="average"
                                  .selected=${u($==="average")}
                                >
                                  ${e.t("presence_sys.ambient_sensor_average",{count:V.length})}
                                </option>`:r}
                            ${V.length>0?t`<optgroup label=${e.t("presence_sys.ambient_group_area")}>
                                  ${V.map(n=>t`<option
                                        value=${n.entity_id}
                                        .selected=${u($===n.entity_id)}
                                      >
                                        ${Ve(n,!1)}
                                      </option>`)}
                                </optgroup>`:r}
                            ${Ee.length>0?t`<optgroup label=${e.t("presence_sys.ambient_group_other")}>
                                  ${Ee.map(n=>t`<option
                                        value=${n.entity_id}
                                        .selected=${u($===n.entity_id)}
                                      >
                                        ${Ve(n,!0)}
                                      </option>`)}
                                </optgroup>`:r}
                            ${Hn?t`<option value=${$} .selected=${u(!0)}>
                                  ${e.t("common.missing_suffix",{id:$})}
                                </option>`:r}
                            <option value="disabled" .selected=${u($==="disabled")}>
                              ${e.t("presence_sys.ambient_sensor_disabled")}
                            </option>
                          </select>`})}
                        ${$!=="disabled"?A({descId:`area-${a}-lux-cal-desc`,label:e.t("presence_sys.ambient_range_label"),labelHtml:t`<span class="row-label row-label-inline">
                                <span>${e.t("presence_sys.ambient_range_label")}</span>
                                <span class="chip ${Ge?"chip-primary":""}">
                                  ${e.t(Ge?"presence_sys.ambient_calibrated_chip":"presence_sys.ambient_default_range_chip")}
                                </span>
                              </span>`,description:Fn,stacked:!0,control:(()=>{let n=`lux-dark-${a}`,o=`lux-bright-${a}`,O=e.fieldErrors[n]||"",D=e.fieldErrors[o]||"",J=O||D,W=`lux-err-${a}`;return t`<div class="stack">
                                  <div class="lux-bounds-row">
                                    <label class="lux-bound-field">
                                      <span>${Je}</span>
                                      <input
                                        type="number"
                                        class="lux-number-input"
                                        min=${String(c.illuminance_dark_lux_min)}
                                        max=${String(c.illuminance_dark_lux_max)}
                                        step="0.1"
                                        aria-label=${`${Je} (${d})`}
                                        aria-invalid=${O?"true":r}
                                        aria-describedby=${O?W:r}
                                        .value=${K(String(Q))}
                                        @input=${()=>{e.fieldErrors[n]&&e.clearFieldError(n)}}
                                        @change=${te=>{let j=te.currentTarget,B=Number(j.value);if(!Number.isFinite(B)||B<c.illuminance_dark_lux_min||B>c.illuminance_dark_lux_max){j.value=String(Q),e.setFieldError(n,e.t("presence_sys.lux_bounds_error"));return}if(B>=G){j.value=String(Q),e.setFieldError(n,e.t("presence_sys.lux_bounds_error")),e.showToast(e.t("presence_sys.lux_bounds_error"),!0);return}e.clearFieldError(n),e.clearFieldError(o),e.groups.setAreaIlluminance(a,{dark_lux:B})}}
                                      />
                                    </label>
                                    <label class="lux-bound-field">
                                      <span>${Xe}</span>
                                      <input
                                        type="number"
                                        class="lux-number-input"
                                        min=${String(c.illuminance_bright_lux_min)}
                                        max=${String(c.illuminance_bright_lux_max)}
                                        step="0.1"
                                        aria-label=${`${Xe} (${d})`}
                                        aria-invalid=${D?"true":r}
                                        aria-describedby=${D?W:r}
                                        .value=${K(String(G))}
                                        @input=${()=>{e.fieldErrors[o]&&e.clearFieldError(o)}}
                                        @change=${te=>{let j=te.currentTarget,B=Number(j.value);if(!Number.isFinite(B)||B<c.illuminance_bright_lux_min||B>c.illuminance_bright_lux_max){j.value=String(G),e.setFieldError(o,e.t("presence_sys.lux_bounds_error"));return}if(B<=Q){j.value=String(G),e.setFieldError(o,e.t("presence_sys.lux_bounds_error")),e.showToast(e.t("presence_sys.lux_bounds_error"),!0);return}e.clearFieldError(n),e.clearFieldError(o),e.groups.setAreaIlluminance(a,{bright_lux:B})}}
                                      />
                                    </label>
                                    <button
                                      type="button"
                                      ?disabled=${e.groups.isCalibratingIlluminance(a)}
                                      class="btn btn-secondary btn-compact"
                                      @click=${()=>{e.groups.calibrateAreaIlluminance(a)}}
                                    >
                                      ${e.groups.isCalibratingIlluminance(a)?e.t("presence_sys.calibrating_lux"):e.t("presence_sys.calibrate_lux_btn")}
                                    </button>
                                  </div>
                                  ${J?t`<span id=${W} class="field-error-text">
                                        ${J}
                                      </span>`:r}
                                </div>`})()}):r}`:r}
                  ${Me&&Be>1?t`<h4 class="subsection-title">
                        ${e.t("presence_sys.subsection_climate")}
                      </h4>`:r}
                  ${Me?t`${A({descId:`area-${a}-temp-sensor-desc`,label:e.t("presence_sys.climate_temp_sensor"),description:e.t("presence_sys.climate_temp_desc"),control:t`<select
                            id=${`area-${a}-temp-sensor`}
                            aria-label=${e.t("presence_sys.climate_temp_aria",{area:d})}
                            .value=${u(C)}
                            @change=${n=>{e.groups.setAreaClimate(a,{temperature_entity:n.currentTarget.value})}}
                          >
                            <option value="auto" .selected=${u(C==="auto")}>
                              ${Ze&&C==="auto"?e.t("presence_sys.climate_sensor_auto",{sensor:Ze}):e.t("presence_sys.climate_sensor_auto_none")}
                            </option>
                            ${ne.length>0?t`<optgroup label=${e.t("presence_sys.ambient_group_area")}>
                                  ${ne.map(n=>t`<option
                                        value=${n.entity_id}
                                        .selected=${u(C===n.entity_id)}
                                      >
                                        ${de(n,!1,be)}
                                      </option>`)}
                                </optgroup>`:r}
                            ${me.length>0?t`<optgroup label=${e.t("presence_sys.ambient_group_other")}>
                                  ${me.map(n=>t`<option
                                        value=${n.entity_id}
                                        .selected=${u(C===n.entity_id)}
                                      >
                                        ${de(n,!0,be)}
                                      </option>`)}
                                </optgroup>`:r}
                            ${In?t`<option value=${C} .selected=${u(!0)}>
                                  ${e.t("common.missing_suffix",{id:C})}
                                </option>`:r}
                            <option
                              value="disabled"
                              .selected=${u(C==="disabled")}
                            >
                              ${e.t("presence_sys.climate_temp_disabled")}
                            </option>
                          </select>`})}
                        ${A({descId:`area-${a}-hum-sensor-desc`,label:e.t("presence_sys.climate_humidity_sensor"),description:e.t("presence_sys.climate_humidity_desc"),control:t`<select
                            id=${`area-${a}-hum-sensor`}
                            aria-label=${e.t("presence_sys.climate_humidity_aria",{area:d})}
                            .value=${u(T)}
                            @change=${n=>{e.groups.setAreaClimate(a,{humidity_entity:n.currentTarget.value})}}
                          >
                            <option value="auto" .selected=${u(T==="auto")}>
                              ${en&&T==="auto"?e.t("presence_sys.climate_sensor_auto",{sensor:en}):e.t("presence_sys.climate_sensor_auto_none")}
                            </option>
                            ${se.length>0?t`<optgroup label=${e.t("presence_sys.ambient_group_area")}>
                                  ${se.map(n=>t`<option
                                        value=${n.entity_id}
                                        .selected=${u(T===n.entity_id)}
                                      >
                                        ${de(n,!1,ge)}
                                      </option>`)}
                                </optgroup>`:r}
                            ${ye.length>0?t`<optgroup label=${e.t("presence_sys.ambient_group_other")}>
                                  ${ye.map(n=>t`<option
                                        value=${n.entity_id}
                                        .selected=${u(T===n.entity_id)}
                                      >
                                        ${de(n,!0,ge)}
                                      </option>`)}
                                </optgroup>`:r}
                            ${Un?t`<option value=${T} .selected=${u(!0)}>
                                  ${e.t("common.missing_suffix",{id:T})}
                                </option>`:r}
                            <option
                              value="disabled"
                              .selected=${u(T==="disabled")}
                            >
                              ${e.t("presence_sys.climate_humidity_disabled")}
                            </option>
                          </select>`})}`:r}
                </div>`})():r}
        </details>
      </div>`};return De({id:"card-area-presence",handoffActive:e.isHandoffTarget("card-area-presence"),title:e.t("card.area_presence_sensors"),subtitle:e.t("presence_sys.area_card_subtitle"),headerActions:q?t`<button
            type="button"
            ?disabled=${!e.can("presence.write")||e.groups.isCalibratingIlluminance()}
            class="btn btn-secondary btn-compact"
            @click=${()=>{e.groups.calibrateAreaIlluminance()}}
          >
            ${e.groups.calibratingAllIlluminance?e.t("presence_sys.calibrating_lux"):e.t("presence_sys.calibrate_all_lux")}
          </button>`:r,body:t`<div id="area-presence-grid-box" class="stack">
        ${p.length?he(p,a=>a.areaId,ie):y.length===0?t`<p class="empty-state">
                ${e.t("presence_sys.empty_areas")}
              </p>`:r}
        ${y.length>0?t`<details
              id="other-areas-presence-drawer"
              ?open=${e.otherAreasPresenceOpen}
              @toggle=${a=>{if(a.target!==a.currentTarget)return;let d=a.currentTarget.open;e.otherAreasPresenceOpen!==d&&(e.otherAreasPresenceOpen=d,e.host.requestUpdate())}}
              class="sub-collapsible"
            >
              <summary>
                ${e.t("presence_sys.other_areas_drawer",{count:y.length})}
              </summary>
              ${e.otherAreasPresenceOpen?t`<div class="card-content stack">
                    ${he(y,a=>a.areaId,ie)}
                  </div>`:r}
            </details>`:r}
      </div>`})};return t`<section id="view-area_tracking">
    <div class="columns">
      <div class="column">
        ${Pe([R,k,x.length>0,l?.ble_proxy_count,l?.catalog?.illuminance_sensors,Sn,An,e.otherAreasPresenceOpen,En,Cn,xn,e.localeOverlay,Tn],Mn)}
      </div>

      <div class="column">
        ${De({id:"card-ble-calibration",title:e.t("card.ble_calibration"),subtitle:e.t("presence_sys.calibration_subtitle"),headerActions:x.length>0?t`<button
                  type="button"
                  id="btn-toggle-ble-stream"
                  aria-pressed=${String(e.bleLiveStreamActive)}
                  @click=${()=>e.groups.toggleBleLiveStream(!e.bleLiveStreamActive)}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.bleLiveStreamActive?e.t("presence_sys.pause_stream"):e.t("presence_sys.resume_stream")}
                </button>`:r,footerActions:x.length===0?t`<button
                  type="button"
                  @click=${()=>e.openDiscoveredDevices("card-discovered-ble")}
                  class="btn btn-secondary"
                >
                  ${e.t("presence_sys.open_discovered")}
                </button>`:r,contentClass:"stack",body:x.length===0?t`<p class="empty-state">
                  ${e.t("presence_sys.empty_ble_devices")}
                </p>`:t`<div
                    id="ble-calibrate-target-box"
                    class="calibrate-target-box${e.bleCalibrateHandoffActive?" handoff-active":""}"
                  >
                    ${e.bleCalibrateHandoffActive?t`<div id="ble-calibrate-handoff-banner" class="calibrate-handoff-banner">
                          <span>${e.t("presence_sys.handoff_ready",{area:ae,device:w?.title||e.t("presence_sys.your_device")})}</span>
                          <button
                            type="button"
                            @click=${()=>{e.bleCalibrateHandoffActive=!1,e.host.requestUpdate()}}
                            class="btn btn-text btn-compact"
                          >
                            ${e.t("action.dismiss")}
                          </button>
                        </div>`:r}

                    ${A({forId:"ble-survey-device-picker",label:e.t("presence_sys.carried_device"),description:e.t("presence_sys.carried_device_desc"),control:t`<select
                        id="ble-survey-device-picker"
                        .value=${u(w?.subentry_id||"")}
                        @change=${s=>e.groups.selectBleSurveyDevice(s.currentTarget.value)}
                      >
                        ${x.map(s=>t`<option
                              value=${s.subentry_id}
                              .selected=${u(s.subentry_id===w?.subentry_id)}
                            >
                              ${s.title} (${s.active_area_name||e.t("common.unassigned")})
                            </option>`)}
                      </select>`})}

                    ${(()=>{if(fn)return t`<div id="ble-calibration-signal-alert" class="alert">
                          <div class="alert-body">
                            <span>${e.t("presence_sys.live_signal_active")}<strong>${w?.active_area_name||e.t("common.unassigned")}</strong>${e.t("presence_sys.packets_observed",{count:v(gn,e.hass,0)})}</span>
                          </div>
                        </div>`;let s=l?.ble_proxy_count!==void 0?Number(l.ble_proxy_count):1,_=Kn(e,w,s);return t`<div
                        id="ble-calibration-signal-alert"
                        class="alert${_.isWarning?" alert-warning":""}"
                      >
                        <div class="alert-body">
                          <span>${_.message}</span>
                        </div>
                      </div>`})()}

                    ${A({forId:"ble-calibrate-area-select",label:e.t("presence_sys.standing_in_area"),description:vn,stacked:!0,control:t`<div class="input-action-row">
                        <select
                          id="ble-calibrate-area-select"
                          .value=${u(I)}
                          @change=${s=>e.groups.selectBleCalibrateArea(s.currentTarget.value)}
                        >
                          ${Y.length?Y.map(s=>{let _=Z.get(s.area_id),N=_?.spot_count??(_?.has_signature?1:0),E=_?.has_signature?N>1?e.t("presence_sys.suffix_spots",{spots:v(N,e.hass,0)}):e.t("presence_sys.suffix_saved"):_&&!_.has_ble_proxy?e.t("presence_sys.suffix_no_proxy"):"";return t`<option
                                  value=${s.area_id}
                                  .selected=${u(s.area_id===I)}
                                >
                                  ${s.area_name}${E}
                                </option>`}):t`<option value="" .selected=${u(!I)}>
                                ${e.t("presence_sys.no_ha_areas_option")}
                              </option>`}
                        </select>
                        <button
                          id="btn-capture-area-signature"
                          type="button"
                          ?disabled=${!e.can("presence.write")||!w||!I||e.isCommandPending("capture_ble_area_signature")}
                          @click=${()=>{e.groups.captureBleAreaSignature(I)}}
                          class="btn btn-primary"
                        >
                          ${F?.has_signature?e.t("presence_sys.add_spot_btn"):e.t("presence_sys.calibrate_area_btn")}
                        </button>
                      </div>`})}
                  </div>

                  <h3 class="subsection-title">${e.t("presence_sys.nearby_proxies")}</h3>
                  ${X.length?he(X,(s,_)=>`${s.area_id}::${s.scanner_source||_}`,s=>{let _=s.scanner_source||"",N=s.area_name||e.t("presence_sys.unassigned_proxy"),E=s.scanner_name||_||e.t("sys_overview.ble_proxy"),b=`--signal-pct:${rn(s.effective_rssi)}%`,p=Number(s.offset_db||0),y=`${p>=0?"+":""}${v(p,e.hass,1)} dB`,q=s.effective_rssi!==null&&s.effective_rssi!==void 0?`${v(s.effective_rssi,e.hass,0)} dBm`:e.t("signal.no_reading"),fe=s.distance_m!==null&&s.distance_m!==void 0?` \u2022 ~${Oe(s.distance_m,e.hass)}`:"",ie=s.age_seconds!==null&&s.age_seconds!==void 0?` \u2022 ${an(s.age_seconds,e.hass)}${s.is_fresh===!1?e.t("presence_sys.stale_suffix"):""}`:"",a=s.packet_rate_hz,d=a!=null&&Number.isFinite(Number(a))&&Number(a)>0,i=d?e.t("presence_sys.rate_suffix",{rate:v(Number(a),e.hass,1)}):"",g=!!s.is_fresh&&d&&(s.packet_count??0)>=2&&Number(a)<.25,le=Math.abs(p)>=.1?e.t("presence_sys.trim_suffix",{offset:y}):"",He=`${q}${fe}${ie}${i}${le}`,re=!!_&&e.openProxyTrims.has(_);return t`<div class="signal-row ${s.is_winner?"winner":""}">
                            <div class="signal-row-head">
                              <span class="signal-row-title">
                                <span class="row-label">${N}</span>
                                <span class="chip">${E}</span>
                                ${s.area_name?r:t`<button
                                      type="button"
                                      @click=${()=>e.openHaPage("/config/devices/dashboard")}
                                      class="btn btn-text btn-compact"
                                    >
                                      ${e.t("presence_sys.assign_area_in_ha")}
                                    </button>`}
                                ${g?t`<span class="chip chip-warning">${e.t("presence_sys.low_rate_chip")}</span>`:r}
                                ${s.is_winner?t`<span class="chip chip-primary">${e.t("presence_sys.active_winner")}</span>`:r}
                              </span>
                              <span class="signal-meta">${He}</span>
                            </div>
                            <div class="signal-track" aria-hidden="true">
                              <div class="signal-fill" style=${b}></div>
                            </div>
                            ${_?t`<details
                                  ?open=${re}
                                  @toggle=${ce=>{let U=ce.currentTarget.open;e.openProxyTrims.has(_)!==U&&(U?e.openProxyTrims.add(_):e.openProxyTrims.delete(_),e.host.requestUpdate())}}
                                  class="sub-collapsible proxy-trim-details"
                                >
                                  <summary>${e.t("presence_sys.antenna_trim")}</summary>
                                  ${re?t`<div class="proxy-trim-body">
                                        <span class="help-text">${e.t("presence_sys.antenna_trim_help",{raw:s.raw_rssi!==null&&s.raw_rssi!==void 0?`${v(s.raw_rssi,e.hass,0)} dBm`:e.t("common.unknown"),offset:y})}</span>
                                        <div class="input-action-row">
                                          <button
                                            type="button"
                                            ?disabled=${!e.can("presence.write")}
                                            aria-label=${e.t("presence_sys.minus_one_db_aria",{proxy:E})}
                                            @click=${()=>{e.groups.setBleScannerOffset(_,p-1)}}
                                            class="btn btn-secondary btn-compact"
                                          >
                                            ${e.t("presence_sys.minus_one_db")}
                                          </button>
                                          <button
                                            type="button"
                                            ?disabled=${!e.can("presence.write")}
                                            aria-label=${e.t("presence_sys.plus_one_db_aria",{proxy:E})}
                                            @click=${()=>{e.groups.setBleScannerOffset(_,p+1)}}
                                            class="btn btn-secondary btn-compact"
                                          >
                                            ${e.t("presence_sys.plus_one_db")}
                                          </button>
                                          <button
                                            type="button"
                                            ?disabled=${!e.can("presence.write")}
                                            aria-label=${e.t("presence_sys.reset_trim_aria",{proxy:E})}
                                            @click=${()=>{e.groups.setBleScannerOffset(_,0)}}
                                            class="btn btn-text btn-compact"
                                          >
                                            ${e.t("action.reset")}
                                          </button>
                                        </div>
                                      </div>`:r}
                                </details>`:r}
                          </div>`}):t`<p class="empty-state">
                        ${e.t("presence_sys.empty_survey")}
                      </p>`}`})}

        ${Pe([e.advancedBleOpen,f?.ble_away_timeout_s,f?.ble_max_radius_m,f?.ble_max_velocity_mps,f?.ble_attenuation,m,e.localeOverlay],()=>{let s=Number(f?.ble_max_radius_m??12),_=m?Math.round(s*P*10)/10:s,N=Number(f?.ble_max_velocity_mps??3.5),E=m?Math.round(N*P*10)/10:N;return t`<details
              id="card-advanced-ble-settings"
              ?open=${e.advancedBleOpen}
              @toggle=${S=>{let b=S.currentTarget.open;e.advancedBleOpen!==b&&(e.advancedBleOpen=b,e.host.requestUpdate())}}
              class="card"
            >
              <summary class="card-header">
                <span class="card-heading">
                  <span class="card-title">${e.t("card.advanced_ble")}</span>
                  <span class="card-subtitle">
                    ${e.t("presence_sys.advanced_subtitle")}
                  </span>
                </span>
              </summary>
              ${e.advancedBleOpen?t`<div class="card-content settings-list">
                    ${A({forId:"sys-ble_away_timeout_s",label:e.t("presence_sys.away_timeout"),description:e.t("presence_sys.away_timeout_desc"),control:t`<input
                        type="number"
                        id="sys-ble_away_timeout_s"
                        min=${String(c.ble_away_timeout_min_s)}
                        max=${String(c.ble_away_timeout_max_s)}
                        step="15"
                        .value=${K(String(f?.ble_away_timeout_s??180))}
                        @change=${S=>{let b=S.currentTarget,p=Number(b.value);if(!Number.isFinite(p)){b.value=String(f?.ble_away_timeout_s??180);return}let y=Math.max(c.ble_away_timeout_min_s,Math.min(c.ble_away_timeout_max_s,Math.round(p)));b.value=String(y),e.entity.stageSystemSetting("ble_away_timeout_s",y,"sys-ble_away_timeout_s")}}
                      />`})}
                    ${A({forId:"sys-ble_max_radius_m",label:m?e.t("presence_sys.max_radius_ft"):e.t("presence_sys.max_radius"),description:m?e.t("presence_sys.max_radius_ft_desc"):e.t("presence_sys.max_radius_desc"),control:t`<input
                        type="number"
                        id="sys-ble_max_radius_m"
                        min=${String(m?Math.round(c.ble_max_radius_min_m*P*10)/10:c.ble_max_radius_min_m)}
                        max=${String(m?Math.round(c.ble_max_radius_max_m*P):c.ble_max_radius_max_m)}
                        step=${m?"1":"0.5"}
                        .value=${K(String(_))}
                        @change=${S=>{let b=S.currentTarget,p=Number(b.value);if(!Number.isFinite(p)){b.value=String(_);return}let y=m?Math.max(c.ble_max_radius_min_m,Math.min(c.ble_max_radius_max_m,Math.round(p/P*100)/100)):Math.max(c.ble_max_radius_min_m,Math.min(c.ble_max_radius_max_m,Math.round(p*100)/100)),q=m?Math.round(y*P*10)/10:y;b.value=String(q),e.entity.stageSystemSetting("ble_max_radius_m",y,"sys-ble_max_radius_m")}}
                      />`})}
                    ${A({forId:"sys-ble_max_velocity_mps",label:m?e.t("presence_sys.max_speed_fps"):e.t("presence_sys.max_speed"),description:m?e.t("presence_sys.max_speed_fps_desc"):e.t("presence_sys.max_speed_desc"),control:t`<input
                        type="number"
                        id="sys-ble_max_velocity_mps"
                        min=${String(m?Math.round(c.ble_max_velocity_min_mps*P*10)/10:c.ble_max_velocity_min_mps)}
                        max=${String(m?Math.round(c.ble_max_velocity_max_mps*P):c.ble_max_velocity_max_mps)}
                        step="0.5"
                        .value=${K(String(E))}
                        @change=${S=>{let b=S.currentTarget,p=Number(b.value);if(!Number.isFinite(p)){b.value=String(E);return}let y=m?Math.max(c.ble_max_velocity_min_mps,Math.min(c.ble_max_velocity_max_mps,Math.round(p/P*100)/100)):Math.max(c.ble_max_velocity_min_mps,Math.min(c.ble_max_velocity_max_mps,Math.round(p*100)/100)),q=m?Math.round(y*P*10)/10:y;b.value=String(q),e.entity.stageSystemSetting("ble_max_velocity_mps",y,"sys-ble_max_velocity_mps")}}
                      />`})}
                    ${A({forId:"sys-ble_attenuation",label:e.t("presence_sys.attenuation"),description:e.t("presence_sys.attenuation_desc"),control:t`<input
                        type="number"
                        id="sys-ble_attenuation"
                        min=${String(c.ble_attenuation_min)}
                        max=${String(c.ble_attenuation_max)}
                        step="0.1"
                        .value=${K(String(f?.ble_attenuation??2.2))}
                        @change=${S=>{let b=S.currentTarget,p=Number(b.value);if(!Number.isFinite(p)){b.value=String(f?.ble_attenuation??2.2);return}let y=Math.max(c.ble_attenuation_min,Math.min(c.ble_attenuation_max,Math.round(p*100)/100));b.value=String(y),e.entity.stageSystemSetting("ble_attenuation",y,"sys-ble_attenuation")}}
                      />`})}
                  </div>`:r}
            </details>`})}
      </div>
    </div>
  </section>`}var Fe=class extends bn{static styles=[on,yn,dn,_n,mn,un];bleDeltaUnsub=null;onStoreBound(l){this.bleDeltaUnsub?.(),this.bleDeltaUnsub=null,!(!l||!this.isConnected)&&(this.bleDeltaUnsub=l.subscribeBleSurveyDelta(()=>{this.requestUpdate()}))}disconnectedCallback(){this.bleDeltaUnsub?.(),this.bleDeltaUnsub=null,super.disconnectedCallback()}firstUpdated(){this.store?.pendingScrollCardId&&this.store.host.requestUpdate()}render(){let l=this.store;return l?Yn(l):r}};typeof customElements<"u"&&!customElements.get("latter-system-presence-view")&&customElements.define("latter-system-presence-view",Fe);export{Fe as LatterSystemPresenceView,Yn as renderSystemPresenceView,Kn as resolveBleCalibrationQuietNotice};
/*! Bundled license information:

lit-html/directives/guard.js:
  (**
   * @license
   * Copyright 2018 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)
*/
