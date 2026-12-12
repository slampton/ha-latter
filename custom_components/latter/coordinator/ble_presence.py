"""BLE spatial option normalization, Area/Floor presence resolution, and BLE tracker lifecycle."""

from __future__ import annotations

from collections.abc import Callable
import logging
import math
from typing import TYPE_CHECKING, Any, Final

from homeassistant.const import STATE_PLAYING
from homeassistant.helpers import area_registry as ar

from ..areas.catalogs import find_area_media_entities
from ..areas.registry import match_area_by_name_or_id
from ..areas.sync import sync_esphome_device_area
from ..areas.telemetry import bind_coordinator_area_listeners
from ..const import CONF_DEFAULT_AREA, EVENT_LATTER
from ..identity import get_bound_esphome_device
from ..presence.ble_math import TX_POWER_1M_DBM, extract_signature_spots
from ..presence.ble_registry import resolve_floor_info
from ..presence.ble_tracker import LatterNativeBleTracker

if TYPE_CHECKING:
    from .area_follow import LatterAreaFollowController
    from .core import LatterCoordinator

_LOGGER = logging.getLogger(__name__)

BLE_REF_MIN_DBM: Final = -90
BLE_REF_MAX_DBM: Final = -30
BLE_OFFSET_MAX_DB: Final = 25.0
BLE_ATTEN_MIN: Final = 1.5
BLE_ATTEN_MAX: Final = 4.5
BLE_RADIUS_MIN_M: Final = 2.0
BLE_RADIUS_MAX_M: Final = 50.0
BLE_VEL_MIN_MPS: Final = 0.5
BLE_VEL_MAX_MPS: Final = 15.0
BLE_AWAY_MIN_S: Final = 30
BLE_AWAY_MAX_S: Final = 900
DWELL_MIN_S: Final = 3
DWELL_MAX_S: Final = 60


def normalize_ble_scanner_offsets(raw: Any) -> dict[str, float]:
    """Sanitize per-scanner RSSI calibration offsets (`-25.0..+25.0 dB`, omitting zero)."""
    if not isinstance(raw, dict):
        return {}
    out: dict[str, float] = {}
    for key, val_raw in raw.items():
        src_k = str(key or "").strip().upper()
        if not src_k:
            continue
        try:
            val = round(
                max(-BLE_OFFSET_MAX_DB, min(BLE_OFFSET_MAX_DB, float(val_raw))),
                1,
            )
            if val != 0.0:
                out[src_k] = val
        except (ValueError, TypeError):
            pass
    return out


def normalize_ble_area_signatures(raw: Any) -> dict[str, dict[str, Any]]:
    """Filter valid BLE Area calibration signatures containing at least one spot."""
    if not isinstance(raw, dict):
        return {}
    return {
        str(area_id): sig
        for area_id, sig in raw.items()
        if area_id and isinstance(sig, dict) and extract_signature_spots(sig)
    }


def parse_opt_bounded_int(raw: Any, lo: int, hi: int) -> int | None:
    """Parse an optional bounded integer from subentry option data."""
    if raw is None or raw == "":
        return None
    try:
        val = float(raw)
    except (ValueError, TypeError):
        return None
    return max(lo, min(hi, round(val))) if math.isfinite(val) else None


def parse_opt_bounded_float(
    raw: Any, lo: float, hi: float, digits: int
) -> float | None:
    """Parse an optional bounded finite float from subentry option data."""
    if raw is None or raw == "":
        return None
    try:
        val = float(raw)
    except (ValueError, TypeError):
        return None
    return round(max(lo, min(hi, val)), digits) if math.isfinite(val) else None


def parse_bounded_float(
    raw: Any, default: float, lo: float, hi: float, digits: int
) -> float:
    """Parse a bounded float with fallback to `default`."""
    try:
        return round(max(lo, min(hi, float(raw))), digits)
    except (ValueError, TypeError):
        return default


def parse_bounded_int(raw: Any, default: int, lo: int, hi: int) -> int:
    """Parse a bounded integer with fallback to `default`."""
    try:
        return max(lo, min(hi, int(raw)))
    except (ValueError, TypeError):
        return default


def resolve_effective_area_state(
    coord: LatterCoordinator, *, away: bool
) -> tuple[str, str, ar.AreaEntry | None]:
    """Resolve the Device's effective `(area_id, area_name, AreaEntry)` for presence views."""
    explicit_default = str(coord.get_opt(CONF_DEFAULT_AREA) or "").strip()
    esp_default = ""
    if not coord.is_ble_tag and coord.esphome_device_id:
        esp_dev = get_bound_esphome_device(coord.hass, coord.esphome_device_id)
        esp_default = str(esp_dev.area_id or "").strip() if esp_dev else ""
    if away:
        return "", "Away", None
    bt = coord.ble_tracker
    ble_candidate = (
        bt.current_area_id
        if (coord.native_ble_tracking_enabled and bt is not None)
        else None
    )
    if coord.is_ble_tag:
        eff_area_id = ble_candidate or coord.active_area_id or explicit_default
    else:
        ble_fallback = ble_candidate if coord.ble_auto_switch_enabled else None
        eff_area_id = (
            coord.active_area_id or ble_fallback or explicit_default or esp_default
        )
    area_reg = ar.async_get(coord.hass)
    area_entry = area_reg.async_get_area(eff_area_id) if eff_area_id else None
    area_state = area_entry.name if area_entry is not None else "Unassigned"
    return eff_area_id or "", area_state, area_entry


def get_current_area_and_distance(
    coord: LatterCoordinator,
) -> tuple[str, dict[str, Any]]:
    """Return `(area_state_name, metric_presence_attributes)` for entities & Studio."""
    away = coord.is_device_away()
    eff_area_id, area_state, area_entry = resolve_effective_area_state(
        coord, away=away
    )
    floor_raw = (
        getattr(area_entry, "floor_id", None)
        if (area_entry is not None and not away)
        else None
    )
    floor_id, resolved_floor_name = resolve_floor_info(coord.hass, floor_raw)
    if away:
        floor_id = ""
        floor_name = "Away"
    elif floor_id:
        floor_name = resolved_floor_name
    else:
        floor_name = "Unassigned"

    bt = coord.ble_tracker
    valid_bt = bt is not None and not away and bool(eff_area_id)
    eff_ref_dbm: int | float = (
        round(bt.effective_ref_power_dbm, 1)
        if bt is not None
        else (
            coord.ble_ref_power
            if coord.ble_ref_power is not None
            else int(TX_POWER_1M_DBM)
        )
    )
    if isinstance(eff_ref_dbm, float) and eff_ref_dbm.is_integer():
        eff_ref_dbm = int(eff_ref_dbm)

    if away or not eff_area_id:
        match_method = ""
    elif bt is not None and coord.native_ble_tracking_enabled and bt.current_area_id:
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
        "assigned_person": coord.assigned_person,
        "last_seen": bt.last_seen_iso if bt is not None else "",
        "area_last_seen": bt.area_last_seen_iso if bt is not None else "",
    }


def on_native_ble_area_detected(
    coord: LatterCoordinator,
    area_id: str,
    scanner_source: str,
    *,
    area_follow: LatterAreaFollowController,
) -> None:
    """Handle a BLE proxy Area transition from `LatterNativeBleTracker`."""
    if area_id == "away":
        area_follow.cancel()
        coord.async_notify_listeners()
        return
    if not coord.ble_auto_switch_enabled:
        coord.async_notify_listeners()
        return
    if area_id and area_id != coord.active_area_id:
        _LOGGER.debug(
            "Native BLE Proxy ('%s') detected '%s' in area '%s' (was '%s')",
            scanner_source,
            coord.device_slug,
            area_id,
            coord.active_area_id,
        )
        coord.async_set_active_area(
            area_id,
            sync_device_registry=True,
            ble_driven=True,
        )
    else:
        coord.async_notify_listeners()


def clear_active_area(
    coord: LatterCoordinator,
    *,
    area_follow: LatterAreaFollowController,
) -> None:
    """Clear the active Area, rebind Area listeners, and emit `area_changed` if changed."""
    area_follow.cancel()
    prev_area = coord.active_area_id
    coord.active_area_id = None
    if prev_area is not None:
        coord.hass.bus.async_fire(
            EVENT_LATTER,
            {
                "type": "area_changed",
                "device_slug": coord.device_slug,
                "previous_area_id": prev_area,
                "area_id": "",
                "assigned_person": coord.assigned_person,
            },
        )
        if not coord.is_ble_tag:
            bind_coordinator_area_listeners(coord)
        coord.schedule_persist_runtime_state()
        coord.async_notify_listeners()
        if not coord.is_ble_tag and coord.on_area_changed_push_slots is not None:
            coord.create_background_task(
                coord.on_area_changed_push_slots(coord),
                f"latter_area_change_slots_{coord.device_slug}",
            )
    else:
        coord.async_notify_listeners()


def set_active_area(
    coord: LatterCoordinator,
    area_id_or_name: str,
    *,
    area_follow: LatterAreaFollowController,
    handoff_media: bool | None = None,
    sync_device_registry: bool = False,
    ble_driven: bool = False,
) -> None:
    """Switch the Device's active Area, run Voice Follows Me / media handoff, and rebind listeners."""
    matched_id = match_area_by_name_or_id(coord.hass, area_id_or_name)
    if not matched_id:
        return
    prev_area = coord.active_area_id
    coord.active_area_id = matched_id
    if prev_area != matched_id:
        coord.last_area_page = 1
        coord.last_area_filter = ""
        coord.replace_area_debounce_unsub(None)
        coord.hass.bus.async_fire(
            EVENT_LATTER,
            {
                "type": "area_changed",
                "device_slug": coord.device_slug,
                "previous_area_id": prev_area or "",
                "area_id": matched_id,
                "assigned_person": coord.assigned_person,
            },
        )

    if coord.is_ble_tag:
        coord.schedule_persist_runtime_state()
        coord.async_notify_listeners()
        return

    if sync_device_registry:
        area_follow.schedule_or_commit(
            esphome_device_id=coord.esphome_device_id,
            target_area_id=matched_id,
            ble_driven=ble_driven,
            dwell_s=coord.area_follow_dwell_s,
            is_allowed_cb=lambda: (
                coord.active_area_id == matched_id
                and not coord.is_device_away()
                and coord.sync_device_area_enabled
                and bool(coord.esphome_device_id)
            ),
        )
    else:
        area_follow.cancel()

    media_map = find_area_media_entities(
        coord.hass, matched_id, coord.local_speaker
    )
    coord.active_remote_slot = 1
    for slot_idx, slot_info in enumerate(coord.get_remote_slots(), start=1):
        if slot_info["area_id"] == matched_id:
            coord.active_remote_slot = slot_idx
            break
    bind_coordinator_area_listeners(coord)
    coord.schedule_persist_runtime_state()

    do_handoff = (
        coord.area_handoff_enabled
        if handoff_media is None
        else bool(handoff_media)
    )
    if do_handoff and media_map["speaker"]:
        prev_state = coord.hass.states.get(coord.active_speaker)
        auto_transfer = bool(
            sync_device_registry
            and prev_state
            and prev_state.state == STATE_PLAYING
            and coord.active_speaker != coord.local_speaker
        )
        coord.async_set_active_speaker(
            media_map["speaker"], transfer_queue=auto_transfer
        )
    else:
        coord.async_notify_listeners()

    if coord.on_area_changed_push_slots is not None:
        coord.create_background_task(
            coord.on_area_changed_push_slots(coord),
            f"latter_area_change_slots_{coord.device_slug}",
        )


def apply_ble_and_area_option_changes(
    coord: LatterCoordinator,
    *,
    configured_ble_tracking: bool,
    configured_default_area: str,
    area_follow: LatterAreaFollowController,
    set_last_areas: Callable[[str, str], None],
    clear_active_area_cb: Callable[[], None],
) -> tuple[bool, str]:
    """Reconcile native BLE tracking and default Area option changes; return updated `(ble, def_area)`."""
    new_ble = coord.native_ble_tracking_enabled
    new_def_area = str(coord.get_opt(CONF_DEFAULT_AREA) or "").strip()
    ble_changed = new_ble != configured_ble_tracking
    area_changed = new_def_area != configured_default_area
    if coord.is_ble_tag or not (ble_changed or area_changed):
        return configured_ble_tracking, configured_default_area
    esp_dev = get_bound_esphome_device(coord.hass, coord.esphome_device_id)
    esp_area = str(esp_dev.area_id or "").strip() if esp_dev else ""
    if not new_ble:
        area_follow.cancel()
        if ble_changed and not area_changed and not new_def_area:
            pinned = str(coord.active_area_id or esp_area or "").strip()
            if pinned:
                new_def_area = pinned
                coord.update_device_config(
                    {**coord.device_data, CONF_DEFAULT_AREA: new_def_area},
                    bump_prefs_seq=False,
                    mark_applied=True,
                )
        if coord.esphome_device_id:
            sync_esphome_device_area(
                coord.hass,
                coord.esphome_device_id,
                new_def_area,
                require_ble_proxy_area=False,
                allow_clear=True,
            )
        set_last_areas(new_def_area, new_def_area)
        if new_def_area:
            coord.async_set_active_area(new_def_area, sync_device_registry=False)
        else:
            clear_active_area_cb()
    else:
        bt = coord.ble_tracker
        has_ble_lock = bool(bt and bt.current_area_id)
        if area_changed and not has_ble_lock:
            fallback_target = new_def_area or esp_area
            if fallback_target:
                coord.async_set_active_area(
                    fallback_target, sync_device_registry=False
                )
            else:
                clear_active_area_cb()
    return new_ble, new_def_area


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
    if not coord.native_ble_tracking_enabled:
        if current_tracker is not None:
            current_tracker.async_stop()
        return None

    tracker = current_tracker
    eff_initial_addresses: list[str] = initial_matched_addresses
    if tracker is not None:
        if (
            getattr(tracker, "beacon_uuid", coord.ble_beacon_uuid)
            != coord.ble_beacon_uuid
            or getattr(tracker, "target_address", coord.ble_target_address)
            != coord.ble_target_address
        ):
            tracker.async_stop()
            tracker = None
            eff_initial_addresses = []
            if clear_matched_addresses is not None:
                clear_matched_addresses()
        else:
            tracker.configure_spatial_engine(
                scanner_offsets=coord.ble_scanner_offsets,
                area_signatures=coord.ble_area_signatures,
                ref_power_dbm=coord.ble_ref_power,
                attenuation=coord.ble_attenuation,
                max_radius_m=coord.ble_max_radius_m,
                max_velocity_mps=coord.ble_max_velocity_mps,
                away_timeout_s=float(coord.ble_away_timeout_s),
            )
    if tracker is None:
        hw_manifest = coord.hardware_manifest
        manifest_beacon = hw_manifest.get("beacon")
        tracker = LatterNativeBleTracker(
            hass=coord.hass,
            beacon_uuid=coord.ble_beacon_uuid,
            device_slug=coord.device_slug,
            on_area_detected=on_area_detected,
            scanner_offsets=coord.ble_scanner_offsets,
            area_signatures=coord.ble_area_signatures,
            ref_power_dbm=coord.ble_ref_power,
            attenuation=coord.ble_attenuation,
            max_radius_m=coord.ble_max_radius_m,
            max_velocity_mps=coord.ble_max_velocity_mps,
            away_timeout_s=float(coord.ble_away_timeout_s),
            target_address=coord.ble_target_address,
            esphome_device_id=coord.esphome_device_id,
            manifest_beacon=(
                manifest_beacon if isinstance(manifest_beacon, dict) else None
            ),
            should_hold_during_ble_sleep=coord.is_ble_sleep_expected,
            initial_matched_addresses=eff_initial_addresses,
            on_address_matched=on_address_matched,
            subentry_id=coord.subentry_id,
        )
        tracker.async_start()
    return tracker
