"""Transport-agnostic Studio CommandBus and QueryBus with declarative RBAC, rev checks, and audit trail."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Collection, Mapping
from typing import Any, Final

from homeassistant.core import HomeAssistant
import probatio as vol

from ..audit_log import get_audit_store
from ..backup import build_backup_bundle, normalize_backup_site_id
from ..const import CONF_SITE_ID, DEFAULT_SITE_ID
from ..coordinator import LatterCoordinator, match_coordinator_target
from ..groups.device_groups import get_device_groups_readonly
from ..hub_registry import (
    async_persist_global_config_snapshot,
    get_domain_data,
    get_global_config,
    get_system_config_lock,
    get_system_config_rev,
    iter_coordinators,
    peek_global_config,
)
from ..presence.ble_fabric import get_all_areas_presence_summary
from ..presence.ble_registry import get_area_signatures_summary
from ..site_runtime import normalize_site_id
from ..wallpapers.pools import list_photo_collections, photo_library_counts
from ..wallpapers.store import wallpaper_snapshot_token
from .domains import ALL_COMMAND_HANDLERS, ALL_COMMAND_SCHEMAS
from .domains.common import (
    CommandHandler,
    StudioCommandError,
    get_combined_system_and_studio_logs,
    resolve_target_coordinator,
)
from .domains.devices_queries import build_discovered_latter_devices
from .domains.groups_controls import build_system_shared_controls
from .domains.presence import build_discovered_ble_devices
from .domains.system import (
    build_entity_catalog,
    build_issues,
    build_partial_studio_state_payload,
    build_studio_state_payload,
    build_system_section,
)
from .settings_cleaners import SettingsScopeError
from .state_gates import (
    COMMAND_POLICIES,
    DEFAULT_STUDIO_ACTOR,
    ActorContext,
    Authorizer,
    CommandPolicy,
    ResourceSubscriptionSpec,
    Scope,
    TargetNotAllowed,
    UnknownStudioCommand,
    actor_allows_site,
    compute_actor_permissions,
    normalize_actor_site_scope,
    parse_subscription_resources,
)

_SITE_SCOPED_FANOUT_COMMANDS: Final[frozenset[str]] = frozenset(
    {
        "apply_batch_device_setting",
        "export_system_backup",
    }
)
_BATCH_RESERVED_TARGETS: Final[frozenset[str]] = frozenset(
    {"all", "online", "roaming", "stationary"}
)
_GLOBAL_ANNOUNCE_TARGETS: Final[frozenset[str]] = frozenset(
    {"", "all", "occupied_areas"}
)
_LOG_QUERY_SECTIONS: Final[frozenset[str]] = frozenset(
    {"system_log", "internal_logs"}
)


def _audit_site_for_actor(actor: ActorContext) -> str:
    """Resolve the concrete site ID used for storing an actor's audit entry."""
    site = normalize_actor_site_scope(actor)
    return DEFAULT_SITE_ID if site == "*" else site


def _effective_query_site_filter(
    actor: ActorContext, params: Mapping[str, Any]
) -> str | None:
    """Resolve normalized site filter (`None` for wildcard, else concrete site ID)."""
    actor_site = normalize_actor_site_scope(actor)
    raw_param_site = str(params.get("site_id") or "").strip().lower()
    if raw_param_site and raw_param_site != "*":
        return normalize_site_id(raw_param_site)
    spec = params.get("resource_spec")
    if isinstance(spec, ResourceSubscriptionSpec) and spec.site_id:
        return normalize_site_id(spec.site_id)
    return None if actor_site == "*" else actor_site


def _query_requests_logs(qname: str, eff_params: Mapping[str, Any]) -> bool:
    """Return True when a Studio read query requests admin-only audit/system logs."""
    if qname == "resource_snapshot":
        spec = eff_params.get("resource_spec")
        if isinstance(spec, ResourceSubscriptionSpec):
            return spec.include_logs
        raw_res = eff_params.get("resources")
        if isinstance(raw_res, Collection) and not isinstance(raw_res, (str, bytes)):
            return any(str(r or "").strip() == "logs" for r in raw_res)
        return False
    if qname not in ("studio_state", "studio_partial_state", "system"):
        return False
    if bool(eff_params.get("include_logs", False)):
        return True
    if qname == "studio_partial_state":
        raw_sections = eff_params.get("sections")
        if isinstance(raw_sections, Collection) and not isinstance(
            raw_sections, (str, bytes)
        ):
            return any(
                str(s or "").strip() in _LOG_QUERY_SECTIONS for s in raw_sections
            )
    return False


def build_actor_session(
    hass: HomeAssistant,
    actor: ActorContext,
    authorizer: Authorizer | None = None,
    *,
    active_site_id: str | None = None,
) -> dict[str, Any]:
    """Build the Studio `session` metadata payload (`role`, `permissions`, `sites`)."""
    site_ids: list[str] = []
    if actor_allows_site(actor, DEFAULT_SITE_ID):
        site_ids.append(DEFAULT_SITE_ID)
    for coord in iter_coordinators(hass):
        sid = _target_site_for_coordinator(coord)
        if sid not in site_ids and actor_allows_site(actor, sid):
            site_ids.append(sid)
    actor_site = normalize_actor_site_scope(actor)
    if actor_site != "*" and actor_site not in site_ids:
        site_ids.append(actor_site)
    if not site_ids:
        site_ids.append(DEFAULT_SITE_ID)

    eff_active = active_site_id or (
        DEFAULT_SITE_ID if actor_site == "*" else actor_site
    )
    if eff_active not in site_ids:
        eff_active = site_ids[0]

    sites = [
        {
            "id": sid,
            "name": "Primary" if sid == DEFAULT_SITE_ID else sid.replace("_", " ").title(),
            "is_default": sid == DEFAULT_SITE_ID,
        }
        for sid in site_ids
    ]
    return {
        "role": actor.role,
        "permissions": compute_actor_permissions(actor, authorizer),
        "sites": sites,
        "active_site_id": eff_active,
    }


def _target_site_for_coordinator(coordinator: LatterCoordinator | None) -> str:
    """Return the normalized site ID of `coordinator`, or `DEFAULT_SITE_ID`."""
    if coordinator is None:
        return DEFAULT_SITE_ID
    return normalize_site_id(
        str(coordinator.get_opt(CONF_SITE_ID, DEFAULT_SITE_ID) or DEFAULT_SITE_ID)
    )


def _coordinators_for_actor(
    hass: HomeAssistant,
    actor: ActorContext,
    *,
    site_filter: str | None = None,
) -> list[LatterCoordinator]:
    """Return all coordinators visible within `actor.site_scope` (and optional `site_filter`)."""
    return [
        c
        for c in iter_coordinators(hass)
        if actor_allows_site(actor, _target_site_for_coordinator(c))
        and (
            site_filter is None
            or _target_site_for_coordinator(c) == site_filter
        )
    ]


def _extract_bundle_referenced_sites(raw_bundle: Any) -> list[str]:
    """Extract normalized `site_id` targets embedded in backup bundle device configs."""
    if not isinstance(raw_bundle, Mapping):
        return []
    sites: list[str] = []
    dev_snap = raw_bundle.get("device")
    if isinstance(dev_snap, Mapping):
        dev_cfg = dev_snap.get("device_config")
        if (
            isinstance(dev_cfg, Mapping)
            and CONF_SITE_ID in dev_cfg
            and dev_cfg[CONF_SITE_ID] is not None
        ):
            sites.append(normalize_backup_site_id(dev_cfg[CONF_SITE_ID]))
    devs_map = raw_bundle.get("devices")
    if isinstance(devs_map, Mapping):
        for snap in devs_map.values():
            if not isinstance(snap, Mapping):
                continue
            dev_cfg = snap.get("device_config")
            if (
                isinstance(dev_cfg, Mapping)
                and CONF_SITE_ID in dev_cfg
                and dev_cfg[CONF_SITE_ID] is not None
            ):
                sites.append(normalize_backup_site_id(dev_cfg[CONF_SITE_ID]))
    return sites


def _extract_payload_referenced_sites(
    hass: HomeAssistant,
    payload: Mapping[str, Any] | None,
    *,
    command_name: str = "",
) -> list[str]:
    """Collect normalized site IDs of all Devices explicitly referenced in `payload`."""
    if not isinstance(payload, Mapping):
        return []
    sub_ids: list[str] = []
    for key in ("subentry_id", "source_subentry_id", "survey_subentry_id"):
        val = str(payload.get(key) or "").strip()
        if val:
            sub_ids.append(val)
    for map_key in ("per_device_patches", "expected_device_revs"):
        raw_map = payload.get(map_key)
        if isinstance(raw_map, Mapping):
            for raw_sub in raw_map:
                sub_str = str(raw_sub or "").strip()
                if sub_str:
                    sub_ids.append(sub_str)
    sites = [
        _target_site_for_coordinator(coord)
        for sid in sub_ids
        if (coord := resolve_target_coordinator(hass, sid)) is not None
    ]
    all_coords: list[LatterCoordinator] | None = None
    if not command_name or command_name == "apply_batch_device_setting":
        raw_tgt = str(payload.get("target") or "").strip()
        if (
            raw_tgt
            and raw_tgt.lower() not in _BATCH_RESERVED_TARGETS
            and not raw_tgt.lower().startswith("group:")
        ):
            all_coords = list(iter_coordinators(hass))
            matched_tgt = match_coordinator_target(hass, all_coords, raw_tgt)
            if matched_tgt is not None:
                sites.append(_target_site_for_coordinator(matched_tgt))
    if not command_name or command_name == "send_announcement":
        raw_tgt_dev = str(payload.get("target_device") or "").strip()
        if (
            raw_tgt_dev
            and raw_tgt_dev.lower() not in _GLOBAL_ANNOUNCE_TARGETS
            and not raw_tgt_dev.lower().startswith("person.")
        ):
            if all_coords is None:
                all_coords = list(iter_coordinators(hass))
            matched = match_coordinator_target(hass, all_coords, raw_tgt_dev)
            if matched is not None:
                sites.append(_target_site_for_coordinator(matched))
    sites.extend(_extract_bundle_referenced_sites(payload.get("bundle")))
    return list(dict.fromkeys(sites))


def _record_security_denial(
    hass: HomeAssistant,
    actor: ActorContext,
    action: str,
    target: str,
    reason: str,
) -> None:
    """Persist a security denial entry in `SecurityAuditStore`."""
    get_audit_store(hass, _audit_site_for_actor(actor)).record(
        action=action,
        category="security",
        level="WARNING",
        actor_user_id=actor.user_id,
        actor_role=actor.role,
        actor_origin=actor.origin,
        target=target,
        outcome="denied",
        message=reason,
    )


class CommandBus:
    """Declarative transport-agnostic dispatcher for all System, Device, and Lifecycle commands."""

    def __init__(
        self,
        hass: HomeAssistant,
        authorizer: Authorizer,
        handlers: Mapping[str, CommandHandler],
        schemas: Mapping[str, vol.Schema],
        *,
        on_mutation: Callable[[HomeAssistant], None] | None = None,
    ) -> None:
        """Initialize the command bus with its authorizer, handler map, and schema map."""
        self._hass = hass
        self._authorizer = authorizer
        self._handlers = dict(handlers)
        self._schemas = dict(schemas)
        self._on_mutation = on_mutation

    def _resolve_policy_and_handler(
        self, cmd: str, scope: Scope | None
    ) -> tuple[CommandPolicy, CommandHandler]:
        policy = COMMAND_POLICIES.get(cmd)
        handler = self._handlers.get(cmd)
        if policy is None or handler is None:
            raise StudioCommandError(
                "unknown_command", f"Unsupported Studio command: {cmd}"
            )
        if scope is not None and policy.scope != scope:
            raise StudioCommandError(
                "wrong_scope",
                f"'{cmd}' is a {policy.scope} command, not a {scope} command",
            )
        return policy, handler

    def _validate_and_parse_rev(
        self,
        policy: CommandPolicy,
        raw_payload: Mapping[str, Any] | None,
        actor: ActorContext,
    ) -> tuple[dict[str, Any], int | None]:
        body = dict(raw_payload or {})
        if (schema := self._schemas.get(policy.name)) is not None:
            try:
                body = dict(schema(body))
            except vol.Invalid as err:
                raise StudioCommandError("invalid_format", str(err)) from err

        effective_rev = (
            body.get("expected_config_rev")
            if body.get("expected_config_rev") is not None
            else actor.expected_rev
        )
        rev_int: int | None = None
        if policy.requires_rev and effective_rev is not None:
            if isinstance(effective_rev, bool):
                raise StudioCommandError(
                    "invalid_format", "expected_config_rev must be an integer"
                )
            try:
                rev_int = int(effective_rev)
            except (TypeError, ValueError) as err:
                raise StudioCommandError(
                    "invalid_format", f"Invalid expected_config_rev: {err}"
                ) from None
            body["expected_config_rev"] = rev_int
        return body, rev_int

    def _resolve_transaction_coordinator(
        self,
        policy: CommandPolicy,
        body: Mapping[str, Any],
        target: LatterCoordinator | None,
    ) -> LatterCoordinator | None:
        if policy.scope == "device":
            return target
        if policy.name == "set_security_pin":
            pin_sub_id = str(body.get("subentry_id") or "").strip()
            if pin_sub_id:
                pin_coord = resolve_target_coordinator(self._hass, pin_sub_id)
                if pin_coord is None:
                    raise StudioCommandError(
                        "not_found",
                        f"No Latter Device with subentry_id '{pin_sub_id}'",
                    )
                if pin_coord.is_ble_tag:
                    raise StudioCommandError(
                        "not_supported",
                        "BLE tags do not support a security PIN",
                    )
                return pin_coord
        return None

    async def _async_invoke_transactional(
        self,
        policy: CommandPolicy,
        handler: CommandHandler,
        target: LatterCoordinator | None,
        rev_coord: LatterCoordinator | None,
        body: dict[str, Any],
        expected_rev: int | None,
        extra: dict[str, Any],
        eff_actor: ActorContext,
    ) -> None:
        _ = expected_rev
        handler_coord = target if policy.scope == "device" else None
        if not policy.requires_rev:
            await handler(
                self._hass,
                handler_coord,
                body,
                peek_global_config(self._hass),
                extra,
                eff_actor,
            )
            extra.pop("_rev_mutated", None)
            return

        if rev_coord is not None:
            if expected_rev is not None:
                async with rev_coord.config_lock:
                    if expected_rev != rev_coord.prefs.device_config_rev:
                        raise StudioCommandError(
                            "conflict",
                            "Settings changed in another session; refreshed latest state.",
                        )
            prev_dev_rev = rev_coord.prefs.device_config_rev
            await handler(
                self._hass,
                handler_coord,
                body,
                dict(get_global_config(self._hass)),
                extra,
                eff_actor,
            )
            if (
                extra.pop("_rev_mutated", False)
                and rev_coord.prefs.device_config_rev <= prev_dev_rev
            ):
                async with rev_coord.config_lock:
                    if rev_coord.prefs.device_config_rev <= prev_dev_rev:
                        rev_coord.prefs.bump_device_config_rev_locked()
            return

        if expected_rev is not None:
            async with get_system_config_lock(self._hass):
                if expected_rev != get_system_config_rev(self._hass):
                    raise StudioCommandError(
                        "conflict",
                        "Settings changed in another session; refreshed latest state.",
                    )
        prev_sys_rev = get_system_config_rev(self._hass)
        await handler(
            self._hass,
            None,
            body,
            get_global_config(self._hass),
            extra,
            eff_actor,
        )
        if (
            extra.pop("_rev_mutated", False)
            and get_system_config_rev(self._hass) <= prev_sys_rev
        ):
            async with get_system_config_lock(self._hass):
                if get_system_config_rev(self._hass) <= prev_sys_rev:
                    await async_persist_global_config_snapshot(
                        self._hass, bump_rev=True
                    )

    async def async_execute(
        self,
        command: str,
        payload: Mapping[str, Any] | None = None,
        *,
        actor: ActorContext | None = None,
        scope: Scope | None = None,
        subentry_id: str | None = None,
        coordinator: LatterCoordinator | None = None,
    ) -> dict[str, Any]:
        """Authorize, validate, enforce optimistic rev, execute, and audit a command."""
        cmd = str(command or "").strip()
        policy, handler = self._resolve_policy_and_handler(cmd, scope)
        eff_actor = actor if actor is not None else DEFAULT_STUDIO_ACTOR

        target = coordinator if policy.scope == "device" else None
        if policy.scope == "device" and target is None:
            target = resolve_target_coordinator(self._hass, subentry_id)

        target_sites: list[str] = []
        if target is not None:
            target_sites.append(_target_site_for_coordinator(target))
        for ref_site in _extract_payload_referenced_sites(
            self._hass, payload, command_name=policy.name
        ):
            if ref_site not in target_sites:
                target_sites.append(ref_site)
        if (
            policy.scope == "system"
            and policy.name not in _SITE_SCOPED_FANOUT_COMMANDS
            and DEFAULT_SITE_ID not in target_sites
        ):
            target_sites.append(DEFAULT_SITE_ID)
        elif not target_sites:
            target_sites.append(
                _audit_site_for_actor(eff_actor)
                if policy.name in _SITE_SCOPED_FANOUT_COMMANDS
                else DEFAULT_SITE_ID
            )

        audit_target = (
            target.device_slug
            if target is not None
            else str(subentry_id or (payload.get("subentry_id") if isinstance(payload, Mapping) else "") or "system")
        )
        try:
            for site_candidate in target_sites:
                self._authorizer.authorize_command(
                    eff_actor, policy, payload, target_site_id=site_candidate
                )
        except TargetNotAllowed as err:
            _record_security_denial(self._hass, eff_actor, cmd, audit_target, str(err))
            raise StudioCommandError("not_allowed", str(err)) from err

        if policy.scope == "device" and target is None:
            raise StudioCommandError(
                "not_found", f"No Latter Device with subentry_id '{subentry_id}'"
            )

        body, expected_rev = self._validate_and_parse_rev(
            policy, payload, eff_actor
        )
        rev_coord = self._resolve_transaction_coordinator(policy, body, target)
        post_commit: list[Callable[[], Awaitable[None]]] = []
        extra: dict[str, Any] = {"_post_commit": post_commit}
        try:
            await self._async_invoke_transactional(
                policy,
                handler,
                target,
                rev_coord,
                body,
                expected_rev,
                extra,
                eff_actor,
            )
            extra.pop("_post_commit", None)
            for post_fn in post_commit:
                await post_fn()
        except TargetNotAllowed as err:
            extra.pop("_post_commit", None)
            _record_security_denial(self._hass, eff_actor, cmd, audit_target, str(err))
            raise StudioCommandError("not_allowed", str(err)) from err
        except SettingsScopeError as err:
            extra.pop("_post_commit", None)
            raise StudioCommandError("invalid_format", str(err)) from err
        finally:
            extra.pop("_post_commit", None)
            extra.pop("_rev_mutated", None)

        if policy.audit:
            get_audit_store(self._hass, _audit_site_for_actor(eff_actor)).record(
                action=cmd,
                category=policy.domain,
                level="INFO",
                actor_user_id=eff_actor.user_id,
                actor_role=eff_actor.role,
                actor_origin=eff_actor.origin,
                target=audit_target,
                outcome="ok",
                message=f"Executed {cmd} ({policy.domain})",
            )

        if not policy.read_only:
            if self._on_mutation is not None:
                self._on_mutation(self._hass)
            extra.setdefault("system_config_rev", get_system_config_rev(self._hass))
            eff_dev_coord = target if target is not None else rev_coord
            if eff_dev_coord is not None:
                extra.setdefault(
                    "device_config_rev", eff_dev_coord.prefs.device_config_rev
                )
        return extra


class QueryBus:
    """Authorized typed read dispatcher for Studio state, slices, catalogs, logs, and backups."""

    def __init__(self, hass: HomeAssistant, authorizer: Authorizer) -> None:
        """Initialize the query bus with its `hass` reference and policy authorizer."""
        self._hass = hass
        self._authorizer = authorizer

    def _resolve_target(
        self, params: Mapping[str, Any]
    ) -> LatterCoordinator | None:
        raw_coord = params.get("coordinator")
        if isinstance(raw_coord, LatterCoordinator):
            return raw_coord
        if raw_coord is not None and hasattr(raw_coord, "subentry_id"):
            return raw_coord  # type: ignore[no-any-return]
        spec = params.get("resource_spec")
        if isinstance(spec, ResourceSubscriptionSpec) and spec.device_subentry_id:
            return resolve_target_coordinator(self._hass, spec.device_subentry_id)
        return resolve_target_coordinator(self._hass, params.get("subentry_id"))

    def _query_devices(
        self,
        target: LatterCoordinator | None,
        scoped_coords: list[LatterCoordinator],
    ) -> dict[str, Any]:
        sys_sec = build_system_section(
            self._hass,
            target.subentry_id if target is not None else "",
            all_coords=scoped_coords,
            skip_sections={
                "locale_strings",
                "system_controls",
                "ble_area_signatures",
                "discovered_ble_devices",
                "photo_collections",
                "device_groups",
                "system_config",
            },
            survey_subentry_id="",
        )
        return {
            "system_devices": sys_sec["system_devices"],
            "discovered_latter_devices": build_discovered_latter_devices(self._hass),
            "ignored_latter_devices": build_discovered_latter_devices(
                self._hass, only_ignored=True
            ),
        }

    def _query_device_detail(
        self,
        params: Mapping[str, Any],
        target: LatterCoordinator | None,
        scoped_coords: list[LatterCoordinator],
        audit_site_id: str | None,
    ) -> dict[str, Any]:
        if target is None:
            raise StudioCommandError(
                "not_found",
                f"No Latter Device with subentry_id '{params.get('subentry_id')}'",
            )
        skip_sections = {
            "locale_strings",
            "discovered_latter_devices",
            "ignored_latter_devices",
            "system_controls",
            "ble_area_signatures",
            "discovered_ble_devices",
            "photo_collections",
            "device_groups",
            "system_config",
        }
        sys_override: dict[str, Any] | None = None
        if audit_site_id is not None:
            sys_override = build_system_section(
                self._hass,
                target.subentry_id,
                all_coords=scoped_coords,
                include_logs=False,
                skip_sections=skip_sections,
                survey_subentry_id="",
                audit_site_id=audit_site_id,
            )
        return build_studio_state_payload(
            self._hass,
            target,
            include_catalog=False,
            include_logs=False,
            skip_sections=skip_sections,
            system_section_override=sys_override,
            survey_subentry_id="",
        )

    def _query_backup_export(
        self,
        params: Mapping[str, Any],
        target: LatterCoordinator | None,
        scoped_coords: list[LatterCoordinator],
    ) -> dict[str, Any]:
        req_scope = str(params.get("scope") or ("device" if target is not None else "system"))
        if req_scope == "device" and target is None:
            raise StudioCommandError(
                "not_found",
                f"No Latter Device with subentry_id '{params.get('subentry_id')}'",
            )
        bundle = build_backup_bundle(
            hass=self._hass,
            scope="device" if req_scope == "device" else "system",
            coordinators=scoped_coords,
            target_coordinator=target if req_scope == "device" else None,
        )
        return {"bundle": bundle}

    def _query_studio_state(
        self,
        params: Mapping[str, Any],
        target: LatterCoordinator | None,
        scoped_coords: list[LatterCoordinator],
        audit_site_id: str | None,
        actor: ActorContext,
    ) -> dict[str, Any]:
        sys_override = params.get("system_section_override")
        if sys_override is None and audit_site_id is not None:
            sys_override = build_system_section(
                self._hass,
                target.subentry_id if target is not None else "",
                all_coords=scoped_coords,
                include_logs=bool(params.get("include_logs", False)),
                skip_sections=params.get("skip_sections", ()),
                online_by_sub=params.get("online_by_sub"),
                lookups_by_sub=params.get("lookups_by_sub"),
                survey_subentry_id=params.get("survey_subentry_id", ""),
                audit_site_id=audit_site_id,
            )
        payload = build_studio_state_payload(
            self._hass,
            target,
            include_catalog=bool(params.get("include_catalog", True)),
            include_logs=bool(params.get("include_logs", False)),
            skip_sections=params.get("skip_sections", ()),
            online_by_sub=params.get("online_by_sub"),
            lookups_by_sub=params.get("lookups_by_sub"),
            system_section_override=sys_override,
            presence_grid_override=params.get("presence_grid_override"),
            catalog_override=params.get("catalog_override"),
            survey_subentry_id=params.get("survey_subentry_id", ""),
        )
        payload["session"] = build_actor_session(
            self._hass, actor, self._authorizer, active_site_id=audit_site_id
        )
        return payload

    def _query_resource_snapshot(
        self,
        params: Mapping[str, Any],
        target: LatterCoordinator | None,
        scoped_coords: list[LatterCoordinator],
        audit_site_id: str | None,
        actor: ActorContext,
    ) -> dict[str, Any]:
        raw_spec = params.get("resource_spec")
        if isinstance(raw_spec, ResourceSubscriptionSpec):
            spec = raw_spec
        else:
            try:
                spec = parse_subscription_resources(
                    params.get("resources"),
                    fallback_subentry_id=params.get("subentry_id"),
                    fallback_site_id=params.get("site_id"),
                )
            except ValueError as err:
                raise StudioCommandError("invalid_format", str(err)) from err

        eff_target = (
            target
            if spec.device_subentry_id is not None
            else None
        )
        skip_sections: set[str] = set()
        if not bool(params.get("include_locale", True)):
            skip_sections.add("locale_strings")
        if not spec.include_discovered:
            skip_sections.update(
                {
                    "discovered_latter_devices",
                    "ignored_latter_devices",
                    "discovered_ble_devices",
                }
            )
        if not spec.include_groups:
            skip_sections.add("system_controls")
        if not spec.include_presence:
            skip_sections.add("ble_area_signatures")
            if eff_target is None and not spec.include_system:
                skip_sections.add("area_presence_grid")
        if not spec.include_photos:
            skip_sections.add("photo_collections")
        if eff_target is None:
            skip_sections.update(
                {"capabilities", "config", "device_prefs", "device_photo_previews"}
            )

        survey_sub_id = (
            str(params.get("survey_subentry_id") or "").strip()
            if spec.include_presence
            else ""
        )
        if params.get("survey_subentry_id") is None and spec.include_presence:
            survey_sub_id_arg: str | None = None
        else:
            survey_sub_id_arg = survey_sub_id

        sys_section = build_system_section(
            self._hass,
            eff_target.subentry_id if eff_target is not None else "",
            all_coords=scoped_coords,
            include_logs=spec.include_logs,
            skip_sections=skip_sections,
            survey_subentry_id=survey_sub_id_arg,
            audit_site_id=audit_site_id,
        )
        payload = build_studio_state_payload(
            self._hass,
            eff_target,
            include_catalog=bool(params.get("include_catalog", False)),
            include_logs=spec.include_logs,
            skip_sections=skip_sections,
            system_section_override=sys_section,
            survey_subentry_id=survey_sub_id_arg,
        )
        payload["subscribed_resources"] = list(spec.resources)
        payload["session"] = build_actor_session(
            self._hass, actor, self._authorizer, active_site_id=audit_site_id
        )
        return payload

    def _dispatch_read(
        self,
        query_name: str,
        params: Mapping[str, Any],
        target: LatterCoordinator | None,
        actor: ActorContext,
    ) -> dict[str, Any]:
        audit_site_id = _effective_query_site_filter(actor, params)
        scoped_coords = _coordinators_for_actor(
            self._hass, actor, site_filter=audit_site_id
        )
        handlers: dict[str, Callable[[], dict[str, Any]]] = {
            "studio_state": lambda: self._query_studio_state(
                params, target, scoped_coords, audit_site_id, actor
            ),
            "resource_snapshot": lambda: self._query_resource_snapshot(
                params, target, scoped_coords, audit_site_id, actor
            ),
            "studio_partial_state": lambda: build_partial_studio_state_payload(
                self._hass,
                target,
                params.get("sections", ()),
                all_coords=scoped_coords,
                include_logs=bool(params.get("include_logs", False)),
                include_catalog=bool(params.get("include_catalog", False)),
                audit_site_id=audit_site_id,
            ),
            "system": lambda: build_system_section(
                self._hass,
                target.subentry_id if target is not None else "",
                all_coords=scoped_coords,
                include_logs=bool(params.get("include_logs", False)),
                skip_sections=params.get("skip_sections", ()),
                survey_subentry_id=params.get("survey_subentry_id", ""),
                audit_site_id=audit_site_id,
            ),
            "devices": lambda: self._query_devices(target, scoped_coords),
            "device_detail": lambda: self._query_device_detail(
                params, target, scoped_coords, audit_site_id
            ),
            "groups": lambda: {
                "device_groups": get_device_groups_readonly(self._hass),
                "system_controls": build_system_shared_controls(
                    self._hass, scoped_coords
                ),
            },
            "presence": lambda: {
                "area_presence_grid": get_all_areas_presence_summary(self._hass),
                "ble_area_signatures": get_area_signatures_summary(self._hass),
                "discovered_ble_devices": build_discovered_ble_devices(
                    self._hass, scoped_coords
                ),
            },
            "photos": lambda: {
                "photo_collections": list_photo_collections(self._hass),
                "photo_library_counts": photo_library_counts(hass=self._hass),
                "wallpaper_token": wallpaper_snapshot_token(self._hass),
            },
            "catalog": lambda: {"catalog": build_entity_catalog(self._hass, target)},
            "issues": lambda: {
                "issues": build_issues(self._hass, scoped_coords)
            },
            "logs": lambda: {
                "internal_logs": get_combined_system_and_studio_logs(
                    self._hass,
                    site_id=audit_site_id,
                )
            },
            "backup_export": lambda: self._query_backup_export(
                params, target, scoped_coords
            ),
        }
        fn = handlers.get(query_name)
        if fn is None:
            raise StudioCommandError("unknown_query", f"Unsupported Studio query: {query_name}")
        return fn()

    def _resolve_query_target_sites(
        self, eff_params: Mapping[str, Any], target: LatterCoordinator | None
    ) -> list[str]:
        target_sites: list[str] = []
        if target is not None:
            target_sites.append(_target_site_for_coordinator(target))
        survey_sub_id = str(eff_params.get("survey_subentry_id") or "").strip()
        if survey_sub_id:
            survey_coord = resolve_target_coordinator(self._hass, survey_sub_id)
            if survey_coord is not None:
                survey_site = _target_site_for_coordinator(survey_coord)
                if survey_site not in target_sites:
                    target_sites.append(survey_site)
        spec = eff_params.get("resource_spec")
        if (
            isinstance(spec, ResourceSubscriptionSpec)
            and spec.site_id
            and spec.site_id not in target_sites
        ):
            target_sites.append(spec.site_id)
        raw_site = str(eff_params.get("site_id") or "").strip()
        if raw_site and raw_site not in target_sites:
            target_sites.append(raw_site)
        return target_sites

    def query(
        self,
        query_name: str,
        params: Mapping[str, Any] | None = None,
        *,
        actor: ActorContext | None = None,
    ) -> dict[str, Any]:
        """Authorize and execute a typed Studio read query."""
        qname = str(query_name or "").strip()
        eff_params: Mapping[str, Any] = params if params is not None else {}
        eff_actor = actor if actor is not None else DEFAULT_STUDIO_ACTOR
        if qname == "resource_snapshot" and not isinstance(
            eff_params.get("resource_spec"), ResourceSubscriptionSpec
        ):
            try:
                parsed_spec = parse_subscription_resources(
                    eff_params.get("resources"),
                    fallback_subentry_id=eff_params.get("subentry_id"),
                    fallback_site_id=eff_params.get("site_id"),
                )
            except ValueError as err:
                raise StudioCommandError("invalid_format", str(err)) from err
            eff_params = {**eff_params, "resource_spec": parsed_spec}
        target = self._resolve_target(eff_params)
        target_sites = self._resolve_query_target_sites(eff_params, target)
        try:
            if target_sites:
                for site_candidate in target_sites:
                    self._authorizer.authorize_query(
                        eff_actor, qname, target_site_id=site_candidate
                    )
            else:
                self._authorizer.authorize_query(
                    eff_actor, qname, target_site_id=None
                )
            if _query_requests_logs(qname, eff_params):
                self._authorizer.authorize_query(
                    eff_actor, "logs", target_site_id=None
                )
        except UnknownStudioCommand:
            raise StudioCommandError(
                "unknown_query", f"Unsupported Studio query: {qname}"
            ) from None
        except TargetNotAllowed as err:
            _record_security_denial(
                self._hass,
                eff_actor,
                f"query:{qname}",
                target.device_slug if target is not None else "system",
                str(err),
            )
            raise StudioCommandError("not_allowed", str(err)) from err
        return self._dispatch_read(qname, eff_params, target, eff_actor)


def create_studio_buses(
    hass: HomeAssistant,
    *,
    on_mutation: Callable[[HomeAssistant], None] | None = None,
) -> tuple[CommandBus, QueryBus]:
    """Construct paired `CommandBus` and `QueryBus` instances sharing one `Authorizer`."""
    authorizer = Authorizer()
    cmd_bus = CommandBus(
        hass,
        authorizer,
        ALL_COMMAND_HANDLERS,
        ALL_COMMAND_SCHEMAS,
        on_mutation=on_mutation,
    )
    qry_bus = QueryBus(hass, authorizer)
    return cmd_bus, qry_bus


def get_command_bus(
    hass: HomeAssistant,
    *,
    on_mutation: Callable[[HomeAssistant], None] | None = None,
) -> CommandBus:
    """Return (or lazily construct) the `CommandBus` stored on `LatterDomainData`."""
    domain_data = get_domain_data(hass)
    if isinstance(domain_data.command_bus, CommandBus):
        if on_mutation is not None and domain_data.command_bus._on_mutation is None:
            domain_data.command_bus._on_mutation = on_mutation
        return domain_data.command_bus
    cmd_bus, qry_bus = create_studio_buses(hass, on_mutation=on_mutation)
    domain_data.command_bus = cmd_bus
    domain_data.query_bus = qry_bus
    return cmd_bus


def get_query_bus(hass: HomeAssistant) -> QueryBus:
    """Return (or lazily construct) the `QueryBus` stored on `LatterDomainData`."""
    domain_data = get_domain_data(hass)
    if isinstance(domain_data.query_bus, QueryBus):
        return domain_data.query_bus
    cmd_bus, qry_bus = create_studio_buses(hass)
    domain_data.command_bus = cmd_bus
    domain_data.query_bus = qry_bus
    return qry_bus


__all__ = [
    "CommandBus",
    "QueryBus",
    "build_actor_session",
    "create_studio_buses",
    "get_command_bus",
    "get_query_bus",
]
