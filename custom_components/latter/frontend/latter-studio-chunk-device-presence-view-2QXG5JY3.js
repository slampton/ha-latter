// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{p as O,r as V}from"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{b as D,d as N,e as E}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import"./latter-studio-chunk-chunk-QZFC6OT2.js";import"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as l,d as c,j as p}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ca as s,c as t}from"./latter-studio-chunk-chunk-PO635SOY.js";var f=3.28084;function Q(e){let v=e.state,a=v?.config||{},x=v?.system_config,P=String(e.hass?.config?.unit_system?.length||"").toLowerCase(),o=P==="mi"||P==="ft",b=a.kind==="ble_tag",S=b||!!a.native_ble_tracking,_=e.can("devices.write"),h=v?.live?.ble_detected_ref_power,R=h!=null&&Number.isFinite(Number(h)),z=R?e.t("dev_presence.ref_power_placeholder_detected",{dbm:s(Number(h),e.hass,0)}):e.t("common.auto"),L=a.ble_ref_power!==null&&a.ble_ref_power!==void 0?String(a.ble_ref_power):"",M=b?v?.live?.ble_transmitter_status:null,C=String(M?.tx_power||"").trim(),k=String(M?.advertise_mode||"").trim(),B=C.toLowerCase().replace(/[^a-z]/g,""),G=k.toLowerCase().replace(/[^a-z]/g,""),j=!!M&&(B==="ultralow"||B==="low"||G==="lowpower"),T=e.entity.getPref("ble_beacon_mode"),I=e.entity.isDevicePrefManagedByGroup("ble_beacon_mode"),A=()=>l`<div class="stacked-field">
      <label for="cfg-ble_target_address">
        ${e.t("dev_presence.target_addr_label")}
      </label>
      <input
        type="text"
        id="cfg-ble_target_address"
        ?disabled=${!_}
        spellcheck="false"
        autocorrect="off"
        autocapitalize="none"
        aria-describedby="ble-target-addr-help"
        placeholder=${e.t("dev_presence.target_addr_placeholder")}
        .value=${p(String(a.ble_target_address||""))}
        @change=${n=>e.entity.stageDeviceSetting("ble_target_address",n.currentTarget.value.trim(),"cfg-ble_target_address")}
      />
      <span id="ble-target-addr-help" class="help-text">
        ${b?e.t("dev_presence.target_addr_help_ble_tag"):e.t("dev_presence.target_addr_help")}
      </span>
    </div>
    <div class="stacked-field">
      <label for="cfg-ble_ref_power">
        ${e.t("dev_presence.ref_power_label")}
      </label>
      <input
        type="number"
        id="cfg-ble_ref_power"
        ?disabled=${!_}
        min=${String(t.ble_ref_power_min_dbm)}
        max=${String(t.ble_ref_power_max_dbm)}
        step="1"
        aria-describedby="ble-ref-power-help"
        placeholder=${z}
        .value=${p(L)}
        @change=${n=>{let g=n.currentTarget,w=g.value.trim();if(w===""){e.entity.stageDeviceSetting("ble_ref_power",null,"cfg-ble_ref_power");return}let y=Number(w);if(!Number.isFinite(y)){g.value=L;return}let $=Math.max(t.ble_ref_power_min_dbm,Math.min(t.ble_ref_power_max_dbm,Math.round(y)));g.value=String($),e.entity.stageDeviceSetting("ble_ref_power",$,"cfg-ble_ref_power")}}
      />
      <span id="ble-ref-power-help" class="help-text">
        ${e.t("dev_presence.ref_power_help")}
      </span>
    </div>`;return l`<section id="view-presence">
    ${V(e)}

    <div class="columns">
      <div class="column">
        ${D({title:e.t("dev_presence.card_area_tracking"),headerActions:I&&S&&T?l`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:I})}
              </span>`:c,footerActions:l`<button
            type="button"
            id="btn-presence-open-areas"
            @click=${()=>e.openSystemSection("area_tracking","card-area-presence")}
            class="btn btn-text"
          >
            ${e.t("dev_presence.open_area_presence")}
          </button>`,contentClass:"settings-list",body:l`${b?c:E({id:"cfg-native_ble_tracking",label:e.t("dev_presence.track_ble_label"),description:e.t("dev_presence.track_ble_desc"),disabled:!_,checked:!!a.native_ble_tracking,onChange:n=>e.entity.stageDeviceSetting("native_ble_tracking",n,"cfg-native_ble_tracking")})}
            ${S?l`${b?c:E({id:"cfg-ble_auto_switch",label:e.tPrefLabel("ble_auto_switch"),description:e.t("dev_presence.auto_switch_desc"),disabled:!_,checked:!!a.ble_auto_switch,onChange:n=>e.entity.stageDeviceSetting("ble_auto_switch",n,"cfg-ble_auto_switch")})}
                  ${N({id:"cfg-default_area",label:e.t("dev_presence.fallback_area_label"),description:e.t("dev_presence.fallback_area_desc"),disabled:!_,value:a.default_area,choices:v?.catalog?.areas,emptyOptionLabel:e.t("dev_presence.fallback_area_auto"),onChange:n=>e.entity.stageDeviceSetting("default_area",n,"cfg-default_area")})}
                  ${T?O(e,T,void 0,e.t("dev_presence.ble_beacon_mode_desc")):c}`:N({id:"cfg-default_area",label:e.t("dev_presence.assigned_area_label"),description:e.t("dev_presence.assigned_area_desc"),disabled:!_,value:a.default_area,choices:v?.catalog?.areas,emptyOptionLabel:e.t("dev_overview.unassigned_option"),onChange:n=>e.entity.stageDeviceSetting("default_area",n,"cfg-default_area")})}`})}
      </div>

      <div class="column">
        ${S?D({id:"card-ble-identity",handoffActive:e.isHandoffTarget("card-ble-identity"),title:e.t("dev_presence.card_ble_identity"),contentClass:"stack",body:l`${b?A():c}
                ${j?l`<div id="ble-companion-power-tip" class="alert">
                      <div class="alert-body">
                        <strong>${e.t("dev_presence.companion_low_title")}</strong>
                        <span>
                          ${e.t("dev_presence.companion_low_body",{txPower:C||e.t("dev_presence.companion_default_power"),modeSuffix:k?e.t("dev_presence.companion_mode_suffix",{mode:k}):"",refSuffix:R?e.t("dev_presence.companion_ref_suffix",{dbm:s(Number(h),e.hass,0)}):""})}
                        </span>
                      </div>
                    </div>`:c}
                ${(()=>{let n=Number(x?.ble_attenuation??2.2),g=Number(x?.ble_max_radius_m??12),w=o?`${s(Math.round(g*f*10)/10,e.hass,1)} ft`:`${s(g,e.hass,1)} m`,y=Number(x?.ble_away_timeout_s??180),$=a.ble_device_attenuation!==null&&a.ble_device_attenuation!==void 0?String(a.ble_device_attenuation):"",F=a.ble_device_max_radius_m!==null&&a.ble_device_max_radius_m!==void 0?String(o?Math.round(Number(a.ble_device_max_radius_m)*f*10)/10:a.ble_device_max_radius_m):"",H=a.ble_device_away_timeout_s!==null&&a.ble_device_away_timeout_s!==void 0?String(a.ble_device_away_timeout_s):"";return l`<details class="sub-collapsible">
                    <summary>${e.t("dev_presence.advanced_overrides")}</summary>
                    <div class="stack">
                      ${b?c:l`${A()}
                            <div class="stacked-field">
                              <label for="cfg-ble_beacon_uuid">
                                ${e.t("dev_presence.ibeacon_uuid_label")}
                              </label>
                              <input
                                type="text"
                                id="cfg-ble_beacon_uuid"
                                ?disabled=${!_}
                                spellcheck="false"
                                autocorrect="off"
                                autocapitalize="none"
                                placeholder=${e.t("dev_presence.ibeacon_uuid_placeholder")}
                                .value=${p(String(a.ble_beacon_uuid||""))}
                                @change=${m=>e.entity.stageDeviceSetting("ble_beacon_uuid",m.currentTarget.value.trim(),"cfg-ble_beacon_uuid")}
                              />
                            </div>`}
                      <div class="stacked-field">
                        <label for="cfg-ble_device_attenuation">
                          ${e.t("dev_presence.override_attenuation_label")}
                        </label>
                        <input
                          type="number"
                          id="cfg-ble_device_attenuation"
                          ?disabled=${!_}
                          min=${String(t.ble_attenuation_min)}
                          max=${String(t.ble_attenuation_max)}
                          step="0.1"
                          aria-describedby="ble-dev-atten-help"
                          placeholder=${e.t("dev_presence.system_default_placeholder",{val:s(n,e.hass,1)})}
                          .value=${p($)}
                          @change=${m=>{let i=m.currentTarget,u=i.value.trim();if(u===""){e.entity.stageDeviceSetting("ble_device_attenuation",null,"cfg-ble_device_attenuation");return}let d=Number(u);if(!Number.isFinite(d)){i.value=$;return}let r=Math.max(t.ble_attenuation_min,Math.min(t.ble_attenuation_max,Math.round(d*100)/100));i.value=String(r),e.entity.stageDeviceSetting("ble_device_attenuation",r,"cfg-ble_device_attenuation")}}
                        />
                        <span id="ble-dev-atten-help" class="help-text">
                          ${e.t("dev_presence.override_attenuation_help",{val:s(n,e.hass,1)})}
                        </span>
                      </div>
                      <div class="stacked-field">
                        <label for="cfg-ble_device_max_radius_m">
                          ${o?e.t("dev_presence.override_max_radius_ft_label"):e.t("dev_presence.override_max_radius_label")}
                        </label>
                        <input
                          type="number"
                          id="cfg-ble_device_max_radius_m"
                          ?disabled=${!_}
                          min=${String(o?Math.round(t.ble_max_radius_min_m*f*10)/10:t.ble_max_radius_min_m)}
                          max=${String(o?Math.round(t.ble_max_radius_max_m*f):t.ble_max_radius_max_m)}
                          step=${o?"1":"0.5"}
                          aria-describedby="ble-dev-radius-help"
                          placeholder=${e.t("dev_presence.system_default_placeholder",{val:w})}
                          .value=${p(F)}
                          @change=${m=>{let i=m.currentTarget,u=i.value.trim();if(u===""){e.entity.stageDeviceSetting("ble_device_max_radius_m",null,"cfg-ble_device_max_radius_m");return}let d=Number(u);if(!Number.isFinite(d)){i.value=F;return}let r=o?Math.max(t.ble_max_radius_min_m,Math.min(t.ble_max_radius_max_m,Math.round(d/f*10)/10)):Math.max(t.ble_max_radius_min_m,Math.min(t.ble_max_radius_max_m,Math.round(d*10)/10)),U=o?Math.round(r*f*10)/10:r;i.value=String(U),e.entity.stageDeviceSetting("ble_device_max_radius_m",r,"cfg-ble_device_max_radius_m")}}
                        />
                        <span id="ble-dev-radius-help" class="help-text">
                          ${e.t("dev_presence.override_max_radius_help",{val:w})}
                        </span>
                      </div>
                      <div class="stacked-field">
                        <label for="cfg-ble_device_away_timeout_s">
                          ${e.t("dev_presence.override_away_timeout_label")}
                        </label>
                        <input
                          type="number"
                          id="cfg-ble_device_away_timeout_s"
                          ?disabled=${!_}
                          min=${String(t.ble_away_timeout_min_s)}
                          max=${String(t.ble_away_timeout_max_s)}
                          step="15"
                          aria-describedby="ble-dev-away-help"
                          placeholder=${e.t("dev_presence.system_default_placeholder",{val:`${s(y,e.hass,0)} s`})}
                          .value=${p(H)}
                          @change=${m=>{let i=m.currentTarget,u=i.value.trim();if(u===""){e.entity.stageDeviceSetting("ble_device_away_timeout_s",null,"cfg-ble_device_away_timeout_s");return}let d=Number(u);if(!Number.isFinite(d)){i.value=H;return}let r=Math.max(t.ble_away_timeout_min_s,Math.min(t.ble_away_timeout_max_s,Math.round(d)));i.value=String(r),e.entity.stageDeviceSetting("ble_device_away_timeout_s",r,"cfg-ble_device_away_timeout_s")}}
                        />
                        <span id="ble-dev-away-help" class="help-text">
                          ${e.t("dev_presence.override_away_timeout_help",{val:s(y,e.hass,0)})}
                        </span>
                      </div>
                    </div>
                  </details>`})()}`}):c}
      </div>
    </div>
  </section>`}export{Q as renderDevicePresenceView};
