"""Transport-agnostic Studio CommandBus and QueryBus with declarative RBAC, rev checks, and audit trail."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.core import HomeAssistant
import probatio as vol

from ..audit_log import get_audit_store
from ..backup import build_backup_bundle
from ..const import CONF_SITE_ID, DEFAULT_SITE_ID
from ..coordinator import LatterCoordinator
from ..groups.device_groups import get_device_groups_readonly
from ..hub_registry import (
    get_domain_data,
    get_system_config_rev,
    iter_coordinators,
    peek_global_config,
)
from ..presence.ble_fabric import get_all_areas_presence_summary
from ..presence.ble_registry import get_area_signatures_summary
from ..wallpapers.pools import list_photo_collections, photo_library_counts
from ..wallpapers.store import wallpaper_snapshot_token
from .domains import ALL_COMMAND_HANDLERS, ALL_COMMAND_SCHEMAS
from .domains.common import (
    CommandHandler,
    StudioCommandError,
    get_combined_system_and_studio_logs,
    resolve_target_coordinator,
)
from .domains.devices import build_discovered_latter_devices
from .domains.groups import build_system_shared_controls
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
    Scope,
    TargetNotAllowed,
    UnknownStudioCommand,
)


def _audit_site_for_actor(actor: ActorContext) -> str:
    """Resolve the concrete site ID used for storing an actor's audit entry."""
    site = str(actor.site_scope or DEFAULT_SITE_ID).strip()
    return DEFAULT_SITE_ID if not site or site == "*" else site


def _target_site_for_coordinator(coordinator: LatterCoordinator | None) -> str:
    """Return the normalized site ID of `coordinator`, or `DEFAULT_SITE_ID`."""
    if coordinator is None:
        return DEFAULT_SITE_ID
    return str(coordinator.get_opt(CONF_SITE_ID, DEFAULT_SITE_ID) or DEFAULT_SITE_ID).strip() or DEFAULT_SITE_ID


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

    def _validate_and_check_rev(
        self,
        policy: CommandPolicy,
        raw_payload: Mapping[str, Any] | None,
        actor: ActorContext,
        target: LatterCoordinator | None,
    ) -> dict[str, Any]:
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
            if policy.scope == "system":
                if rev_int != get_system_config_rev(self._hass):
                    raise StudioCommandError(
                        "conflict",
                        "Settings changed in another session; refreshed latest state.",
                    )
            elif target is not None and rev_int != target.prefs.device_config_rev:
                raise StudioCommandError(
                    "conflict",
                    "Settings changed in another session; refreshed latest state.",
                )
        return body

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

        target = coordinator
        if policy.scope == "device" and target is None:
            target = resolve_target_coordinator(self._hass, subentry_id)

        target_site_id = _target_site_for_coordinator(target)
        if policy.scope == "system" and isinstance(payload, Mapping):
            payload_sub = str(payload.get("subentry_id") or "").strip()
            if payload_sub:
                sub_coord = resolve_target_coordinator(self._hass, payload_sub)
                if sub_coord is not None:
                    target_site_id = _target_site_for_coordinator(sub_coord)

        audit_target = (
            target.device_slug
            if target is not None
            else str(subentry_id or (payload.get("subentry_id") if isinstance(payload, Mapping) else "") or "system")
        )
        try:
            self._authorizer.authorize_command(
                eff_actor, policy, payload, target_site_id=target_site_id
            )
        except TargetNotAllowed as err:
            _record_security_denial(self._hass, eff_actor, cmd, audit_target, str(err))
            raise StudioCommandError("not_allowed", str(err)) from err

        if policy.scope == "device" and target is None:
            raise StudioCommandError(
                "not_found", f"No Latter Device with subentry_id '{subentry_id}'"
            )

        body = self._validate_and_check_rev(policy, payload, eff_actor, target)
        extra: dict[str, Any] = {}
        global_cfg = peek_global_config(self._hass)
        try:
            await handler(
                self._hass,
                target if policy.scope == "device" else None,
                body,
                global_cfg,
                extra,
                eff_actor,
            )
        except TargetNotAllowed as err:
            _record_security_denial(self._hass, eff_actor, cmd, audit_target, str(err))
            raise StudioCommandError("not_allowed", str(err)) from err
        except SettingsScopeError as err:
            raise StudioCommandError("invalid_format", str(err)) from err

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
            if target is not None:
                extra.setdefault("device_config_rev", target.prefs.device_config_rev)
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
        return resolve_target_coordinator(self._hass, params.get("subentry_id"))

    def _query_devices(
        self, target: LatterCoordinator | None
    ) -> dict[str, Any]:
        all_coords = list(iter_coordinators(self._hass))
        sys_sec = build_system_section(
            self._hass,
            target.subentry_id if target is not None else "",
            all_coords=all_coords,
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
        self, params: Mapping[str, Any], target: LatterCoordinator | None
    ) -> dict[str, Any]:
        if target is None:
            raise StudioCommandError(
                "not_found",
                f"No Latter Device with subentry_id '{params.get('subentry_id')}'",
            )
        return build_studio_state_payload(
            self._hass,
            target,
            include_catalog=False,
            include_logs=False,
            skip_sections={
                "locale_strings",
                "discovered_latter_devices",
                "ignored_latter_devices",
                "system_controls",
                "ble_area_signatures",
                "discovered_ble_devices",
                "photo_collections",
                "device_groups",
                "system_config",
            },
            survey_subentry_id="",
        )

    def _query_backup_export(
        self, params: Mapping[str, Any], target: LatterCoordinator | None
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
            coordinators=list(iter_coordinators(self._hass)),
            target_coordinator=target if req_scope == "device" else None,
        )
        return {"bundle": bundle}

    def _dispatch_read(
        self,
        query_name: str,
        params: Mapping[str, Any],
        target: LatterCoordinator | None,
    ) -> dict[str, Any]:
        handlers: dict[str, Callable[[], dict[str, Any]]] = {
            "studio_state": lambda: build_studio_state_payload(
                self._hass,
                target,
                include_catalog=bool(params.get("include_catalog", True)),
                include_logs=bool(params.get("include_logs", False)),
                skip_sections=params.get("skip_sections", ()),
                online_by_sub=params.get("online_by_sub"),
                lookups_by_sub=params.get("lookups_by_sub"),
                system_section_override=params.get("system_section_override"),
                presence_grid_override=params.get("presence_grid_override"),
                catalog_override=params.get("catalog_override"),
                survey_subentry_id=params.get("survey_subentry_id", ""),
            ),
            "studio_partial_state": lambda: build_partial_studio_state_payload(
                self._hass,
                target,
                params.get("sections", ()),
                include_logs=bool(params.get("include_logs", False)),
                include_catalog=bool(params.get("include_catalog", False)),
            ),
            "system": lambda: build_system_section(
                self._hass,
                target.subentry_id if target is not None else "",
                include_logs=bool(params.get("include_logs", False)),
                skip_sections=params.get("skip_sections", ()),
                survey_subentry_id=params.get("survey_subentry_id", ""),
            ),
            "devices": lambda: self._query_devices(target),
            "device_detail": lambda: self._query_device_detail(params, target),
            "groups": lambda: {
                "device_groups": get_device_groups_readonly(self._hass),
                "system_controls": build_system_shared_controls(self._hass),
            },
            "presence": lambda: {
                "area_presence_grid": get_all_areas_presence_summary(self._hass),
                "ble_area_signatures": get_area_signatures_summary(self._hass),
                "discovered_ble_devices": build_discovered_ble_devices(
                    self._hass, list(iter_coordinators(self._hass))
                ),
            },
            "photos": lambda: {
                "photo_collections": list_photo_collections(self._hass),
                "photo_library_counts": photo_library_counts(hass=self._hass),
                "wallpaper_token": wallpaper_snapshot_token(self._hass),
            },
            "catalog": lambda: {"catalog": build_entity_catalog(self._hass, target)},
            "issues": lambda: {
                "issues": build_issues(self._hass, list(iter_coordinators(self._hass)))
            },
            "logs": lambda: {"internal_logs": get_combined_system_and_studio_logs(self._hass)},
            "backup_export": lambda: self._query_backup_export(params, target),
        }
        fn = handlers.get(query_name)
        if fn is None:
            raise StudioCommandError("unknown_query", f"Unsupported Studio query: {query_name}")
        return fn()

    def query(
        self,
        query_name: str,
        params: Mapping[str, Any] | None = None,
        *,
        actor: ActorContext | None = None,
    ) -> dict[str, Any]:
        """Authorize and execute a typed Studio read query."""
        qname = str(query_name or "").strip()
        eff_params = params if params is not None else {}
        eff_actor = actor if actor is not None else DEFAULT_STUDIO_ACTOR
        target = self._resolve_target(eff_params)
        target_site_id = (
            _target_site_for_coordinator(target)
            if target is not None
            else str(eff_params.get("site_id") or DEFAULT_SITE_ID).strip() or DEFAULT_SITE_ID
        )
        try:
            self._authorizer.authorize_query(
                eff_actor, qname, target_site_id=target_site_id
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
        return self._dispatch_read(qname, eff_params, target)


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
    "create_studio_buses",
    "get_command_bus",
    "get_query_bus",
]
