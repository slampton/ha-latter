/**
 * System tools view (`system_tools`, `D-020` / `D-040` / `D-064` / `D-066`).
 */

import { renderCard, renderSettingsRow } from "../components/controls.js";
import {
  handleRadioGroupArrowKey,
  renderExternalLinkHint,
} from "../components/controls/aria-helpers.js";
import { PROTOCOL_LIMITS, STUDIO_LIMITS, STUDIO_REV } from "../constants.js";
import { focusSafe, html, live, nothing, type TemplateResult } from "../lib/lit.js";
import type { StudioStore } from "../state/store.js";
import type { StudioBindingRole, StudioRoleBinding } from "../types.js";
import { formatCatalogEntityLabel } from "../utils/format.js";

const DOCS_URL = "https://github.com/slampton/ha-latter";
const ISSUES_URL = "https://github.com/slampton/ha-latter/issues";

export function renderSystemToolsView(store: StudioStore): TemplateResult {
  const data = store.state;
  const allDevices = data?.system_devices || [];
  const latterDevices = allDevices.filter((d) => d.kind !== "ble_tag");
  const bleTagCount = allDevices.length - latterDevices.length;
  const primaryCamera =
    (data?.system_config?.camera_entities || []).map((c) => String(c || "").trim()).find(Boolean) || "";
  const camConfigs = data?.system_config?.camera_configs || {};
  const primaryCamMeta = primaryCamera
    ? (data?.catalog?.cameras || []).find((c) => c.id === primaryCamera)
    : undefined;
  const primaryCameraLabel = primaryCamera
    ? String(camConfigs[primaryCamera]?.label || "").trim() || formatCatalogEntityLabel(primaryCamMeta?.name, primaryCamera)
    : "";

  const isPrivacyLocked = !store.can("privacy.shielded");
  const canTestIntercom = store.can("intercom.test") && !isPrivacyLocked;
  const canReadLogs = store.can("logs.read");
  const canManageBackup = store.can("backup.manage");
  const canAdminSecurity = store.can("security.admin");
  const canTestDoorbell = Boolean(canTestIntercom && primaryCamera && latterDevices.length > 0);
  const doorbellTestDescription = !primaryCamera
    ? store.t("tools_sys.doorbell_desc_no_cam")
    : !latterDevices.length
      ? store.t("tools_sys.doorbell_desc_no_dev")
      : store.t("tools_sys.doorbell_desc_ready", { camera: primaryCameraLabel });

  const annTitleErr = store.fieldErrors["ann-title"] || "";
  const annMessageErr = store.fieldErrors["ann-message"] || "";
  const sysPinErr = store.fieldErrors["sys-security-pin-input"] || "";
  const lanUrlErr = store.fieldErrors["sys-lan-media-base-url"] || "";
  const rbacErr = store.fieldErrors["rbac-user-id-input"] || "";
  const hasSystemPin = store.hasSystemSecurityPin;
  const isFullHaAdmin = !data?.session || data.session.role === "admin";
  const canEditPerimeterOverrides = canAdminSecurity && isFullHaAdmin;
  const roleBindings: ReadonlyArray<StudioRoleBinding> = data?.system_config?.studio_role_bindings || [];
  const haUsers = data?.catalog?.ha_users || [];
  const catalogAreas = data?.catalog?.areas || [];
  const haUserNameById = new Map(haUsers.map((u) => [u.id, u.name]));
  const areaNameById = new Map(catalogAreas.map((a) => [a.id, a.name]));
  const unboundHaUsers = haUsers.filter((u) => !roleBindings.some((b) => b.user_id === u.id));

  const formatBindingRole = (role: StudioBindingRole): string =>
    role === "msp_admin"
      ? store.t("tools_sys.rbac_role_site_operator")
      : role === "guest"
        ? store.t("tools_sys.rbac_role_guest")
        : store.t("tools_sys.rbac_role_member");

  const commitRoleBindings = (nextBindings: StudioRoleBinding[]): void => {
    store.entity.stageSystemSetting("studio_role_bindings", nextBindings, "rbac-user-id-input", 0);
    void store.entity.flushSystemSettings();
  };

  const addRoleBinding = (): void => {
    const uid = store.rbacUserIdDraft.trim();
    if (!uid) {
      store.setFieldError("rbac-user-id-input", store.t("tools_sys.rbac_user_required"));
      return;
    }
    if (roleBindings.some((b) => b.user_id === uid)) {
      store.setFieldError("rbac-user-id-input", store.t("tools_sys.rbac_user_duplicate"));
      return;
    }
    store.clearFieldError("rbac-user-id-input");
    const validAreas = new Set(catalogAreas.map((a) => a.id));
    const areaScope = Array.from(store.rbacAreaScopeDraft).filter((id) => validAreas.has(id));
    const nextEntry: StudioRoleBinding = {
      user_id: uid,
      role: store.rbacRoleDraft,
      site_scope: store.scopeContext.site_id || "primary",
      area_scope: areaScope,
    };
    store.rbacUserIdDraft = "";
    store.rbacAreaScopeDraft.clear();
    commitRoleBindings([...roleBindings, nextEntry]);
    store.host.requestUpdate();
  };
  const isBroadcast = store.announceMode === "broadcast";
  const effectiveAnnounceTarget =
    isBroadcast && store.announceTarget !== "all" && store.announceTarget !== "occupied_areas"
      ? "all"
      : store.announceTarget;

  const setAnnounceMode = (next: "notify" | "broadcast"): void => {
    store.announceMode = next;
    if (next === "broadcast" && store.announceTarget !== "all" && store.announceTarget !== "occupied_areas") {
      store.announceTarget = "all";
    }
    store.host.requestUpdate();
  };

  const sysInfo = data?.system_info;
  const haVer = sysInfo?.ha_version || store.hass?.config?.version || store.t("common.unknown");
  const rawIntVer = sysInfo?.integration_version || data?.version || "";
  const intVer = rawIntVer ? `v${rawIntVer}` : store.t("common.unknown");
  const protoRev = sysInfo?.supported_protocol_rev
    ? sysInfo.min_protocol_rev && sysInfo.min_protocol_rev !== sysInfo.supported_protocol_rev
      ? `v${sysInfo.min_protocol_rev}–v${sysInfo.supported_protocol_rev}`
      : `v${sysInfo.supported_protocol_rev}`
    : store.t("common.unknown");
  const studioRev = `rev ${String(sysInfo?.studio_rev ?? STUDIO_REV)}`;

  const renderIntercomShieldNotice = (): TemplateResult | typeof nothing =>
    isPrivacyLocked
      ? html`<div role="status" class="alert alert-info">
          <div class="alert-body">
            <strong>${store.t("privacy.shield_title")}</strong>
            <span>${store.t("privacy.shield_intercom_desc")}</span>
          </div>
        </div>`
      : nothing;

  const supportRows: ReadonlyArray<[string, string]> = [
    [store.t("support.ha_version"), haVer],
    [store.t("support.integration_version"), intVer],
    [store.t("support.protocol_rev"), protoRev],
    [store.t("support.studio_rev"), studioRev],
    [
      store.t("support.managed_devices"),
      store.t("support.managed_devices_value", {
        total: allDevices.length,
        displays: latterDevices.length,
        trackers: bleTagCount,
      }),
    ],
  ];

  return html`<section id="view-system_tools">
    <div class="columns">
      <div class="column">
        ${renderCard({
          id: "card-notifications-announcements",
          title: store.t("card.notifications_announcements"),
          subtitle: store.t("tools_sys.announce_subtitle"),
          contentClass: "stack",
          body: html`${renderIntercomShieldNotice()}
            <div
              role="radiogroup"
              aria-label=${store.t("tools_sys.announce_mode_aria")}
              @keydown=${(ev: KeyboardEvent) =>
                handleRadioGroupArrowKey(ev, ["notify", "broadcast"] as const, store.announceMode, setAnnounceMode, (next) => `[data-mode="${next}"]`)}
              class="segmented"
            >
              <button type="button" data-mode="notify" tabindex=${!isBroadcast ? "0" : "-1"} aria-checked=${String(!isBroadcast)} @click=${() => setAnnounceMode("notify")} role="radio">${store.t("tools_sys.screen_notification")}</button>
              <button type="button" data-mode="broadcast" tabindex=${isBroadcast ? "0" : "-1"} aria-checked=${String(isBroadcast)} @click=${() => setAnnounceMode("broadcast")} role="radio">${store.t("tools_sys.voice_broadcast")}</button>
            </div>

            <div class="stacked-field">
              <label for="ann-target">${store.t("tools_sys.target_label")}</label>
              <select
                id="ann-target"
                ?disabled=${isPrivacyLocked}
                .value=${live(effectiveAnnounceTarget)}
                @change=${(ev: Event) => {
                  store.announceTarget = (ev.currentTarget as HTMLSelectElement).value || "all";
                  store.host.requestUpdate();
                }}
              >
                <option value="all" .selected=${live(effectiveAnnounceTarget === "all")}>
                  ${store.t(isBroadcast ? "tools_sys.all_broadcast_speakers" : "tools_sys.all_displays")}
                </option>
                <option value="occupied_areas" .selected=${live(effectiveAnnounceTarget === "occupied_areas")}>${store.t("tools_sys.occupied_areas_only")}</option>
                ${!isBroadcast
                  ? latterDevices.map((d) => html`<option value=${d.device_slug} .selected=${live(effectiveAnnounceTarget === d.device_slug)}>${store.t("tools_sys.device_prefix", { title: d.title })}</option>`)
                  : nothing}
              </select>
            </div>

            ${!isBroadcast
              ? html`<div class="stacked-field">
                    <label for="ann-title">${store.t("tools_sys.notification_title")}</label>
                    <input
                      type="text"
                      id="ann-title"
                      ?disabled=${isPrivacyLocked}
                      maxlength=${String(STUDIO_LIMITS.announce_title_max_len)}
                      aria-invalid=${annTitleErr ? "true" : nothing}
                      aria-describedby=${annTitleErr ? "ann-title-error" : nothing}
                      placeholder=${store.t("tools_sys.notification_title_placeholder")}
                      .value=${focusSafe(store.announceTitle)}
                      @input=${(ev: Event) => {
                        if (store.fieldErrors["ann-title"]) store.clearFieldError("ann-title");
                        store.announceTitle = (ev.currentTarget as HTMLInputElement).value;
                      }}
                    />
                    ${annTitleErr ? html`<span id="ann-title-error" class="field-error-text">${annTitleErr}</span>` : nothing}
                  </div>
                  <div class="list-row-main">
                    <div class="stacked-field">
                      <label for="ann-priority">${store.t("tools_sys.priority")}</label>
                      <select
                        id="ann-priority"
                        ?disabled=${isPrivacyLocked}
                        .value=${live(store.announcePriority)}
                        @change=${(ev: Event) => {
                          store.announcePriority = (ev.currentTarget as HTMLSelectElement).value as "normal" | "warning" | "critical";
                        }}
                      >
                        <option value="normal" .selected=${live(store.announcePriority === "normal")}>${store.t("tools_sys.priority_normal")}</option>
                        <option value="warning" .selected=${live(store.announcePriority === "warning")}>${store.t("tools_sys.priority_warning")}</option>
                        <option value="critical" .selected=${live(store.announcePriority === "critical")}>${store.t("tools_sys.priority_critical")}</option>
                      </select>
                    </div>
                    <label class="inline-switch">
                      <input
                        type="checkbox"
                        role="switch"
                        ?disabled=${isPrivacyLocked}
                        .checked=${live(store.announceIncludeCamera)}
                        @change=${(ev: Event) => { store.announceIncludeCamera = (ev.currentTarget as HTMLInputElement).checked; }}
                        class="switch"
                      />
                      <span>${store.t("tools_sys.include_camera")}</span>
                    </label>
                  </div>`
              : nothing}

            <div class="stacked-field">
              <label for="ann-message">${store.t("tools_sys.message")}</label>
              <textarea
                id="ann-message"
                rows="3"
                ?disabled=${isPrivacyLocked}
                maxlength=${String(STUDIO_LIMITS.announce_message_max_len)}
                aria-invalid=${annMessageErr ? "true" : nothing}
                aria-describedby=${annMessageErr ? "ann-message-error" : nothing}
                placeholder=${store.t("tools_sys.message_placeholder")}
                .value=${focusSafe(store.announceMessage)}
                @input=${(ev: Event) => {
                  if (store.fieldErrors["ann-message"]) store.clearFieldError("ann-message");
                  store.announceMessage = (ev.currentTarget as HTMLTextAreaElement).value;
                }}
              ></textarea>
              ${annMessageErr ? html`<span id="ann-message-error" class="field-error-text">${annMessageErr}</span>` : nothing}
            </div>

            <div class="input-action-row">
              <button
                type="button"
                id="btn-send-announcement"
                ?disabled=${!canTestIntercom || store.isCommandPending("send_announcement")}
                @click=${() => void store.tools.sendAnnouncement()}
                class="btn btn-primary"
              >
                ${store.t("tools_sys.send_now")}
              </button>
              ${isBroadcast
                ? html`<button type="button" id="btn-configure-broadcast-speakers" @click=${() => store.openSystemSection("shared_entities", "card-voice-broadcasts")} class="btn btn-text">${store.t("tools_sys.configure_broadcast_speakers")}</button>`
                : nothing}
            </div>`,
        })}

        ${renderCard({
          id: "card-doorbell-intercom-audio",
          handoffActive: store.isHandoffTarget("card-doorbell-intercom-audio"),
          title: store.t("card.doorbell_intercom_audio"),
          subtitle: store.t("tools_sys.doorbell_subtitle"),
          contentClass: "stack",
          body: html`${renderIntercomShieldNotice()}
            <div class="settings-list">
              ${renderSettingsRow({
                label: store.t("tools_sys.source_device"),
                forId: "doorbell-test-device",
                description: store.t("tools_sys.source_device_desc"),
                control: html`<select
                  id="doorbell-test-device"
                  ?disabled=${!canTestDoorbell}
                  .value=${live(store.doorbellTestSubentryId)}
                  @change=${(ev: Event) => {
                    store.doorbellTestSubentryId = (ev.currentTarget as HTMLSelectElement).value;
                    store.host.requestUpdate();
                  }}
                >
                  ${latterDevices.length
                    ? latterDevices.map((d) => html`<option value=${d.subentry_id} .selected=${live(d.subentry_id === store.doorbellTestSubentryId)}>${d.title}</option>`)
                    : html`<option value="" .selected=${live(!store.doorbellTestSubentryId)}>${store.t("tools_sys.no_latter_devices")}</option>`}
                </select>`,
              })}
              ${renderSettingsRow({
                id: "row-doorbell-test-reply",
                label: store.t("tools_sys.test_door_reply"),
                forId: "doorbell-test-reply",
                description: doorbellTestDescription,
                stacked: true,
                control: html`<div class="input-action-row">
                  <input
                    type="text"
                    id="doorbell-test-reply"
                    maxlength=${String(STUDIO_LIMITS.doorbell_test_reply_max_len)}
                    placeholder=${store.t("tools_sys.doorbell_reply_placeholder")}
                    ?disabled=${!canTestDoorbell}
                    .value=${focusSafe(store.doorbellTestReply)}
                    @input=${(ev: Event) => { store.doorbellTestReply = (ev.currentTarget as HTMLInputElement).value; }}
                  />
                  <button
                    type="button"
                    id="btn-play-door-speaker"
                    ?disabled=${!canTestDoorbell || store.isCommandPending("test_doorbell_speaker")}
                    @click=${() => void store.entity.testDoorbellSpeaker()}
                    class="btn btn-primary btn-compact"
                  >
                    ${store.t("tools_sys.play_door_speaker")}
                  </button>
                  ${!primaryCamera
                    ? html`<button type="button" @click=${() => store.openSystemSection("shared_entities", "card-cameras-doorbell")} class="btn btn-text btn-compact">${store.t("action.open_shared_entities")}</button>`
                    : nothing}
                </div>`,
              })}
            </div>`,
        })}

        ${canReadLogs
          ? html`<details
              id="card-system-logs"
              ?open=${store.logsOpen}
              @toggle=${(ev: Event) => {
                store.tools.onToggleLogsDetails((ev.currentTarget as HTMLDetailsElement).open);
                store.host.requestUpdate();
              }}
              class="card"
            >
              <summary class="card-header">
                <span class="card-heading"><span class="card-title">${store.t("card.system_device_logs")}</span></span>
              </summary>
              ${store.logsOpen
                ? html`<div class="card-content stack">
                    <div class="input-action-row">
                      <select
                        aria-label=${store.t("tools_sys.logs_filter_aria")}
                        .value=${live(store.logFilter)}
                        @change=${(ev: Event) => {
                          store.logFilter = (ev.currentTarget as HTMLSelectElement).value || "all";
                          store.host.requestUpdate();
                        }}
                      >
                        <option value="all" .selected=${live(store.logFilter === "all")}>${store.t("tools_sys.logs_all")}</option>
                        <option value="latter" .selected=${live(store.logFilter === "latter")}>${store.t("tools_sys.logs_studio")}</option>
                        <option value="errors" .selected=${live(store.logFilter === "errors")}>${store.t("tools_sys.logs_errors")}</option>
                        ${allDevices.map((d) => html`<option value=${`device:${d.device_slug}`} .selected=${live(store.logFilter === `device:${d.device_slug}`)}>${store.t("tools_sys.device_prefix", { title: d.title })}</option>`)}
                      </select>
                      <button type="button" @click=${() => void store.refreshLogsOnly()} class="btn btn-secondary btn-compact">${store.t("tools_sys.refresh_logs")}</button>
                      <button type="button" @click=${() => void store.tools.copyLogsToClipboard()} class="btn btn-secondary btn-compact">${store.t("tools_sys.copy_logs")}</button>
                      <button type="button" id="btn-clear-internal-logs" ?disabled=${!canAdminSecurity} @click=${() => void store.tools.clearInternalLogs()} class="btn btn-text btn-compact">${store.t("tools_sys.clear_logs")}</button>
                      <button type="button" @click=${() => store.openHaPage("/config/logs")} class="btn btn-text btn-compact">${store.t("action.open_ha_logs")}</button>
                    </div>
                    <pre tabindex="0" role="region" aria-label=${store.t("tools_sys.logs_output_aria")} class="log-output">${store.tools.formatVisibleLogs()}</pre>
                  </div>`
                : nothing}
            </details>`
          : nothing}
      </div>

      <div class="column">
        ${renderCard({
          id: "card-backup-restore",
          handoffActive: store.isHandoffTarget("card-backup-restore"),
          title: store.t("card.backup_restore"),
          subtitle: store.t("tools_sys.backup_subtitle"),
          contentClass: "stack",
          body: html`<div class="stacked-field">
              <label for="bkp-scope-select">${store.t("tools_sys.export_scope")}</label>
              <div class="input-action-row">
                <select
                  id="bkp-scope-select"
                  .value=${live(store.backupExportScope)}
                  @change=${(ev: Event) => {
                    store.backupExportScope = (ev.currentTarget as HTMLSelectElement).value;
                    store.host.requestUpdate();
                  }}
                >
                  <option value="system" .selected=${live(store.backupExportScope === "system")}>${store.t("tools_sys.entire_system")}</option>
                  ${allDevices.map((d) => html`<option value=${`device:${d.subentry_id}`} .selected=${live(store.backupExportScope === `device:${d.subentry_id}`)}>${store.t("tools_sys.device_prefix", { title: d.title })}</option>`)}
                </select>
                <button type="button" id="btn-download-backup" ?disabled=${!canManageBackup} @click=${() => void store.tools.exportBackup()} class="btn btn-secondary">${store.t("action.download_backup")}</button>
              </div>
            </div>

            <div class="stacked-field">
              <label for="input-restore-backup">${store.t("tools_sys.restore_from_backup")}</label>
              <input
                type="file"
                id="input-restore-backup"
                accept=".json,application/json"
                @change=${(ev: Event) => {
                  const inp = ev.currentTarget as HTMLInputElement;
                  store.selectedBackupFile = inp.files?.[0] ?? null;
                  store.host.requestUpdate();
                }}
              />
            </div>

            <div class="stacked-field">
              <label for="bkp-restore-device">${store.t("tools_sys.target_device_restore")}</label>
              <select
                id="bkp-restore-device"
                .value=${live(store.backupRestoreSubentryId)}
                @change=${(ev: Event) => {
                  store.backupRestoreSubentryId = (ev.currentTarget as HTMLSelectElement).value;
                  store.host.requestUpdate();
                }}
              >
                <option value="" .selected=${live(!store.backupRestoreSubentryId)}>${store.t("tools_sys.auto_system_backup")}</option>
                ${allDevices.map((d) => html`<option value=${d.subentry_id} .selected=${live(d.subentry_id === store.backupRestoreSubentryId)}>${d.title}</option>`)}
              </select>
            </div>

            <div class="input-action-row">
              <button type="button" id="btn-restore-backup" ?disabled=${!canManageBackup || !store.selectedBackupFile} @click=${() => void store.tools.requestRestoreFromUploadedFile()} class="btn btn-primary">${store.t("action.restore_backup")}</button>
            </div>`,
        })}

        ${renderCard({
          id: "card-perimeter-security",
          handoffActive: store.isHandoffTarget("card-perimeter-security"),
          title: store.t("card.perimeter_security_signing"),
          subtitle: store.t("tools_sys.security_signing_subtitle"),
          contentClass: "settings-list",
          body: html`${renderSettingsRow({
              forId: "sys-security-pin-input",
              label: store.t("tools_sys.system_pin_label"),
              description: store.t("tools_sys.system_pin_desc"),
              stacked: true,
              control: html`<div class="input-action-row">
                <span id="sys-security-pin-status" class="chip ${hasSystemPin ? "chip-success" : ""}">
                  ${store.t(hasSystemPin ? "status.pin_configured" : "status.pin_not_set")}
                </span>
                <input
                  type=${store.showSystemPin ? "text" : "password"}
                  id="sys-security-pin-input"
                  inputmode="numeric"
                  pattern="[0-9]*"
                  maxlength=${String(PROTOCOL_LIMITS.pin_max_digits)}
                  autocomplete="new-password"
                  aria-invalid=${sysPinErr ? "true" : nothing}
                  aria-describedby=${sysPinErr ? "sys-security-pin-error" : nothing}
                  placeholder=${store.t(hasSystemPin ? "tools_sys.pin_replace_placeholder" : "tools_sys.pin_digits_placeholder")}
                  .value=${focusSafe(store.systemPinDraft)}
                  @input=${(ev: Event) => {
                    if (store.fieldErrors["sys-security-pin-input"]) store.clearFieldError("sys-security-pin-input");
                    store.systemPinDraft = (ev.currentTarget as HTMLInputElement).value;
                    store.host.requestUpdate();
                  }}
                />
                <button
                  type="button"
                  id="btn-toggle-sys-pin"
                  aria-pressed=${String(store.showSystemPin)}
                  aria-label=${store.t(store.showSystemPin ? "action.hide_pin" : "action.show_pin")}
                  @click=${() => { store.showSystemPin = !store.showSystemPin; store.host.requestUpdate(); }}
                  class="btn btn-secondary btn-compact pin-toggle-btn"
                >
                  ${store.t(store.showSystemPin ? "action.hide_pin" : "action.show_pin")}
                </button>
                <button type="button" id="btn-save-security-pin" ?disabled=${!canAdminSecurity || store.pinBusy || !store.systemPinDraft.trim()} @click=${() => void store.tools.saveSecurityPin("system")} class="btn btn-primary btn-compact">${store.t("tools_sys.save_pin")}</button>
                ${hasSystemPin
                  ? html`<button type="button" id="btn-clear-security-pin" ?disabled=${!canAdminSecurity || store.pinBusy} @click=${() => store.tools.requestClearSecurityPin("system")} class="btn btn-danger btn-compact">${store.t("tools_sys.clear_pin")}</button>`
                  : nothing}
              </div>
              ${sysPinErr ? html`<span id="sys-security-pin-error" class="field-error-text">${sysPinErr}</span>` : nothing}`,
            })}
            ${renderSettingsRow({
              label: store.t("tools_sys.signing_key_label"),
              description: store.t("tools_sys.signing_key_desc"),
              control: html`<button type="button" id="btn-rotate-signing-key" ?disabled=${!canAdminSecurity} @click=${() => store.tools.requestRotateSigningKey()} class="btn btn-secondary btn-compact">${store.t("tools_sys.rotate_signing_key")}</button>`,
            })}
            ${renderSettingsRow({
              forId: "sys-lan-media-base-url",
              label: store.t("tools_sys.lan_base_url_label"),
              description: store.t("tools_sys.lan_base_url_desc"),
              stacked: true,
              control: html`<div class="input-action-row">
                <input
                  type="url"
                  id="sys-lan-media-base-url"
                  ?disabled=${!canEditPerimeterOverrides}
                  maxlength=${String(STUDIO_LIMITS.lan_media_base_url_max_len)}
                  aria-invalid=${lanUrlErr ? "true" : nothing}
                  aria-describedby=${lanUrlErr ? "sys-lan-media-base-url-error" : nothing}
                  placeholder=${store.t("tools_sys.lan_base_url_placeholder")}
                  .value=${focusSafe(data?.system_config?.lan_media_base_url || "")}
                  @input=${() => {
                    if (store.fieldErrors["sys-lan-media-base-url"]) {
                      store.clearFieldError("sys-lan-media-base-url");
                    }
                  }}
                  @change=${(ev: Event) => {
                    const nextVal = (ev.currentTarget as HTMLInputElement).value.trim();
                    store.entity.stageSystemSetting(
                      "lan_media_base_url",
                      nextVal,
                      "sys-lan-media-base-url",
                    );
                  }}
                />
              </div>
              ${lanUrlErr ? html`<span id="sys-lan-media-base-url-error" class="field-error-text">${lanUrlErr}</span>` : nothing}`,
            })}
            ${isFullHaAdmin
              ? renderSettingsRow({
                  forId: "rbac-user-id-input",
                  label: store.t("tools_sys.rbac_label"),
                  description: store.t("tools_sys.rbac_desc"),
                  stacked: true,
                  control: html`<div id="rbac-bindings-section" class="stack">
                    ${roleBindings.length > 0
                      ? html`<div id="rbac-bindings-list" class="stack">
                          ${roleBindings.map((b) => {
                            const userName = haUserNameById.get(b.user_id);
                            const userLabel =
                              userName && userName !== b.user_id
                                ? `${userName} (${b.user_id})`
                                : b.user_id;
                            const areaLabel = b.area_scope?.length
                              ? b.area_scope.map((aid) => areaNameById.get(aid) || aid).join(", ")
                              : store.t("tools_sys.rbac_all_areas");
                            return html`<div class="input-action-row" data-user-id=${b.user_id}>
                              <strong>${userLabel}</strong>
                              <span class="chip chip-primary">${formatBindingRole(b.role)}</span>
                              <span class="chip">${areaLabel}</span>
                              <button
                                type="button"
                                ?disabled=${!canEditPerimeterOverrides}
                                aria-label=${store.t("action.remove_item", { item: userLabel })}
                                @click=${() =>
                                  commitRoleBindings(
                                    roleBindings.filter((x) => x.user_id !== b.user_id),
                                  )}
                                class="btn btn-text btn-compact"
                              >
                                ${store.t("action.delete")}
                              </button>
                            </div>`;
                          })}
                        </div>`
                      : html`<div id="rbac-bindings-empty" class="empty-state">
                          ${store.t("tools_sys.rbac_empty")}
                        </div>`}
                    <div class="input-action-row">
                      ${unboundHaUsers.length > 0
                        ? html`<select
                            id="rbac-user-select"
                            aria-label=${store.t("tools_sys.rbac_user_select_aria")}
                            ?disabled=${!canEditPerimeterOverrides ||
                            roleBindings.length >= STUDIO_LIMITS.studio_role_bindings_max}
                            .value=${live(
                              unboundHaUsers.some((u) => u.id === store.rbacUserIdDraft)
                                ? store.rbacUserIdDraft
                                : "",
                            )}
                            @change=${(ev: Event) => {
                              store.rbacUserIdDraft = (ev.currentTarget as HTMLSelectElement).value;
                              if (store.fieldErrors["rbac-user-id-input"]) {
                                store.clearFieldError("rbac-user-id-input");
                              }
                              store.host.requestUpdate();
                            }}
                          >
                            <option
                              value=""
                              .selected=${live(
                                !unboundHaUsers.some((u) => u.id === store.rbacUserIdDraft),
                              )}
                            >
                              ${store.t("tools_sys.rbac_choose_ha_user")}
                            </option>
                            ${unboundHaUsers.map(
                              (u) => html`<option
                                value=${u.id}
                                .selected=${live(u.id === store.rbacUserIdDraft)}
                              >
                                ${u.name} (${u.id})
                              </option>`,
                            )}
                          </select>`
                        : nothing}
                      <input
                        type="text"
                        id="rbac-user-id-input"
                        ?disabled=${!canEditPerimeterOverrides ||
                        roleBindings.length >= STUDIO_LIMITS.studio_role_bindings_max}
                        maxlength=${String(STUDIO_LIMITS.studio_user_id_max_len)}
                        aria-label=${store.t("tools_sys.rbac_user_id_label")}
                        aria-invalid=${rbacErr ? "true" : nothing}
                        aria-describedby=${rbacErr ? "rbac-user-id-error" : nothing}
                        placeholder=${store.t("tools_sys.rbac_user_id_placeholder")}
                        .value=${focusSafe(store.rbacUserIdDraft)}
                        @input=${(ev: Event) => {
                          if (store.fieldErrors["rbac-user-id-input"]) {
                            store.clearFieldError("rbac-user-id-input");
                          }
                          store.rbacUserIdDraft = (ev.currentTarget as HTMLInputElement).value;
                          store.host.requestUpdate();
                        }}
                      />
                      <select
                        id="rbac-role-select"
                        aria-label=${store.t("tools_sys.rbac_role_label")}
                        ?disabled=${!canEditPerimeterOverrides ||
                        roleBindings.length >= STUDIO_LIMITS.studio_role_bindings_max}
                        .value=${live(store.rbacRoleDraft)}
                        @change=${(ev: Event) => {
                          store.rbacRoleDraft = (ev.currentTarget as HTMLSelectElement)
                            .value as StudioBindingRole;
                          store.host.requestUpdate();
                        }}
                      >
                        <option value="member" .selected=${live(store.rbacRoleDraft === "member")}>
                          ${store.t("tools_sys.rbac_role_member")}
                        </option>
                        <option value="guest" .selected=${live(store.rbacRoleDraft === "guest")}>
                          ${store.t("tools_sys.rbac_role_guest")}
                        </option>
                        <option
                          value="msp_admin"
                          .selected=${live(store.rbacRoleDraft === "msp_admin")}
                        >
                          ${store.t("tools_sys.rbac_role_site_operator")}
                        </option>
                      </select>
                      <button
                        type="button"
                        ?disabled=${!canEditPerimeterOverrides ||
                        roleBindings.length >= STUDIO_LIMITS.studio_role_bindings_max ||
                        !store.rbacUserIdDraft.trim()}
                        id="btn-add-role-binding"
                        @click=${addRoleBinding}
                        class="btn btn-secondary btn-compact"
                      >
                        ${store.t("tools_sys.rbac_add_btn")}
                      </button>
                    </div>
                    ${catalogAreas.length > 0
                      ? html`<div
                          role="group"
                          aria-label=${store.t("tools_sys.rbac_area_scope_label")}
                          class="input-action-row"
                        >
                          ${catalogAreas.map((a) => {
                            const selected = store.rbacAreaScopeDraft.has(a.id);
                            return html`<button
                              type="button"
                              aria-pressed=${String(selected)}
                              ?disabled=${!canEditPerimeterOverrides ||
                              roleBindings.length >= STUDIO_LIMITS.studio_role_bindings_max}
                              @click=${() => {
                                if (store.rbacAreaScopeDraft.has(a.id)) {
                                  store.rbacAreaScopeDraft.delete(a.id);
                                } else {
                                  store.rbacAreaScopeDraft.add(a.id);
                                }
                                store.host.requestUpdate();
                              }}
                              class="btn btn-compact ${selected ? "btn-primary" : "btn-secondary"}"
                            >
                              ${a.name}
                            </button>`;
                          })}
                        </div>`
                      : nothing}
                    ${rbacErr
                      ? html`<span id="rbac-user-id-error" class="field-error-text">${rbacErr}</span>`
                      : nothing}
                  </div>`,
                })
              : nothing}`,
        })}

        ${renderCard({
          id: "card-support-diagnostics",
          handoffActive: store.isHandoffTarget("card-support-diagnostics"),
          title: store.t("card.support_diagnostics"),
          subtitle: store.t("card.support_subtitle"),
          contentClass: "stack",
          footerActions: html`<a href=${DOCS_URL} target="_blank" rel="noopener noreferrer" class="btn btn-text">${store.t("support.documentation")}${renderExternalLinkHint(store.t("shell.opens_new_tab"))}</a>
            <a href=${ISSUES_URL} target="_blank" rel="noopener noreferrer" class="btn btn-text">${store.t("support.report_issue")}${renderExternalLinkHint(store.t("shell.opens_new_tab"))}</a>`,
          body: html`<div class="kv-list">${supportRows.map(([lbl, val]) => html`<div class="kv-row"><span>${lbl}</span><strong>${val}</strong></div>`)}</div>
            <div class="input-action-row">
              <button type="button" id="btn-download-system-diagnostics" @click=${() => void store.tools.downloadSystemDiagnostics()} class="btn btn-primary">${store.t("support.download_system_diagnostics")}</button>
              <button type="button" id="btn-copy-system-info" @click=${() => void store.tools.copySystemInfoSummary()} class="btn btn-secondary">${store.t("support.copy_summary")}</button>
            </div>`,
        })}
      </div>
    </div>
  </section>`;
}
