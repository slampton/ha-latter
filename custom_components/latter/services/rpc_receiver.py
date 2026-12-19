"""Native `esphome.latter_rpc` event router, `(boot_id, seq)` deduplicator, and bound transport watcher."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
import json
import logging
from typing import Any, Final

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.helpers.recorder import DATA_INSTANCE as RECORDER_DATA_INSTANCE

from ..const import LATTER_RPC_EVENT_TYPE, LATTER_RPC_PAYLOAD_KEY, RPC_DEVICE_HELLO
from ..coordinator import LatterCoordinator, register_rpc_receiver_factory
from ..hub_registry import LatterDomainData, get_domain_data, peek_domain_data
from ..identity import (
    esphome_config_entry_for_device,
    find_device_entity_by_suffix,
    normalize_hardware_manifest,
)
from .rpc_dispatcher import async_dispatch_bound_rpc

_LOGGER = logging.getLogger(__name__)

MAX_RPC_BYTES: Final[int] = 16384
DEDUP_HISTORY_LIMIT: Final[int] = 64
RECONNECT_DEFER_SECONDS: Final[float] = 0.5

_HEADER_PARTS_COUNT: Final[int] = 2
_MAX_BOOT_ID_HEX_LEN: Final[int] = 16
_MAX_UNBOUND_HELLO_CACHE: Final[int] = 32
_HEX_CHARS: Final[frozenset[str]] = frozenset("0123456789abcdefABCDEF")
_ALLOWED_RPC_EVENT_KEYS: Final[frozenset[str]] = frozenset(
    {"device_id", LATTER_RPC_PAYLOAD_KEY}
)
_FALLBACK_AVAIL_PROBES: Final[tuple[tuple[str, tuple[str, ...]], ...]] = (
    ("button", ("_actions_restart_device",)),
    ("light", ("_display_screen_backlight",)),
    ("sensor", ("_wi_fi_signal", "_ip_address")),
)


@dataclass(slots=True)
class RpcFrame:
    """One atomic frame received from an ESPHome `esphome.latter_rpc` event."""

    boot_id: str
    seq: int
    payload_json: str


def parse_rpc_frame(raw: str | None) -> RpcFrame | None:
    """Parse `<boot_hex>:<seq>|<json>`, or return None on malformed/oversize input."""
    if not raw or not isinstance(raw, str) or "|" not in raw:
        return None
    header, body = raw.split("|", 1)
    hparts = header.split(":")
    if len(hparts) != _HEADER_PARTS_COUNT:
        return None
    boot_id, seq_s = hparts
    if (
        not boot_id
        or len(boot_id) > _MAX_BOOT_ID_HEX_LEN
        or not all(c in _HEX_CHARS for c in boot_id)
        or not seq_s.isascii()
        or not seq_s.isdigit()
    ):
        return None
    seq = int(seq_s)
    if seq <= 0 or len(body.encode("utf-8")) > MAX_RPC_BYTES:
        return None
    return RpcFrame(boot_id=boot_id.lower(), seq=seq, payload_json=body)


def decode_rpc_envelope(raw_json: str) -> tuple[str, dict[str, object]] | None:
    """Decode `{"s": "<service>", "d": {...}}` into `(service_name, data_dict)`."""
    try:
        parsed = json.loads(raw_json)
    except (ValueError, TypeError):
        return None
    if not isinstance(parsed, dict):
        return None
    svc = str(parsed.get("s") or "").strip()
    if not svc or not svc.isascii():
        return None
    svc = svc.removeprefix("latter.")
    data = parsed.get("d")
    if data is None:
        return svc, {}
    if not isinstance(data, dict):
        return None
    return svc, dict(data)


class RpcDeduplicator:
    """Per-Device bounded `(boot_id, seq)` replay filter for atomic `esphome.latter_rpc` frames."""

    def __init__(self) -> None:
        self._completed: OrderedDict[tuple[str, int], None] = OrderedDict()
        self._last_boot_id: str = ""

    def feed(self, raw: str | None) -> tuple[str, dict[str, object]] | None:
        """Parse and deduplicate one RPC frame; return `(service, data)` once per `(boot_id, seq)`."""
        frame = parse_rpc_frame(raw)
        if frame is None:
            return None
        if self._last_boot_id and frame.boot_id != self._last_boot_id:
            self._completed.clear()
        self._last_boot_id = frame.boot_id

        msg_key = (frame.boot_id, frame.seq)
        if msg_key in self._completed:
            return None
        self._completed[msg_key] = None
        while len(self._completed) > DEDUP_HISTORY_LIMIT:
            self._completed.popitem(last=False)
        return decode_rpc_envelope(frame.payload_json)


def ensure_rpc_event_excluded_from_recorder(hass: HomeAssistant) -> bool:
    """Exclude high-frequency `esphome.latter_rpc` events from HA SQLite Recorder when active."""
    domain_data = get_domain_data(hass)
    if domain_data.rpc_recorder_excluded:
        return True
    hass_data = getattr(hass, "data", None)
    if not isinstance(hass_data, Mapping):
        return False
    recorder = hass_data.get(RECORDER_DATA_INSTANCE)
    excluded = getattr(recorder, "exclude_event_types", None)
    if isinstance(excluded, set):
        excluded.add(LATTER_RPC_EVENT_TYPE)
        domain_data.rpc_recorder_excluded = True
        return True
    return False


def _extract_hello_manifest(raw_frame: str) -> dict[str, Any]:
    frame = parse_rpc_frame(raw_frame)
    if frame is None:
        return {}
    decoded = decode_rpc_envelope(frame.payload_json)
    if decoded is None or decoded[0] != RPC_DEVICE_HELLO:
        return {}
    raw_manifest = decoded[1].get("manifest")
    if isinstance(raw_manifest, str) and raw_manifest.strip().startswith("{"):
        try:
            raw_manifest = json.loads(raw_manifest)
        except (TypeError, ValueError):
            return {}
    return normalize_hardware_manifest(raw_manifest)


def _cache_unbound_hello(
    domain_data: LatterDomainData, dev_id: str, raw_frame: str
) -> None:
    manifest = _extract_hello_manifest(raw_frame)
    if not manifest:
        return
    cache = domain_data.unbound_hello_manifests
    cache.pop(dev_id, None)
    cache[dev_id] = manifest
    while len(cache) > _MAX_UNBOUND_HELLO_CACHE:
        cache.pop(next(iter(cache)), None)


@callback
def _handle_rpc_bus_event(hass: HomeAssistant, event: Event[Any]) -> None:
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    if not domain_data.rpc_recorder_excluded:
        ensure_rpc_event_excluded_from_recorder(hass)
    data = getattr(event, "data", None)
    if not isinstance(data, Mapping) or not (
        set(data.keys()) <= _ALLOWED_RPC_EVENT_KEYS
    ):
        return
    dev_id = str(data.get("device_id") or "").strip()
    raw_frame = data.get(LATTER_RPC_PAYLOAD_KEY)
    if not dev_id or not isinstance(raw_frame, str) or not raw_frame:
        return
    receiver = domain_data.rpc_receivers_by_esphome_id.get(dev_id)
    if receiver is not None:
        receiver.handle_rpc_frame(raw_frame)
        return
    _cache_unbound_hello(domain_data, dev_id, raw_frame)


@callback
def ensure_rpc_event_router(hass: HomeAssistant) -> None:
    """Register the singleton O(1) `esphome.latter_rpc` event listener and Recorder exclusion."""
    domain_data = get_domain_data(hass)
    ensure_rpc_event_excluded_from_recorder(hass)
    if domain_data.rpc_event_unsub is not None:
        return

    @callback
    def _on_event(event: Event[Any]) -> None:
        _handle_rpc_bus_event(hass, event)

    domain_data.rpc_event_unsub = hass.bus.async_listen(LATTER_RPC_EVENT_TYPE, _on_event)


@callback
def async_stop_rpc_event_router(hass: HomeAssistant) -> None:
    """Unsubscribe the domain-wide `esphome.latter_rpc` router and clear cached manifests."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    unsub = domain_data.rpc_event_unsub
    domain_data.rpc_event_unsub = None
    if callable(unsub):
        unsub()
    domain_data.rpc_receivers_by_esphome_id.clear()
    domain_data.unbound_hello_manifests.clear()
    domain_data.rpc_recorder_excluded = False


def _esphome_runtime_entry_data(
    hass: HomeAssistant, esphome_device_id: str | None
) -> tuple[bool | None, Any]:
    """Return `(available, runtime_data)` from the bound ESPHome `ConfigEntry`, or `(None, None)`."""
    if not esphome_device_id:
        return None, None
    ce = esphome_config_entry_for_device(hass, esphome_device_id)
    rt = getattr(ce, "runtime_data", None) if ce is not None else None
    avail = getattr(rt, "available", None) if rt is not None else None
    if isinstance(avail, bool):
        return avail, rt
    return None, None


def _find_fallback_availability_entity(
    hass: HomeAssistant, esphome_device_id: str | None
) -> str | None:
    """Resolve one bound ESPHome entity for availability fallback when `runtime_data` is absent."""
    if not esphome_device_id:
        return None
    for domain, suffixes in _FALLBACK_AVAIL_PROBES:
        ent_id = find_device_entity_by_suffix(
            hass, esphome_device_id, domain, suffixes
        )
        if ent_id:
            return ent_id
    return None


class LatterRpcReceiver:
    """Routes bound `esphome.latter_rpc` events and tracks ESPHome transport availability."""

    def __init__(self, hass: HomeAssistant, coordinator: LatterCoordinator) -> None:
        self.hass = hass
        self.coordinator = coordinator
        self._dedup = RpcDeduplicator()
        self._bound_esphome_device_id: str | None = None
        self._tracked_avail_entity_id: str | None = None
        self._was_unavailable: bool = False
        self._unsub_runtime_avail: Callable[[], None] | None = None
        self._unsub_avail_state: Callable[[], None] | None = None
        self._unsub_ent_reg: Callable[[], None] | None = None
        self._unsub_reconnect_timer: Callable[[], None] | None = None
        coordinator.attach_rpc_receiver(self)

    @property
    def bound_esphome_device_id(self) -> str | None:
        """Return the currently bound ESPHome `device_id`, or None."""
        return self._bound_esphome_device_id

    @property
    def is_reconnect_deferred(self) -> bool:
        """Return True while waiting briefly after reconnect for `device_hello`."""
        return self._unsub_reconnect_timer is not None

    def is_device_unavailable(self) -> bool:
        """Return True when the bound ESPHome transport reports unavailable."""
        dev_id = self._bound_esphome_device_id or self.coordinator.esphome_device_id
        rt_avail, _rt = _esphome_runtime_entry_data(self.hass, dev_id)
        if rt_avail is not None:
            return not rt_avail
        ent_id = self._tracked_avail_entity_id
        if not ent_id:
            return False
        st = self.hass.states.get(ent_id)
        return st is not None and st.state == STATE_UNAVAILABLE

    @callback
    def start(self) -> None:
        """Register with the `esphome.latter_rpc` router and subscribe to transport availability."""
        ensure_rpc_event_router(self.hass)
        self.rebind()
        if self._unsub_ent_reg is None:
            self._unsub_ent_reg = self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED,
                self._async_on_entity_registry_updated,
            )

    @callback
    def _clear_availability_subs(self) -> None:
        if self._unsub_runtime_avail is not None:
            self._unsub_runtime_avail()
            self._unsub_runtime_avail = None
        if self._unsub_avail_state is not None:
            self._unsub_avail_state()
            self._unsub_avail_state = None
        self._tracked_avail_entity_id = None

    @callback
    def _unregister_router_binding(self) -> None:
        prev_id = self._bound_esphome_device_id
        self._bound_esphome_device_id = None
        if not prev_id:
            return
        domain_data = peek_domain_data(self.hass)
        if (
            domain_data is not None
            and domain_data.rpc_receivers_by_esphome_id.get(prev_id) is self
        ):
            domain_data.rpc_receivers_by_esphome_id.pop(prev_id, None)

    @callback
    def stop(self) -> None:
        """Unregister from the RPC router and unsubscribe all availability listeners."""
        self._cancel_reconnect_timer()
        self._clear_availability_subs()
        self._unregister_router_binding()
        if self._unsub_ent_reg is not None:
            self._unsub_ent_reg()
            self._unsub_ent_reg = None
        self._was_unavailable = False

    @callback
    def _cancel_reconnect_timer(self) -> bool:
        if self._unsub_reconnect_timer is None:
            return False
        self._unsub_reconnect_timer()
        self._unsub_reconnect_timer = None
        return True

    @callback
    def _schedule_reconnect_fallback(self) -> None:
        self._cancel_reconnect_timer()
        self._unsub_reconnect_timer = async_call_later(
            self.hass, RECONNECT_DEFER_SECONDS, self._async_on_reconnect_timer
        )

    @callback
    def _async_on_reconnect_timer(self, _now: Any = None) -> None:
        self._unsub_reconnect_timer = None
        if self._was_unavailable or self.is_device_unavailable() or self.hass.is_stopping:
            return
        self.coordinator.on_transport_reconnected()

    @callback
    def _bind_availability_watchers(self, dev_id: str) -> None:
        rt_avail, rt = _esphome_runtime_entry_data(self.hass, dev_id)
        if rt_avail is not None and rt is not None:
            self._clear_availability_subs()
            self._was_unavailable = not rt_avail
            sub_fn = getattr(rt, "async_subscribe_device_updated", None)
            if callable(sub_fn):
                self._unsub_runtime_avail = sub_fn(self._on_esphome_runtime_updated)
            return

        ent_id = _find_fallback_availability_entity(self.hass, dev_id)
        if ent_id == self._tracked_avail_entity_id and self._unsub_avail_state is not None:
            return
        self._clear_availability_subs()
        self._tracked_avail_entity_id = ent_id
        if not ent_id:
            return
        self._unsub_avail_state = async_track_state_change_event(
            self.hass, [ent_id], self._async_on_avail_entity_state_change
        )
        st = self.hass.states.get(ent_id)
        self._was_unavailable = st is not None and st.state == STATE_UNAVAILABLE

    @callback
    def rebind(self) -> None:
        """Bind to the ESPHome device in the `esphome.latter_rpc` router and attach availability watchers."""
        if self.coordinator.is_ble_tag:
            self.stop()
            return
        dev_id = self.coordinator.esphome_device_id
        if dev_id != self._bound_esphome_device_id:
            self._cancel_reconnect_timer()
            self._unregister_router_binding()
            self._bound_esphome_device_id = dev_id
            if dev_id:
                domain_data = get_domain_data(self.hass)
                domain_data.rpc_receivers_by_esphome_id[dev_id] = self
                domain_data.unbound_hello_manifests.pop(dev_id, None)
        if not dev_id:
            self._clear_availability_subs()
            return
        ensure_rpc_event_router(self.hass)
        self._bind_availability_watchers(dev_id)

    @callback
    def _async_on_entity_registry_updated(
        self, event: Event[er.EventEntityRegistryUpdatedData]
    ) -> None:
        if self._unsub_runtime_avail is not None:
            return
        action = event.data.get("action")
        if action not in ("create", "update", "remove"):
            return
        ent_id = str(event.data.get("entity_id") or "")
        old_ent_id = str(event.data.get("old_entity_id") or "")
        if (
            self._tracked_avail_entity_id is None
            or ent_id == self._tracked_avail_entity_id
            or (old_ent_id and old_ent_id == self._tracked_avail_entity_id)
        ):
            self.rebind()

    @callback
    def _handle_availability_transition(self, is_available: bool) -> None:
        if not is_available:
            self._cancel_reconnect_timer()
            if not self._was_unavailable:
                self._was_unavailable = True
                _LOGGER.info(
                    "Latter device '%s' is unavailable",
                    self.coordinator.device_slug,
                )
            self.coordinator.on_transport_disconnected()
            return
        if self._was_unavailable:
            self._was_unavailable = False
            _LOGGER.info(
                "Latter device '%s' reconnected",
                self.coordinator.device_slug,
            )
            self.coordinator.async_update_listeners()
            self._schedule_reconnect_fallback()

    @callback
    def _on_esphome_runtime_updated(self) -> None:
        dev_id = self._bound_esphome_device_id or self.coordinator.esphome_device_id
        rt_avail, _rt = _esphome_runtime_entry_data(self.hass, dev_id)
        if rt_avail is not None:
            self._handle_availability_transition(rt_avail)

    @callback
    def _async_on_avail_entity_state_change(
        self, event: Event[EventStateChangedData]
    ) -> None:
        new_state = event.data.get("new_state")
        if new_state is None:
            return
        self._handle_availability_transition(new_state.state != STATE_UNAVAILABLE)

    @callback
    def handle_rpc_frame(self, raw_frame: str) -> None:
        """Ingest, deduplicate, and dispatch one `esphome.latter_rpc` payload frame."""
        decoded = self._dedup.feed(raw_frame)
        if decoded is None:
            return
        is_hello = decoded[0] == RPC_DEVICE_HELLO
        if self._was_unavailable:
            self._was_unavailable = False
            _LOGGER.info(
                "Latter device '%s' reconnected",
                self.coordinator.device_slug,
            )
            self._cancel_reconnect_timer()
            self.coordinator.async_update_listeners()
        elif is_hello and self._cancel_reconnect_timer():
            self.coordinator.async_update_listeners()
        self._dispatch_decoded(decoded)

    @callback
    def _dispatch_decoded(self, decoded: tuple[str, dict[str, object]]) -> None:
        svc_name, data = decoded
        coro = self._async_safe_dispatch(svc_name, data)
        task_name = f"latter_rpc_{self.coordinator.device_slug}_{svc_name}"
        if svc_name in ("music_browse", "area_browse", "calendar_fetch"):
            self.coordinator.replace_browse_task(svc_name, coro, task_name)
            return
        self.coordinator.create_background_task(coro, task_name)

    async def _async_safe_dispatch(
        self,
        svc_name: str,
        data: dict[str, object],
    ) -> None:
        try:
            await async_dispatch_bound_rpc(self.hass, self.coordinator, svc_name, data)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning(
                "Bound RPC '%s' from device '%s' failed: %s",
                svc_name,
                self.coordinator.device_slug,
                err,
            )


register_rpc_receiver_factory(LatterRpcReceiver)
