"""Admin-gated 4-endpoint WebSocket API adapter for Latter Studio, delegating to `SiteBackend`.

Exposes the 4 canonical WebSocket endpoints:
1. `latter/system/subscribe` (`resources`, `site_id?`, `survey_subentry_id?`, `studio_rev`)
2. `latter/system/get_state` (`resources`, `site_id?`, `include_logs?`, `studio_rev`)
3. `latter/system/command` (`command`, `site_id?`, `subentry_id?`, `expected_config_rev?`, `payload?`, `studio_rev`)
4. `latter/device/command` (`command`, `site_id?`, `subentry_id`, `expected_config_rev?`, `payload?`, `studio_rev`)
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
import logging
import math
from typing import Any, Final

from homeassistant.components.websocket_api import async_register_command
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import (
    async_response,
    websocket_command,
)
from homeassistant.components.websocket_api.messages import event_message
from homeassistant.const import (
    EVENT_HOMEASSISTANT_STOP,
    EVENT_SERVICE_REGISTERED,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
    issue_registry as ir,
)
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
import probatio as vol

from ..areas.registry import format_ambient_lux, get_tracked_illuminance_entity_ids
from ..audit_log import get_audit_store
from ..const import (
    DOMAIN,
    INTEGRATION_VERSION,
    STUDIO_REV,
)
from ..coordinator import LatterCoordinator
from ..hub_registry import (
    get_domain_data,
    get_system_config_rev,
    is_irrelevant_registry_update,
    is_own_area_write_event,
    iter_coordinators,
    peek_global_config,
    register_studio_subscriber,
)
from ..identity import LATTER_CONTRACT_ACTION_SUFFIXES, device_entities
from ..presence.ble_fabric import (
    build_survey_delta_payload,
    get_ble_fabric,
)
from .bus import get_site_backend
from .domains.common import (
    CATALOG_RELEVANT_DOMAINS,
    STUDIO_BULK_CONTROL_DOMAINS,
    StudioCommandError,
    resolve_target_coordinator,
)
from .schema_helpers import non_bool_int as _non_bool_int
from .state_gates import (
    COMMAND_POLICIES,
    ActorContext,
    CatalogGate,
    CommandDomain,
    CommandPolicy,
    ResourceChangeGate,
    ResourceSubscriptionSpec,
    Scope,
    is_catalog_relevant_registry_event,
    parse_subscription_resources,
    quantize_rssi_bucket,
    resolve_actor_from_ha_user,
)

_LOGGER = logging.getLogger(__name__)
_SURVEY_COALESCE_INTERVAL_S: Final = 0.25
_PUSH_DEBOUNCE_S: Final = 0.4

_STUDIO_STATUS_WATCH_SUFFIXES: Final[tuple[str, ...]] = (
    "_wi_fi_signal",
    "_ip_address",
    "_battery_level",
    "_battery_charging",
    "_usb_power_connected",
    "_project_firmware",
)

_DOMAIN_COMMAND_RESOURCES: Final[dict[CommandDomain, tuple[str, ...]]] = {
    "system": ("system",),
    "devices": ("system", "groups"),
    "groups": ("system", "groups"),
    "presence": ("system", "presence"),
    "photos": ("system", "photos"),
    "security": ("system",),
    "intercom": ("system",),
    "backup": ("system", "groups", "photos"),
}

_DISCOVERY_COMMANDS: Final[frozenset[str]] = frozenset(
    {
        "add_latter_device",
        "remove_device",
        "ignore_discovered_device",
        "unignore_discovered_device",
        "add_ble_device",
    }
)


UNAUTHORIZED_STUDIO_MSG: Final = (
    "Studio access requires an Administrator or assigned Latter role."
)


def _actor_from_ws_connection(
    connection: ActiveConnection,
    msg: Mapping[str, Any],
    *,
    hass: HomeAssistant | None = None,
) -> ActorContext | None:
    """Resolve an interactive Studio `ActorContext`, rejecting unbound non-admins fail-closed."""
    resolved_hass: HomeAssistant | None = hass or getattr(connection, "hass", None)
    user = getattr(connection, "user", None)
    user_id = str(getattr(user, "id", "") or "").strip() or None
    raw_rev = msg.get("expected_config_rev")
    expected_rev = (
        int(raw_rev)
        if isinstance(raw_rev, int) and not isinstance(raw_rev, bool)
        else None
    )
    global_cfg = peek_global_config(resolved_hass) if resolved_hass is not None else {}
    actor = resolve_actor_from_ha_user(
        user,
        global_cfg,
        origin="studio",
        expected_rev=expected_rev,
    )
    if actor is not None:
        return actor
    action_name = str(msg.get("command") or msg.get("type") or "studio_ws").strip()
    if resolved_hass is not None:
        get_audit_store(resolved_hass).record(
            action=action_name,
            category="security",
            level="WARNING",
            actor_user_id=user_id,
            actor_role="guest",
            actor_origin="studio",
            target="studio",
            outcome="denied",
            message=(
                "Unauthenticated Studio WebSocket request"
                if user is None
                else UNAUTHORIZED_STUDIO_MSG
            ),
        )
    send_err = getattr(connection, "send_error", None)
    if callable(send_err) and "id" in msg:
        send_err(msg["id"], "unauthorized", UNAUTHORIZED_STUDIO_MSG)
    return None


async def _async_refresh_ha_operator_users(hass: HomeAssistant) -> None:
    """Refresh cached non-admin active Home Assistant users for Admin role-binding UI."""
    auth_mgr = getattr(hass, "auth", None)
    get_users = getattr(auth_mgr, "async_get_users", None)
    if not callable(get_users):
        return
    try:
        users = await get_users()
    except Exception:  # noqa: BLE001
        return
    rows: list[dict[str, str]] = []
    for u in users or ():
        if (
            getattr(u, "system_generated", False)
            or not getattr(u, "is_active", True)
            or getattr(u, "is_admin", False)
        ):
            continue
        uid = str(getattr(u, "id", "") or "").strip()
        if not uid:
            continue
        uname = str(getattr(u, "name", "") or uid).strip() or uid
        rows.append({"id": uid, "name": uname})
    rows.sort(key=lambda item: (item["name"].lower(), item["id"]))
    get_domain_data(hass).ha_operator_users = rows


def _check_studio_rev(
    connection: ActiveConnection, msg: dict[str, Any]
) -> bool:
    """Validate mandatory `studio_rev`; send `studio_rev_mismatch` and return False on mismatch."""
    rev = msg.get("studio_rev")
    if rev != STUDIO_REV:
        connection.send_error(
            msg["id"],
            "studio_rev_mismatch",
            f"Studio client revision ({rev}) does not match backend revision ({STUDIO_REV}); reload Latter Studio.",
        )
        return False
    return True


async def _async_authorize_and_warm_ws(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
    *,
    warm_users: bool = False,
) -> ActorContext | None:
    """Authorize a Studio WS call, verify `studio_rev`, and optionally refresh Admin HA user list."""
    actor = _actor_from_ws_connection(connection, msg, hass=hass)
    if actor is None or not _check_studio_rev(connection, msg):
        return None
    if warm_users and actor.role == "admin":
        await _async_refresh_ha_operator_users(hass)
    return actor


async def async_execute_studio_command(
    hass: HomeAssistant,
    command: str,
    payload: Mapping[str, Any] | None = None,
    *,
    scope: Scope | None = None,
    site_id: str | None = None,
    subentry_id: str | None = None,
    coordinator: LatterCoordinator | None = None,
    actor: ActorContext | None = None,
) -> dict[str, Any]:
    """Execute a transport-agnostic Studio command through `SiteBackend` -> `CommandBus`."""
    backend = get_site_backend(
        hass, site_id, actor=actor, action_label=str(command or "").strip()
    )
    return await backend.async_execute_command(
        command,
        payload,
        actor=actor,
        scope=scope,
        subentry_id=subentry_id,
        coordinator=coordinator,
    )


@websocket_command({
    vol.Required("type"): "latter/system/get_state",
    vol.Optional("subentry_id"): vol.Any(str, None),
    vol.Optional("site_id"): vol.Any(str, None),
    vol.Optional("resources"): [str],
    vol.Optional("include_logs", default=False): bool,
    vol.Optional("include_catalog", default=True): bool,
    vol.Optional("include_locale", default=True): bool,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_get_state(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return resource-scoped Latter Studio state via `SiteBackend.query_snapshot`."""
    actor = await _async_authorize_and_warm_ws(
        hass,
        connection,
        msg,
        warm_users=bool(msg.get("include_catalog", True)),
    )
    if actor is None:
        return
    raw_resources = msg.get("resources")
    eff_resources: list[str] | None = (
        [str(r) for r in raw_resources]
        if isinstance(raw_resources, list)
        else None
    )
    if eff_resources is None and msg.get("subentry_id"):
        eff_resources = [
            "system",
            "groups",
            "presence",
            "photos",
            "discovered",
            f"device/{str(msg['subentry_id']).strip()}",
        ]
    elif eff_resources is None:
        eff_resources = ["system", "groups", "presence", "photos", "discovered"]

    try:
        spec = parse_subscription_resources(
            eff_resources,
            fallback_subentry_id=msg.get("subentry_id"),
            fallback_site_id=msg.get("site_id"),
        )
        backend = get_site_backend(
            hass,
            spec.site_id or msg.get("site_id"),
            actor=actor,
            action_label="query:resource_snapshot",
        )
        res = backend.query_snapshot(
            {
                "resource_spec": spec,
                "include_logs": bool(msg.get("include_logs", False)),
                "include_catalog": bool(msg.get("include_catalog", True)),
                "include_locale": bool(msg.get("include_locale", True)),
                "survey_subentry_id": "",
            },
            actor=actor,
        )
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], res)


def _register_ble_survey_listener(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg_id: int,
    survey_sub_id: str,
    ble_fabric: Any,
) -> tuple[Callable[[], None], Callable[[], None]]:
    """Attach a 4 Hz coalesced BLE survey listener and return `(unsub, cancel_timer)`."""
    survey_timer_cancel: list[Any] = [None]
    pending_tracker: list[Any] = [None]

    @callback
    def _flush_pending_survey(_now: Any = None) -> None:
        survey_timer_cancel[0] = None
        tracker = pending_tracker[0]
        pending_tracker[0] = None
        if (
            tracker is None
            or hass.is_stopping
            or resolve_target_coordinator(hass, survey_sub_id) is None
        ):
            return
        delta = build_survey_delta_payload(tracker)
        connection.send_message(event_message(msg_id, delta))

    @callback
    def _on_survey_delta(tracker: Any) -> None:
        if (
            hass.is_stopping
            or resolve_target_coordinator(hass, survey_sub_id) is None
        ):
            return
        pending_tracker[0] = tracker
        if survey_timer_cancel[0] is None:
            survey_timer_cancel[0] = async_call_later(
                hass, _SURVEY_COALESCE_INTERVAL_S, _flush_pending_survey
            )

    @callback
    def _cancel_timer() -> None:
        if callable(survey_timer_cancel[0]):
            survey_timer_cancel[0]()
            survey_timer_cancel[0] = None
        pending_tracker[0] = None

    return (
        ble_fabric.register_survey_listener(
            _on_survey_delta, subentry_id=survey_sub_id
        ),
        _cancel_timer,
    )


def _volume_overrides_signature(
    hass: HomeAssistant,
) -> tuple[tuple[str, str], ...]:
    """Return an O(1)-comparable signature of System `volume_overrides` for catalog gating."""
    raw = peek_global_config(hass).get("volume_overrides")
    if not isinstance(raw, list):
        return ()
    return tuple(
        sorted(
            (str(ov.get("speaker") or "").strip(), str(ov.get("target") or "").strip())
            for ov in raw
            if isinstance(ov, Mapping)
            and str(ov.get("speaker") or "").strip()
            and str(ov.get("target") or "").strip()
        )
    )


def _sync_subscribed_coordinators(
    hass: HomeAssistant,
    coord_unsubs: dict[int, Any],
    schedule_push: Callable[[], None],
) -> bool:
    """Reconcile coordinator listeners in `coord_unsubs`, returning True on roster change."""
    current = list(iter_coordinators(hass))
    current_ids = {id(c) for c in current}
    changed = False
    for cid in list(coord_unsubs):
        if cid not in current_ids:
            changed = True
            u = coord_unsubs.pop(cid)
            if callable(u):
                u()
    for c in current:
        cid = id(c)
        if cid not in coord_unsubs:
            changed = True
            coord_unsubs[cid] = c.async_add_listener(schedule_push)
    return changed


def _wifi_signal_bucket_from_state(state_obj: Any) -> int | None:
    if state_obj is None or state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
        return None
    try:
        val = float(state_obj.state)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val):
        return None
    return quantize_rssi_bucket(round(val))


def _rebind_subscribed_entity_states(
    hass: HomeAssistant,
    spec: ResourceSubscriptionSpec,
    state_unsub: list[Any],
    schedule_push: Callable[[], None],
) -> None:
    """Rebind `async_track_state_change_event` across watched Device entities."""
    if callable(state_unsub[0]):
        state_unsub[0]()
        state_unsub[0] = None
    target = (
        resolve_target_coordinator(hass, spec.device_subentry_id)
        if spec.device_subentry_id
        else None
    )
    entity_ids = sorted({
        e.entity_id
        for c in iter_coordinators(hass)
        for e in device_entities(hass, c.esphome_device_id)
        if (
            (target is not None and c is target)
            or (spec.include_groups and e.domain in STUDIO_BULK_CONTROL_DOMAINS)
            or e.domain == "update"
            or e.entity_id.endswith(_STUDIO_STATUS_WATCH_SUFFIXES)
        )
    })

    @callback
    def _entity_changed(event: Any) -> None:
        data = getattr(event, "data", None)
        if isinstance(data, Mapping):
            eid = str(data.get("entity_id") or "")
            if eid.endswith("_wi_fi_signal") and _wifi_signal_bucket_from_state(
                data.get("old_state")
            ) == _wifi_signal_bucket_from_state(data.get("new_state")):
                return
        schedule_push()

    if entity_ids:
        state_unsub[0] = async_track_state_change_event(
            hass, entity_ids, _entity_changed
        )


def _illuminance_state_display_key(state_obj: Any) -> str | None:
    """Return formatted lux display string for `state_obj`, or `None` when unavailable/invalid."""
    if state_obj is None or state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
        return None
    try:
        val = float(state_obj.state)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val < 0.0:
        return None
    return format_ambient_lux(val)


def _rebind_subscribed_illuminance_states(
    hass: HomeAssistant,
    lux_unsub: list[Any],
    schedule_push: Callable[[], None],
) -> None:
    """Rebind lightweight targeted illuminance listeners across tracked Area lux sensors."""
    if callable(lux_unsub[0]):
        lux_unsub[0]()
        lux_unsub[0] = None
    entity_ids = sorted(get_tracked_illuminance_entity_ids(hass))
    if not entity_ids:
        return

    @callback
    def _lux_changed(event: Any) -> None:
        if _illuminance_state_display_key(
            event.data.get("old_state")
        ) != _illuminance_state_display_key(event.data.get("new_state")):
            schedule_push()

    lux_unsub[0] = async_track_state_change_event(hass, entity_ids, _lux_changed)


def _cleanup_subscription_handles(
    debounce_cancel: list[Any],
    state_unsub: list[Any],
    coord_unsubs: dict[int, Any],
    unsubs: list[Any],
) -> None:
    """Cancel all timers and listeners attached to a Studio WebSocket subscription."""
    for slot in (debounce_cancel, state_unsub):
        if callable(slot[0]):
            slot[0]()
            slot[0] = None
    for u in coord_unsubs.values():
        if callable(u):
            u()
    coord_unsubs.clear()
    for u in unsubs:
        if callable(u):
            u()
    unsubs.clear()


@callback
def _bind_subscription_cleanup(
    hass: HomeAssistant,
    debounce_cancel: list[Any],
    state_unsub: list[Any],
    coord_unsubs: dict[int, Any],
    unsubs: list[Any],
) -> Callable[[], None]:
    """Build an idempotent subscription cleanup callback that also fires on HA stop."""
    stop_unsub: list[Any] = [None]

    @callback
    def _cleanup_all() -> None:
        if callable(stop_unsub[0]):
            unsub_fn = stop_unsub[0]
            stop_unsub[0] = None
            if not hass.is_stopping:
                unsub_fn()
        _cleanup_subscription_handles(
            debounce_cancel, state_unsub, coord_unsubs, unsubs
        )

    @callback
    def _on_ha_stop(_ev: Any) -> None:
        stop_unsub[0] = None
        _cleanup_subscription_handles(
            debounce_cancel, state_unsub, coord_unsubs, unsubs
        )

    stop_unsub[0] = hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _on_ha_stop)
    return _cleanup_all


def _attach_subscription_listeners(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg_id: int,
    spec: ResourceSubscriptionSpec,
    survey_sub_id: str,
    schedule_push: Callable[[], None],
    registry_changed: Callable[[Any], None],
    unsubs: list[Any],
) -> None:
    """Attach Studio subscriber, registry, and resource-scoped occupancy/BLE survey listeners."""
    unsubs.append(register_studio_subscriber(hass, schedule_push))
    if spec.include_presence or spec.include_system or spec.device_subentry_id:
        ble_fabric = get_ble_fabric(hass)
        unsubs.append(ble_fabric.register_occupancy_listener(schedule_push))
        if spec.include_presence and survey_sub_id:
            unsubs.extend(
                _register_ble_survey_listener(
                    hass,
                    connection,
                    msg_id,
                    survey_sub_id,
                    ble_fabric,
                )
            )

    @callback
    def _on_repairs_updated(event: Any) -> None:
        data = getattr(event, "data", None)
        if isinstance(data, Mapping) and data.get("domain") not in (None, DOMAIN):
            return
        schedule_push()

    @callback
    def _on_service_registered(event: Any) -> None:
        data = getattr(event, "data", None)
        if not isinstance(data, Mapping) or data.get("domain") != "esphome":
            return
        svc = str(data.get("service") or "")
        if any(svc.endswith(sfx) for sfx in LATTER_CONTRACT_ACTION_SUFFIXES):
            registry_changed(event)

    unsubs.extend(
        (
            hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, registry_changed),
            hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, registry_changed),
            hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, registry_changed),
            hass.bus.async_listen(fr.EVENT_FLOOR_REGISTRY_UPDATED, registry_changed),
            hass.bus.async_listen(
                ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED, _on_repairs_updated
            ),
            hass.bus.async_listen(EVENT_SERVICE_REGISTERED, _on_service_registered),
        )
    )


def _live_spec_if_device_present(
    hass: HomeAssistant, spec: ResourceSubscriptionSpec
) -> ResourceSubscriptionSpec:
    """Drop `device/{id}` from live subscription pushes if that subentry was removed."""
    if spec.device_subentry_id and resolve_target_coordinator(
        hass, spec.device_subentry_id
    ) is None:
        return ResourceSubscriptionSpec(
            include_system=spec.include_system,
            site_id=spec.site_id,
            device_subentry_id=None,
            include_presence=spec.include_presence,
            include_photos=spec.include_photos,
            include_discovered=spec.include_discovered,
            include_groups=spec.include_groups,
            include_logs=spec.include_logs,
            resources=tuple(
                r for r in spec.resources if not r.startswith("device/")
            )
            or ("system",),
        )
    return spec


def _dispatch_resource_push(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg_id: int,
    spec: ResourceSubscriptionSpec,
    survey_sub_id: str,
    *,
    actor: ActorContext,
    catalog_gate: CatalogGate,
    change_gate: ResourceChangeGate,
) -> None:
    """Query subscribed resources via `SiteBackend` and push only changed slices."""
    live_actor = resolve_actor_from_ha_user(
        getattr(connection, "user", None),
        peek_global_config(hass),
        origin="studio",
    )
    if live_actor is None:
        return
    live_spec = _live_spec_if_device_present(hass, spec)
    try:
        backend = get_site_backend(
            hass,
            live_spec.site_id,
            actor=live_actor,
            action_label="query:resource_snapshot",
        )
        payload = backend.query_snapshot(
            {
                "resource_spec": live_spec,
                "include_catalog": catalog_gate.take(),
                "include_locale": False,
                "survey_subentry_id": survey_sub_id,
            },
            actor=live_actor,
        )
    except StudioCommandError:
        return
    if change_gate.filter_unchanged(payload):
        connection.send_message(event_message(msg_id, payload))


@websocket_command({
    vol.Required("type"): "latter/system/subscribe",
    vol.Optional("resources"): [str],
    vol.Optional("site_id"): vol.Any(str, None),
    vol.Optional("subentry_id"): vol.Any(str, None),
    vol.Optional("survey_subentry_id"): vol.Any(str, None),
    vol.Optional("include_catalog", default=True): bool,
    vol.Optional("include_locale", default=True): bool,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_subscribe(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Subscribe to resource-scoped Latter Studio updates backed directly by `SiteBackend`."""
    actor = await _async_authorize_and_warm_ws(
        hass,
        connection,
        msg,
        warm_users=bool(msg.get("include_catalog", True)),
    )
    if actor is None:
        return
    try:
        spec = parse_subscription_resources(
            msg.get("resources"),
            fallback_subentry_id=msg.get("subentry_id"),
            fallback_site_id=msg.get("site_id"),
        )
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return

    survey_sub_id = str(msg.get("survey_subentry_id") or "").strip()
    try:
        backend = get_site_backend(
            hass,
            spec.site_id or msg.get("site_id"),
            actor=actor,
            action_label="query:resource_snapshot",
        )
        initial_payload = backend.query_snapshot(
            {
                "resource_spec": spec,
                "include_catalog": bool(msg.get("include_catalog", True)),
                "include_locale": bool(msg.get("include_locale", True)),
                "survey_subentry_id": survey_sub_id,
            },
            actor=actor,
        )
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return

    unsubs: list[Any] = []
    debounce_cancel: list[Any] = [None]
    state_unsub: list[Any] = [None]
    lux_unsub: list[Any] = [None]
    coord_unsubs: dict[int, Any] = {}
    catalog_gate = CatalogGate()
    change_gate = ResourceChangeGate()
    change_gate.record_initial(initial_payload)
    last_vol_ov_sig: list[tuple[tuple[str, str], ...]] = [
        _volume_overrides_signature(hass)
    ]
    last_sys_cfg_rev: list[int] = [get_system_config_rev(hass)]
    watch_lux = spec.include_presence or spec.device_subentry_id is not None

    @callback
    def _rebind_all_watchers() -> None:
        _sync_subscribed_coordinators(hass, coord_unsubs, _schedule_push)
        _rebind_subscribed_entity_states(hass, spec, state_unsub, _schedule_push)
        if watch_lux:
            _rebind_subscribed_illuminance_states(hass, lux_unsub, _schedule_push)

    @callback
    def _push_now(_now: Any = None) -> None:
        debounce_cancel[0] = None
        if _sync_subscribed_coordinators(hass, coord_unsubs, _schedule_push):
            _rebind_subscribed_entity_states(
                hass, spec, state_unsub, _schedule_push
            )
        cur_sys_rev = get_system_config_rev(hass)
        if cur_sys_rev != last_sys_cfg_rev[0]:
            last_sys_cfg_rev[0] = cur_sys_rev
            if watch_lux:
                _rebind_subscribed_illuminance_states(
                    hass, lux_unsub, _schedule_push
                )
        cur_vol_sig = _volume_overrides_signature(hass)
        if cur_vol_sig != last_vol_ov_sig[0]:
            last_vol_ov_sig[0] = cur_vol_sig
            catalog_gate.mark_dirty()
        _dispatch_resource_push(
            hass,
            connection,
            msg["id"],
            spec,
            survey_sub_id,
            actor=actor,
            catalog_gate=catalog_gate,
            change_gate=change_gate,
        )

    @callback
    def _schedule_push() -> None:
        if not hass.is_stopping and debounce_cancel[0] is None:
            debounce_cancel[0] = async_call_later(hass, _PUSH_DEBOUNCE_S, _push_now)

    @callback
    def _cleanup_lux() -> None:
        if callable(lux_unsub[0]):
            lux_unsub[0]()
            lux_unsub[0] = None

    unsubs.append(_cleanup_lux)

    @callback
    def _registry_changed(event: Any) -> None:
        ev_type = str(getattr(event, "event_type", "") or "")
        ev_data = getattr(event, "data", None)
        if is_own_area_write_event(hass, event) or is_irrelevant_registry_update(
            ev_type, ev_data
        ):
            return
        if is_catalog_relevant_registry_event(
            ev_type,
            ev_data if isinstance(ev_data, Mapping) else None,
            CATALOG_RELEVANT_DOMAINS,
        ):
            catalog_gate.mark_dirty()
        _rebind_all_watchers()
        _schedule_push()

    _rebind_all_watchers()
    _attach_subscription_listeners(
        hass,
        connection,
        msg["id"],
        spec,
        survey_sub_id,
        _schedule_push,
        _registry_changed,
        unsubs,
    )

    connection.subscriptions[msg["id"]] = _bind_subscription_cleanup(
        hass, debounce_cancel, state_unsub, coord_unsubs, unsubs
    )
    connection.send_result(msg["id"], {"subscribed": True})
    connection.send_message(event_message(msg["id"], initial_payload))


def _resolve_post_command_target(
    hass: HomeAssistant,
    selected: LatterCoordinator | None,
    extra: dict[str, Any],
) -> LatterCoordinator | None:
    """Resolve the post-command selected coordinator after device removal or adoption."""
    removed_id = extra.pop("removed_subentry_id", None)
    if selected is not None and removed_id == selected.subentry_id:
        return None
    if selected is None and extra.get("adopted_subentry_id"):
        return resolve_target_coordinator(hass, str(extra["adopted_subentry_id"]))
    return selected


def _resources_for_command(
    policy: CommandPolicy | None,
    cmd: str,
    post_selected: LatterCoordinator | None,
) -> list[str]:
    """Derive the minimal resource slices refreshed in a post-command response."""
    domain: CommandDomain = policy.domain if policy is not None else "system"
    resources = list(_DOMAIN_COMMAND_RESOURCES.get(domain, ("system",)))
    if cmd in _DISCOVERY_COMMANDS and "discovered" not in resources:
        resources.append("discovered")
    if cmd == "clear_internal_logs" and "logs" not in resources:
        resources.append("logs")
    if post_selected is not None:
        resources.append(f"device/{post_selected.subentry_id}")
    return resources


async def _async_handle_ws_command_impl(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
    scope: Scope,
) -> None:
    """Run a Studio command via `SiteBackend` and answer with refreshed domain resources."""
    actor = _actor_from_ws_connection(connection, msg, hass=hass)
    if actor is None or not _check_studio_rev(connection, msg):
        return
    cmd = str(msg["command"]).strip()
    body = dict(msg.get("payload") or {})
    selected = resolve_target_coordinator(hass, msg.get("subentry_id"))
    site_id = msg.get("site_id")
    try:
        extra = await async_execute_studio_command(
            hass,
            cmd,
            body,
            scope=scope,
            site_id=site_id,
            subentry_id=msg.get("subentry_id") if scope == "device" else None,
            coordinator=selected if scope == "device" else None,
            actor=actor,
        )
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    except Exception as err:
        _LOGGER.exception("Latter Studio command '%s' failed: %s", cmd, err)
        connection.send_error(msg["id"], "command_failed", str(err))
        return

    policy = COMMAND_POLICIES.get(cmd)
    if policy is not None and policy.read_only:
        connection.send_result(msg["id"], extra)
        return

    post_selected = _resolve_post_command_target(hass, selected, extra)
    spec = parse_subscription_resources(
        _resources_for_command(policy, cmd, post_selected),
        fallback_site_id=site_id,
    )
    try:
        backend = get_site_backend(
            hass,
            spec.site_id or site_id,
            actor=actor,
            action_label="query:resource_snapshot",
        )
        state_payload = backend.query_snapshot(
            {
                "resource_spec": spec,
                "include_catalog": False,
                "include_locale": False,
                "survey_subentry_id": (
                    None
                    if (policy is not None and policy.domain == "presence")
                    else ""
                ),
            },
            actor=actor,
        )
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], {**state_payload, **extra})


@websocket_command({
    vol.Required("type"): "latter/system/command",
    vol.Required("command"): str,
    vol.Optional("subentry_id"): vol.Any(str, None),
    vol.Optional("site_id"): vol.Any(str, None),
    vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    vol.Optional("payload", default={}): dict,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_system_command(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Execute a role-authorized System command from Latter Studio."""
    await _async_handle_ws_command_impl(hass, connection, msg, "system")


@websocket_command({
    vol.Required("type"): "latter/device/command",
    vol.Required("command"): str,
    vol.Required("subentry_id"): str,
    vol.Optional("site_id"): vol.Any(str, None),
    vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    vol.Optional("payload", default={}): dict,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_device_command(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Execute a role-authorized Device command from Latter Studio."""
    await _async_handle_ws_command_impl(hass, connection, msg, "device")


@callback
def async_register_studio_ws_commands(hass: HomeAssistant) -> None:
    """Register the 4 canonical Latter Studio WebSocket API commands."""
    domain_data = get_domain_data(hass)
    if domain_data.studio_ws_registered_version == INTEGRATION_VERSION:
        return
    domain_data.studio_ws_registered_version = INTEGRATION_VERSION
    for handler in (
        ws_handle_get_state,
        ws_handle_subscribe,
        ws_handle_system_command,
        ws_handle_device_command,
    ):
        async_register_command(hass, handler)


__all__ = [
    "STUDIO_REV",
    "StudioCommandError",
    "async_execute_studio_command",
    "async_register_studio_ws_commands",
    "ws_handle_device_command",
    "ws_handle_get_state",
    "ws_handle_subscribe",
    "ws_handle_system_command",
]
