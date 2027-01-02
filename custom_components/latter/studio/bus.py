"""Transport-agnostic Studio `CommandBus`, `QueryBus` (`resource_snapshot`), Privacy Shield, and `SiteBackend`."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Collection, Mapping
from typing import Any, Final, Protocol

from homeassistant.core import HomeAssistant
import probatio as vol

from ..audit_log import get_audit_store
from ..const import CONF_DEFAULT_AREA, DEFAULT_SITE_ID
from ..coordinator import LatterCoordinator
from ..hub_registry import (
    async_persist_global_config_snapshot,
    get_domain_data,
    get_global_config,
    get_system_config_lock,
    get_system_config_rev,
    iter_coordinators,
    peek_domain_data,
    peek_global_config,
)
from ..identity import get_bound_esphome_device
from ..site_runtime import normalize_site_id
from .domains import ALL_COMMAND_HANDLERS, ALL_COMMAND_SCHEMAS
from .domains.common import (
    CommandHandler,
    StudioCommandError,
    resolve_target_coordinator,
)
from .domains.system import (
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

_PRIVACY_SHIELDED_LIVE_URL_KEYS: Final[tuple[str, ...]] = (
    "alert_camera_url",
    "camera_snapshot_url",
    "camera_stream_url",
    "camera_grid_url",
    "preview_url",
    "ws_url",
    "intercom_ws_url",
    "tx_url",
)


def _audit_site_for_actor(
    actor: ActorContext, explicit_site_id: str | None = None
) -> str:
    """Resolve the concrete site ID used for storing an actor's audit entry."""
    clean_explicit = str(explicit_site_id or "").strip().lower()
    if clean_explicit and clean_explicit != "*":
        return normalize_site_id(clean_explicit)
    site = normalize_actor_site_scope(actor)
    return DEFAULT_SITE_ID if site == "*" else site


def _resolve_target_site_id(
    explicit_site_id: str | None,
    *,
    target: LatterCoordinator | None = None,
) -> str:
    """Resolve the concrete target Site ID for a local `CommandBus` or `QueryBus` call."""
    clean = str(explicit_site_id or "").strip().lower()
    if clean and clean != "*":
        return normalize_site_id(clean)
    if target is not None:
        return normalize_site_id(getattr(target, "site_id", DEFAULT_SITE_ID))
    return DEFAULT_SITE_ID


def _record_security_denial(
    hass: HomeAssistant,
    actor: ActorContext,
    action: str,
    target: str,
    reason: str,
    *,
    site_id: str | None = None,
) -> None:
    """Persist a security denial entry in `SecurityAuditStore`."""
    get_audit_store(hass, _audit_site_for_actor(actor, site_id)).record(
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


def list_registered_site_ids(hass: HomeAssistant) -> list[str]:
    """Return all registered Site IDs (`DEFAULT_SITE_ID` plus any bridged `SiteBackend`s)."""
    site_ids: list[str] = [DEFAULT_SITE_ID]
    domain_data = peek_domain_data(hass)
    if domain_data is not None:
        for sid in sorted(domain_data.site_backends):
            norm = normalize_site_id(sid)
            if norm not in site_ids:
                site_ids.append(norm)
    return site_ids


def build_actor_session(
    hass: HomeAssistant,
    actor: ActorContext,
    authorizer: Authorizer | None = None,
    *,
    active_site_id: str | None = None,
) -> dict[str, Any]:
    """Build the Studio `session` metadata payload (`role`, `permissions`, `sites`)."""
    site_ids: list[str] = [
        sid
        for sid in list_registered_site_ids(hass)
        if actor_allows_site(actor, sid)
    ]
    actor_site = normalize_actor_site_scope(actor)
    if actor_site != "*" and actor_site not in site_ids:
        site_ids.append(actor_site)
    if not site_ids:
        site_ids.append(DEFAULT_SITE_ID)

    eff_active = (
        normalize_site_id(active_site_id)
        if active_site_id and str(active_site_id).strip() != "*"
        else (DEFAULT_SITE_ID if actor_site == "*" else actor_site)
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


def _effective_coord_area_id(
    hass: HomeAssistant, coord: LatterCoordinator
) -> str:
    """Resolve `coord`'s effective Area ID (`active_area_id`, `default_area`, or bound ESPHome `area_id`)."""
    active = str(getattr(coord.presence, "active_area_id", "") or "").strip()
    if active:
        return active
    default_area = str(coord.get_opt(CONF_DEFAULT_AREA, "") or "").strip()
    if default_area:
        return default_area
    if not coord.is_ble_tag and coord.esphome_device_id:
        esp_dev = get_bound_esphome_device(hass, coord.esphome_device_id)
        if esp_dev is not None and esp_dev.area_id:
            return str(esp_dev.area_id).strip()
    return ""


def _enforce_actor_area_command_scope(
    hass: HomeAssistant,
    actor: ActorContext,
    cmd: str,
    payload: Mapping[str, Any] | None,
    target: LatterCoordinator | None,
) -> None:
    """Enforce `actor.area_scope` on Device-targeted and announcement commands."""
    if actor.area_scope is None:
        return
    if target is not None:
        dev_area = _effective_coord_area_id(hass, target)
        if not actor.allows_area(dev_area):
            raise TargetNotAllowed(
                f"Actor area scope does not permit targeting Device in Area '{dev_area or 'unassigned'}'"
            )
    if cmd == "send_announcement":
        raw_tgt = str((payload or {}).get("target_device") or "").strip()
        matched_coord = next(
            (c for c in iter_coordinators(hass) if c.device_slug == raw_tgt),
            None,
        )
        if matched_coord is None or not actor.allows_area(
            _effective_coord_area_id(hass, matched_coord)
        ):
            raise TargetNotAllowed(
                "Area-scoped role may only send announcements to Devices in permitted Areas"
            )


def _filter_snapshot_for_actor(
    payload: dict[str, Any], actor: ActorContext
) -> None:
    """Apply non-admin metadata redaction and Area-scope filtering to a Studio snapshot."""
    if actor.role != "admin":
        sys_cfg = payload.get("system_config")
        if isinstance(sys_cfg, Mapping):
            payload["system_config"] = {**sys_cfg, "studio_role_bindings": []}
        cat = payload.get("catalog")
        if isinstance(cat, Mapping):
            payload["catalog"] = {**cat, "ha_users": []}
    if actor.area_scope is None:
        return
    live = payload.get("live")
    if isinstance(live, Mapping) and isinstance(
        live.get("area_presence_grid"), list
    ):
        payload["live"] = {
            **live,
            "area_presence_grid": [
                row
                for row in live["area_presence_grid"]
                if isinstance(row, Mapping)
                and actor.allows_area(str(row.get("area_id") or ""))
            ],
        }
    if isinstance(payload.get("ble_area_signatures"), list):
        payload["ble_area_signatures"] = [
            row
            for row in payload["ble_area_signatures"]
            if isinstance(row, Mapping)
            and actor.allows_area(str(row.get("area_id") or ""))
        ]


def _redact_privacy_shielded_snapshot(payload: dict[str, Any]) -> None:
    """Redact camera secrets, private calendars/events, and intercom WS URLs under Privacy Shield."""
    sys_cfg = payload.get("system_config")
    if isinstance(sys_cfg, Mapping):
        payload["system_config"] = {
            **sys_cfg,
            "camera_configs": {},
            "calendar_entities": [],
        }
    cat = payload.get("catalog")
    if isinstance(cat, Mapping):
        payload["catalog"] = {
            **cat,
            "calendars": [],
        }
    dev_cfg = payload.get("config")
    if isinstance(dev_cfg, Mapping) and "calendar_entities" in dev_cfg:
        payload["config"] = {**dev_cfg, "calendar_entities": []}
    live = payload.get("live")
    if isinstance(live, Mapping):
        redacted_live = dict(live)
        for url_key in _PRIVACY_SHIELDED_LIVE_URL_KEYS:
            if url_key in redacted_live:
                redacted_live[url_key] = ""
        for list_key in ("calendar_events", "calendar_records"):
            if list_key in redacted_live:
                redacted_live[list_key] = []
        icall = redacted_live.get("intercom_call")
        if isinstance(icall, Mapping):
            redacted_call = dict(icall)
            for k in ("ws_url", "tx_url", "camera_url"):
                if k in redacted_call:
                    redacted_call[k] = ""
            redacted_live["intercom_call"] = redacted_call
        payload["live"] = redacted_live


class CommandBus:
    """Declarative transport-agnostic dispatcher for all System and Device commands."""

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
        site_id: str | None = None,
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
        target_site_id = _resolve_target_site_id(site_id, target=target)

        audit_target = (
            target.device_slug
            if target is not None
            else str(
                subentry_id
                or (payload.get("subentry_id") if isinstance(payload, Mapping) else "")
                or "system"
            )
        )
        try:
            self._authorizer.authorize_command(
                eff_actor, policy, payload, target_site_id=target_site_id
            )
            _enforce_actor_area_command_scope(
                self._hass, eff_actor, cmd, payload, target
            )
        except TargetNotAllowed as err:
            _record_security_denial(
                self._hass,
                eff_actor,
                cmd,
                audit_target,
                str(err),
                site_id=target_site_id,
            )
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
            _record_security_denial(
                self._hass,
                eff_actor,
                cmd,
                audit_target,
                str(err),
                site_id=target_site_id,
            )
            raise StudioCommandError("not_allowed", str(err)) from err
        except SettingsScopeError as err:
            extra.pop("_post_commit", None)
            raise StudioCommandError("invalid_format", str(err)) from err
        finally:
            extra.pop("_post_commit", None)
            extra.pop("_rev_mutated", None)

        if policy.audit:
            get_audit_store(self._hass, target_site_id).record(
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
    """Authorized read dispatcher executing the single canonical `resource_snapshot` query."""

    def __init__(self, hass: HomeAssistant, authorizer: Authorizer) -> None:
        """Initialize the query bus with its `hass` reference and policy authorizer."""
        self._hass = hass
        self._authorizer = authorizer

    def _resolve_target(
        self, params: Mapping[str, Any], spec: ResourceSubscriptionSpec
    ) -> LatterCoordinator | None:
        raw_coord = params.get("coordinator")
        if isinstance(raw_coord, LatterCoordinator):
            return raw_coord
        if raw_coord is not None and hasattr(raw_coord, "subentry_id"):
            return raw_coord  # type: ignore[no-any-return]
        if spec.device_subentry_id:
            return resolve_target_coordinator(self._hass, spec.device_subentry_id)
        return resolve_target_coordinator(self._hass, params.get("subentry_id"))

    def _parse_spec(
        self, params: Mapping[str, Any]
    ) -> ResourceSubscriptionSpec:
        raw_spec = params.get("resource_spec")
        if isinstance(raw_spec, ResourceSubscriptionSpec):
            spec = raw_spec
        else:
            raw_res = params.get("resources")
            tokens: list[str] | None = None
            if isinstance(raw_res, Collection) and not isinstance(
                raw_res, (str, bytes)
            ):
                tokens = [str(r) for r in raw_res]
            try:
                spec = parse_subscription_resources(
                    tokens,
                    fallback_subentry_id=params.get("subentry_id"),
                    fallback_site_id=params.get("site_id"),
                )
            except ValueError as err:
                raise StudioCommandError("invalid_format", str(err)) from err
        if bool(params.get("include_logs", False)) and not spec.include_logs:
            return ResourceSubscriptionSpec(
                include_system=spec.include_system,
                site_id=spec.site_id,
                device_subentry_id=spec.device_subentry_id,
                include_presence=spec.include_presence,
                include_photos=spec.include_photos,
                include_discovered=spec.include_discovered,
                include_groups=spec.include_groups,
                include_logs=True,
                resources=(*spec.resources, "logs")
                if "logs" not in spec.resources
                else spec.resources,
            )
        return spec

    def _build_resource_snapshot(
        self,
        params: Mapping[str, Any],
        spec: ResourceSubscriptionSpec,
        target: LatterCoordinator | None,
        target_site_id: str,
        actor: ActorContext,
    ) -> dict[str, Any]:
        eff_target = target if spec.device_subentry_id is not None else None
        if spec.device_subentry_id is not None and eff_target is None:
            raise StudioCommandError(
                "not_found",
                f"No Latter Device with subentry_id '{spec.device_subentry_id}'",
            )
        if (
            eff_target is not None
            and actor.area_scope is not None
            and not actor.allows_area(
                _effective_coord_area_id(self._hass, eff_target)
            )
        ):
            _record_security_denial(
                self._hass,
                actor,
                "query:resource_snapshot",
                eff_target.device_slug,
                "Actor area scope does not permit querying this Device",
                site_id=target_site_id,
            )
            raise StudioCommandError(
                "not_allowed",
                "Actor area scope does not permit querying this Device",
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
        if not spec.include_groups and not spec.include_system and eff_target is None:
            skip_sections.add("device_groups")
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
        survey_sub_id_arg: str | None = (
            None
            if params.get("survey_subentry_id") is None and spec.include_presence
            else survey_sub_id
        )

        all_coords = [
            c
            for c in iter_coordinators(self._hass)
            if c.site_id == target_site_id
            and (
                actor.area_scope is None
                or actor.allows_area(_effective_coord_area_id(self._hass, c))
            )
        ]
        sys_section = build_system_section(
            self._hass,
            eff_target.subentry_id if eff_target is not None else "",
            all_coords=all_coords,
            include_logs=spec.include_logs,
            skip_sections=skip_sections,
            survey_subentry_id=survey_sub_id_arg,
            audit_site_id=target_site_id,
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
        if not spec.include_logs and not spec.include_system:
            payload.pop("internal_logs", None)
        payload["subscribed_resources"] = list(spec.resources)
        payload["session"] = build_actor_session(
            self._hass, actor, self._authorizer, active_site_id=target_site_id
        )
        _filter_snapshot_for_actor(payload, actor)
        if not actor.can_access_privacy_shielded:
            _redact_privacy_shielded_snapshot(payload)
        return payload

    def query(
        self,
        query_name: str,
        params: Mapping[str, Any] | None = None,
        *,
        actor: ActorContext | None = None,
    ) -> dict[str, Any]:
        """Authorize and execute the canonical `resource_snapshot` Studio query."""
        qname = str(query_name or "").strip()
        eff_params: Mapping[str, Any] = params if params is not None else {}
        eff_actor = actor if actor is not None else DEFAULT_STUDIO_ACTOR
        if qname != "resource_snapshot":
            raise StudioCommandError(
                "unknown_query", f"Unsupported Studio query: {qname}"
            )
        spec = self._parse_spec(eff_params)
        target = self._resolve_target(eff_params, spec)
        explicit_site = str(eff_params.get("site_id") or spec.site_id or "").strip()
        target_site_id = _resolve_target_site_id(explicit_site or None, target=target)
        try:
            self._authorizer.authorize_query(
                eff_actor,
                qname,
                target_site_id=target_site_id,
                include_logs=spec.include_logs,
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
                site_id=target_site_id,
            )
            raise StudioCommandError("not_allowed", str(err)) from err
        return self._build_resource_snapshot(
            eff_params, spec, target, target_site_id, eff_actor
        )


class SiteBackend(Protocol):
    """Multi-Site routing boundary above `CommandBus` and `QueryBus` (`LocalSiteBackend` or bridge)."""

    site_id: str

    async def async_execute_command(
        self,
        command: str,
        payload: Mapping[str, Any] | None = None,
        *,
        actor: ActorContext | None = None,
        scope: Scope | None = None,
        subentry_id: str | None = None,
        coordinator: LatterCoordinator | None = None,
    ) -> dict[str, Any]:
        """Execute a Studio/MCP command on this Site."""

    def query_snapshot(
        self,
        params: Mapping[str, Any] | None = None,
        *,
        actor: ActorContext | None = None,
    ) -> dict[str, Any]:
        """Execute `resource_snapshot` on this Site."""


class LocalSiteBackend:
    """Default `SiteBackend` executing commands and queries on the local Home Assistant hub."""

    def __init__(
        self,
        hass: HomeAssistant,
        command_bus: CommandBus,
        query_bus: QueryBus,
        *,
        site_id: str = DEFAULT_SITE_ID,
    ) -> None:
        """Bind a local site backend to `command_bus` and `query_bus`."""
        self._hass = hass
        self._command_bus = command_bus
        self._query_bus = query_bus
        self.site_id: str = normalize_site_id(site_id)

    async def async_execute_command(
        self,
        command: str,
        payload: Mapping[str, Any] | None = None,
        *,
        actor: ActorContext | None = None,
        scope: Scope | None = None,
        subentry_id: str | None = None,
        coordinator: LatterCoordinator | None = None,
    ) -> dict[str, Any]:
        """Execute `command` on the local `CommandBus` scoped to `self.site_id`."""
        return await self._command_bus.async_execute(
            command,
            payload,
            actor=actor,
            scope=scope,
            site_id=self.site_id,
            subentry_id=subentry_id,
            coordinator=coordinator,
        )

    def query_snapshot(
        self,
        params: Mapping[str, Any] | None = None,
        *,
        actor: ActorContext | None = None,
    ) -> dict[str, Any]:
        """Query `resource_snapshot` on the local `QueryBus` scoped to `self.site_id`."""
        merged_params = {**(params or {}), "site_id": self.site_id}
        return self._query_bus.query(
            "resource_snapshot", merged_params, actor=actor
        )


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


def register_site_backend(hass: HomeAssistant, backend: SiteBackend) -> None:
    """Register a local or bridged `SiteBackend` for `backend.site_id` on `LatterDomainData`."""
    get_domain_data(hass).site_backends[normalize_site_id(backend.site_id)] = backend


def get_site_backend(
    hass: HomeAssistant,
    site_id: str | None = None,
    *,
    actor: ActorContext | None = None,
    action_label: str = "site_route",
) -> SiteBackend:
    """Resolve and authorize the `SiteBackend` handling `site_id` (`LocalSiteBackend` for `'primary'`)."""
    eff_actor = actor if actor is not None else DEFAULT_STUDIO_ACTOR
    clean_site = str(site_id or "").strip().lower()
    if clean_site and clean_site != "*":
        eff_site_id = normalize_site_id(clean_site)
    else:
        actor_site = normalize_actor_site_scope(eff_actor)
        eff_site_id = DEFAULT_SITE_ID if actor_site == "*" else actor_site
    if not actor_allows_site(eff_actor, eff_site_id):
        actor_site = normalize_actor_site_scope(eff_actor)
        reason = f"Actor site scope '{actor_site}' cannot target site '{eff_site_id}'"
        _record_security_denial(
            hass,
            eff_actor,
            action_label,
            eff_site_id,
            reason,
            site_id=eff_site_id,
        )
        raise StudioCommandError("not_allowed", reason)
    domain_data = get_domain_data(hass)
    registered = domain_data.site_backends.get(eff_site_id)
    if registered is not None:
        return registered  # type: ignore[no-any-return]
    if eff_site_id == DEFAULT_SITE_ID:
        local = LocalSiteBackend(
            hass,
            get_command_bus(hass),
            get_query_bus(hass),
            site_id=DEFAULT_SITE_ID,
        )
        domain_data.site_backends[DEFAULT_SITE_ID] = local
        return local
    raise StudioCommandError(
        "not_found", f"No SiteBackend registered for site '{eff_site_id}'"
    )


__all__ = [
    "CommandBus",
    "LocalSiteBackend",
    "QueryBus",
    "SiteBackend",
    "build_actor_session",
    "create_studio_buses",
    "get_command_bus",
    "get_query_bus",
    "get_site_backend",
    "list_registered_site_ids",
    "register_site_backend",
]
