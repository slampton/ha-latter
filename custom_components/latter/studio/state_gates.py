"""Pure-stdlib Studio resource subscriptions, 4-tier RBAC permissions, Privacy Shield, and target guards."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
import hashlib
import json
import re
from typing import Any, Final, Literal, Protocol

from ..const import DEFAULT_SITE_ID
from ..protocol_specs import (
    ALLOWED_DEVICE_ACTIONS as ALLOWED_DEVICE_ACTIONS,
    COMMAND_POLICIES_RAW,
    DEVICE_COMMANDS as DEVICE_COMMANDS,
    DEVICE_ENTITY_VERBS as DEVICE_ENTITY_VERBS,
    SYSTEM_COMMANDS as SYSTEM_COMMANDS,
)
from ..setting_specs import (
    SENSITIVE_PERIMETER_CONFIG_KEYS as SENSITIVE_PERIMETER_CONFIG_KEYS,
)
from .settings_cleaners import clean_setting_value

WIFI_RSSI_DEADBAND_DB: Final[int] = 3

STATIC_STUDIO_RESOURCES: Final[frozenset[str]] = frozenset(
    {"system", "presence", "photos", "discovered", "groups", "logs"}
)
_RESOURCE_SLUG_RE: Final = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")

# Slices eligible for content-digest suppression on live subscription updates.
_DIFF_TRACKED_TOP_KEYS: Final[tuple[str, ...]] = (
    "session",
    "system_info",
    "system_config",
    "system_devices",
    "issues",
    "ble_proxy_count",
    "has_security_pin",
    "wallpaper_token",
    "device_groups",
    "discovered_latter_devices",
    "ignored_latter_devices",
    "discovered_ble_devices",
    "ble_area_signatures",
    "photo_collections",
    "photo_library_counts",
    "locale_strings",
    "internal_logs",
    "capabilities",
    "config",
    "device_prefs",
    "device_photo_previews",
    "quick_actions",
    "speaker_volume",
    "esphome",
    "links",
    "live",
)

_METADATA_ENVELOPE_KEYS: Final[frozenset[str]] = frozenset(
    {
        "type",
        "subentry_id",
        "title",
        "version",
        "studio_rev",
        "system_config_rev",
        "device_config_rev",
        "subscribed_resources",
    }
)


def quantize_rssi_bucket(rssi: object) -> int | None:
    """Bucket a Wi-Fi RSSI value into `WIFI_RSSI_DEADBAND_DB` (3 dBm) steps for deadbanding."""
    if rssi is None or isinstance(rssi, bool) or not isinstance(rssi, (int, float)):
        return None
    return round(float(rssi) / WIFI_RSSI_DEADBAND_DB) * WIFI_RSSI_DEADBAND_DB


def is_catalog_relevant_registry_event(
    event_type: str,
    event_data: Mapping[str, Any] | None,
    catalog_domains: Collection[str],
) -> bool:
    """Return True when a registry event can change Studio's entity/Area catalog."""
    if event_type in (
        "area_registry_updated",
        "device_registry_updated",
        "floor_registry_updated",
    ):
        return True
    if event_type != "entity_registry_updated":
        return False
    if not isinstance(event_data, Mapping):
        return True
    for key in ("entity_id", "old_entity_id"):
        raw = str(event_data.get(key) or "").strip()
        if "." in raw and raw.split(".", 1)[0] in catalog_domains:
            return True
    return False


class CatalogGate:
    """Per-subscription flag: does the next live push need the entity catalog?"""

    def __init__(self) -> None:
        """Start clean: the subscription's first answer already carried the catalog."""
        self._dirty = False

    def mark_dirty(self) -> None:
        """A registry changed; the next push carries the catalog."""
        self._dirty = True

    def take(self) -> bool:
        """Return True once after a registry change, then False until the next one."""
        dirty, self._dirty = self._dirty, False
        return dirty


@dataclass(frozen=True, slots=True)
class ResourceSubscriptionSpec:
    """Parsed resource-scoped subscription descriptor (`system`, `site/{id}`, `device/{id}`, ...)."""

    include_system: bool = True
    site_id: str | None = None
    device_subentry_id: str | None = None
    include_presence: bool = False
    include_photos: bool = False
    include_discovered: bool = False
    include_groups: bool = False
    include_logs: bool = False
    resources: tuple[str, ...] = ("system",)


def _parse_single_resource(
    token: str,
    state: dict[str, Any],
    ordered: list[str],
) -> None:
    if token in STATIC_STUDIO_RESOURCES:
        state[token] = True
        if token not in ordered:
            ordered.append(token)
        return
    if token.startswith("site/"):
        raw_site = token[5:].strip().lower()
        if not raw_site or (raw_site != "*" and not _RESOURCE_SLUG_RE.match(raw_site)):
            raise ValueError(f"Invalid site resource: {token!r}")
        if state["site_id"] is not None and state["site_id"] != raw_site:
            raise ValueError("Subscription cannot target multiple sites simultaneously")
        state["site_id"] = raw_site
        canonical = f"site/{raw_site}"
        if canonical not in ordered:
            ordered.append(canonical)
        return
    if token.startswith("device/"):
        raw_sub = token[7:].strip()
        if not raw_sub or not _RESOURCE_SLUG_RE.match(raw_sub):
            raise ValueError(f"Invalid device resource: {token!r}")
        if state["device_subentry_id"] is not None and state["device_subentry_id"] != raw_sub:
            raise ValueError("Subscription cannot target multiple devices simultaneously")
        state["device_subentry_id"] = raw_sub
        canonical = f"device/{raw_sub}"
        if canonical not in ordered:
            ordered.append(canonical)
        return
    raise ValueError(f"Unknown subscription resource: {token!r}")


def parse_subscription_resources(
    raw_resources: Collection[str] | None,
    *,
    fallback_subentry_id: str | None = None,
    fallback_site_id: str | None = None,
) -> ResourceSubscriptionSpec:
    """Parse & validate resource-scoped subscription channels into `ResourceSubscriptionSpec`."""
    state: dict[str, Any] = {
        "system": False,
        "presence": False,
        "photos": False,
        "discovered": False,
        "groups": False,
        "logs": False,
        "site_id": None,
        "device_subentry_id": None,
    }
    ordered: list[str] = []
    tokens = (
        [str(r or "").strip() for r in raw_resources if str(r or "").strip()]
        if raw_resources is not None
        else []
    )
    if not tokens:
        state["system"] = True
        ordered.append("system")
    else:
        for tok in tokens:
            _parse_single_resource(tok, state, ordered)

    if state["device_subentry_id"] is None and fallback_subentry_id:
        clean_sub = str(fallback_subentry_id).strip()
        if clean_sub:
            if not _RESOURCE_SLUG_RE.match(clean_sub):
                raise ValueError(f"Invalid subentry_id: {clean_sub!r}")
            state["device_subentry_id"] = clean_sub
            canonical = f"device/{clean_sub}"
            if canonical not in ordered:
                ordered.append(canonical)

    if state["site_id"] is None and fallback_site_id:
        clean_site = str(fallback_site_id).strip().lower()
        if clean_site:
            if clean_site != "*" and not _RESOURCE_SLUG_RE.match(clean_site):
                raise ValueError(f"Invalid site_id: {clean_site!r}")
            state["site_id"] = clean_site
            canonical = f"site/{clean_site}"
            if canonical not in ordered:
                ordered.append(canonical)

    if not any(
        (
            state["system"],
            state["presence"],
            state["photos"],
            state["discovered"],
            state["groups"],
            state["logs"],
            state["device_subentry_id"] is not None,
        )
    ):
        state["system"] = True
        ordered.insert(0, "system")

    return ResourceSubscriptionSpec(
        include_system=bool(state["system"]),
        site_id=state["site_id"],
        device_subentry_id=state["device_subentry_id"],
        include_presence=bool(state["presence"]),
        include_photos=bool(state["photos"]),
        include_discovered=bool(state["discovered"]),
        include_groups=bool(state["groups"]),
        include_logs=bool(state["logs"]),
        resources=tuple(ordered),
    )


def _normalize_slice_for_digest(key: str, value: Any) -> Any:
    if key == "system_devices" and isinstance(value, list):
        return [
            (
                {**row, "wifi_rssi": quantize_rssi_bucket(row.get("wifi_rssi"))}
                if isinstance(row, Mapping) and "wifi_rssi" in row
                else row
            )
            for row in value
        ]
    return value


def _slice_digest(key: str, value: Any) -> str:
    norm = _normalize_slice_for_digest(key, value)
    raw = json.dumps(norm, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


class ResourceChangeGate:
    """Compact per-subscription digest gate stripping unchanged slices from live resource pushes."""

    def __init__(self) -> None:
        """Start with empty slice digests."""
        self._digests: dict[str, str] = {}
        self._envelope_state: tuple[Any, Any, Any] = (None, None, None)

    @staticmethod
    def _envelope_tuple(payload: Mapping[str, Any]) -> tuple[Any, Any, Any]:
        return (
            payload.get("subentry_id"),
            payload.get("system_config_rev"),
            payload.get("device_config_rev"),
        )

    def record_initial(self, payload: Mapping[str, Any]) -> None:
        """Record baseline digests from the initial subscription snapshot."""
        self._digests.clear()
        self._envelope_state = self._envelope_tuple(payload)
        for key in _DIFF_TRACKED_TOP_KEYS:
            if key in payload:
                self._digests[key] = _slice_digest(key, payload[key])

    def filter_unchanged(self, payload: dict[str, Any]) -> bool:
        """Remove unchanged top-level slices in-place; return True if any content changed."""
        next_env = self._envelope_tuple(payload)
        changed = "catalog" in payload or next_env != self._envelope_state
        self._envelope_state = next_env
        for key in _DIFF_TRACKED_TOP_KEYS:
            if key not in payload:
                self._digests.pop(key, None)
                continue
            digest = _slice_digest(key, payload[key])
            if self._digests.get(key) == digest:
                payload.pop(key, None)
            else:
                self._digests[key] = digest
                changed = True
        if changed:
            return True
        return any(k not in _METADATA_ENVELOPE_KEYS for k in payload)


# ---------------------------------------------------------------------------
# Studio Command Scopes, Policies, Orthogonal 4-Tier ActorContext & Authorizer
# ---------------------------------------------------------------------------

Scope = Literal["system", "device"]
ActorRole = Literal["msp_admin", "admin", "member", "guest"]
ActorOrigin = Literal["studio", "mcp", "service"]
PrivacyScope = Literal[
    "standard", "perimeter_checked", "sensitive_admin", "privacy_shielded"
]
CommandDomain = Literal[
    "system", "devices", "groups", "presence", "photos", "security", "intercom", "backup"
]

_ROLE_RANK: Final[dict[ActorRole, int]] = {
    "guest": 1,
    "member": 2,
    "msp_admin": 3,
    "admin": 3,
}

QUERY_MIN_ROLES: Final[dict[str, ActorRole]] = {
    "resource_snapshot": "guest",
}

_DOMAIN_CAPABILITY_MAP: Final[dict[CommandDomain, str]] = {
    "system": "system.write",
    "devices": "devices.write",
    "groups": "groups.write",
    "presence": "presence.write",
    "photos": "photos.write",
    "security": "security.admin",
    "intercom": "intercom.test",
    "backup": "backup.manage",
}


@dataclass(frozen=True, slots=True)
class ActorContext:
    """Orthogonal 4-tier RBAC identity, capabilities, Privacy Shield gate, and Site/Area scope."""

    user_id: str | None = None
    role: ActorRole = "admin"
    site_scope: str = DEFAULT_SITE_ID
    origin: ActorOrigin = "studio"
    expected_rev: int | None = None
    capabilities: frozenset[str] | None = None
    privacy_shield_blocked: bool | None = None
    area_scope: frozenset[str] | None = None

    @property
    def is_privacy_shield_blocked(self) -> bool:
        """Return True when Privacy Shield blocks camera/calendar/intercom secrets for this actor."""
        if self.privacy_shield_blocked is not None:
            return bool(self.privacy_shield_blocked)
        return not (self.role == "admin" and self.origin != "mcp")

    @property
    def can_access_privacy_shielded(self) -> bool:
        """Return True when the actor may read/invoke Privacy Shielded surfaces."""
        return not self.is_privacy_shield_blocked

    @property
    def is_interactive_admin(self) -> bool:
        """Return True when the actor is a human/interactive admin (never MCP)."""
        return self.role in ("admin", "msp_admin") and self.origin != "mcp"

    @property
    def can_modify_perimeter(self) -> bool:
        """Return True when the actor may modify perimeter security settings."""
        return self.role in ("admin", "msp_admin") and self.origin != "mcp"

    def allows_area(self, area_id: str | None) -> bool:
        """Return True when `self.area_scope` is unrestricted (`None`) or includes `area_id`."""
        if self.area_scope is None:
            return True
        clean = str(area_id or "").strip()
        return bool(clean and clean in self.area_scope)


DEFAULT_STUDIO_ACTOR: Final[ActorContext] = ActorContext()


def resolve_actor_from_ha_user(
    user: Any,
    global_cfg: Mapping[str, Any],
    *,
    origin: ActorOrigin = "studio",
    expected_rev: int | None = None,
) -> ActorContext | None:
    """Resolve an `ActorContext` from a Home Assistant user and persisted `studio_role_bindings`."""
    if user is None:
        return None
    user_id = str(getattr(user, "id", "") or "").strip() or None
    if bool(getattr(user, "is_admin", False)):
        return ActorContext(
            user_id=user_id,
            role="admin",
            site_scope="*",
            area_scope=None,
            origin=origin,
            expected_rev=expected_rev,
        )
    if not user_id:
        return None
    bindings = clean_setting_value(
        "studio_role_bindings",
        global_cfg.get("studio_role_bindings"),
        strict=False,
    )
    if not isinstance(bindings, list):
        return None
    matched = next(
        (
            b
            for b in bindings
            if isinstance(b, Mapping) and str(b.get("user_id") or "") == user_id
        ),
        None,
    )
    if matched is None:
        return None
    raw_areas = matched.get("area_scope")
    area_scope = (
        frozenset(str(a) for a in raw_areas if str(a or "").strip())
        if isinstance(raw_areas, list) and raw_areas
        else None
    )
    return ActorContext(
        user_id=user_id,
        role=matched["role"],
        site_scope=str(matched.get("site_scope") or DEFAULT_SITE_ID),
        area_scope=area_scope,
        origin=origin,
        expected_rev=expected_rev,
    )


@dataclass(frozen=True, slots=True)
class CommandPolicy:
    """Declarative policy loaded from `studio_contract.json['studio_contract']['command_policies']`."""

    name: str
    scope: Scope
    domain: CommandDomain
    min_role: ActorRole
    privacy_scope: PrivacyScope
    requires_rev: bool
    audit: bool
    mcp_exposed: bool
    read_only: bool


def _load_command_policies() -> dict[str, CommandPolicy]:
    policies: dict[str, CommandPolicy] = {}
    for cmd_name, raw in COMMAND_POLICIES_RAW.items():
        scope: Scope = "device" if raw.get("scope") == "device" else "system"
        domain_val = str(raw.get("domain") or "system")
        min_role_val = str(raw.get("min_role") or "admin")
        privacy_val = str(raw.get("privacy_scope") or "standard")
        policies[cmd_name] = CommandPolicy(
            name=cmd_name,
            scope=scope,
            domain=domain_val,  # type: ignore[arg-type]
            min_role=min_role_val,  # type: ignore[arg-type]
            privacy_scope=privacy_val,  # type: ignore[arg-type]
            requires_rev=bool(raw.get("requires_rev", False)),
            audit=bool(raw.get("audit", False)),
            mcp_exposed=bool(raw.get("mcp_exposed", False)),
            read_only=bool(raw.get("read_only", False)),
        )
    return policies


COMMAND_POLICIES: Final[dict[str, CommandPolicy]] = _load_command_policies()


class _HasSubentryId(Protocol):
    subentry_id: str


class UnknownStudioCommand(KeyError):
    """The Studio sent a command this integration doesn't implement."""


class TargetNotAllowed(ValueError):
    """A Studio command, query, entity, or verb is denied by policy or target bounds."""


_FULL_HA_ADMIN_ONLY_KEYS: Final[frozenset[str]] = frozenset(
    {"studio_role_bindings", "lan_media_base_url"}
)


def _mapping_touches_keys(mapping: Any, keys: frozenset[str]) -> bool:
    return isinstance(mapping, Mapping) and bool(keys & mapping.keys())


def _bundle_touches_keys(raw_bundle: Any, keys: frozenset[str]) -> bool:
    if not isinstance(raw_bundle, Mapping):
        return False
    dev_snap = raw_bundle.get("device")
    if isinstance(dev_snap, Mapping) and _mapping_touches_keys(
        dev_snap.get("device_config"), keys
    ):
        return True
    devs_map = raw_bundle.get("devices")
    if isinstance(devs_map, Mapping) and any(
        isinstance(snap, Mapping)
        and _mapping_touches_keys(snap.get("device_config"), keys)
        for snap in devs_map.values()
    ):
        return True
    raw_global = raw_bundle.get("global_config")
    if isinstance(raw_global, Mapping):
        if _mapping_touches_keys(raw_global, keys):
            return True
        raw_groups = raw_global.get("device_groups")
        if isinstance(raw_groups, list) and any(
            isinstance(grp, Mapping)
            and _mapping_touches_keys(grp.get("device_config"), keys)
            for grp in raw_groups
        ):
            return True
    return False


def _payload_touches_keys(
    payload: Mapping[str, Any] | None, keys: frozenset[str]
) -> bool:
    """Return True if a command payload attempts to mutate any key in `keys`."""
    if not isinstance(payload, Mapping):
        return False
    raw_key = str(payload.get("key") or "").strip()
    if raw_key and raw_key in keys:
        return True
    for container_key in ("config", "baseline", "settings"):
        if _mapping_touches_keys(payload.get(container_key), keys):
            return True
    raw_copy_keys = payload.get("copy_keys")
    if isinstance(raw_copy_keys, (list, tuple, set)) and any(
        str(k or "").strip() in keys for k in raw_copy_keys
    ):
        return True
    raw_per_dev = payload.get("per_device_patches")
    if isinstance(raw_per_dev, Mapping) and any(
        _mapping_touches_keys(patch, keys) for patch in raw_per_dev.values()
    ):
        return True
    return _bundle_touches_keys(payload.get("bundle"), keys)


def _payload_touches_sensitive_perimeter(payload: Mapping[str, Any] | None) -> bool:
    """Return True if a command payload attempts to mutate perimeter security keys."""
    return _payload_touches_keys(payload, SENSITIVE_PERIMETER_CONFIG_KEYS)


def normalize_actor_site_scope(actor: ActorContext) -> str:
    """Return normalized `actor.site_scope` (`'*'` or lowercase site ID, defaulting to `DEFAULT_SITE_ID`)."""
    return str(actor.site_scope or DEFAULT_SITE_ID).strip().lower() or DEFAULT_SITE_ID


def actor_allows_site(actor: ActorContext, site_id: str | None) -> bool:
    """Return True when `actor.site_scope` covers `site_id` (wildcard `'*'` matches all Sites)."""
    actor_site = normalize_actor_site_scope(actor)
    if actor_site == "*":
        return True
    norm_target = str(site_id or DEFAULT_SITE_ID).strip().lower() or DEFAULT_SITE_ID
    return norm_target == actor_site


def _required_capability_for_policy(policy: CommandPolicy) -> str:
    if policy.privacy_scope == "privacy_shielded":
        return "privacy.shielded"
    if policy.name in ("device_action", "esphome_entity_action"):
        return "devices.operate"
    if policy.read_only:
        return "backup.manage" if policy.domain == "backup" else "system.read"
    return _DOMAIN_CAPABILITY_MAP.get(policy.domain, "system.write")


class Authorizer:
    """Declarative RBAC, capability, Area/Site-scope, and Privacy Shield gate."""

    def authorize_command(
        self,
        actor: ActorContext,
        policy: CommandPolicy,
        payload: Mapping[str, Any] | None = None,
        *,
        target_site_id: str | None = None,
    ) -> None:
        """Raise `TargetNotAllowed` when `actor` is not authorized for `policy` and `payload`."""
        if _ROLE_RANK.get(actor.role, 0) < _ROLE_RANK[policy.min_role]:
            raise TargetNotAllowed(
                f"Role '{actor.role}' cannot execute '{policy.name}' (requires '{policy.min_role}')"
            )
        if actor.capabilities is not None:
            req_cap = _required_capability_for_policy(policy)
            if req_cap not in actor.capabilities:
                raise TargetNotAllowed(
                    f"Actor lacks required capability '{req_cap}' for '{policy.name}'"
                )
        if target_site_id is not None and not actor_allows_site(actor, target_site_id):
            actor_site = normalize_actor_site_scope(actor)
            norm_target = str(target_site_id or DEFAULT_SITE_ID).strip().lower() or DEFAULT_SITE_ID
            raise TargetNotAllowed(
                f"Actor site scope '{actor_site}' cannot target site '{norm_target}'"
            )
        if actor.area_scope is not None and isinstance(payload, Mapping):
            raw_area = payload.get("area_id")
            if raw_area is not None and not actor.allows_area(str(raw_area)):
                raise TargetNotAllowed(
                    f"Actor area scope does not permit targeting Area '{raw_area}'"
                )
        if actor.origin == "mcp" and not policy.mcp_exposed:
            raise TargetNotAllowed(
                f"Command '{policy.name}' is restricted to interactive admin sessions"
            )
        if policy.privacy_scope == "privacy_shielded" and not actor.can_access_privacy_shielded:
            raise TargetNotAllowed(
                f"Studio command '{policy.name}' is protected by Site Owner Privacy Shield"
            )
        if policy.privacy_scope == "sensitive_admin" and not actor.is_interactive_admin:
            raise TargetNotAllowed(
                f"Studio command '{policy.name}' is restricted to interactive admin sessions"
            )
        if actor.role != "admin" and _payload_touches_keys(
            payload, _FULL_HA_ADMIN_ONLY_KEYS
        ):
            raise TargetNotAllowed(
                "Operator role bindings and LAN media base URL require a Home Assistant Administrator"
            )
        if (
            policy.privacy_scope == "perimeter_checked"
            and not actor.can_modify_perimeter
            and _payload_touches_sensitive_perimeter(payload)
        ):
            raise TargetNotAllowed(
                "Perimeter security policy cannot be modified by automated sessions"
            )

    def authorize_query(
        self,
        actor: ActorContext,
        query_name: str,
        *,
        target_site_id: str | None = None,
        include_logs: bool = False,
    ) -> None:
        """Raise `TargetNotAllowed` when `actor` is not authorized to read `query_name`."""
        min_role = QUERY_MIN_ROLES.get(query_name)
        if min_role is None:
            raise UnknownStudioCommand(query_name)
        if _ROLE_RANK.get(actor.role, 0) < _ROLE_RANK[min_role]:
            raise TargetNotAllowed(
                f"Role '{actor.role}' cannot query '{query_name}' (requires '{min_role}')"
            )
        if actor.capabilities is not None and "system.read" not in actor.capabilities:
            raise TargetNotAllowed("Actor lacks 'system.read' capability")
        if target_site_id is not None and not actor_allows_site(actor, target_site_id):
            actor_site = normalize_actor_site_scope(actor)
            norm_target = str(target_site_id or DEFAULT_SITE_ID).strip().lower() or DEFAULT_SITE_ID
            raise TargetNotAllowed(
                f"Actor site scope '{actor_site}' cannot query site '{norm_target}'"
            )
        if include_logs:
            if _ROLE_RANK.get(actor.role, 0) < _ROLE_RANK["admin"]:
                raise TargetNotAllowed("Role cannot query diagnostic or security logs")
            if actor.capabilities is not None and "logs.read" not in actor.capabilities:
                raise TargetNotAllowed("Actor lacks 'logs.read' capability")


_PERMISSION_PROBES: Final[tuple[tuple[str, str], ...]] = (
    ("system.read", "query:resource_snapshot"),
    ("logs.read", "query_logs:resource_snapshot"),
    ("backup.manage", "cmd:export_system_backup"),
    ("devices.operate", "cmd:device_action"),
    ("system.write", "cmd:save_system_config"),
    ("devices.write", "cmd:save_device_config"),
    ("groups.write", "cmd:update_group_baseline"),
    ("presence.write", "cmd:set_area_fusion"),
    ("photos.write", "cmd:create_photo_collection"),
    ("intercom.test", "cmd:send_announcement"),
    ("security.admin", "cmd:set_security_pin"),
    ("privacy.shielded", "cmd:mint_camera_preview_url"),
)


def compute_actor_permissions(
    actor: ActorContext,
    authorizer: Authorizer | None = None,
) -> list[str]:
    """Compute sorted Studio UI permission tokens granted to `actor` by `Authorizer`."""
    auth = authorizer if authorizer is not None else Authorizer()
    granted: list[str] = []
    for perm, probe in _PERMISSION_PROBES:
        kind, name = probe.split(":", 1)
        try:
            if kind == "query":
                auth.authorize_query(actor, name)
            elif kind == "query_logs":
                auth.authorize_query(actor, name, include_logs=True)
            else:
                pol = COMMAND_POLICIES.get(name)
                if pol is None:
                    continue
                auth.authorize_command(actor, pol)
            granted.append(perm)
        except (TargetNotAllowed, UnknownStudioCommand):
            continue
    return sorted(granted)


def find_by_subentry_id[T: _HasSubentryId](
    items: Iterable[T], subentry_id: str | None
) -> T | None:
    """Return the item whose `subentry_id` equals `subentry_id` exactly, else `None`."""
    target = str(subentry_id or "").strip()
    if not target:
        return None
    return next((item for item in items if item.subentry_id == target), None)


def allowed_entity_targets(
    requested: Iterable[object], allowed: Collection[str], what: str
) -> list[str]:
    """Return the requested entity IDs if every one of them is in `allowed`, else raise `TargetNotAllowed`."""
    ids: list[str] = []
    for item in requested:
        ent = str(item or "").strip()
        if ent and ent not in ids:
            ids.append(ent)
    if not ids:
        raise TargetNotAllowed("No entity given")
    rejected = [ent for ent in ids if ent not in allowed]
    if rejected:
        raise TargetNotAllowed(f"Not {what}: {', '.join(rejected)}")
    return ids


def checked_entity_verb(body: Mapping[str, object], verbs: Collection[str]) -> str:
    """Return the action verb of an entity action; option/level verbs must be empty or known."""
    action = str(body.get("action") or "").strip().lower()
    if body.get("option") is not None or body.get("level") is not None:
        allowed_param_verbs = {"", *verbs, "select_option", "set_value", "set_level"}
        if action not in allowed_param_verbs:
            raise TargetNotAllowed(f"Unsupported action '{action}'")
        return action
    if action not in verbs:
        raise TargetNotAllowed(f"Unsupported action '{action or '(none)'}'")
    return action
