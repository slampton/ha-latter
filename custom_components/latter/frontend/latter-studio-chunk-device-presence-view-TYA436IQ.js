// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{p as V,r as z}from"./latter-studio-chunk-chunk-SXOGTIS3.js";import{b as k,d as N,e as E}from"./latter-studio-chunk-chunk-IDUQRCIC.js";import"./latter-studio-chunk-chunk-ABFC24SB.js";import"./latter-studio-chunk-chunk-ZR45K5YS.js";import"./latter-studio-chunk-chunk-NJTVX62J.js";import{b as l,d as r,j as p}from"./latter-studio-chunk-chunk-J56WCRRA.js";import{Ba as s,c as a}from"./latter-studio-chunk-chunk-LMBRJ3LB.js";var g=3.28084;function X(e){let v=e.state,t=v?.config||{},x=v?.system_config,P=String(e.hass?.config?.unit_system?.length||"").toLowerCase(),o=P==="mi"||P==="ft",b=t.kind==="ble_tag",R=t.ble_beacon_enabled??e.entity.getPref("ble_beacon_enabled")?.value,S=b||!!R,_=e.can("devices.write"),h=v?.live?.ble_detected_ref_power,L=h!=null&&Number.isFinite(Number(h)),G=L?e.t("dev_presence.ref_power_placeholder_detected",{dbm:s(Number(h),e.hass,0)}):e.t("common.auto"),C=t.ble_ref_power!==null&&t.ble_ref_power!==void 0?String(t.ble_ref_power):"",M=b?v?.live?.ble_transmitter_status:null,B=String(M?.tx_power||"").trim(),T=String(M?.advertise_mode||"").trim(),I=B.toLowerCase().replace(/[^a-z]/g,""),j=T.toLowerCase().replace(/[^a-z]/g,""),U=!!M&&(I==="ultralow"||I==="low"||j==="lowpower"),D=e.entity.getPref("ble_beacon_mode"),A=e.entity.isDevicePrefManagedByGroup("ble_beacon_mode"),F=()=>l`<div class="stacked-field">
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
        .value=${p(String(t.ble_target_address||""))}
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
        min=${String(a.ble_ref_power_min_dbm)}
        max=${String(a.ble_ref_power_max_dbm)}
        step="1"
        aria-describedby="ble-ref-power-help"
        placeholder=${G}
        .value=${p(C)}
        @change=${n=>{let f=n.currentTarget,w=f.value.trim();if(w===""){e.entity.stageDeviceSetting("ble_ref_power",null,"cfg-ble_ref_power");return}let y=Number(w);if(!Number.isFinite(y)){f.value=C;return}let $=Math.max(a.ble_ref_power_min_dbm,Math.min(a.ble_ref_power_max_dbm,Math.round(y)));f.value=String($),e.entity.stageDeviceSetting("ble_ref_power",$,"cfg-ble_ref_power")}}
      />
      <span id="ble-ref-power-help" class="help-text">
        ${e.t("dev_presence.ref_power_help")}
      </span>
    </div>`;return l`<section id="view-presence">
    ${z(e)}

    <div class="columns">
      <div class="column">
        ${k({title:e.t("dev_presence.card_area_tracking"),headerActions:A&&S&&D?l`<span class="group-managed-hint">
                ${e.t("dev_common.managed_by_group",{group:A})}
              </span>`:r,footerActions:l`<button
            type="button"
            id="btn-presence-open-areas"
            @click=${()=>e.openSystemSection("area_tracking","card-area-presence")}
            class="btn btn-text"
          >
            ${e.t("dev_presence.open_area_presence")}
          </button>`,contentClass:"settings-list",body:l`${b?r:E({id:"cfg-ble_beacon_enabled",label:e.t("dev_presence.track_ble_label"),description:e.t("dev_presence.track_ble_desc"),disabled:!_,checked:!!R,onChange:n=>e.entity.stageDeviceSetting("ble_beacon_enabled",n,"cfg-ble_beacon_enabled")})}
            ${S?l`${b?r:E({id:"cfg-ble_auto_switch",label:e.tPrefLabel("ble_auto_switch"),description:e.t("dev_presence.auto_switch_desc"),disabled:!_,checked:!!t.ble_auto_switch,onChange:n=>e.entity.stageDeviceSetting("ble_auto_switch",n,"cfg-ble_auto_switch")})}
                  ${N({id:"cfg-default_area",label:e.t("dev_presence.fallback_area_label"),description:e.t("dev_presence.fallback_area_desc"),disabled:!_,value:t.default_area,choices:v?.catalog?.areas,emptyOptionLabel:e.t("dev_presence.fallback_area_auto"),onChange:n=>e.entity.stageDeviceSetting("default_area",n,"cfg-default_area")})}
                  ${D?V(e,D,void 0,e.t("dev_presence.ble_beacon_mode_desc")):r}`:N({id:"cfg-default_area",label:e.t("dev_presence.assigned_area_label"),description:e.t("dev_presence.assigned_area_desc"),disabled:!_,value:t.default_area,choices:v?.catalog?.areas,emptyOptionLabel:e.t("dev_overview.unassigned_option"),onChange:n=>e.entity.stageDeviceSetting("default_area",n,"cfg-default_area")})}`})}
      </div>

      <div class="column">
        ${S?k({id:"card-ble-identity",handoffActive:e.isHandoffTarget("card-ble-identity"),title:e.t("dev_presence.card_ble_identity"),contentClass:"stack",body:l`${b?F():r}
                ${U?l`<div id="ble-companion-power-tip" class="alert">
                      <div class="alert-body">
                        <strong>${e.t("dev_presence.companion_low_title")}</strong>
                        <span>
                          ${e.t("dev_presence.companion_low_body",{txPower:B||e.t("dev_presence.companion_default_power"),modeSuffix:T?e.t("dev_presence.companion_mode_suffix",{mode:T}):"",refSuffix:L?e.t("dev_presence.companion_ref_suffix",{dbm:s(Number(h),e.hass,0)}):""})}
                        </span>
                      </div>
                    </div>`:r}
                ${(()=>{let n=Number(x?.ble_attenuation??2.2),f=Number(x?.ble_max_radius_m??12),w=o?`${s(Math.round(f*g*10)/10,e.hass,1)} ft`:`${s(f,e.hass,1)} m`,y=Number(x?.ble_away_timeout_s??180),$=t.ble_device_attenuation!==null&&t.ble_device_attenuation!==void 0?String(t.ble_device_attenuation):"",H=t.ble_device_max_radius_m!==null&&t.ble_device_max_radius_m!==void 0?String(o?Math.round(Number(t.ble_device_max_radius_m)*g*10)/10:t.ble_device_max_radius_m):"",O=t.ble_device_away_timeout_s!==null&&t.ble_device_away_timeout_s!==void 0?String(t.ble_device_away_timeout_s):"";return l`<details class="sub-collapsible">
                    <summary>${e.t("dev_presence.advanced_overrides")}</summary>
                    <div class="stack">
                      ${b?r:l`${F()}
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
                                .value=${p(String(t.ble_beacon_uuid||""))}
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
                          min=${String(a.ble_attenuation_min)}
                          max=${String(a.ble_attenuation_max)}
                          step="0.1"
                          aria-describedby="ble-dev-atten-help"
                          placeholder=${e.t("dev_presence.system_default_placeholder",{val:s(n,e.hass,1)})}
                          .value=${p($)}
                          @change=${m=>{let i=m.currentTarget,u=i.value.trim();if(u===""){e.entity.stageDeviceSetting("ble_device_attenuation",null,"cfg-ble_device_attenuation");return}let d=Number(u);if(!Number.isFinite(d)){i.value=$;return}let c=Math.max(a.ble_attenuation_min,Math.min(a.ble_attenuation_max,Math.round(d*100)/100));i.value=String(c),e.entity.stageDeviceSetting("ble_device_attenuation",c,"cfg-ble_device_attenuation")}}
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
                          min=${String(o?Math.round(a.ble_max_radius_min_m*g*10)/10:a.ble_max_radius_min_m)}
                          max=${String(o?Math.round(a.ble_max_radius_max_m*g):a.ble_max_radius_max_m)}
                          step=${o?"1":"0.5"}
                          aria-describedby="ble-dev-radius-help"
                          placeholder=${e.t("dev_presence.system_default_placeholder",{val:w})}
                          .value=${p(H)}
                          @change=${m=>{let i=m.currentTarget,u=i.value.trim();if(u===""){e.entity.stageDeviceSetting("ble_device_max_radius_m",null,"cfg-ble_device_max_radius_m");return}let d=Number(u);if(!Number.isFinite(d)){i.value=H;return}let c=o?Math.max(a.ble_max_radius_min_m,Math.min(a.ble_max_radius_max_m,Math.round(d/g*10)/10)):Math.max(a.ble_max_radius_min_m,Math.min(a.ble_max_radius_max_m,Math.round(d*10)/10)),W=o?Math.round(c*g*10)/10:c;i.value=String(W),e.entity.stageDeviceSetting("ble_device_max_radius_m",c,"cfg-ble_device_max_radius_m")}}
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
                          min=${String(a.ble_away_timeout_min_s)}
                          max=${String(a.ble_away_timeout_max_s)}
                          step="15"
                          aria-describedby="ble-dev-away-help"
                          placeholder=${e.t("dev_presence.system_default_placeholder",{val:`${s(y,e.hass,0)} s`})}
                          .value=${p(O)}
                          @change=${m=>{let i=m.currentTarget,u=i.value.trim();if(u===""){e.entity.stageDeviceSetting("ble_device_away_timeout_s",null,"cfg-ble_device_away_timeout_s");return}let d=Number(u);if(!Number.isFinite(d)){i.value=O;return}let c=Math.max(a.ble_away_timeout_min_s,Math.min(a.ble_away_timeout_max_s,Math.round(d)));i.value=String(c),e.entity.stageDeviceSetting("ble_device_away_timeout_s",c,"cfg-ble_device_away_timeout_s")}}
                        />
                        <span id="ble-dev-away-help" class="help-text">
                          ${e.t("dev_presence.override_away_timeout_help",{val:s(y,e.hass,0)})}
                        </span>
                      </div>
                    </div>
                  </details>`})()}`}):r}
      </div>
    </div>
  </section>`}export{X as renderDevicePresenceView};
