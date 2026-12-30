"""Pure-stdlib Studio subscription token/digest gates, command scopes, and target guards."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
import hashlib
import json
from typing import Any, Final, Literal, Protocol

from ..const import DEFAULT_SITE_ID
from ..protocol_specs import (
    ALLOWED_DEVICE_ACTIONS as ALLOWED_DEVICE_ACTIONS,
    COMMAND_POLICIES_RAW,
    DEVICE_COMMANDS as DEVICE_COMMANDS,
    DEVICE_ENTITY_VERBS as DEVICE_ENTITY_VERBS,
    LIFECYCLE_COMMANDS as LIFECYCLE_COMMANDS,
    SYSTEM_COMMANDS as SYSTEM_COMMANDS,
)
from ..setting_specs import (
    SENSITIVE_PERIMETER_CONFIG_KEYS as SENSITIVE_PERIMETER_CONFIG_KEYS,
)

WIFI_RSSI_DEADBAND_DB: Final[int] = 3

HASH_GATED_SECTIONS: Final[tuple[str, ...]] = (
    "discovered_ble_devices",
    "ble_area_signatures",
    "discovered_latter_devices",
    "ignored_latter_devices",
    "system_devices",
)

HEAVY_SUBSCRIPTION_SECTIONS: Final[tuple[str, ...]] = (
    "discovered_ble_devices",
    "photo_collections",
    "ble_area_signatures",
    "system_controls",
    "discovered_latter_devices",
    "ignored_latter_devices",
    "locale_strings",
)

REV_STABLE_SUBSCRIPTION_SECTIONS: Final[tuple[str, ...]] = (
    "device_groups",
    "system_config",
    "config",
    "capabilities",
    "device_prefs",
    "device_photo_previews",
    "area_presence_grid",
)

TOKEN_GATED_SECTIONS: Final[tuple[str, ...]] = (
    *HEAVY_SUBSCRIPTION_SECTIONS,
    *REV_STABLE_SUBSCRIPTION_SECTIONS,
)


def quantize_rssi_bucket(rssi: object) -> int | None:
    """Bucket a Wi-Fi RSSI value into `WIFI_RSSI_DEADBAND_DB` (3 dBm) steps for hash deadbanding."""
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
class SubscriptionTokenSnapshot:
    """O(1) change-detection tokens for all gated Studio subscription sections."""

    wallpaper_token: int
    hmac_secret: bytes
    utc_day: int
    system_config_rev: int
    subentry_id: str
    display_shape: str
    language: str
    locales_loaded: bool
    registry_rev: int
    ble_dirty_rev: int
    coordinator_ids: tuple[str, ...]
    controls_signature: tuple[tuple[Any, ...], ...]
    ble_discovery_bucket: int = 0
    volume_overrides_sig: tuple[tuple[str, str], ...] = ()
    ble_proxy_areas: frozenset[str] = frozenset()
    device_config_rev: int = 0
    ble_occupancy_rev: int = 0
    lux_sig: tuple[tuple[str, str | None], ...] = ()
    capabilities_sig: tuple[Any, ...] = ()
    active_wallpaper_id: str = ""


class SectionTokenGate:
    """Per-subscription O(1) token gate deciding which sections to skip before building."""

    def __init__(
        self,
        *,
        include_discovered_ble: bool = False,
        include_controls: bool = False,
    ) -> None:
        """Initialize empty sent-token map with opt-in `discovered_ble_devices` and `system_controls` gating."""
        self._sent_tokens: dict[str, Any] = {}
        self._include_discovered_ble = bool(include_discovered_ble)
        self._include_controls = bool(include_controls)

    @property
    def include_discovered_ble(self) -> bool:
        """Return True when this subscription opted into live `discovered_ble_devices` pushes."""
        return self._include_discovered_ble

    @property
    def include_controls(self) -> bool:
        """Return True when this subscription opted into live `system_controls` pushes."""
        return self._include_controls

    @staticmethod
    def section_tokens(snap: SubscriptionTokenSnapshot) -> dict[str, Any]:
        """Map every token-gated subscription section to its O(1) invalidation token."""
        reg_sys_tok = (snap.registry_rev, snap.system_config_rev, snap.coordinator_ids)
        return {
            "locale_strings": (snap.language, snap.locales_loaded),
            "photo_collections": snap.wallpaper_token,
            "discovered_latter_devices": reg_sys_tok,
            "ignored_latter_devices": reg_sys_tok,
            "discovered_ble_devices": (
                snap.ble_dirty_rev,
                snap.coordinator_ids,
                snap.ble_discovery_bucket,
            ),
            "ble_area_signatures": (
                snap.system_config_rev,
                snap.registry_rev,
                snap.ble_proxy_areas,
            ),
            "system_controls": (
                snap.system_config_rev,
                snap.wallpaper_token,
                snap.controls_signature,
            ),
            "device_groups": snap.system_config_rev,
            "system_config": snap.system_config_rev,
            "capabilities": (
                snap.subentry_id,
                snap.capabilities_sig,
            ),
            "device_prefs": (
                snap.subentry_id,
                snap.device_config_rev,
                snap.capabilities_sig,
            ),
            "device_photo_previews": (
                snap.subentry_id,
                snap.device_config_rev,
                snap.wallpaper_token,
                snap.hmac_secret,
                snap.utc_day,
            ),
            "config": (
                snap.subentry_id,
                snap.device_config_rev,
                snap.system_config_rev,
                snap.capabilities_sig,
                snap.wallpaper_token,
                snap.active_wallpaper_id,
            ),
            "area_presence_grid": (
                snap.ble_occupancy_rev,
                snap.registry_rev,
                snap.system_config_rev,
                snap.coordinator_ids,
                snap.lux_sig,
            ),
        }

    def has_sent(self, key: str) -> bool:
        """Return True if `key` has already been pushed on this subscription."""
        return key in self._sent_tokens

    def mark_dirty(self, *keys: str) -> None:
        """Force the next live push to rebuild and resend `keys` (or all when empty)."""
        if not keys:
            self._sent_tokens.clear()
            return
        for key in keys:
            self._sent_tokens.pop(key, None)

    def record_initial(
        self,
        snap: SubscriptionTokenSnapshot,
        payload: Mapping[str, Any],
        *,
        skipped_initial: Collection[str] = (),
    ) -> None:
        """Record baseline tokens for sections sent in initial payload or client-held via `skipped_initial`."""
        live = payload.get("live")
        live_map = live if isinstance(live, Mapping) else {}
        skipped_set = set(skipped_initial)
        for key, token in self.section_tokens(snap).items():
            if key == "discovered_ble_devices" and not self._include_discovered_ble:
                continue
            if key == "system_controls" and not self._include_controls:
                continue
            present = (
                ("area_presence_grid" in live_map)
                if key == "area_presence_grid"
                else (key in payload)
            )
            if present or key in skipped_set:
                self._sent_tokens[key] = token

    def compute_skip_sections(self, snap: SubscriptionTokenSnapshot) -> set[str]:
        """Return gated sections proven unchanged by O(1) tokens so they are skipped before build."""
        skipped = {
            key
            for key, token in self.section_tokens(snap).items()
            if key in self._sent_tokens and self._sent_tokens[key] == token
        }
        if not self._include_discovered_ble:
            skipped.add("discovered_ble_devices")
        if not self._include_controls:
            skipped.add("system_controls")
        return skipped

    def commit(
        self,
        snap: SubscriptionTokenSnapshot,
        skipped: Collection[str],
    ) -> None:
        """Record tokens for sections built on this push (including hash-filtered unchanged sections)."""
        for key, token in self.section_tokens(snap).items():
            if key in skipped:
                continue
            self._sent_tokens[key] = token


class SectionHashGate:
    """Per-subscription content-digest gate omitting unchanged heavy System sections on live pushes."""

    def __init__(self) -> None:
        """Initialize empty section digest map."""
        self._digests: dict[str, str] = {}

    def mark_dirty(self, *keys: str) -> None:
        """Force the next live push to resend the specified sections (or all when empty)."""
        if not keys:
            self._digests.clear()
            return
        for k in keys:
            self._digests.pop(k, None)

    def has_sent(self, key: str) -> bool:
        """Return True if `key` has already been pushed on this subscription."""
        return key in self._digests

    @staticmethod
    def _normalize_for_hash(key: str, value: Any) -> Any:
        if key == "system_devices" and isinstance(value, list):
            return [
                (
                    {
                        **row,
                        "wifi_rssi": quantize_rssi_bucket(row.get("wifi_rssi")),
                    }
                    if isinstance(row, Mapping) and "wifi_rssi" in row
                    else row
                )
                for row in value
            ]
        return value

    def record_initial(
        self,
        payload: Mapping[str, Any],
        keys: Iterable[str] = HEAVY_SUBSCRIPTION_SECTIONS,
    ) -> None:
        """Record baseline section digests from the initial full subscription push without stripping."""
        for k in keys:
            if k in payload:
                norm = self._normalize_for_hash(k, payload[k])
                raw = json.dumps(norm, sort_keys=True, separators=(",", ":"))
                self._digests[k] = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def filter_sections(
        self,
        payload: dict[str, Any],
        keys: Iterable[str] = HEAVY_SUBSCRIPTION_SECTIONS,
    ) -> dict[str, Any]:
        """Strip sections whose content digest is unchanged since the previous push on this subscription."""
        for k in keys:
            if k not in payload:
                continue
            norm = self._normalize_for_hash(k, payload[k])
            raw = json.dumps(norm, sort_keys=True, separators=(",", ":"))
            digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
            if self._digests.get(k) == digest:
                payload.pop(k, None)
            else:
                self._digests[k] = digest
        return payload

    def record_initial_live_key(self, payload: Mapping[str, Any], key: str) -> None:
        """Record baseline digest for a nested `payload['live'][key]` section."""
        live = payload.get("live")
        if isinstance(live, Mapping) and key in live:
            raw = json.dumps(live[key], sort_keys=True, separators=(",", ":"))
            self._digests[f"live.{key}"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def filter_live_key(self, payload: dict[str, Any], key: str) -> dict[str, Any]:
        """Strip `payload['live'][key]` when its content digest matches the previous push."""
        live = payload.get("live")
        if not isinstance(live, dict) or key not in live:
            return payload
        digest_key = f"live.{key}"
        raw = json.dumps(live[key], sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
        if self._digests.get(digest_key) == digest:
            live.pop(key, None)
        else:
            self._digests[digest_key] = digest
        return payload


# ---------------------------------------------------------------------------
# Studio Command Scopes, Policies, ActorContext, Authorizer & Target Checks
# ---------------------------------------------------------------------------

Scope = Literal["system", "device"]
ActorRole = Literal["admin", "operator", "viewer"]
ActorOrigin = Literal["studio", "mcp", "service"]
PrivacyScope = Literal["standard", "perimeter_checked", "sensitive_admin"]
CommandDomain = Literal[
    "system", "devices", "groups", "presence", "photos", "security", "intercom", "backup"
]

_ROLE_RANK: Final[dict[ActorRole, int]] = {
    "viewer": 1,
    "operator": 2,
    "admin": 3,
}

QUERY_MIN_ROLES: Final[dict[str, ActorRole]] = {
    "studio_state": "viewer",
    "studio_partial_state": "viewer",
    "system": "viewer",
    "devices": "viewer",
    "device_detail": "viewer",
    "groups": "viewer",
    "presence": "viewer",
    "photos": "viewer",
    "catalog": "viewer",
    "issues": "viewer",
    "logs": "admin",
    "backup_export": "admin",
}


@dataclass(frozen=True, slots=True)
class ActorContext:
    """Explicit identity, RBAC role, site scope, origin, and optimistic rev for bus execution."""

    user_id: str | None = None
    role: ActorRole = "admin"
    site_scope: str = DEFAULT_SITE_ID
    origin: ActorOrigin = "studio"
    expected_rev: int | None = None

    @property
    def is_interactive_admin(self) -> bool:
        """Return True when the actor is a human/interactive admin (never MCP)."""
        return self.role == "admin" and self.origin != "mcp"

    @property
    def can_modify_perimeter(self) -> bool:
        """Return True when the actor may modify perimeter security settings."""
        return self.role == "admin" and self.origin != "mcp"


DEFAULT_STUDIO_ACTOR: Final[ActorContext] = ActorContext()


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


def _mapping_touches_sensitive_perimeter(mapping: Any) -> bool:
    return isinstance(mapping, Mapping) and bool(
        SENSITIVE_PERIMETER_CONFIG_KEYS & mapping.keys()
    )


def _bundle_touches_sensitive_perimeter(raw_bundle: Any) -> bool:
    if not isinstance(raw_bundle, Mapping):
        return False
    dev_snap = raw_bundle.get("device")
    if isinstance(dev_snap, Mapping) and _mapping_touches_sensitive_perimeter(
        dev_snap.get("device_config")
    ):
        return True
    devs_map = raw_bundle.get("devices")
    if isinstance(devs_map, Mapping) and any(
        isinstance(snap, Mapping)
        and _mapping_touches_sensitive_perimeter(snap.get("device_config"))
        for snap in devs_map.values()
    ):
        return True
    raw_global = raw_bundle.get("global_config")
    if isinstance(raw_global, Mapping):
        if _mapping_touches_sensitive_perimeter(raw_global):
            return True
        raw_groups = raw_global.get("device_groups")
        if isinstance(raw_groups, list) and any(
            isinstance(grp, Mapping)
            and _mapping_touches_sensitive_perimeter(grp.get("device_config"))
            for grp in raw_groups
        ):
            return True
    return False


def _payload_touches_sensitive_perimeter(payload: Mapping[str, Any] | None) -> bool:
    """Return True if a command payload attempts to mutate perimeter security keys."""
    if not isinstance(payload, Mapping):
        return False
    raw_key = str(payload.get("key") or "").strip()
    if raw_key and raw_key in SENSITIVE_PERIMETER_CONFIG_KEYS:
        return True
    for container_key in ("config", "baseline", "settings"):
        if _mapping_touches_sensitive_perimeter(payload.get(container_key)):
            return True
    raw_copy_keys = payload.get("copy_keys")
    if isinstance(raw_copy_keys, (list, tuple, set)) and any(
        str(k or "").strip() in SENSITIVE_PERIMETER_CONFIG_KEYS for k in raw_copy_keys
    ):
        return True
    raw_per_dev = payload.get("per_device_patches")
    if isinstance(raw_per_dev, Mapping) and any(
        _mapping_touches_sensitive_perimeter(patch)
        for patch in raw_per_dev.values()
    ):
        return True
    return _bundle_touches_sensitive_perimeter(payload.get("bundle"))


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


class Authorizer:
    """Declarative RBAC, site-scope, and Privacy Shield policy gate for CommandBus and QueryBus."""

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
        if target_site_id is not None and not actor_allows_site(actor, target_site_id):
            actor_site = normalize_actor_site_scope(actor)
            norm_target = str(target_site_id or DEFAULT_SITE_ID).strip().lower() or DEFAULT_SITE_ID
            raise TargetNotAllowed(
                f"Actor site scope '{actor_site}' cannot target site '{norm_target}'"
            )
        if actor.origin == "mcp" and not policy.mcp_exposed:
            raise TargetNotAllowed(
                f"Command '{policy.name}' is restricted to interactive admin sessions"
            )
        if policy.privacy_scope == "sensitive_admin" and not actor.is_interactive_admin:
            raise TargetNotAllowed(
                f"Studio command '{policy.name}' is restricted to interactive admin sessions"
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
    ) -> None:
        """Raise `TargetNotAllowed` when `actor` is not authorized to read `query_name`."""
        min_role = QUERY_MIN_ROLES.get(query_name)
        if min_role is None:
            raise UnknownStudioCommand(query_name)
        if _ROLE_RANK.get(actor.role, 0) < _ROLE_RANK[min_role]:
            raise TargetNotAllowed(
                f"Role '{actor.role}' cannot query '{query_name}' (requires '{min_role}')"
            )
        if target_site_id is not None and not actor_allows_site(actor, target_site_id):
            actor_site = normalize_actor_site_scope(actor)
            norm_target = str(target_site_id or DEFAULT_SITE_ID).strip().lower() or DEFAULT_SITE_ID
            raise TargetNotAllowed(
                f"Actor site scope '{actor_site}' cannot query site '{norm_target}'"
            )


def command_scope(cmd: str) -> Scope:
    """Return the scope (`system` or `device`) for any registered System, Device, or Lifecycle command."""
    if (policy := COMMAND_POLICIES.get(cmd)) is not None:
        return policy.scope
    if cmd in DEVICE_COMMANDS:
        return "device"
    if cmd in SYSTEM_COMMANDS:
        return "system"
    raise UnknownStudioCommand(cmd)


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
