"""BLE spatial option normalization, Area/Floor presence resolution, and BLE tracker lifecycle."""

from __future__ import annotations

from collections.abc import Callable
import logging
from typing import TYPE_CHECKING, Any, Final

from homeassistant.const import STATE_PLAYING
from homeassistant.core import callback
from homeassistant.helpers import area_registry as ar, device_registry as dr
from homeassistant.helpers.event import async_call_later

from ..areas.curation import find_area_media_entities
from ..areas.registry import match_area_by_name_or_id, resolve_active_area_entry
from ..areas.sync import sync_esphome_device_area
from ..areas.telemetry import bind_coordinator_area_listeners
from ..const import (
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_HANDOFF,
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AREA_SIGNATURES,
    CONF_BLE_ATTENUATION,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_AWAY_TIMEOUT_S,
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_BEACON_UUID,
    CONF_BLE_CATEGORY,
    CONF_BLE_DEVICE_ATTENUATION,
    CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
    CONF_BLE_DEVICE_MAX_RADIUS_M,
    CONF_BLE_MAX_RADIUS_M,
    CONF_BLE_MAX_VELOCITY_MPS,
    CONF_BLE_REF_POWER,
    CONF_BLE_SCANNER_OFFSETS,
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_SLUG,
    CONF_SYNC_DEVICE_AREA,
    CONF_SYSTEM_BLE_UUID,
    DEFAULT_AREA_FOLLOW_DWELL_S,
    DEFAULT_AREA_HANDOFF,
    DEFAULT_BLE_ATTENUATION,
    DEFAULT_BLE_AUTO_SWITCH,
    DEFAULT_BLE_AWAY_TIMEOUT_S,
    DEFAULT_BLE_BEACON_ENABLED,
    DEFAULT_BLE_BEACON_UUID,
    DEFAULT_BLE_CATEGORY,
    DEFAULT_BLE_MAX_RADIUS_M,
    DEFAULT_BLE_MAX_VELOCITY_MPS,
    DEFAULT_SYNC_DEVICE_AREA,
    EVENT_LATTER,
    SUBENTRY_DEVICE,
    derive_device_beacon_minor,
    derive_device_beacon_uuid,
    derive_site_beacon_major,
)
from ..identity import get_bound_esphome_device
from ..intercom.call_hub import peek_call_hub
from ..presence.ble_discovery import classify_ble_target_category
from ..presence.ble_math import (
    TX_POWER_1M_DBM,
    normalize_ble_area_signatures,
    normalize_ble_scanner_offsets,
)
from ..presence.ble_registry import (
    normalize_uuid_hex,
    resolve_floor_info,
)
from ..presence.ble_tracker import LatterNativeBleTracker
from ..protocol_specs import STUDIO_LIMITS
from ..studio.settings_cleaners import clean_setting_value
from .area_follow import LatterAreaFollowController

if TYPE_CHECKING:
    from .core import LatterCoordinator

_LOGGER = logging.getLogger(__name__)
_PERSISTED_MATCHED_BLE_MAX: Final[int] = int(
    STUDIO_LIMITS["persisted_matched_ble_addresses_max"]
)


def resolve_effective_area_state(
    coord: LatterCoordinator, *, away: bool
) -> tuple[str, str, ar.AreaEntry | None]:
    """Resolve the Device's effective `(area_id, area_name, AreaEntry)` for presence views."""
    if away:
        return "", "Away", None
    area_entry = resolve_active_area_entry(coord)
    if area_entry is None:
        return "", "Unassigned", None
    return area_entry.id, area_entry.name, area_entry


def sync_ble_tracker(
    coord: LatterCoordinator,
    current_tracker: LatterNativeBleTracker | None,
    *,
    initial_matched_addresses: list[str],
    on_area_detected: Callable[[str, str], None],
    on_address_matched: Callable[[str], None],
    clear_matched_addresses: Callable[[], None] | None = None,
) -> LatterNativeBleTracker | None:
    """Start, stop, or reconfigure the native BLE spatial tracker from current options."""
    presence: Any = getattr(coord, "presence", coord)
    if not presence.native_ble_tracking_enabled:
        if current_tracker is not None:
            current_tracker.async_stop()
        return None

    is_ble_tag = bool(getattr(coord, "is_ble_tag", False))
    exp_major: int | None = (
        None if is_ble_tag else getattr(presence, "ble_beacon_major", None)
    )
    exp_minor: int | None = (
        None if is_ble_tag else getattr(presence, "ble_beacon_minor", None)
    )
    tracker = current_tracker
    eff_initial_addresses: list[str] = initial_matched_addresses
    if tracker is not None:
        if (
            getattr(tracker, "beacon_uuid", presence.ble_beacon_uuid)
            != presence.ble_beacon_uuid
            or getattr(tracker, "target_address", presence.ble_target_address)
            != presence.ble_target_address
            or getattr(tracker, "expected_major", exp_major) != exp_major
            or getattr(tracker, "expected_minor", exp_minor) != exp_minor
        ):
            tracker.async_stop()
            tracker = None
            eff_initial_addresses = []
            if clear_matched_addresses is not None:
                clear_matched_addresses()
        else:
            tracker.configure_spatial_engine(
                scanner_offsets=presence.ble_scanner_offsets,
                area_signatures=presence.ble_area_signatures,
                ref_power_dbm=presence.ble_ref_power,
                attenuation=presence.ble_attenuation,
                max_radius_m=presence.ble_max_radius_m,
                max_velocity_mps=presence.ble_max_velocity_mps,
                away_timeout_s=float(presence.ble_away_timeout_s),
            )
    if tracker is None:
        hw_manifest = coord.hardware_manifest
        manifest_beacon = hw_manifest.get("beacon")
        tracker = LatterNativeBleTracker(
            hass=coord.hass,
            beacon_uuid=presence.ble_beacon_uuid,
            device_slug=coord.device_slug,
            on_area_detected=on_area_detected,
            scanner_offsets=presence.ble_scanner_offsets,
            area_signatures=presence.ble_area_signatures,
            ref_power_dbm=presence.ble_ref_power,
            attenuation=presence.ble_attenuation,
            max_radius_m=presence.ble_max_radius_m,
            max_velocity_mps=presence.ble_max_velocity_mps,
            away_timeout_s=float(presence.ble_away_timeout_s),
            target_address=presence.ble_target_address,
            esphome_device_id=coord.esphome_device_id,
            manifest_beacon=(
                manifest_beacon if isinstance(manifest_beacon, dict) else None
            ),
            should_hold_during_ble_sleep=presence.is_ble_sleep_expected,
            initial_matched_addresses=eff_initial_addresses,
            on_address_matched=on_address_matched,
            subentry_id=coord.subentry_id,
            expected_major=exp_major,
            expected_minor=exp_minor,
        )
        tracker.async_start()
    return tracker


class CoordinatorPresence:
    """Owns BLE tracking, active Area resolution, Voice Follows Me dwell, and Area listeners."""

    def __init__(self, coord: LatterCoordinator) -> None:
        """Initialize presence, BLE, and Area state for `coord`."""
        self._coord = coord
        self.area_follow = LatterAreaFollowController(coord.hass)
        self.active_area_id: str | None = coord.get_opt(CONF_DEFAULT_AREA)
        self.ble_tracker: LatterNativeBleTracker | None = None
        self.matched_ble_addresses: list[str] = []
        self.configured_default_area: str = str(
            coord.get_opt(CONF_DEFAULT_AREA, "") or ""
        ).strip()
        self.configured_ble_tracking: bool = self.native_ble_tracking_enabled
        self.last_esp_area: str = ""
        self.last_latter_area: str = ""
        self.cached_effective_ble_category: str | None = None
        self.cached_ble_model: tuple[str, str, float, str] | None = None
        self.last_area_filter: str = "scene"
        self.last_area_page: int = 1
        self.on_area_changed_push_slots: Callable[[Any], Any] | None = None
        self._unsub_alarm_state: Callable[[], None] | None = None
        self._unsub_remotes_state: Callable[[], None] | None = None
        self._unsub_shortcuts_state: Callable[[], None] | None = None
        self._unsub_area_entities_state: Callable[[], None] | None = None
        self._unsub_area_debounce: Callable[[], None] | None = None
        self._unsub_media_handoff_dwell: Callable[[], None] | None = None

    @property
    def native_ble_tracking_enabled(self) -> bool:
        return bool(
            self._coord.get_opt(
                CONF_BLE_BEACON_ENABLED, DEFAULT_BLE_BEACON_ENABLED
            )
        )

    @property
    def derived_ble_beacon_uuid(self) -> str:
        """Return the shared Site-wide 128-bit iBeacon UUID from `CONF_SYSTEM_BLE_UUID` (or default)."""
        sys_raw = str(self._coord.get_opt(CONF_SYSTEM_BLE_UUID) or "").strip()
        return derive_device_beacon_uuid(sys_raw)

    @property
    def ble_beacon_uuid(self) -> str:
        sub = self._coord.live_subentry()
        sub_raw = str(sub.data.get(CONF_BLE_BEACON_UUID) or "").strip()
        if sub_raw and normalize_uuid_hex(sub_raw) != normalize_uuid_hex(
            DEFAULT_BLE_BEACON_UUID
        ):
            return sub_raw.upper()
        return self.derived_ble_beacon_uuid

    @property
    def ble_beacon_major(self) -> int:
        """Return the deterministic u16 iBeacon Major for this Coordinator's Site."""
        return derive_site_beacon_major(self._coord.site_id)

    @property
    def ble_beacon_minor(self) -> int:
        """Return the deterministic collision-free u16 iBeacon Minor (`100..65534`) across sibling subentries."""
        entry = getattr(self._coord, "entry", None)
        raw_subentries = getattr(entry, "subentries", None)
        assigned: set[int] = set()
        if isinstance(raw_subentries, dict):
            siblings = sorted(
                (
                    s
                    for s in raw_subentries.values()
                    if getattr(s, "subentry_type", SUBENTRY_DEVICE) == SUBENTRY_DEVICE
                ),
                key=lambda s: (
                    str(getattr(s, "subentry_id", "") or ""),
                    str(getattr(s, "unique_id", "") or ""),
                ),
            )
            for sib in siblings:
                sib_data = getattr(sib, "data", {}) or {}
                seed = str(
                    getattr(sib, "unique_id", None)
                    or getattr(sib, "subentry_id", None)
                    or sib_data.get(CONF_DEVICE_SLUG)
                    or ""
                ).strip()
                minor = derive_device_beacon_minor(seed, reserved_minors=assigned)
                assigned.add(minor)
                if getattr(sib, "subentry_id", None) == self._coord.subentry_id:
                    return minor
        sub = self._coord.live_subentry()
        fallback_seed = str(
            sub.unique_id or sub.subentry_id or self._coord.device_slug
        ).strip()
        return derive_device_beacon_minor(fallback_seed, reserved_minors=assigned)

    @property
    def ble_target_address(self) -> str:
        return str(self._coord.get_opt(CONF_BLE_TARGET_ADDRESS, "") or "").strip()

    @property
    def configured_ble_category(self) -> str:
        raw = (
            str(
                self._coord.get_opt(CONF_BLE_CATEGORY, DEFAULT_BLE_CATEGORY)
                or DEFAULT_BLE_CATEGORY
            )
            .strip()
            .lower()
        )
        return raw if raw in ("auto", "phone", "ble_tag") else DEFAULT_BLE_CATEGORY

    @property
    def effective_ble_category(self) -> str:
        if not self._coord.is_ble_tag:
            return ""
        if self.cached_effective_ble_category is None:
            self.cached_effective_ble_category = classify_ble_target_category(
                self._coord.hass,
                self.ble_target_address,
                self.configured_ble_category,
            )
        return self.cached_effective_ble_category

    @property
    def ble_scanner_offsets(self) -> dict[str, float]:
        return normalize_ble_scanner_offsets(
            self._coord.get_opt(CONF_BLE_SCANNER_OFFSETS, {})
        )

    @property
    def ble_area_signatures(self) -> dict[str, dict[str, Any]]:
        return normalize_ble_area_signatures(
            self._coord.get_opt(CONF_BLE_AREA_SIGNATURES, {})
        )

    @property
    def ble_ref_power(self) -> int | None:
        val: int | None = clean_setting_value(
            CONF_BLE_REF_POWER,
            self._coord.live_subentry_data().get(CONF_BLE_REF_POWER),
        )
        return val

    @property
    def ble_device_attenuation(self) -> float | None:
        val: float | None = clean_setting_value(
            CONF_BLE_DEVICE_ATTENUATION,
            self._coord.live_subentry_data().get(CONF_BLE_DEVICE_ATTENUATION),
        )
        return val

    @property
    def ble_device_max_radius_m(self) -> float | None:
        val: float | None = clean_setting_value(
            CONF_BLE_DEVICE_MAX_RADIUS_M,
            self._coord.live_subentry_data().get(CONF_BLE_DEVICE_MAX_RADIUS_M),
        )
        return val

    @property
    def ble_device_away_timeout_s(self) -> int | None:
        val: int | None = clean_setting_value(
            CONF_BLE_DEVICE_AWAY_TIMEOUT_S,
            self._coord.live_subentry_data().get(CONF_BLE_DEVICE_AWAY_TIMEOUT_S),
        )
        return val

    @property
    def ble_attenuation(self) -> float:
        if (override := self.ble_device_attenuation) is not None:
            return override
        return float(
            clean_setting_value(
                CONF_BLE_ATTENUATION,
                self._coord.get_opt(CONF_BLE_ATTENUATION, DEFAULT_BLE_ATTENUATION),
            )
        )

    @property
    def ble_max_radius_m(self) -> float:
        if (override := self.ble_device_max_radius_m) is not None:
            return override
        return float(
            clean_setting_value(
                CONF_BLE_MAX_RADIUS_M,
                self._coord.get_opt(CONF_BLE_MAX_RADIUS_M, DEFAULT_BLE_MAX_RADIUS_M),
            )
        )

    @property
    def ble_max_velocity_mps(self) -> float:
        return float(
            clean_setting_value(
                CONF_BLE_MAX_VELOCITY_MPS,
                self._coord.get_opt(
                    CONF_BLE_MAX_VELOCITY_MPS, DEFAULT_BLE_MAX_VELOCITY_MPS
                ),
            )
        )

    @property
    def ble_away_timeout_s(self) -> int:
        if (override := self.ble_device_away_timeout_s) is not None:
            return override
        return int(
            clean_setting_value(
                CONF_BLE_AWAY_TIMEOUT_S,
                self._coord.get_opt(
                    CONF_BLE_AWAY_TIMEOUT_S, DEFAULT_BLE_AWAY_TIMEOUT_S
                ),
            )
        )

    @property
    def assigned_person(self) -> str:
        return str(self._coord.get_opt(CONF_ASSIGNED_PERSON, "") or "").strip()

    @property
    def ble_auto_switch_enabled(self) -> bool:
        return bool(
            self._coord.get_opt(CONF_BLE_AUTO_SWITCH, DEFAULT_BLE_AUTO_SWITCH)
        )

    @property
    def sync_device_area_enabled(self) -> bool:
        return self._coord.is_roaming_device and bool(
            self._coord.get_opt(CONF_SYNC_DEVICE_AREA, DEFAULT_SYNC_DEVICE_AREA)
        )

    @property
    def area_follow_dwell_s(self) -> int:
        return int(
            clean_setting_value(
                CONF_AREA_FOLLOW_DWELL_S,
                self._coord.get_opt(
                    CONF_AREA_FOLLOW_DWELL_S, DEFAULT_AREA_FOLLOW_DWELL_S
                ),
            )
        )

    @property
    def area_handoff_enabled(self) -> bool:
        return bool(
            self._coord.get_opt(CONF_AREA_HANDOFF, DEFAULT_AREA_HANDOFF)
        )

    @property
    def last_area_follow_write(self) -> dict[str, Any] | None:
        return self.area_follow.last_area_follow_write

    @property
    def active_area_name(self) -> str:
        area_entry = resolve_active_area_entry(self._coord)
        return area_entry.name if area_entry else "Unassigned"

    def is_ble_sleep_expected(self) -> bool:
        """Return True when BLE silence is intentional (light sleep/docked pause or hibernate)."""
        if self._coord.is_ble_tag:
            return False
        if self._coord.transport.is_device_online():
            telem_ble = self._coord.prefs.device_telemetry.get("ble_active")
            return isinstance(telem_ble, bool) and not telem_ble
        return bool(
            self._coord.transport.entered_hibernate
            and int(self._coord.hardware_manifest.get("battery", 0) or 0) == 1
        )

    def is_device_away(self) -> bool:
        """Return True when native BLE tracking confirms the Device or BLE Tag is away."""
        if not self.native_ble_tracking_enabled or self.ble_tracker is None:
            return False
        if not self.ble_tracker.is_away:
            return False
        if self._coord.is_ble_tag:
            return True
        if self._coord.transport.is_device_online():
            return False
        return not self.is_ble_sleep_expected()

    def get_current_area_and_distance(self) -> tuple[str, dict[str, Any]]:
        """Return `(area_state_name, metric_presence_attributes)` for entities & Studio."""
        away = self.is_device_away()
        eff_area_id, area_state, area_entry = resolve_effective_area_state(
            self._coord, away=away
        )
        floor_raw = (
            getattr(area_entry, "floor_id", None)
            if (area_entry is not None and not away)
            else None
        )
        floor_id, resolved_floor_name = resolve_floor_info(
            self._coord.hass, floor_raw
        )
        if away:
            floor_id = ""
            floor_name = "Away"
        elif floor_id:
            floor_name = resolved_floor_name
        else:
            floor_name = "Unassigned"

        bt = self.ble_tracker
        valid_bt = bt is not None and not away and bool(eff_area_id)
        eff_ref_dbm: int | float = (
            round(bt.effective_ref_power_dbm, 1)
            if bt is not None
            else (
                self.ble_ref_power
                if self.ble_ref_power is not None
                else int(TX_POWER_1M_DBM)
            )
        )
        if isinstance(eff_ref_dbm, float) and eff_ref_dbm.is_integer():
            eff_ref_dbm = int(eff_ref_dbm)

        if away or not eff_area_id:
            match_method = ""
        elif bt is not None and self.native_ble_tracking_enabled and bt.current_area_id:
            match_method = bt.match_method or "distance"
        else:
            match_method = "static"

        return area_state, {
            "area_id": eff_area_id,
            "area_name": area_state,
            "floor_id": floor_id,
            "floor_name": floor_name,
            "is_home": not away,
            "closest_proxy": bt.closest_scanner if (valid_bt and bt) else "",
            "distance_m": bt.winning_distance_m if (valid_bt and bt) else None,
            "rssi": bt.winning_rssi if (valid_bt and bt) else None,
            "raw_rssi": bt.winning_raw_rssi if (valid_bt and bt) else None,
            "ref_power_dbm": eff_ref_dbm,
            "match_method": match_method,
            "assigned_person": self.assigned_person,
            "last_seen": bt.last_seen_iso if bt is not None else "",
            "area_last_seen": bt.area_last_seen_iso if bt is not None else "",
        }

    @callback
    def replace_area_debounce_unsub(
        self, unsub: Callable[[], None] | None
    ) -> None:
        """Cancel any pending Area telemetry debounce callback and store `unsub`."""
        if self._unsub_area_debounce is not None:
            self._unsub_area_debounce()
        self._unsub_area_debounce = unsub

    @callback
    def replace_area_listener_unsubs(
        self,
        *,
        alarm: Callable[[], None] | None = None,
        remotes: Callable[[], None] | None = None,
        shortcuts: Callable[[], None] | None = None,
        area_entities: Callable[[], None] | None = None,
    ) -> None:
        """Cancel prior Area/home/shortcut state listeners and store replacements."""
        for attr, new_unsub in (
            ("_unsub_alarm_state", alarm),
            ("_unsub_remotes_state", remotes),
            ("_unsub_shortcuts_state", shortcuts),
            ("_unsub_area_entities_state", area_entities),
        ):
            old_unsub = getattr(self, attr)
            if old_unsub is not None:
                old_unsub()
            setattr(self, attr, new_unsub)

    @callback
    def cancel_media_handoff_dwell(self) -> None:
        """Cancel any pending BLE-driven automatic media handoff dwell timer."""
        if self._unsub_media_handoff_dwell is not None:
            self._unsub_media_handoff_dwell()
            self._unsub_media_handoff_dwell = None

    @callback
    def clear_media_handoff_dwell_ref(self) -> None:
        """Clear fired media handoff dwell handle without invoking it."""
        self._unsub_media_handoff_dwell = None

    @callback
    def schedule_media_handoff_dwell(self, unsub: Callable[[], None]) -> None:
        """Store a new BLE-driven media handoff dwell timer handle."""
        self.cancel_media_handoff_dwell()
        self._unsub_media_handoff_dwell = unsub

    @callback
    def async_record_own_area_write(self, device_id: str, area_id: str) -> None:
        """Record an intentional Area write by Latter to prevent Device Registry feedback loops."""
        if self._coord.is_ble_tag:
            return
        clean = str(area_id or "").strip()
        if self._coord.esphome_device_id and device_id == self._coord.esphome_device_id:
            self.last_esp_area = clean
            return
        dev_reg = dr.async_get(self._coord.hass)
        dev = dev_reg.async_get(device_id)
        if isinstance(dev, dr.DeviceEntry) and (
            bool(dev.identifiers & self._coord.device_identifiers)
            or (
                self._coord.esphome_device_id
                and dev.via_device_id == self._coord.esphome_device_id
            )
        ):
            self.last_latter_area = clean

    @callback
    def on_ble_address_matched(self, addr: str) -> None:
        """Persist a newly matched BLE advertising address (LRU bounded)."""
        norm = str(addr or "").strip().upper()
        if not norm:
            return
        if self.matched_ble_addresses and self.matched_ble_addresses[0] == norm:
            return
        self.matched_ble_addresses = [
            norm,
            *(a for a in self.matched_ble_addresses if a != norm),
        ][:_PERSISTED_MATCHED_BLE_MAX]
        self._coord.schedule_persist_runtime_state()

    @callback
    def clear_matched_ble_addresses(self) -> None:
        """Clear persisted matched BLE addresses when target UUID/MAC changes."""
        if self.matched_ble_addresses:
            self.matched_ble_addresses = []
            self._coord.schedule_persist_runtime_state()

    @callback
    def on_native_ble_area_detected(
        self, area_id: str, scanner_source: str
    ) -> None:
        """Handle a BLE proxy Area transition from `LatterNativeBleTracker`."""
        if area_id == "away":
            self.area_follow.cancel()
            self.cancel_media_handoff_dwell()
            self._coord.async_notify_listeners()
            return
        if not self.ble_auto_switch_enabled:
            self._coord.async_notify_listeners()
            self._coord.transport.maybe_finish_reconnect_post_delay_early()
            return
        if area_id and area_id != self.active_area_id:
            _LOGGER.debug(
                "Native BLE Proxy ('%s') detected '%s' in area '%s' (was '%s')",
                scanner_source,
                self._coord.device_slug,
                area_id,
                self.active_area_id,
            )
            self.set_active_area(
                area_id,
                sync_device_registry=True,
                ble_driven=True,
            )
        else:
            self._coord.async_notify_listeners()
        self._coord.transport.maybe_finish_reconnect_post_delay_early()

    @callback
    def clear_active_area(self) -> None:
        """Clear the active Area, rebind Area listeners, and emit `area_changed` if changed."""
        self.area_follow.cancel()
        self.cancel_media_handoff_dwell()
        prev_area = self.active_area_id
        self.active_area_id = None
        if prev_area is not None:
            self._coord.hass.bus.async_fire(
                EVENT_LATTER,
                {
                    "type": "area_changed",
                    "device_slug": self._coord.device_slug,
                    "previous_area_id": prev_area,
                    "area_id": "",
                    "assigned_person": self.assigned_person,
                },
            )
            if not self._coord.is_ble_tag:
                self._coord.media.refresh_remote_session_pinning()
                bind_coordinator_area_listeners(self._coord)
                if (
                    hub := peek_call_hub(self._coord.hass, self._coord.site_id)
                ) is not None:
                    hub.invalidate_site_peers()
            self._coord.schedule_persist_runtime_state()
            self._coord.async_notify_listeners()
            if (
                not self._coord.is_ble_tag
                and self.on_area_changed_push_slots is not None
            ):
                self._coord.create_background_task(
                    self.on_area_changed_push_slots(self._coord),
                    f"latter_area_change_slots_{self._coord.device_slug}",
                )
        else:
            self._coord.async_notify_listeners()

    def _reconcile_remote_slot_on_area_change(
        self, matched_id: str, prev_remote_entities: list[str]
    ) -> None:
        media = self._coord.media
        media.refresh_remote_session_pinning()
        new_remote_entities = media.get_effective_remote_entities()
        if new_remote_entities != prev_remote_entities:
            media.active_remote_slot = 1
            for slot_idx, slot_info in enumerate(
                media.get_remote_slots(), start=1
            ):
                if slot_info["area_id"] == matched_id:
                    media.active_remote_slot = slot_idx
                    break
        elif new_remote_entities:
            media.active_remote_slot = max(
                1, min(media.active_remote_slot, len(new_remote_entities))
            )

    @callback
    def set_active_area(
        self,
        area_id_or_name: str,
        *,
        handoff_media: bool | None = None,
        sync_device_registry: bool = False,
        ble_driven: bool = False,
    ) -> None:
        """Switch the Device's active Area, run Voice Follows Me / media handoff, and rebind listeners."""
        matched_id = match_area_by_name_or_id(self._coord.hass, area_id_or_name)
        if not matched_id:
            return
        prev_remote_entities = (
            []
            if self._coord.is_ble_tag
            else self._coord.media.get_effective_remote_entities()
        )
        prev_area = self.active_area_id
        self.active_area_id = matched_id
        if prev_area != matched_id:
            self.last_area_page = 1
            self.last_area_filter = ""
            self.replace_area_debounce_unsub(None)
            self._coord.hass.bus.async_fire(
                EVENT_LATTER,
                {
                    "type": "area_changed",
                    "device_slug": self._coord.device_slug,
                    "previous_area_id": prev_area or "",
                    "area_id": matched_id,
                    "assigned_person": self.assigned_person,
                },
            )
            if not self._coord.is_ble_tag and (
                hub := peek_call_hub(self._coord.hass, self._coord.site_id)
            ) is not None:
                hub.invalidate_site_peers()

        if self._coord.is_ble_tag:
            self._coord.schedule_persist_runtime_state()
            self._coord.async_notify_listeners()
            return

        if sync_device_registry:
            self.area_follow.schedule_or_commit(
                esphome_device_id=self._coord.esphome_device_id,
                target_area_id=matched_id,
                ble_driven=ble_driven,
                dwell_s=self.area_follow_dwell_s,
                is_allowed_cb=lambda: (
                    self.active_area_id == matched_id
                    and not self.is_device_away()
                    and self.sync_device_area_enabled
                    and bool(self._coord.esphome_device_id)
                ),
            )
        else:
            self.area_follow.cancel()

        media_map = find_area_media_entities(
            self._coord.hass, matched_id, self._coord.local_speaker
        )
        self._reconcile_remote_slot_on_area_change(
            matched_id, prev_remote_entities
        )
        bind_coordinator_area_listeners(self._coord)
        self._coord.schedule_persist_runtime_state()

        self.cancel_media_handoff_dwell()
        do_handoff = (
            self.area_handoff_enabled
            if handoff_media is None
            else bool(handoff_media)
        )
        if do_handoff and media_map["speaker"]:
            target_speaker = media_map["speaker"]
            cur_speaker = self._coord.media.active_speaker
            prev_state = self._coord.hass.states.get(cur_speaker)
            auto_transfer = bool(
                sync_device_registry
                and prev_state
                and prev_state.state == STATE_PLAYING
                and cur_speaker != self._coord.local_speaker
            )
            if (
                ble_driven
                and auto_transfer
                and target_speaker != cur_speaker
                and self.area_follow_dwell_s > 0
            ):
                self._coord.async_notify_listeners()

                @callback
                def _commit_media_handoff(_now: Any) -> None:
                    self.clear_media_handoff_dwell_ref()
                    if self.active_area_id != matched_id or self.is_device_away():
                        return
                    live_spk = self._coord.media.active_speaker
                    cur_state = self._coord.hass.states.get(live_spk)
                    still_playing = bool(
                        cur_state
                        and cur_state.state == STATE_PLAYING
                        and live_spk != self._coord.local_speaker
                    )
                    self._coord.media.async_set_active_speaker(
                        target_speaker, transfer_queue=still_playing
                    )

                self.schedule_media_handoff_dwell(
                    async_call_later(
                        self._coord.hass,
                        float(self.area_follow_dwell_s),
                        _commit_media_handoff,
                    )
                )
            else:
                self._coord.media.async_set_active_speaker(
                    target_speaker, transfer_queue=auto_transfer
                )
        else:
            self._coord.async_notify_listeners()

        if self.on_area_changed_push_slots is not None:
            self._coord.create_background_task(
                self.on_area_changed_push_slots(self._coord),
                f"latter_area_change_slots_{self._coord.device_slug}",
            )

    @callback
    def apply_ble_and_area_option_changes(self) -> None:
        """Reconcile native BLE tracking and default Area option changes."""
        new_ble = self.native_ble_tracking_enabled
        new_def_area = str(self._coord.get_opt(CONF_DEFAULT_AREA) or "").strip()
        ble_changed = new_ble != self.configured_ble_tracking
        area_changed = new_def_area != self.configured_default_area
        if self._coord.is_ble_tag or not (ble_changed or area_changed):
            return
        esp_dev = get_bound_esphome_device(
            self._coord.hass, self._coord.esphome_device_id
        )
        esp_area = str(esp_dev.area_id or "").strip() if esp_dev else ""
        if not new_ble:
            self.area_follow.cancel()
            self.cancel_media_handoff_dwell()
            if ble_changed and not area_changed and not new_def_area:
                pinned = str(self.active_area_id or esp_area or "").strip()
                if pinned:
                    new_def_area = pinned
                    self._coord.prefs.update_device_config(
                        {**self._coord.device_data, CONF_DEFAULT_AREA: new_def_area},
                        bump_prefs_seq=False,
                        mark_applied=True,
                    )
            if self._coord.esphome_device_id:
                sync_esphome_device_area(
                    self._coord.hass,
                    self._coord.esphome_device_id,
                    new_def_area,
                    require_ble_proxy_area=False,
                    allow_clear=True,
                )
            self.last_esp_area = new_def_area
            self.last_latter_area = new_def_area
            if new_def_area:
                self.set_active_area(new_def_area, sync_device_registry=False)
            else:
                self.clear_active_area()
        else:
            bt = self.ble_tracker
            has_ble_lock = bool(bt and bt.current_area_id)
            if area_changed and not has_ble_lock:
                fallback_target = new_def_area or esp_area
                if fallback_target:
                    self.set_active_area(
                        fallback_target, sync_device_registry=False
                    )
                else:
                    self.clear_active_area()
        self.configured_ble_tracking = new_ble
        self.configured_default_area = new_def_area

    @callback
    def sync_ble_tracker(self) -> None:
        """Start, stop, or reconfigure the native BLE spatial tracker from current options."""
        self.ble_tracker = sync_ble_tracker(
            self._coord,
            self.ble_tracker,
            initial_matched_addresses=self.matched_ble_addresses,
            on_area_detected=self.on_native_ble_area_detected,
            on_address_matched=self.on_ble_address_matched,
            clear_matched_addresses=self.clear_matched_ble_addresses,
        )

    @callback
    def cleanup(self) -> None:
        """Stop BLE tracking and cancel all Area/dwell listeners on unload."""
        self.cached_ble_model = None
        self.area_follow.cancel()
        self.cancel_media_handoff_dwell()
        self.replace_area_debounce_unsub(None)
        self.replace_area_listener_unsubs()
        if self.ble_tracker is not None:
            self.ble_tracker.async_stop()
            self.ble_tracker = None
