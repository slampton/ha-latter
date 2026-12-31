"""Admin-gated WebSocket API adapter for Latter Studio, delegating to `CommandBus` and `QueryBus`.

The websocket type is the scope (`studio/state_gates.py`): `latter/system/*` commands never act on the
Studio's selected Device (a System command that acts on one Device names it in its own payload), and
`latter/device/*` commands act on the Device named by the message's required `subentry_id`.
Subscriptions (`latter/system/subscribe`) are resource-scoped (`system`, `site/{site_id}`,
`device/{subentry_id}`, `presence`, `photos`, `discovered`, `groups`, `logs`) and backed directly
by `QueryBus`.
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
    require_admin,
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
from .bus import get_command_bus, get_query_bus
from .domains.common import (
    CATALOG_RELEVANT_DOMAINS,
    STUDIO_BULK_CONTROL_DOMAINS,
    StudioCommandError,
    resolve_target_coordinator,
)
from .schema_helpers import non_bool_int as _non_bool_int
from .state_gates import (
    COMMAND_POLICIES,
    DEFAULT_STUDIO_ACTOR,
    ActorContext,
    CatalogGate,
    CommandDomain,
    CommandPolicy,
    ResourceChangeGate,
    ResourceSubscriptionSpec,
    Scope,
    actor_allows_site,
    is_catalog_relevant_registry_event,
    parse_subscription_resources,
    quantize_rssi_bucket,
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

_ALLOWED_GET_STATE_SECTIONS: Final[frozenset[str]] = frozenset(
    {
        "discovered_ble_devices",
        "discovered_latter_devices",
        "ignored_latter_devices",
        "system_log",
        "internal_logs",
        "system_devices",
        "system_controls",
        "photo_collections",
        "photo_library_counts",
        "device_photo_previews",
        "ble_area_signatures",
        "locale_strings",
        "device_groups",
        "system_config",
        "issues",
        "catalog",
        "area_presence_grid",
    }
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


def _actor_from_ws_connection(
    connection: ActiveConnection, msg: Mapping[str, Any]
) -> ActorContext:
    """Build an interactive Studio `ActorContext` from the authenticated WS connection."""
    user = getattr(connection, "user", None)
    user_id = str(getattr(user, "id", "") or "").strip() or None
    raw_rev = msg.get("expected_config_rev")
    expected_rev = (
        int(raw_rev)
        if isinstance(raw_rev, int) and not isinstance(raw_rev, bool)
        else None
    )
    return ActorContext(
        user_id=user_id,
        role="admin",
        site_scope="*",
        origin="studio",
        expected_rev=expected_rev,
    )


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


async def async_execute_studio_command(
    hass: HomeAssistant,
    command: str,
    payload: Mapping[str, Any] | None = None,
    *,
    scope: Scope | None = None,
    subentry_id: str | None = None,
    coordinator: LatterCoordinator | None = None,
    actor: ActorContext | None = None,
) -> dict[str, Any]:
    """Execute a transport-agnostic Studio command through `CommandBus`."""
    bus = get_command_bus(hass)
    return await bus.async_execute(
        command,
        payload,
        actor=actor,
        scope=scope,
        subentry_id=subentry_id,
        coordinator=coordinator,
    )


@require_admin
@websocket_command({
    vol.Required("type"): "latter/system/get_state",
    vol.Optional("subentry_id"): vol.Any(str, None),
    vol.Optional("site_id"): vol.Any(str, None),
    vol.Optional("resources"): [str],
    vol.Optional("include_logs", default=False): bool,
    vol.Optional("include_catalog"): bool,
    vol.Optional("sections"): [str],
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_get_state(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return full, resource-scoped, or partial Latter Studio state via `QueryBus`."""
    if not _check_studio_rev(connection, msg):
        return
    actor = _actor_from_ws_connection(connection, msg)
    qbus = get_query_bus(hass)
    raw_sections = msg.get("sections")
    if isinstance(raw_sections, list) and raw_sections:
        clean_sections = [
            str(s or "").strip() for s in raw_sections if str(s or "").strip()
        ]
        unknown = [s for s in clean_sections if s not in _ALLOWED_GET_STATE_SECTIONS]
        if unknown:
            connection.send_error(
                msg["id"],
                "invalid_format",
                f"Unknown get_state section(s): {', '.join(unknown)}",
            )
            return
        include_logs = (
            bool(msg.get("include_logs", False))
            or ("system_log" in clean_sections)
            or ("internal_logs" in clean_sections)
        )
        include_catalog = bool(
            msg.get("include_catalog", "catalog" in clean_sections)
        )
        try:
            res = qbus.query(
                "studio_partial_state",
                {
                    "subentry_id": msg.get("subentry_id"),
                    "site_id": msg.get("site_id"),
                    "sections": clean_sections,
                    "include_logs": include_logs,
                    "include_catalog": include_catalog,
                },
                actor=actor,
            )
        except StudioCommandError as err:
            connection.send_error(msg["id"], err.code, str(err))
            return
        connection.send_result(msg["id"], res)
        return

    raw_resources = msg.get("resources")
    if isinstance(raw_resources, list) and raw_resources:
        try:
            spec = parse_subscription_resources(
                raw_resources,
                fallback_subentry_id=msg.get("subentry_id"),
                fallback_site_id=msg.get("site_id"),
            )
            res = qbus.query(
                "resource_snapshot",
                {
                    "resource_spec": spec,
                    "include_catalog": bool(msg.get("include_catalog", True)),
                    "include_locale": True,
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
        return

    try:
        res = qbus.query(
            "studio_state",
            {
                "subentry_id": msg.get("subentry_id"),
                "site_id": msg.get("site_id"),
                "include_catalog": bool(msg.get("include_catalog", True)),
                "include_logs": bool(msg.get("include_logs", False)),
                "survey_subentry_id": "",
            },
            actor=actor,
        )
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], res)


def _site_allowed_for_sub(
    actor: ActorContext, site_filter: str | None, site_id: str
) -> bool:
    return actor_allows_site(actor, site_id) and (
        site_filter in (None, "*") or site_id == site_filter
    )


def _register_ble_survey_listener(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg_id: int,
    survey_sub_id: str,
    ble_fabric: Any,
    *,
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
    site_filter: str | None = None,
) -> tuple[Callable[[], None], Callable[[], None]]:
    """Attach a site-scoped 4 Hz coalesced BLE survey listener and return `(unsub, cancel_timer)`."""
    survey_timer_cancel: list[Any] = [None]
    pending_tracker: list[Any] = [None]

    def _survey_allowed() -> bool:
        survey_coord = resolve_target_coordinator(hass, survey_sub_id)
        return survey_coord is not None and _site_allowed_for_sub(
            actor, site_filter, survey_coord.site_id
        )

    @callback
    def _flush_pending_survey(_now: Any = None) -> None:
        survey_timer_cancel[0] = None
        tracker = pending_tracker[0]
        pending_tracker[0] = None
        if tracker is None or hass.is_stopping or not _survey_allowed():
            return
        delta = build_survey_delta_payload(tracker)
        connection.send_message(event_message(msg_id, delta))

    @callback
    def _on_survey_delta(tracker: Any) -> None:
        if hass.is_stopping or not _survey_allowed():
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


def _scoped_subscribe_coordinators(
    hass: HomeAssistant, actor: ActorContext, site_filter: str | None
) -> list[LatterCoordinator]:
    return [
        c
        for c in iter_coordinators(hass)
        if _site_allowed_for_sub(actor, site_filter, c.site_id)
    ]


def _sync_subscribed_coordinators(
    hass: HomeAssistant,
    coord_unsubs: dict[int, Any],
    schedule_push: Callable[[], None],
    *,
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
    site_filter: str | None = None,
) -> bool:
    """Reconcile site-scoped coordinator listeners in `coord_unsubs`, returning True on roster change."""
    current = _scoped_subscribe_coordinators(hass, actor, site_filter)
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
    *,
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    """Rebind `async_track_state_change_event` across watched site-scoped Device entities."""
    if callable(state_unsub[0]):
        state_unsub[0]()
        state_unsub[0] = None
    target = (
        resolve_target_coordinator(hass, spec.device_subentry_id)
        if spec.device_subentry_id
        else None
    )
    if target is not None and not _site_allowed_for_sub(
        actor, spec.site_id, target.site_id
    ):
        target = None
    entity_ids = sorted({
        e.entity_id
        for c in _scoped_subscribe_coordinators(hass, actor, spec.site_id)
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
    *,
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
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
                    actor=actor,
                    site_filter=spec.site_id,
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


def _live_spec_for_actor(
    hass: HomeAssistant,
    actor: ActorContext,
    spec: ResourceSubscriptionSpec,
    survey_sub_id: str,
) -> tuple[ResourceSubscriptionSpec, str]:
    """Ensure mid-subscription Device site migrations drop inaccessible targets safely."""
    eff_spec = spec
    if spec.device_subentry_id:
        target = resolve_target_coordinator(hass, spec.device_subentry_id)
        if target is not None and not _site_allowed_for_sub(
            actor, spec.site_id, target.site_id
        ):
            eff_spec = ResourceSubscriptionSpec(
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
                ),
            )
    eff_survey = survey_sub_id
    if eff_survey:
        survey_coord = resolve_target_coordinator(hass, eff_survey)
        if survey_coord is not None and not _site_allowed_for_sub(
            actor, spec.site_id, survey_coord.site_id
        ):
            eff_survey = ""
    return eff_spec, eff_survey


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
    """Query subscribed resources and push only slices whose digests changed."""
    live_spec, eff_survey = _live_spec_for_actor(hass, actor, spec, survey_sub_id)
    try:
        payload = get_query_bus(hass).query(
            "resource_snapshot",
            {
                "resource_spec": live_spec,
                "include_catalog": catalog_gate.take(),
                "include_locale": False,
                "survey_subentry_id": eff_survey,
            },
            actor=actor,
        )
    except StudioCommandError:
        return
    if change_gate.filter_unchanged(payload):
        connection.send_message(event_message(msg_id, payload))


@require_admin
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
    """Subscribe to resource-scoped Latter Studio updates backed directly by `QueryBus`."""
    if not _check_studio_rev(connection, msg):
        return
    actor = _actor_from_ws_connection(connection, msg)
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
        initial_payload = get_query_bus(hass).query(
            "resource_snapshot",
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
        _sync_subscribed_coordinators(
            hass, coord_unsubs, _schedule_push, actor=actor, site_filter=spec.site_id
        )
        _rebind_subscribed_entity_states(
            hass, spec, state_unsub, _schedule_push, actor=actor
        )
        if watch_lux:
            _rebind_subscribed_illuminance_states(hass, lux_unsub, _schedule_push)

    @callback
    def _push_now(_now: Any = None) -> None:
        debounce_cancel[0] = None
        if _sync_subscribed_coordinators(
            hass, coord_unsubs, _schedule_push, actor=actor, site_filter=spec.site_id
        ):
            _rebind_subscribed_entity_states(
                hass, spec, state_unsub, _schedule_push, actor=actor
            )
        cur_sys_rev = get_system_config_rev(hass)
        if cur_sys_rev != last_sys_cfg_rev[0]:
            last_sys_cfg_rev[0] = cur_sys_rev
            if watch_lux:
                _rebind_subscribed_illuminance_states(hass, lux_unsub, _schedule_push)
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
        actor=actor,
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
    """Run a Studio command via `CommandBus` and answer with refreshed domain resources."""
    if not _check_studio_rev(connection, msg):
        return
    cmd = str(msg["command"]).strip()
    body = dict(msg.get("payload") or {})
    selected = resolve_target_coordinator(hass, msg.get("subentry_id"))
    actor = _actor_from_ws_connection(connection, msg)
    try:
        extra = await async_execute_studio_command(
            hass,
            cmd,
            body,
            scope=scope,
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
        fallback_site_id=msg.get("site_id"),
    )
    try:
        state_payload = get_query_bus(hass).query(
            "resource_snapshot",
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


@require_admin
@websocket_command({
    vol.Required("type"): "latter/system/command",
    vol.Required("command"): str,
    vol.Optional("subentry_id"): vol.Any(str, None),
    vol.Optional("site_id"): vol.Any(str, None),
    vol.Optional("payload", default={}): dict,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_system_command(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Execute an admin-gated System command from Latter Studio."""
    await _async_handle_ws_command_impl(hass, connection, msg, "system")


@require_admin
@websocket_command({
    vol.Required("type"): "latter/device/command",
    vol.Required("command"): str,
    vol.Required("subentry_id"): str,
    vol.Optional("payload", default={}): dict,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_device_command(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Execute an admin-gated Device command from Latter Studio."""
    await _async_handle_ws_command_impl(hass, connection, msg, "device")


@require_admin
@websocket_command({
    vol.Required("type"): "latter/system/export",
    vol.Optional("site_id"): vol.Any(str, None),
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_system_export(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Export the System's non-secret settings and every Device's settings via `CommandBus`."""
    if not _check_studio_rev(connection, msg):
        return
    try:
        extra = await async_execute_studio_command(
            hass,
            "export_system_backup",
            {},
            scope="system",
            actor=_actor_from_ws_connection(connection, msg),
        )
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], {"bundle": extra["bundle"]})


@require_admin
@websocket_command({
    vol.Required("type"): "latter/device/export",
    vol.Required("subentry_id"): str,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_device_export(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Export one Device's non-secret settings via `CommandBus`."""
    if not _check_studio_rev(connection, msg):
        return
    try:
        extra = await async_execute_studio_command(
            hass,
            "export_device_backup",
            {},
            scope="device",
            subentry_id=msg["subentry_id"],
            actor=_actor_from_ws_connection(connection, msg),
        )
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], {"bundle": extra["bundle"]})


@require_admin
@websocket_command({
    vol.Required("type"): "latter/system/import",
    vol.Optional("subentry_id"): vol.Any(str, None),
    vol.Optional("site_id"): vol.Any(str, None),
    vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    vol.Required("bundle"): dict,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_system_import(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Restore a System backup via `CommandBus` and answer with refreshed Studio resources."""
    if not _check_studio_rev(connection, msg):
        return
    payload: dict[str, Any] = {"bundle": msg["bundle"]}
    if msg.get("expected_config_rev") is not None:
        payload["expected_config_rev"] = msg["expected_config_rev"]
    actor = _actor_from_ws_connection(connection, msg)
    try:
        extra = await async_execute_studio_command(
            hass,
            "import_system_backup",
            payload,
            scope="system",
            actor=actor,
        )
        spec = parse_subscription_resources(
            ("system", "groups", "photos"),
            fallback_subentry_id=msg.get("subentry_id"),
            fallback_site_id=msg.get("site_id"),
        )
        state_payload = get_query_bus(hass).query(
            "resource_snapshot",
            {
                "resource_spec": spec,
                "include_catalog": False,
                "include_locale": False,
                "survey_subentry_id": "",
            },
            actor=actor,
        )
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(
        msg["id"],
        {
            **state_payload,
            "restore_summary": extra.get("restore_summary"),
            "per_device_outcomes": extra.get("per_device_outcomes", []),
        },
    )


@require_admin
@websocket_command({
    vol.Required("type"): "latter/device/import",
    vol.Required("subentry_id"): str,
    vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    vol.Required("bundle"): dict,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_device_import(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Restore a Device backup via `CommandBus` and answer with refreshed Studio resources."""
    if not _check_studio_rev(connection, msg):
        return
    payload: dict[str, Any] = {"bundle": msg["bundle"]}
    if msg.get("expected_config_rev") is not None:
        payload["expected_config_rev"] = msg["expected_config_rev"]
    actor = _actor_from_ws_connection(connection, msg)
    try:
        extra = await async_execute_studio_command(
            hass,
            "import_device_backup",
            payload,
            scope="device",
            subentry_id=msg["subentry_id"],
            actor=actor,
        )
        spec = parse_subscription_resources(
            ("system", f"device/{msg['subentry_id']}"),
        )
        state_payload = get_query_bus(hass).query(
            "resource_snapshot",
            {
                "resource_spec": spec,
                "include_catalog": False,
                "include_locale": False,
                "survey_subentry_id": "",
            },
            actor=actor,
        )
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(
        msg["id"],
        {
            **state_payload,
            "restore_summary": extra.get("restore_summary"),
            "per_device_outcomes": extra.get("per_device_outcomes", []),
        },
    )


@require_admin
@websocket_command({
    vol.Required("type"): "latter/device/reset",
    vol.Required("subentry_id"): str,
    vol.Optional("device_settings", default=True): bool,
    vol.Optional("latter_options", default=True): bool,
    vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_device_reset(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Reset a Device to defaults via `CommandBus` and answer with refreshed Studio resources."""
    if not _check_studio_rev(connection, msg):
        return
    payload: dict[str, Any] = {
        "device_settings": msg["device_settings"],
        "latter_options": msg["latter_options"],
    }
    if msg.get("expected_config_rev") is not None:
        payload["expected_config_rev"] = msg["expected_config_rev"]
    actor = _actor_from_ws_connection(connection, msg)
    try:
        await async_execute_studio_command(
            hass,
            "reset_device",
            payload,
            scope="device",
            subentry_id=msg["subentry_id"],
            actor=actor,
        )
        spec = parse_subscription_resources(
            ("system", f"device/{msg['subentry_id']}"),
        )
        state_payload = get_query_bus(hass).query(
            "resource_snapshot",
            {
                "resource_spec": spec,
                "include_catalog": False,
                "include_locale": False,
                "survey_subentry_id": "",
            },
            actor=actor,
        )
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], state_payload)


@callback
def async_register_studio_ws_commands(hass: HomeAssistant) -> None:
    """Register all Latter Studio WebSocket API commands."""
    domain_data = get_domain_data(hass)
    if domain_data.studio_ws_registered_version == INTEGRATION_VERSION:
        return
    domain_data.studio_ws_registered_version = INTEGRATION_VERSION
    for handler in (
        ws_handle_get_state,
        ws_handle_subscribe,
        ws_handle_system_command,
        ws_handle_device_command,
        ws_handle_system_export,
        ws_handle_device_export,
        ws_handle_system_import,
        ws_handle_device_import,
        ws_handle_device_reset,
    ):
        async_register_command(hass, handler)


__all__ = [
    "STUDIO_REV",
    "StudioCommandError",
    "async_execute_studio_command",
    "async_register_studio_ws_commands",
    "ws_handle_device_command",
    "ws_handle_device_export",
    "ws_handle_device_import",
    "ws_handle_device_reset",
    "ws_handle_get_state",
    "ws_handle_subscribe",
    "ws_handle_system_command",
    "ws_handle_system_export",
    "ws_handle_system_import",
]
