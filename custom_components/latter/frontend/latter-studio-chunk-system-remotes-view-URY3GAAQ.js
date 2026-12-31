// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{o as I}from"./latter-studio-chunk-chunk-FVFIYKWZ.js";import{b as m}from"./latter-studio-chunk-chunk-FH3XYC43.js";import"./latter-studio-chunk-chunk-5E5URMMY.js";import{o as x}from"./latter-studio-chunk-chunk-QZFC6OT2.js";import{o as f}from"./latter-studio-chunk-chunk-73ZRGB34.js";import{b as s,d as L,i as r,j as E,k as A,o as y,q as g}from"./latter-studio-chunk-chunk-7YOO2JEV.js";import{Ia as O,c as d}from"./latter-studio-chunk-chunk-PO635SOY.js";function X(e){let h=e.state,c=h?.system_config,n=h?.catalog||{},u=c?.remotes_list||[],p=c?.volume_overrides||[],v=c?.remote_groups||[],S=n.areas||[],C=x(n),G=n.volume_targets||n.remotes||[],R=u.filter(Boolean),M=t=>{let i=(n.remotes||[]).find(l=>l.id===t);return O(i?.name,t)},o=e.can("system.write");return s`<section id="view-remotes">
    <div class="columns">
      <div class="column">
        ${m({title:e.t("card.remote_controls"),subtitle:e.t("remotes.controls_subtitle"),headerActions:s`<button
            type="button"
            ?disabled=${!o||u.length>=f.remotes_list}
            @click=${()=>e.entity.addStringListRow("remotes_list","",f.remotes_list)}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("remotes.add_remote")}
          </button>`,body:I({id:"remotes-list",items:u,choices:n.remotes,disabled:!o,emptyOptionLabel:e.t("remotes.choose_remote"),emptyStateText:e.t("remotes.empty_remotes"),selectAriaLabel:e.t("remotes.remote_aria"),removeAriaLabel:e.t("remotes.remove_remote"),slotLabel:t=>t===0?e.t("remotes.slot_primary"):e.t("remotes.slot_n",{index:t+1}),onReorder:(t,i)=>e.entity.reorderStringListRows("remotes_list",t,i),onChange:(t,i)=>e.entity.updateStringListRow("remotes_list",t,i),onRemove:t=>e.entity.removeStringListRow("remotes_list",t)})})}

        ${m({id:"card-volume-overrides",title:e.t("card.volume_overrides"),subtitle:e.t("remotes.overrides_subtitle"),headerActions:s`<button
            type="button"
            ?disabled=${!o||p.length>=d.volume_overrides_max}
            @click=${()=>e.entity.addVolumeOverrideRow()}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("remotes.add_override")}
          </button>`,body:s`<div id="volume-overrides-list" class="stack">
            ${p.length?p.map((t,i)=>s`<div class="list-row">
                    <div class="list-row-main">
                      <div class="stacked-field">
                        <span class="field-label">${e.t("remotes.when_playing_on")}</span>
                        <select
                          aria-label=${e.t("remotes.speaker_aria")}
                          ?disabled=${!o}
                          .value=${r(t.speaker)}
                          @change=${l=>e.entity.updateVolumeOverrideRow(i,"speaker",l.currentTarget.value)}
                        >
                          ${y(C,t.speaker,e.t("remotes.choose_speaker"))}
                        </select>
                      </div>
                      <div class="stacked-field">
                        <span class="field-label">${e.t("remotes.change_volume_on")}</span>
                        <select
                          aria-label=${e.t("remotes.volume_target_aria")}
                          ?disabled=${!o}
                          .value=${r(t.target)}
                          @change=${l=>e.entity.updateVolumeOverrideRow(i,"target",l.currentTarget.value)}
                        >
                          ${y(G,t.target,e.t("remotes.choose_volume_target"))}
                        </select>
                      </div>
                    </div>
                    ${g(e.t("remotes.remove_override_aria"),()=>e.entity.removeVolumeOverrideRow(i),!o)}
                  </div>`):s`<p class="empty-state">${e.t("remotes.empty_overrides")}</p>`}
          </div>`})}
      </div>

      <div class="column">
        ${m({id:"card-remote-groups",handoffActive:e.isHandoffTarget("card-remote-groups"),title:e.t("card.remote_groups"),subtitle:e.t("remotes.groups_subtitle"),headerActions:s`<button
            type="button"
            ?disabled=${!o||v.length>=d.remote_groups_max}
            @click=${()=>e.entity.addRemoteGroupRow()}
            class="btn btn-secondary btn-compact"
          >
            ${e.t("remotes.add_group")}
          </button>`,body:s`<div id="remote-groups-list" class="stack">
            ${v.length?A(v,t=>t.id,(t,i)=>{let l=Array.isArray(t.remotes)?t.remotes:[],k=l.filter(a=>R.includes(a)).concat(R.filter(a=>!l.includes(a))),w=`rg-name-${t.id}`,T=`rg-area-${t.id}`,V=!t.area_id||S.some(a=>a.id===t.area_id);return s`<div class="list-block">
                      <div class="list-row-head">
                        <div class="list-row-main">
                          <div class="stacked-field">
                            <label for=${w}>${e.t("remotes.group_name")}</label>
                            <input
                              type="text"
                              id=${w}
                              ?disabled=${!o}
                              maxlength=${String(d.remote_group_name_max_len)}
                              placeholder=${e.t("remotes.group_name_placeholder")}
                              .value=${E(t.name||"")}
                              @change=${a=>e.entity.updateRemoteGroupField(t.id,"name",a.currentTarget.value)}
                            />
                          </div>
                          <div class="stacked-field">
                            <label for=${T}>${e.t("remotes.loads_in_area")}</label>
                            <select
                              id=${T}
                              ?disabled=${!o}
                              aria-label=${e.t("remotes.area_aria")}
                              .value=${r(t.area_id||"")}
                              @change=${a=>e.entity.updateRemoteGroupField(t.id,"area_id",a.currentTarget.value)}
                            >
                              <option value="" .selected=${r(!t.area_id)}>
                                ${e.t("remotes.no_area_option")}
                              </option>
                              ${!V&&t.area_id?s`<option value=${t.area_id} .selected=${r(!0)} disabled>
                                    ${e.t("common.missing_suffix",{id:t.area_id})}
                                  </option>`:L}
                              ${S.map(a=>s`<option value=${a.id} .selected=${r(a.id===t.area_id)}>
                                    ${a.name}
                                  </option>`)}
                            </select>
                          </div>
                        </div>
                        ${g(e.t("remotes.delete_group_aria",{name:t.name||t.id}),()=>e.entity.removeRemoteGroupRow(t.id),!o)}
                      </div>
                      <div class="stacked-field">
                        <span id=${`rg-remotes-${i}`} class="field-label">
                          ${e.t("remotes.group_remotes_label")}
                        </span>
                        <div role="group" aria-labelledby=${`rg-remotes-${i}`} class="pill-list">
                          ${k.length?k.map(a=>{let _=l.indexOf(a),$=_>=0,b=M(a),H=$?_===0?e.t("remotes.primary_badge",{name:b}):e.t("remotes.numbered_badge",{index:_+1,name:b}):e.t("remotes.add_badge",{name:b});return s`<span class="pill ${$?"enabled":""}">
                                  <button
                                    type="button"
                                    ?disabled=${!o}
                                    aria-pressed=${$?"true":"false"}
                                    @click=${()=>e.entity.toggleRemoteInGroup(t.id,a)}
                                    class="pill-toggle"
                                  >
                                    ${H}
                                  </button>
                                </span>`}):s`<span class="help-text">
                                ${e.t("remotes.add_remotes_first")}
                              </span>`}
                        </div>
                      </div>
                    </div>`}):s`<p class="empty-state">${e.t("remotes.empty_groups")}</p>`}
          </div>`})}
      </div>
    </div>
  </section>`}export{X as renderSystemRemotesView};
