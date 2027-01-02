"""Multi-scanner `LatterNativeBleTracker` orchestrating Kalman RSSI scoring, signatures, and RPA matching."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
import logging
import math
import time
from typing import Any, Final

from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    entity_registry as er,
)
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util import dt as dt_util

from ..const import (
    DEFAULT_BLE_ATTENUATION,
    DEFAULT_BLE_AWAY_TIMEOUT_S,
    DEFAULT_BLE_BEACON_UUID,
    DEFAULT_BLE_MAX_RADIUS_M,
    DEFAULT_BLE_MAX_VELOCITY_MPS,
)
from ..protocol_specs import STUDIO_LIMITS
from .ble_matching import (
    build_scanner_calibration_row,
    capture_area_signature_vector,
    extract_entity_target_metadata,
    fallback_device_mac_for_entity,
    matches_eddystone_service_data,
    matches_ibeacon_payload,
    parse_explicit_non_entity_target,
)
from .ble_math import (
    BLE_ATTEN_MAX,
    BLE_ATTEN_MIN,
    BLE_AWAY_MAX_S,
    BLE_AWAY_MIN_S,
    BLE_RADIUS_MAX_M,
    BLE_RADIUS_MIN_M,
    BLE_REF_MAX_DBM,
    BLE_REF_MIN_DBM,
    BLE_VEL_MAX_MPS,
    BLE_VEL_MIN_MPS,
    CORROBORATION_BONUS_DB,
    CORROBORATION_MIN_DBM,
    CROSS_FLOOR_ATTENUATION_DB,
    RSSI_HYSTERESIS_DEADBAND_DBM,
    SILENCE_DECAY_DB_PER_S,
    SILENCE_GRACE_SECONDS,
    STALE_PROXY_SECONDS,
    TX_POWER_1M_DBM,
    WAKE_COALESCE_SECONDS,
    AreaDecision,
    ScannerObservationState,
    continuous_distance_m,
    decide_area,
    normalize_ble_area_signatures,
    normalize_ble_scanner_offsets,
    rssi_to_distance_m,
    safe_rssi_int,
    within_rssi_deadband,
)
from .ble_registry import (
    APPLE_COMPANY_ID,
    IBEACON_PREFIX,
    MATCHED_BLE_ADDRESS_TTL_SECONDS,
    SURVEY_RETENTION_SECONDS as SURVEY_RETENTION_SECONDS,
    WAKE_GAP_SECONDS,
    coerce_uint16,
    current_ble_scanners,
    extract_adv_ref_power_dbm,
    get_ble_proxy_area_ids,
    get_ble_signature_area_ids,
    int_to_mac,
    mac_to_int,
    normalize_uuid_hex,
    resolve_scanner_area_id,
)
from .ble_scoring import (
    BleFabricPort as BleFabricPort,
    _clamp_float_param as _clamp_float_param,
    discover_target_device_macs as discover_target_device_macs,
    get_active_ble_fabric as get_active_ble_fabric,
    score_signature_area as score_signature_area,
    score_signature_vector as score_signature_vector,
    update_scanner_kalman_state as update_scanner_kalman_state,
)

_LOGGER = logging.getLogger(__name__)
_UNMAPPED: Final = "__unmapped__"
_MAX_MATCHED_ADDRESSES: Final = 64
_PERSISTED_MATCHED_ADDRESSES: Final[int] = int(
    STUDIO_LIMITS["persisted_matched_ble_addresses_max"]
)
_UUID_HEX_LEN: Final = 32
_IBEACON_MIN_BYTES: Final = 20
_MIN_REF_DBM: Final[float] = float(BLE_REF_MIN_DBM)
_MAX_REF_DBM: Final[float] = float(BLE_REF_MAX_DBM)
_MIN_ATTENUATION: Final[float] = float(BLE_ATTEN_MIN)
_MAX_ATTENUATION: Final[float] = float(BLE_ATTEN_MAX)
_MIN_RADIUS_M: Final[float] = float(BLE_RADIUS_MIN_M)
_MAX_RADIUS_M: Final[float] = float(BLE_RADIUS_MAX_M)
_MIN_VELOCITY_MPS: Final[float] = float(BLE_VEL_MIN_MPS)
_MAX_VELOCITY_MPS: Final[float] = float(BLE_VEL_MAX_MPS)
_MIN_AWAY_TIMEOUT_S: Final[float] = float(BLE_AWAY_MIN_S)
_MAX_AWAY_TIMEOUT_S: Final[float] = float(BLE_AWAY_MAX_S)
_RECENT_WAKE_PACKET_S: Final = 6.0
_SCORE_ROUND_DIGITS: Final = 6
_MISSING_RSSI_SENTINEL: Final = -999
_MIN_VALID_RSSI_DBM: Final = -100
_MAX_FUTURE_SKEW_S: Final = 60.0
_POLL_DEDUPE_EPS_S: Final = 1e-4
_ADV_DEDUPE_EPS_S: Final = 1e-6
_EARLY_MAC_DISCOVERY_PKTS: Final = 3
_MIN_CORROBORATED_SCANNERS: Final = 2


class LatterNativeBleTracker:
    """Multi-scanner BLE spatial positioning tracker with Kalman filter, vector Area signatures, and RPA matching."""

    def __init__(
        self,
        hass: HomeAssistant,
        beacon_uuid: str,
        device_slug: str,
        on_area_detected: Callable[[str, str], None],
        scanner_offsets: Mapping[str, float] | None = None,
        area_signatures: Mapping[str, Mapping[str, Any]] | None = None,
        ref_power_dbm: float | str | None = None,
        attenuation: float = DEFAULT_BLE_ATTENUATION,
        max_radius_m: float = DEFAULT_BLE_MAX_RADIUS_M,
        max_velocity_mps: float = DEFAULT_BLE_MAX_VELOCITY_MPS,
        away_timeout_s: float = float(DEFAULT_BLE_AWAY_TIMEOUT_S),
        target_address: str = "",
        esphome_device_id: str | None = None,
        manifest_beacon: dict[str, Any] | None = None,
        should_hold_during_ble_sleep: Callable[[], bool] | None = None,
        initial_matched_addresses: Iterable[str] | None = None,
        on_address_matched: Callable[[str], None] | None = None,
        subentry_id: str = "",
        expected_major: int | None = None,
        expected_minor: int | None = None,
    ) -> None:
        """Initialize the native BLE spatial positioning tracker."""
        self.hass = hass
        self.subentry_id = str(subentry_id or "").strip()
        self.beacon_uuid = str(beacon_uuid or "").strip()
        self._target_uuid_hex = normalize_uuid_hex(beacon_uuid)
        self.expected_major: int | None = coerce_uint16(expected_major)
        self.expected_minor: int | None = coerce_uint16(expected_minor)
        self._explicit_major: int | None = None
        self._explicit_minor: int | None = None
        self._target_eddystone_namespace_hex = ""
        self._target_address = str(target_address or "").strip()
        self.target_address = self._target_address
        self._raw_slug = device_slug
        self._esphome_device_id = esphome_device_id
        self._manifest_beacon: dict[str, Any] = (
            dict(manifest_beacon) if isinstance(manifest_beacon, dict) else {}
        )
        self._should_hold_during_ble_sleep = should_hold_during_ble_sleep
        self._on_address_matched = on_address_matched
        self._on_area_detected = on_area_detected
        self._init_runtime_and_rf_state(initial_matched_addresses)
        self.configure_spatial_engine(
            scanner_offsets=scanner_offsets,
            area_signatures=area_signatures,
            ref_power_dbm=ref_power_dbm,
            attenuation=attenuation,
            max_radius_m=max_radius_m,
            max_velocity_mps=max_velocity_mps,
            away_timeout_s=away_timeout_s,
            re_evaluate=False,
        )
        self._seed_explicit_target_address(sync_fabric=False)

    def _init_runtime_and_rf_state(self, initial_matched_addresses: Iterable[str] | None) -> None:
        now_init = time.monotonic()
        self._scanner_offsets: dict[str, float] = {}
        self._area_signatures: dict[str, dict[str, Any]] = {}
        self._configured_ref_power_dbm: float | None = None
        self._entity_ref_power_dbm: float | None = None
        self.detected_ref_power_dbm: float | None = None
        self._attenuation: float = float(DEFAULT_BLE_ATTENUATION)
        self._max_radius_m: float = float(DEFAULT_BLE_MAX_RADIUS_M)
        self._max_velocity_mps: float = float(DEFAULT_BLE_MAX_VELOCITY_MPS)
        self._away_timeout_s: float = float(DEFAULT_BLE_AWAY_TIMEOUT_S)
        self._scanner_states: dict[str, ScannerObservationState] = {}
        self._unmapped_rssi: dict[str, tuple[int, float]] = {}
        self._scanner_area_cache: dict[str, str] = {}
        self._scanner_name_cache: dict[str, tuple[int, str]] = {}
        self._last_adv_ts_by_scanner: dict[str, float] = {}
        self._target_mac_ints: set[int] = set()
        self._dynamic_target_mac_int: int | None = None
        self._dynamic_target_mac_str: str = ""
        self._last_mac_discovery_mono: float = 0.0
        self._matched_ble_addresses: dict[str, float] = {}
        if not ("." in self._target_address and not self._esphome_device_id):
            for raw_addr in initial_matched_addresses or ():
                norm_init = str(raw_addr or "").strip().upper()
                if mac_to_int(norm_init) is not None and len(self._matched_ble_addresses) < _MAX_MATCHED_ADDRESSES:
                    self._matched_ble_addresses[norm_init] = now_init
        self.current_area_id: str | None = None
        self._awaiting_fresh_wake_lock: bool = False
        self._wake_coalesce_until: float = 0.0
        self._unsub_wake_coalesce: Callable[[], None] | None = None
        self._unsub_target_entity: Callable[[], None] | None = None
        self.closest_scanner: str = ""
        self.match_method: str = ""
        self.packets_seen: int = 0
        self.last_packet_monotonic: float = 0.0
        self.last_seen_iso: str = ""
        self.area_last_seen_iso: str = ""
        self._started_monotonic: float = now_init
        self._ble_wake_monotonic: float = 0.0
        self._last_switch_monotonic: float = 0.0
        self.is_away: bool = False
        self.winning_rssi: int | None = None
        self.winning_raw_rssi: int | None = None
        self.winning_distance_m: float | None = None

    @property
    def last_switch_monotonic(self) -> float:
        """Return monotonic timestamp of the most recent confirmed Area transition."""
        return self._last_switch_monotonic

    @property
    def raw_slug(self) -> str:
        """Return the normalized `device_slug` owned by this tracker."""
        return self._raw_slug

    @property
    def wants_eddystone_matcher(self) -> bool:
        """Return True when this tracker needs the Eddystone-UID service-data matcher."""
        if self._target_eddystone_namespace_hex:
            return True
        t_low = self._target_address.lower()
        if t_low.startswith("eddystone:"):
            return True
        return bool(
            not self._esphome_device_id
            and self._target_uuid_hex
            and "." not in t_low
            and "-" not in t_low
            and not t_low.startswith(("ibeacon:", "bthome:"))
            and self._explicit_major is None
            and self._explicit_minor is None
        )

    @property
    def effective_ref_power_dbm(self) -> float:
        """Return configured 1 m reference power, entity TX power, advertisement power, or `-59.0` dBm."""
        for candidate in (self._configured_ref_power_dbm, self._entity_ref_power_dbm, self.detected_ref_power_dbm):
            if candidate is not None:
                return float(candidate)
        return TX_POWER_1M_DBM

    @property
    def matched_ble_addresses(self) -> list[str]:
        """Return up to 8 most-recently matched BLE addresses for runtime persistence."""
        return sorted(
            self._matched_ble_addresses,
            key=lambda k: self._matched_ble_addresses[k],
            reverse=True,
        )[:_PERSISTED_MATCHED_ADDRESSES]

    @property
    def target_macs_formatted(self) -> list[str]:
        """Return candidate Wi-Fi/BLE MAC addresses for the target ESPHome device or dynamic RPA."""
        macs = {int_to_mac(m) for m in self._target_mac_ints}
        if self._dynamic_target_mac_int is not None:
            macs.add(int_to_mac(self._dynamic_target_mac_int))
        return sorted(macs)

    def owns_bound_mac_int(self, mac_int: int | None) -> bool:
        """Return True if `mac_int` matches this tracker's bound static or dynamic target MAC."""
        if mac_int is None:
            return False
        return (
            mac_int == self._dynamic_target_mac_int
            or mac_int in self._target_mac_ints
        )

    @property
    def target_uuid_hex(self) -> str:
        """Normalized lowercase 32-hex iBeacon/Eddystone target UUID."""
        return self._target_uuid_hex

    @property
    def manifest_uuid_hex(self) -> str:
        """Normalized lowercase 32-hex pre-sync hardware manifest iBeacon UUID (if reported)."""
        raw_u = str(self._manifest_beacon.get("uuid") or "").strip()
        norm_u = normalize_uuid_hex(raw_u) if raw_u else ""
        return norm_u if len(norm_u) == _UUID_HEX_LEN else ""

    @property
    def presync_uuid_hexes(self) -> tuple[str, ...]:
        """Return candidate 32-hex iBeacon UUIDs advertised before `latter_set_beacon_uuid` sync completes."""
        return tuple(dict.fromkeys(u for u, _maj, _min in self._presync_manifest_tuples()))

    @property
    def target_eddystone_namespace_hex(self) -> str:
        """Normalized lowercase 20-hex Eddystone-UID namespace."""
        return self._target_eddystone_namespace_hex

    def indexed_mac_ints(self) -> set[int]:
        """Return all static, dynamic, and matched MAC integers for O(1) fabric indexing."""
        mac_ints: set[int] = set(self._target_mac_ints)
        if self._dynamic_target_mac_int is not None:
            mac_ints.add(self._dynamic_target_mac_int)
        for matched_addr in self._matched_ble_addresses:
            if (m_int := mac_to_int(matched_addr)) is not None:
                mac_ints.add(m_int)
        return mac_ints

    def _get_scanner_offset(self, scanner_source: str) -> float:
        return float(self._scanner_offsets.get(scanner_source.strip().upper(), 0.0))

    @callback
    def record_matched_ble_address(
        self, addr: str, *, seed_scanners: bool = True
    ) -> None:
        """Record a matched BLE address with monotonic timestamp, bounded to 64 entries."""
        norm = str(addr or "").strip().upper()
        if not norm:
            return
        if (
            "." in self._target_address
            and not self._esphome_device_id
            and self._dynamic_target_mac_str
            and norm != self._dynamic_target_mac_str
        ):
            return
        is_new = norm not in self._matched_ble_addresses
        now_mono = time.monotonic()
        self._matched_ble_addresses[norm] = now_mono
        evicted = (
            self._prune_expired_matched_ble_addresses(now_mono)
            if (is_new or len(self._matched_ble_addresses) > _MAX_MATCHED_ADDRESSES)
            else False
        )
        if len(self._matched_ble_addresses) > _MAX_MATCHED_ADDRESSES:
            oldest = min(
                self._matched_ble_addresses,
                key=lambda k: self._matched_ble_addresses[k],
            )
            self._matched_ble_addresses.pop(oldest, None)
            evicted = True
        if is_new and self._on_address_matched is not None:
            self._on_address_matched(norm)
        if is_new or evicted:
            fabric = get_active_ble_fabric(self.hass)
            if fabric is not None:
                fabric.sync_tracker_addresses()
                if is_new and seed_scanners and fabric.has_tracker(self):
                    fabric.seed_tracker_from_scanners_once(self, only_address=norm)

    @callback
    def _prune_expired_matched_ble_addresses(self, now_mono: float) -> bool:
        """Evict expired rotating BLE addresses (RPAs) after TTL while keeping static/bound/coprocessor MACs."""
        if not self._matched_ble_addresses:
            return False
        newest_addr = (
            max(self._matched_ble_addresses, key=lambda k: self._matched_ble_addresses[k])
            if self._esphome_device_id
            else ""
        )
        evicted = False
        for addr, ts in list(self._matched_ble_addresses.items()):
            if (now_mono - ts) <= MATCHED_BLE_ADDRESS_TTL_SECONDS:
                continue
            if self._dynamic_target_mac_str and addr == self._dynamic_target_mac_str:
                continue
            if newest_addr and addr == newest_addr:
                continue
            addr_int = mac_to_int(addr)
            if addr_int is not None and addr_int in self._target_mac_ints:
                continue
            self._matched_ble_addresses.pop(addr, None)
            evicted = True
        return evicted

    @callback
    def _apply_dynamic_entity_mac(
        self, raw_mac: str, *, sync_fabric: bool = True
    ) -> None:
        """Update `_dynamic_target_mac_int` and evict rotated RPAs in `O(1)`."""
        c_int = mac_to_int(raw_mac)
        if c_int is None:
            return
        formatted = int_to_mac(c_int)
        prev_str = self._dynamic_target_mac_str
        changed = (
            self._dynamic_target_mac_int != c_int
            or formatted not in self._matched_ble_addresses
        )
        self._dynamic_target_mac_int = c_int
        self._dynamic_target_mac_str = formatted
        if prev_str and prev_str != formatted:
            self._matched_ble_addresses.pop(prev_str, None)
        if not self._esphome_device_id:
            for stale_k in list(self._matched_ble_addresses):
                if stale_k != formatted:
                    self._matched_ble_addresses.pop(stale_k, None)
        self._matched_ble_addresses[formatted] = time.monotonic()
        if changed and self._on_address_matched is not None:
            self._on_address_matched(formatted)
        if sync_fabric and changed:
            fabric = get_active_ble_fabric(self.hass)
            if fabric is not None and fabric.has_tracker(self):
                fabric.sync_tracker_addresses()
                fabric.seed_tracker_from_scanners_once(self)

    @callback
    def _async_on_target_entity_state_change(
        self, event: Event[EventStateChangedData]
    ) -> None:
        """React immediately when a tracked `private_ble_device`, `mobile_app`, or `ibeacon` entity updates."""
        if event.data.get("new_state") is None:
            return
        self._seed_explicit_target_address(sync_fabric=True)

    def _extract_entity_target_metadata(
        self, st: Any, ent_entry: er.RegistryEntry | None
    ) -> tuple[str, tuple[str, int | None, int | None] | None]:
        cur_mac, parsed_ib, ent_ref = extract_entity_target_metadata(
            self.hass, st, ent_entry
        )
        if ent_ref is not None:
            self._entity_ref_power_dbm = ent_ref
            self.detected_ref_power_dbm = ent_ref
        return cur_mac, parsed_ib

    def _fallback_device_mac_for_entity(
        self, ent_entry: er.RegistryEntry | None
    ) -> str:
        return fallback_device_mac_for_entity(self.hass, ent_entry)

    @callback
    def _seed_entity_target_address(
        self, t_addr: str, *, sync_fabric: bool
    ) -> None:
        st = self.hass.states.get(t_addr)
        ent_entry = er.async_get(self.hass).async_get(t_addr)
        prev_ib = (self._target_uuid_hex, self._explicit_major, self._explicit_minor)
        prev_ent_ref = self._entity_ref_power_dbm
        cur_mac, parsed_ib = self._extract_entity_target_metadata(st, ent_entry)
        if parsed_ib is not None:
            self._target_uuid_hex, self._explicit_major, self._explicit_minor = parsed_ib

        is_beacon_entity = parsed_ib is not None or (
            ent_entry is not None and ent_entry.platform in ("mobile_app", "ibeacon")
        )
        if not cur_mac and not is_beacon_entity:
            cur_mac = self._fallback_device_mac_for_entity(ent_entry)

        if cur_mac:
            self._apply_dynamic_entity_mac(cur_mac, sync_fabric=sync_fabric)
        elif (
            not self._esphome_device_id
            and (self._target_uuid_hex, self._explicit_major, self._explicit_minor) != prev_ib
        ):
            self._matched_ble_addresses.clear()
            if sync_fabric:
                fabric = get_active_ble_fabric(self.hass)
                if fabric is not None and fabric.has_tracker(self):
                    fabric.sync_tracker_addresses()
                    fabric.seed_tracker_from_scanners_once(self)
        if (
            sync_fabric
            and self._entity_ref_power_dbm != prev_ent_ref
            and self._scanner_states
        ):
            self._evaluate_best_area(time.monotonic())

    @callback
    def _seed_explicit_target_address(self, *, sync_fabric: bool = True) -> None:
        """Seed MAC, iBeacon/Eddystone UID, Companion App UUID-Major-Minor, or dynamic RPA."""
        t_addr = self._target_address
        if not t_addr:
            return
        m_int = mac_to_int(t_addr)
        if m_int is not None:
            self._target_mac_ints.add(m_int)
            self.record_matched_ble_address(int_to_mac(m_int), seed_scanners=sync_fabric)
            return
        if "." in t_addr:
            self._seed_entity_target_address(t_addr, sync_fabric=sync_fabric)
            return

        uuid_hex, major, minor, eddy_ns = parse_explicit_non_entity_target(t_addr)
        if uuid_hex is not None:
            self._target_uuid_hex = uuid_hex
            if major is not None or minor is not None:
                self._explicit_major, self._explicit_minor = major, minor
        elif eddy_ns is not None:
            self._target_eddystone_namespace_hex = eddy_ns

    @callback
    def update_manifest_beacon(self, beacon: dict[str, Any] | None) -> None:
        """Update cached hardware manifest beacon metadata (`uuid`, `major`, `minor`, `ref_power`)."""
        if not isinstance(beacon, dict):
            return
        prev_beacon = dict(self._manifest_beacon)
        prev_uuid = self._target_uuid_hex
        self._manifest_beacon = dict(beacon)
        for p_key in ("ref_power", "tx_power_1m", "measured_power"):
            raw_rp = beacon.get(p_key)
            if (
                isinstance(raw_rp, (int, float))
                and not isinstance(raw_rp, bool)
                and _MIN_REF_DBM <= float(raw_rp) <= _MAX_REF_DBM
            ):
                self.detected_ref_power_dbm = float(raw_rp)
                break
        norm_u = normalize_uuid_hex(str(beacon.get("uuid") or "").strip())
        default_u = normalize_uuid_hex(DEFAULT_BLE_BEACON_UUID)
        hub_assigned_beacon = (
            self.expected_major is not None or self.expected_minor is not None
        )
        if (
            len(norm_u) == _UUID_HEX_LEN
            and not self._target_address
            and (
                not self._target_uuid_hex
                or (
                    not hub_assigned_beacon
                    and self._target_uuid_hex == default_u
                    and norm_u != default_u
                )
            )
        ):
            self._target_uuid_hex = norm_u
        if (
            self._manifest_beacon != prev_beacon
            or self._target_uuid_hex != prev_uuid
            or not self._matched_ble_addresses
        ):
            fabric = get_active_ble_fabric(self.hass)
            if fabric is not None and fabric.has_tracker(self):
                if (
                    self._target_uuid_hex != prev_uuid
                    or self._manifest_beacon != prev_beacon
                ):
                    fabric.sync_tracker_addresses()
                fabric.seed_tracker_from_scanners_once(self)

    def _resolve_beacon_major_minor(self) -> tuple[int | None, int | None]:
        """Return expected iBeacon `(major, minor)` IDs from explicit target, hub assignment, or manifest."""
        if self._explicit_major is not None or self._explicit_minor is not None:
            return self._explicit_major, self._explicit_minor
        if self.expected_major is not None or self.expected_minor is not None:
            return self.expected_major, self.expected_minor
        beacon_cfg = self._manifest_beacon
        major_val = coerce_uint16(beacon_cfg.get("major")) if isinstance(beacon_cfg, dict) else None
        minor_val = coerce_uint16(beacon_cfg.get("minor")) if isinstance(beacon_cfg, dict) else None
        return major_val, minor_val

    def _presync_manifest_tuples(self) -> tuple[tuple[str, int, int], ...]:
        if not isinstance(self._manifest_beacon, dict) or not self._manifest_beacon:
            return ()
        m_major = coerce_uint16(self._manifest_beacon.get("major"))
        m_minor = coerce_uint16(self._manifest_beacon.get("minor"))
        if m_major is None or m_minor is None:
            return ()
        if self.manifest_uuid_hex:
            return ((self.manifest_uuid_hex, m_major, m_minor),)
        uuids: list[str] = []
        if len(self._target_uuid_hex) == _UUID_HEX_LEN:
            uuids.append(self._target_uuid_hex)
        default_u = normalize_uuid_hex(DEFAULT_BLE_BEACON_UUID)
        if default_u not in uuids:
            uuids.append(default_u)
        return tuple((u, m_major, m_minor) for u in uuids)

    def _is_presync_manifest_unambiguous(
        self, candidate: tuple[str, int, int]
    ) -> bool:
        fabric = get_active_ble_fabric(self.hass)
        if fabric is None:
            return True
        for other in getattr(fabric, "_trackers", ()):
            if other is self:
                continue
            other_fn = getattr(other, "_presync_manifest_tuples", None)
            if callable(other_fn) and candidate in other_fn():
                return False
        return True

    def _matches_ibeacon_payload(self, apple_bytes: bytes) -> bool:
        expected_major, expected_minor = self._resolve_beacon_major_minor()
        if matches_ibeacon_payload(
            apple_bytes,
            target_uuid_hex=self._target_uuid_hex,
            explicit_major=self._explicit_major,
            explicit_minor=self._explicit_minor,
            expected_major=expected_major,
            expected_minor=expected_minor,
            has_esphome_device_id=bool(self._esphome_device_id),
        ):
            return True
        if (
            self._explicit_major is None
            and self._explicit_minor is None
            and (self.expected_major is not None or self.expected_minor is not None)
        ):
            target_triple = (self._target_uuid_hex, expected_major, expected_minor)
            for presync in self._presync_manifest_tuples():
                if presync == target_triple or not self._is_presync_manifest_unambiguous(
                    presync
                ):
                    continue
                m_uuid, m_major, m_minor = presync
                if matches_ibeacon_payload(
                    apple_bytes,
                    target_uuid_hex=m_uuid,
                    explicit_major=None,
                    explicit_minor=None,
                    expected_major=m_major,
                    expected_minor=m_minor,
                    has_esphome_device_id=bool(self._esphome_device_id),
                ):
                    return True
        return False

    def _matches_eddystone_service_data(
        self, service_data: Mapping[str, bytes]
    ) -> bool:
        return matches_eddystone_service_data(
            service_data,
            target_uuid_hex=self._target_uuid_hex,
            target_eddystone_namespace_hex=self._target_eddystone_namespace_hex,
        )

    def matches_raw_adv(
        self,
        address: str,
        mfg_data: Mapping[int, bytes],
        service_data: Mapping[str, bytes] | None = None,
        *,
        allow_ibeacon_fallback: bool = True,
        ambiguous_bound_mac: bool = False,
    ) -> bool:
        """Return True if advertisement matches static/dynamic MAC, framed iBeacon, or Eddystone-UID."""
        norm_addr = str(address or "").strip().upper()
        adv_int = mac_to_int(norm_addr) if norm_addr else None

        apple_bytes = mfg_data.get(APPLE_COMPANY_ID)
        has_ibeacon_frame = bool(
            apple_bytes
            and len(apple_bytes) >= _IBEACON_MIN_BYTES
            and apple_bytes[:2] == IBEACON_PREFIX
        )

        if self.owns_bound_mac_int(adv_int):
            if (
                ambiguous_bound_mac
                and has_ibeacon_frame
                and apple_bytes is not None
                and self._target_uuid_hex
            ):
                return self._matches_ibeacon_payload(apple_bytes)
            return True
        if not allow_ibeacon_fallback:
            return False

        if (
            norm_addr
            and norm_addr in self._matched_ble_addresses
            and not self._target_uuid_hex
            and not self._target_eddystone_namespace_hex
        ):
            return True

        if (
            has_ibeacon_frame
            and apple_bytes is not None
            and self._target_uuid_hex
            and self._matches_ibeacon_payload(apple_bytes)
        ):
            return True

        return bool(service_data and self._matches_eddystone_service_data(service_data))

    def _matches_target_device(
        self,
        service_info: object,
        *,
        allow_ibeacon_fallback: bool = True,
        ambiguous_bound_mac: bool = False,
    ) -> bool:
        """Return True if a `BluetoothServiceInfoBleak` object matches this tracker and extract ref power."""
        mfg_data: Mapping[int, bytes] = getattr(
            service_info, "manufacturer_data", {}
        ) or {}
        service_data: Mapping[str, bytes] = getattr(
            service_info, "service_data", {}
        ) or {}
        adv_address = str(getattr(service_info, "address", "") or "")
        matched = self.matches_raw_adv(
            adv_address,
            mfg_data,
            service_data,
            allow_ibeacon_fallback=allow_ibeacon_fallback,
            ambiguous_bound_mac=ambiguous_bound_mac,
        )
        if matched:
            if adv_address:
                self.record_matched_ble_address(adv_address)
            detected = extract_adv_ref_power_dbm(service_info, mfg_data, service_data)
            if detected is not None:
                self.detected_ref_power_dbm = detected
        return matched

    @callback
    def invalidate_scanner_cache(self) -> None:
        """Clear per-tracker scanner-to-Area cache and refresh bound ESPHome MACs."""
        self._scanner_area_cache.clear()
        if self._esphome_device_id:
            self._target_mac_ints = discover_target_device_macs(self.hass, self._esphome_device_id)

    @callback
    def maybe_discover_bound_macs(self, now_mono: float, interval_s: float) -> bool:
        """Retry bound ESPHome MAC discovery periodically until populated."""
        if (
            self._target_mac_ints
            or not self._esphome_device_id
            or (now_mono - self._last_mac_discovery_mono) < interval_s
        ):
            return False
        self._last_mac_discovery_mono = now_mono
        self._target_mac_ints = discover_target_device_macs(self.hass, self._esphome_device_id)
        return bool(self._target_mac_ints)

    @callback
    def configure_spatial_engine(
        self,
        *,
        scanner_offsets: Mapping[str, float] | None = None,
        area_signatures: Mapping[str, Mapping[str, Any]] | None = None,
        ref_power_dbm: float | str | None = None,
        attenuation: float = DEFAULT_BLE_ATTENUATION,
        max_radius_m: float = DEFAULT_BLE_MAX_RADIUS_M,
        max_velocity_mps: float = DEFAULT_BLE_MAX_VELOCITY_MPS,
        away_timeout_s: float = float(DEFAULT_BLE_AWAY_TIMEOUT_S),
        re_evaluate: bool = True,
    ) -> None:
        """Update per-scanner offsets, vector signatures, reference power, and System RF parameters live."""
        if scanner_offsets is not None:
            self._scanner_offsets = normalize_ble_scanner_offsets(scanner_offsets)
        if area_signatures is not None:
            self._area_signatures = normalize_ble_area_signatures(area_signatures)

        self._configured_ref_power_dbm = None
        if ref_power_dbm is not None and ref_power_dbm != "" and not isinstance(ref_power_dbm, bool):
            try:
                parsed_ref = float(ref_power_dbm)
                if math.isfinite(parsed_ref):
                    self._configured_ref_power_dbm = max(_MIN_REF_DBM, min(_MAX_REF_DBM, parsed_ref))
            except (TypeError, ValueError):
                pass

        for param, val in (
            ("_attenuation", (attenuation, _MIN_ATTENUATION, _MAX_ATTENUATION, float(DEFAULT_BLE_ATTENUATION))),
            ("_max_radius_m", (max_radius_m, _MIN_RADIUS_M, _MAX_RADIUS_M, float(DEFAULT_BLE_MAX_RADIUS_M))),
            ("_max_velocity_mps", (max_velocity_mps, _MIN_VELOCITY_MPS, _MAX_VELOCITY_MPS, float(DEFAULT_BLE_MAX_VELOCITY_MPS))),
            ("_away_timeout_s", (away_timeout_s, _MIN_AWAY_TIMEOUT_S, _MAX_AWAY_TIMEOUT_S, float(DEFAULT_BLE_AWAY_TIMEOUT_S))),
        ):
            setattr(self, param, _clamp_float_param(*val))
        if re_evaluate and self._scanner_states:
            self._evaluate_best_area(time.monotonic())

    @callback
    def _cancel_wake_coalesce_timer(self) -> None:
        if self._unsub_wake_coalesce is not None:
            self._unsub_wake_coalesce()
            self._unsub_wake_coalesce = None

    @callback
    def _async_on_wake_coalesce_timer(self, _now: Any = None) -> None:
        self._unsub_wake_coalesce = None
        self._wake_coalesce_until = 0.0
        self._evaluate_best_area(max(time.monotonic(), self.last_packet_monotonic))

    @property
    def awaiting_fresh_wake_lock(self) -> bool:
        """Return True while waiting for the first post-wake BLE Area fix."""
        return self._awaiting_fresh_wake_lock

    def _area_has_registered_scanner(self, area_id: str | None) -> bool:
        return bool(
            area_id
            and (
                area_id in get_ble_proxy_area_ids(self.hass)
                or area_id in get_ble_signature_area_ids(self.hass)
            )
        )

    @callback
    def check_away_timeout(self, now_mono: float) -> None:
        """Transition tracker to Away if no BLE packet arrived within `_away_timeout_s`."""
        fabric = get_active_ble_fabric(self.hass)
        if self._prune_expired_matched_ble_addresses(now_mono) and fabric is not None:
            fabric.sync_tracker_addresses()
        prune_cutoff = 2.0 * SURVEY_RETENTION_SECONDS
        for stale_src in [
            src
            for src, st in self._scanner_states.items()
            if (now_mono - st.last_obs_time) > prune_cutoff
        ]:
            self._scanner_states.pop(stale_src, None)
            self._last_adv_ts_by_scanner.pop(stale_src, None)
            self._scanner_area_cache.pop(stale_src, None)
        for stale_unmapped in [
            src
            for src, (_rssi, ts) in self._unmapped_rssi.items()
            if (now_mono - ts) > prune_cutoff
        ]:
            self._unmapped_rssi.pop(stale_unmapped, None)
        ref_mono = max(
            self.last_packet_monotonic if self.last_packet_monotonic > 0.0 else self._started_monotonic,
            self._ble_wake_monotonic,
        )
        if self.is_away or ref_mono <= 0.0 or (now_mono - ref_mono) < self._away_timeout_s:
            return
        if self._should_hold_during_ble_sleep is not None and self._should_hold_during_ble_sleep():
            return
        self._cancel_wake_coalesce_timer()
        self.is_away = True
        self.current_area_id = None
        self.closest_scanner = ""
        self.match_method = ""
        self._awaiting_fresh_wake_lock = False
        self.winning_rssi = None
        self.winning_raw_rssi = None
        self.winning_distance_m = None
        self._on_area_detected("away", "")
        if fabric is not None:
            fabric.notify_occupancy_listeners()

    @callback
    def note_ble_radio_active(self, now_mono: float | None = None) -> None:
        """Grant a fresh away-timeout window and re-seed scanner addresses when BLE resumes."""
        self._ble_wake_monotonic = now_mono if now_mono is not None else time.monotonic()
        was_away = self.is_away
        self.is_away = False
        if (fabric := get_active_ble_fabric(self.hass)) is not None:
            if not self._matched_ble_addresses:
                fabric.seed_tracker_from_scanners_once(self)
            fabric.sync_tracker_addresses()
            if was_away:
                fabric.notify_occupancy_listeners()

    @callback
    def reset_for_device_wake(self) -> None:
        """Clear stale RSSI history on wake while preserving sticky `current_area_id` until fresh BLE lock."""
        now = time.monotonic()
        self._ble_wake_monotonic = now
        was_away = self.is_away
        self.is_away = False
        fabric = get_active_ble_fabric(self.hass)
        if self.last_packet_monotonic > 0.0 and (now - self.last_packet_monotonic) < _RECENT_WAKE_PACKET_S:
            if was_away and fabric is not None:
                fabric.notify_occupancy_listeners()
            return
        self._cancel_wake_coalesce_timer()
        self._scanner_states.clear()
        self._unmapped_rssi.clear()
        self._scanner_area_cache.clear()
        self._last_adv_ts_by_scanner.clear()
        self._awaiting_fresh_wake_lock = True
        self._wake_coalesce_until = now + WAKE_COALESCE_SECONDS if self.current_area_id else 0.0
        self._last_switch_monotonic = 0.0
        if self._esphome_device_id:
            self._target_mac_ints = discover_target_device_macs(self.hass, self._esphome_device_id)
        self._seed_explicit_target_address(sync_fabric=False)
        if fabric is not None:
            if not self._matched_ble_addresses:
                fabric.seed_tracker_from_scanners_once(self)
            fabric.sync_tracker_addresses()
            if was_away:
                fabric.notify_occupancy_listeners()

    @callback
    def async_start(self) -> None:
        """Register this tracker with `LatterBleFabric` and bind dynamic RPA state listener."""
        self.async_stop()
        self._started_monotonic = time.monotonic()
        if self._esphome_device_id:
            self._target_mac_ints = discover_target_device_macs(self.hass, self._esphome_device_id)
        self._seed_explicit_target_address(sync_fabric=False)
        if "." in self._target_address:
            self._unsub_target_entity = async_track_state_change_event(
                self.hass, [self._target_address], self._async_on_target_entity_state_change
            )
        if (fabric := get_active_ble_fabric(self.hass, create=True)) is not None:
            fabric.register_tracker(self)
        _LOGGER.debug(
            "Latter Native BLE Area Tracker registered with shared BLE Fabric (device=%s, UUID=%s, macs=%s)",
            self._raw_slug,
            self._target_uuid_hex,
            self.target_macs_formatted,
        )

    @callback
    def async_stop(self) -> None:
        """Unregister this tracker from `LatterBleFabric` and cancel all timers/listeners."""
        self._cancel_wake_coalesce_timer()
        if self._unsub_target_entity is not None:
            self._unsub_target_entity()
            self._unsub_target_entity = None
        if (fabric := get_active_ble_fabric(self.hass)) is not None:
            fabric.unregister_tracker(self)
        self._scanner_states.clear()
        self._unmapped_rssi.clear()
        self._scanner_area_cache.clear()
        self._scanner_name_cache.clear()
        self._last_adv_ts_by_scanner.clear()

    def filtered_distance_for_scanner(
        self, scanner_source: str, now: float | None = None
    ) -> float | None:
        """Return continuous Kalman-filtered distance (m) to `scanner_source` (or panel Wi-Fi STA MAC), else `None`."""
        norm_src = str(scanner_source or "").strip().upper()
        if not norm_src or self.is_away:
            return None
        eval_now = time.monotonic() if now is None else float(now)
        st = self._scanner_states.get(norm_src)
        if st is None and (target_int := mac_to_int(norm_src)) is not None:
            for cand_src, cand_st in self._scanner_states.items():
                cand_int = mac_to_int(cand_src)
                if cand_int is not None and (cand_int - target_int) in (0, 1, 2):
                    st = cand_st
                    break
        if st is None or st.packet_count <= 0:
            return None
        age_s = max(0.0, eval_now - st.last_obs_time)
        if age_s > STALE_PROXY_SECONDS:
            return None
        ref_shift = self.effective_ref_power_dbm - TX_POWER_1M_DBM
        norm_dbm = (
            st.x_dbm
            + self._get_scanner_offset(st.source)
            - ref_shift
            - SILENCE_DECAY_DB_PER_S * max(0.0, age_s - SILENCE_GRACE_SECONDS)
        )
        return continuous_distance_m(norm_dbm, self._attenuation)

    def _build_scanner_calibration_row(
        self, src: str, now: float, registered_names: Mapping[str, str], area_reg: ar.AreaRegistry
    ) -> dict[str, Any]:
        return build_scanner_calibration_row(self, src, now, registered_names, area_reg)

    def get_scanner_calibration_telemetry(self) -> list[dict[str, Any]]:
        """Return per-scanner BLE calibration and site survey telemetry in canonical meters."""
        area_reg = ar.async_get(self.hass)
        now = time.monotonic()
        registered_names = {
            raw_src.upper(): str(getattr(sc, "name", "") or raw_src).strip()
            for sc in current_ble_scanners(self.hass)
            if (raw_src := str(getattr(sc, "source", "") or "").strip())
        }
        all_sources = (
            set(registered_names)
            | set(self._scanner_states)
            | set(self._unmapped_rssi)
            | set(self._scanner_offsets)
        )
        rows = [
            self._build_scanner_calibration_row(src, now, registered_names, area_reg)
            for src in all_sources
            if src
        ]
        rows.sort(
            key=lambda r: (
                r["effective_rssi"] is None,
                -(r["effective_rssi"] if r["effective_rssi"] is not None else _MISSING_RSSI_SENTINEL),
                (r["area_name"] or "~").lower(),
                r["scanner_name"].lower(),
            )
        )
        return rows

    def capture_area_signature(self) -> dict[str, dict[str, float | int]]:
        """Capture normalized 1 m-equivalent multi-scanner RSSI vector across recent scanners (`<= 15 s`)."""
        return capture_area_signature_vector(self, time.monotonic())

    @callback
    def async_on_ble_advertisement(
        self,
        service_info: object,
        _change: object,
        *,
        allow_ibeacon_fallback: bool = True,
        ambiguous_bound_mac: bool = False,
    ) -> None:
        """Process incoming BLE advertisement callback from an ESPHome BLE proxy."""
        rssi_int = safe_rssi_int(getattr(service_info, "rssi", None))
        source = str(getattr(service_info, "source", "") or "")
        if rssi_int is None or not source or rssi_int <= _MIN_VALID_RSSI_DBM:
            return
        adv_ts = getattr(service_info, "time", None)
        now_mono = time.monotonic()
        obs_mono = float(adv_ts) if adv_ts is not None else now_mono
        if adv_ts is not None and (now_mono - obs_mono) > SURVEY_RETENTION_SECONDS:
            return
        if not self._matches_target_device(
            service_info,
            allow_ibeacon_fallback=allow_ibeacon_fallback,
            ambiguous_bound_mac=ambiguous_bound_mac,
        ):
            return
        self.ingest_proxy_observation(source, rssi_int, obs_mono, source)

    def _resolve_cached_scanner_area(self, norm_source: str) -> str | None:
        cached_area = self._scanner_area_cache.get(norm_source)
        if cached_area is None:
            cached_area = resolve_scanner_area_id(self.hass, norm_source) or _UNMAPPED
            self._scanner_area_cache[norm_source] = cached_area
        return None if cached_area == _UNMAPPED else cached_area

    @callback
    def ingest_proxy_observation(
        self,
        source: str,
        rssi: int,
        obs_time: float,
        scanner_name: str = "",
        *,
        from_poll: bool = False,
    ) -> None:
        """Ingest a `(scanner_source, rssi)` observation and evaluate spatial Area transitions."""
        norm_source = str(source or "").strip().upper()
        if not norm_source:
            return
        now = time.monotonic()
        eval_now = max(now, obs_time) if (obs_time - now) <= _MAX_FUTURE_SKEW_S else now

        prev_adv_ts = self._last_adv_ts_by_scanner.get(norm_source)
        if prev_adv_ts is not None:
            if from_poll and obs_time <= (prev_adv_ts + _POLL_DEDUPE_EPS_S):
                self._evaluate_best_area(eval_now, "")
                return
            if not from_poll and obs_time <= (prev_adv_ts + _ADV_DEDUPE_EPS_S):
                return

        self._last_adv_ts_by_scanner[norm_source] = obs_time
        just_woke = (
            not from_poll
            and not self._awaiting_fresh_wake_lock
            and self.last_packet_monotonic > 0.0
            and (obs_time - self.last_packet_monotonic) >= WAKE_GAP_SECONDS
        )
        self.last_packet_monotonic = max(self.last_packet_monotonic, obs_time)
        self.packets_seen += 1
        self.last_seen_iso = dt_util.utcnow().isoformat(timespec="seconds")

        if self._esphome_device_id and not self._target_mac_ints and self.packets_seen <= _EARLY_MAC_DISCOVERY_PKTS:
            self._target_mac_ints = discover_target_device_macs(self.hass, self._esphome_device_id)
            if self._target_mac_ints and (fabric := get_active_ble_fabric(self.hass)) is not None:
                fabric.sync_tracker_addresses()

        if just_woke:
            self._cancel_wake_coalesce_timer()
            self._scanner_states.clear()
            self._last_switch_monotonic = 0.0
            self._awaiting_fresh_wake_lock = True
            self._wake_coalesce_until = eval_now + WAKE_COALESCE_SECONDS if self.current_area_id else 0.0

        update_scanner_kalman_state(
            self._scanner_states,
            norm_source,
            int(rssi),
            obs_time,
            scanner_name,
            offset_db=self._get_scanner_offset(norm_source),
            ref_shift=self.effective_ref_power_dbm - TX_POWER_1M_DBM,
            attenuation=self._attenuation,
            max_velocity_mps=self._max_velocity_mps,
        )
        area_id = self._resolve_cached_scanner_area(norm_source)
        if not area_id:
            self._unmapped_rssi[norm_source] = (int(rssi), obs_time)
            if self._area_signatures and (eval_now - obs_time) <= STALE_PROXY_SECONDS:
                self._evaluate_best_area(eval_now, norm_source)
            elif (fabric := get_active_ble_fabric(self.hass)) is not None:
                fabric.emit_survey_delta(self)
            return

        self._unmapped_rssi.pop(norm_source, None)
        if (eval_now - obs_time) <= STALE_PROXY_SECONDS:
            self._evaluate_best_area(eval_now, norm_source)

    def _collect_area_scores(
        self, now: float, is_cross_floor: Callable[[str], bool]
    ) -> tuple[dict[str, float], dict[str, tuple[str, float, int, str]], dict[str, int]]:
        ref_shift = self.effective_ref_power_dbm - TX_POWER_1M_DBM
        fresh_norm: dict[str, float] = {}
        fresh_ages: dict[str, float] = {}
        area_candidates: dict[str, list[tuple[float, float, ScannerObservationState, str]]] = {}

        for src, st in self._scanner_states.items():
            if st.packet_count <= 0 or (age_s := max(0.0, now - st.last_obs_time)) > STALE_PROXY_SECONDS:
                continue
            norm_dbm = st.x_dbm + self._get_scanner_offset(src) - ref_shift
            fresh_norm[src] = norm_dbm
            fresh_ages[src] = age_s
            a_id = self._resolve_cached_scanner_area(src)
            if not a_id or rssi_to_distance_m(norm_dbm, attenuation=self._attenuation) > self._max_radius_m:
                continue
            decayed = norm_dbm - SILENCE_DECAY_DB_PER_S * max(0.0, age_s - SILENCE_GRACE_SECONDS)
            area_candidates.setdefault(a_id, []).append((decayed, norm_dbm, st, src))

        scores: dict[str, float] = {}
        area_winner_meta: dict[str, tuple[str, float, int, str]] = {}
        area_packet_counts: dict[str, int] = {}

        for a_id, cand_list in area_candidates.items():
            best_decayed, best_norm, best_st, best_src = min(
                cand_list,
                key=lambda item: (-round(item[0], _SCORE_ROUND_DIGITS), -round(item[1], _SCORE_ROUND_DIGITS), item[3]),
            )
            corroborating = sum(1 for _dec, n_dbm, _s, _src in cand_list if n_dbm >= CORROBORATION_MIN_DBM)
            score = best_decayed + (CORROBORATION_BONUS_DB if corroborating >= _MIN_CORROBORATED_SCANNERS else 0.0)
            scores[a_id] = score - (CROSS_FLOOR_ATTENUATION_DB if is_cross_floor(a_id) else 0.0)
            area_winner_meta[a_id] = (best_src, best_norm, best_st.raw_rssi, "distance")
            area_packet_counts[a_id] = sum(item[2].packet_count for item in cand_list)

        for sig_area_id, sig in self._area_signatures.items():
            sig_res = score_signature_area(
                sig_area_id,
                sig,
                fresh_norm=fresh_norm,
                fresh_ages=fresh_ages,
                resolve_scanner_area=self._resolve_cached_scanner_area,
                is_cross_floor=is_cross_floor,
            )
            if sig_res is None:
                continue
            sig_score, sig_best_src, sig_scanners = sig_res
            if sig_area_id in scores and sig_score < scores[sig_area_id]:
                has_strong_own_proxy = any(
                    src in fresh_norm
                    and self._resolve_cached_scanner_area(src) == sig_area_id
                    and isinstance(st_cfg, Mapping)
                    and fresh_norm[src] > float(st_cfg.get("mean", -75.0))
                    for src, st_cfg in sig_scanners.items()
                )
                if has_strong_own_proxy or (
                    len(fresh_norm) < _MIN_CORROBORATED_SCANNERS
                    and len(sig_scanners) >= _MIN_CORROBORATED_SCANNERS
                ):
                    continue
            sig_st = self._scanner_states.get(sig_best_src)
            sig_norm = fresh_norm.get(sig_best_src, sig_score)
            scores[sig_area_id] = sig_score
            area_winner_meta[sig_area_id] = (
                sig_best_src,
                sig_norm,
                sig_st.raw_rssi if sig_st is not None else round(sig_norm),
                "signature",
            )
            area_packet_counts[sig_area_id] = max(
                1, sum(self._scanner_states[s].packet_count for s in sig_scanners if s in self._scanner_states)
            )
        return scores, area_winner_meta, area_packet_counts

    def _apply_winner_metrics(
        self, win_area: str, area_winner_meta: Mapping[str, tuple[str, float, int, str]]
    ) -> None:
        if (meta := area_winner_meta.get(win_area)) is None:
            return
        win_src, win_norm_dbm, win_raw_dbm, win_method = meta
        if win_src:
            self.closest_scanner = win_src
        self.winning_rssi = round(win_norm_dbm)
        self.winning_raw_rssi = int(win_raw_dbm)
        self.winning_distance_m = rssi_to_distance_m(win_norm_dbm, attenuation=self._attenuation)
        self.match_method = win_method

    def _commit_area_decision(
        self,
        now: float,
        latest_source: str,
        decision: AreaDecision,
        area_winner_meta: Mapping[str, tuple[str, float, int, str]],
    ) -> None:
        fabric = get_active_ble_fabric(self.hass)
        best_area = decision.best_area_id
        if best_area == self.current_area_id:
            meta = area_winner_meta.get(best_area)
            if meta is not None and meta[0]:
                self.closest_scanner, self.match_method = meta[0], meta[3]
            elif latest_source:
                self.closest_scanner = latest_source
            if meta is not None and within_rssi_deadband(self.winning_rssi, meta[1]):
                if fabric is not None:
                    fabric.emit_survey_delta(self)
                return
            prev_rssi = self.winning_rssi
            self._apply_winner_metrics(best_area, area_winner_meta)
            if fabric is not None:
                fabric.emit_survey_delta(self)
                if self.winning_rssi != prev_rssi:
                    fabric.notify_distance_listeners()
            return

        _LOGGER.debug(
            "BLE area candidate (%s): area=%s score=%.1fdBm current=%s score=%.1fdBm switch=%s (deadband=%.1fdBm)",
            self._raw_slug,
            best_area,
            decision.best_score,
            self.current_area_id,
            decision.current_score,
            decision.switch,
            RSSI_HYSTERESIS_DEADBAND_DBM,
        )
        if not decision.switch:
            if fabric is not None:
                fabric.emit_survey_delta(self)
            return

        self.current_area_id = best_area
        self._apply_winner_metrics(best_area, area_winner_meta)
        if not self.closest_scanner and latest_source:
            self.closest_scanner = latest_source
        self._last_switch_monotonic = now
        self.area_last_seen_iso = dt_util.utcnow().isoformat(timespec="seconds")
        self._on_area_detected(best_area, self.closest_scanner)
        if fabric is not None:
            fabric.emit_survey_delta(self)
            fabric.notify_occupancy_listeners()

    @callback
    def _evaluate_best_area(self, now: float, latest_source: str = "") -> None:
        """Evaluate multi-scanner path-loss + vector signature scores with wake coalescing and deadband."""
        area_reg = ar.async_get(self.hass)
        prior_area_id = None if self._awaiting_fresh_wake_lock else self.current_area_id
        anchor_floor_area_id = prior_area_id
        cur_area_entry = area_reg.async_get_area(anchor_floor_area_id) if anchor_floor_area_id else None
        cur_floor_id = cur_area_entry.floor_id if cur_area_entry else None

        def _is_cross_floor(area_id: str) -> bool:
            if not cur_floor_id or area_id == anchor_floor_area_id:
                return False
            cand_entry = area_reg.async_get_area(area_id)
            cand_floor_id = cand_entry.floor_id if cand_entry else None
            return bool(cand_floor_id and cand_floor_id != cur_floor_id)

        scores, area_winner_meta, area_packet_counts = self._collect_area_scores(now, _is_cross_floor)
        fabric = get_active_ble_fabric(self.hass)
        if not scores:
            if fabric is not None:
                fabric.emit_survey_delta(self)
            return

        top_area_id = min(
            scores.items(),
            key=lambda item: (-round(item[1], _SCORE_ROUND_DIGITS), item[0] != prior_area_id, item[0]),
        )[0]
        challenger_pkts = area_packet_counts.get(top_area_id, 1)
        decision = decide_area(
            scores, prior_area_id, now, self._last_switch_monotonic, challenger_packet_count=challenger_pkts
        )
        if decision is None:
            if fabric is not None:
                fabric.emit_survey_delta(self)
            return

        if (
            self._awaiting_fresh_wake_lock
            and self.current_area_id is not None
            and decision.best_area_id != self.current_area_id
            and now < self._wake_coalesce_until
            and challenger_pkts < _MIN_CORROBORATED_SCANNERS
            and self._area_has_registered_scanner(self.current_area_id)
        ):
            if self._unsub_wake_coalesce is None:
                self._unsub_wake_coalesce = async_call_later(
                    self.hass, WAKE_COALESCE_SECONDS, self._async_on_wake_coalesce_timer
                )
            if fabric is not None:
                fabric.emit_survey_delta(self)
            return

        self._cancel_wake_coalesce_timer()
        self._wake_coalesce_until = 0.0
        self._awaiting_fresh_wake_lock = False
        self.is_away = False
        self._commit_area_decision(now, latest_source, decision, area_winner_meta)
