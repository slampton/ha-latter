"""Per-Device coordinator package (`LatterCoordinator` facade + 6 stateful collaborators)."""

from .ble_presence import CoordinatorPresence
from .core import (
    LatterCoordinator,
    esphome_runtime_entry_data,
    match_coordinator_target,
    resolve_coordinator,
)
from .domain_cache import DomainCacheStore
from .hello_prefs import CoordinatorPrefs, DeviceConfigSnapshot
from .intercom_state import IntercomSession
from .media_state import CoordinatorMedia
from .protocol_transport import CoordinatorTransport
from .runtime import LatterDeviceRuntime
from .visuals import CoordinatorVisuals

__all__ = [
    "CoordinatorMedia",
    "CoordinatorPrefs",
    "CoordinatorPresence",
    "CoordinatorTransport",
    "CoordinatorVisuals",
    "DeviceConfigSnapshot",
    "DomainCacheStore",
    "IntercomSession",
    "LatterCoordinator",
    "LatterDeviceRuntime",
    "esphome_runtime_entry_data",
    "match_coordinator_target",
    "resolve_coordinator",
]
