// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{p as n,r as y,t as l}from"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{b as a}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import"./latter-studio-chunk-chunk-QZFC6OT2.js";import"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as d,d as i}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import"./latter-studio-chunk-chunk-PO635SOY.js";var f=new Set(["button","switch","select","number"]);function S(e){let m=e.state?.capabilities?.has_battery===!1,r=e.entity.getPrefs(["tap_to_wake","pickup_to_wake","battery_screen_timeout","docked_idle_timeout","battery_hibernate_timeout"]),_=e.entity.getPrefs(["do_not_disturb","notify_wake_policy","dnd_allow_critical"]),u=e.entity.getPrefs(["bedtime_active","bedtime_display","bedtime_brightness","bedtime_mute_wake_word","bedtime_schedule","bedtime_start_hour","bedtime_end_hour"]),h=!!u.find(t=>t.key==="bedtime_schedule")?.value,s=u.filter(t=>h||t.key!=="bedtime_start_hour"&&t.key!=="bedtime_end_hour"),c=e.entity.getSectionItems("battery"),p=c.filter(t=>f.has(t.domain)),b=c.filter(t=>!f.has(t.domain)),v=c.length>0,g=!r.length&&!_.length&&!s.length&&!v,w=e.entity.isDevicePrefManagedByGroup("docked_idle_timeout")||e.entity.isDevicePrefManagedByGroup("tap_to_wake"),o=t=>{switch(t){case"tap_to_wake":return e.t("dev_power.tap_to_wake_desc");case"pickup_to_wake":return e.t("dev_power.pickup_to_wake_desc");case"battery_screen_timeout":return e.t("dev_power.battery_screen_timeout_desc");case"docked_idle_timeout":return m?e.t("dev_power.idle_screen_timeout_desc"):e.t("dev_power.docked_idle_timeout_desc");case"battery_hibernate_timeout":return e.t("dev_power.battery_hibernate_timeout_desc");case"do_not_disturb":return e.t("dev_power.do_not_disturb_desc");case"bedtime_active":return e.t("dev_power.bedtime_mode_desc");case"bedtime_schedule":return e.t("dev_power.bedtime_schedule_desc");case"bedtime_display":return e.t("dev_power.bedtime_idle_display_desc");default:return}};return d`<section id="view-power">
    ${y(e)}

    <div class="columns">
      <div class="column">
        ${r.length?d`<div
              id="card-sleep-wake"
              class="card${e.isHandoffTarget("card-sleep-wake")?" handoff-active":""}"
              data-entity-card
            >
              <div class="card-header">
                <div class="card-heading">
                  <h2 class="card-title">${e.t("dev_power.card_sleep_wake")}</h2>
                </div>
                ${w?d`<div class="card-header-actions">
                      <span class="group-managed-hint">
                        ${e.t("dev_common.managed_by_group",{group:w})}
                      </span>
                    </div>`:i}
              </div>
              <div class="card-content settings-list">
                ${r.map(t=>n(e,t,t.key==="docked_idle_timeout"&&m?e.t("dev_power.idle_screen_timeout_label"):void 0,o(t.key)))}
              </div>
            </div>`:g?a({title:e.t("view.power"),body:d`<p class="empty-state">${e.t("dev_power.empty")}</p>`}):i}
        ${v?a({id:"card-power-battery",title:e.t("dev_power.card_power_battery"),contentClass:"stack",body:d`${p.length?d`<div class="settings-list">
                      ${p.map(t=>l(e,t))}
                    </div>`:i}
                ${b.length?d`<div class="kv-list">
                      ${b.map(t=>l(e,t))}
                    </div>`:i}`}):i}
      </div>
      <div class="column">
        ${_.length?a({id:"card-dnd-notifications",title:e.t("dev_power.card_dnd_notifications"),subtitle:e.t("dev_power.card_dnd_notifications_subtitle"),contentClass:"settings-list",body:d`${_.map(t=>n(e,t,void 0,o(t.key)))}`}):i}
        ${s.length?a({id:"card-bedtime-mode",handoffActive:e.isHandoffTarget("card-bedtime-mode"),title:e.t("dev_power.card_bedtime"),subtitle:e.t("dev_power.card_bedtime_subtitle"),contentClass:"settings-list",body:d`${s.map(t=>n(e,t,void 0,o(t.key)))}`}):i}
      </div>
    </div>
  </section>`}export{S as renderDevicePowerView};
