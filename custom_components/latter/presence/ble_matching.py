"""BLE target payload matching, entity metadata parsing, and scanner survey telemetry builders."""

from __future__ import annotations

from collections.abc import Mapping
import math
import re
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)

from ..hub_registry import peek_domain_data
from ..identity import iter_devices
from .ble_math import (
    EDDYSTONE_UUID_PREFIX,
    SIGNATURE_CAPTURE_WINDOW_SECONDS,
    SIGNATURE_RING_WINDOW_SECONDS,
    STALE_PROXY_SECONDS,
    TX_POWER_1M_DBM,
    resolve_companion_tx_ref_power_dbm,
    rssi_to_distance_m,
)
from .ble_registry import (
    SURVEY_RETENTION_SECONDS,
    extract_ibeacon_entity_identity,
    mac_to_int,
    normalize_uuid_hex,
    parse_ibeacon_identity,
    resolve_scanner_area_id,
)

if TYPE_CHECKING:
    from .ble_tracker import LatterNativeBleTracker

_UUID_HEX_LEN: Final = 32
_EDDYSTONE_NS_HEX_LEN: Final = 20
_IBEACON_FULL_BYTES: Final = 22
_EDDYSTONE_MIN_SVC_BYTES: Final = 12
_EDDYSTONE_UID_MIN_BYTES: Final = 18
_EDDYSTONE_FRAME_MASK: Final = 0xF0
_ESP_ADJACENT_MAC_DELTA: Final = 2
_MIN_PAIR_SCANNERS: Final = 2


def extract_entity_target_metadata(
    hass: HomeAssistant, st: Any, ent_entry: er.RegistryEntry | None
) -> tuple[str, tuple[str, int | None, int | None] | None, float | None]:
    """Extract `(current_mac, ibeacon_identity, entity_ref_power_dbm)` from a tracked entity state."""
    parsed_ib: tuple[str, int | None, int | None] | None = None
    cur_mac = ""
    ent_ref: float | None = None
    if st is not None:
        cur_mac = str(
            st.attributes.get("current_address")
            or st.attributes.get("mac")
            or st.attributes.get("address")
            or ""
        ).strip()
        raw_id = str(st.attributes.get("id") or st.attributes.get("uuid") or "").strip()
        if raw_id:
            parsed_ib = parse_ibeacon_identity(
                raw_id, st.attributes.get("major"), st.attributes.get("minor")
            )
        mp_raw = (
            st.attributes.get("Measured power")
            if st.attributes.get("Measured power") is not None
            else st.attributes.get("measured_power")
        )
        tx_lvl = (
            st.attributes.get("Transmitting power")
            if st.attributes.get("Transmitting power") is not None
            else st.attributes.get("transmitting_power")
        )
        ent_ref = resolve_companion_tx_ref_power_dbm(mp_raw, tx_lvl)
    if (
        parsed_ib is None
        and ent_entry is not None
        and ent_entry.platform == "ibeacon"
    ):
        parsed_ib = extract_ibeacon_entity_identity(hass, ent_entry, st)
    return cur_mac, parsed_ib, ent_ref


def fallback_device_mac_for_entity(
    hass: HomeAssistant, ent_entry: er.RegistryEntry | None
) -> str:
    """Resolve fallback BLE MAC from the Device Registry entry owning `ent_entry`."""
    if ent_entry is None or not ent_entry.device_id:
        return ""
    dev_entry = dr.async_get(hass).async_get(ent_entry.device_id)
    if not isinstance(dev_entry, dr.DeviceEntry):
        return ""
    for _ct, cv in dev_entry.connections:
        if mac_to_int(str(cv)) is not None:
            return str(cv)
    for _dom, iv in dev_entry.identifiers:
        if mac_to_int(str(iv)) is not None:
            return str(iv)
    return ""


def parse_explicit_non_entity_target(
    raw_target: str,
) -> tuple[str | None, int | None, int | None, str | None]:
    """Parse explicit iBeacon UUID[-Major-Minor] or Eddystone namespace into `(uuid_hex, major, minor, eddy_ns)`."""
    stripped = raw_target.strip()
    if not stripped.lower().startswith(("eddystone:", "bthome:")):
        parsed_direct = parse_ibeacon_identity(stripped)
        if parsed_direct is not None:
            return parsed_direct[0], parsed_direct[1], parsed_direct[2], None
    for prefix in ("eddystone:", "ibeacon:", "bthome:"):
        if stripped.lower().startswith(prefix):
            stripped = stripped[len(prefix) :].strip()
            break
    hex_only = re.sub(r"[^0-9a-f]", "", stripped.lower())
    if len(hex_only) == _UUID_HEX_LEN:
        return hex_only, None, None, None
    if len(hex_only) == _EDDYSTONE_NS_HEX_LEN:
        return None, None, None, hex_only
    norm_u = normalize_uuid_hex(stripped.split(":", 1)[0])
    if len(norm_u) == _UUID_HEX_LEN:
        return norm_u, None, None, None
    if len(norm_u) == _EDDYSTONE_NS_HEX_LEN:
        return None, None, None, norm_u
    return None, None, None, None


def matches_ibeacon_payload(
    apple_bytes: bytes,
    *,
    target_uuid_hex: str,
    explicit_major: int | None,
    explicit_minor: int | None,
    expected_major: int | None,
    expected_minor: int | None,
    has_esphome_device_id: bool,
) -> bool:
    """Match an Apple iBeacon manufacturer payload against target UUID and expected major/minor."""
    if apple_bytes[2:18].hex().lower() != target_uuid_hex:
        return False
    major_val = (apple_bytes[18] << 8) | apple_bytes[19]
    minor_val: int | None = (
        (apple_bytes[20] << 8) | apple_bytes[21]
        if len(apple_bytes) >= _IBEACON_FULL_BYTES
        else None
    )
    major_mismatch = (
        major_val != expected_major
        if explicit_major is not None
        else (
            expected_major is not None
            and expected_major >= 0
            and major_val != expected_major
        )
    )
    if major_mismatch:
        return False
    if explicit_minor is not None:
        return minor_val == expected_minor
    if explicit_major is not None:
        return True
    return (
        minor_val == expected_minor
        if (expected_minor is not None and expected_minor >= 0)
        else not has_esphome_device_id
    )


def matches_eddystone_service_data(
    service_data: Mapping[str, bytes],
    *,
    target_uuid_hex: str,
    target_eddystone_namespace_hex: str,
) -> bool:
    """Match an Eddystone-UID service data frame against 32-hex UID or 20-hex namespace."""
    for svc_uuid, svc_bytes in service_data.items():
        u_low = str(svc_uuid).lower()
        if (
            (u_low.startswith(EDDYSTONE_UUID_PREFIX) or u_low == "feaa")
            and isinstance(svc_bytes, (bytes, bytearray))
            and len(svc_bytes) >= _EDDYSTONE_MIN_SVC_BYTES
        ):
            raw_b = bytes(svc_bytes)
            if len(raw_b) >= _EDDYSTONE_UID_MIN_BYTES and (raw_b[0] & _EDDYSTONE_FRAME_MASK) == 0x00:
                uid_32 = raw_b[2:18].hex().lower()
                ns_20 = raw_b[2:12].hex().lower()
                if target_uuid_hex and uid_32 == target_uuid_hex:
                    return True
                if (
                    target_eddystone_namespace_hex
                    and ns_20 == target_eddystone_namespace_hex
                ):
                    return True
    return False


def resolve_scanner_display_name(
    tracker: LatterNativeBleTracker,
    scanner_source: str,
    registered_names: Mapping[str, str],
) -> str:
    """Resolve human-readable display name for a BLE scanner source MAC with registry-rev cache."""
    norm = scanner_source.strip().upper()
    if registered_names.get(norm):
        return registered_names[norm]
    st = tracker._scanner_states.get(norm)
    if st is not None and st.scanner_name and st.scanner_name.upper() != norm:
        return st.scanner_name
    domain_data = peek_domain_data(tracker.hass)
    idx = domain_data.area_state_index if domain_data is not None else None
    reg_rev = idx.registry_rev if idx is not None and idx.started else -1
    if (
        reg_rev >= 0
        and (cached := tracker._scanner_name_cache.get(norm)) is not None
        and cached[0] == reg_rev
    ):
        return cached[1]
    resolved = norm
    if (src_int := mac_to_int(norm)) is not None:
        for dev in iter_devices(dr.async_get(tracker.hass)):
            for _ct, cv in dev.connections:
                c_int = mac_to_int(str(cv))
                if (
                    c_int is not None
                    and abs(src_int - c_int) <= _ESP_ADJACENT_MAC_DELTA
                    and (lbl := str(dev.name_by_user or dev.name or "").strip())
                ):
                    resolved = lbl
                    break
            if resolved != norm:
                break
    if reg_rev >= 0:
        if len(tracker._scanner_name_cache) >= 64:
            tracker._scanner_name_cache.clear()
        tracker._scanner_name_cache[norm] = (reg_rev, resolved)
    return resolved


def build_scanner_calibration_row(
    tracker: LatterNativeBleTracker,
    src: str,
    now: float,
    registered_names: Mapping[str, str],
    area_reg: ar.AreaRegistry,
) -> dict[str, Any]:
    """Build one scanner calibration/survey telemetry row for Studio."""
    ref_shift = tracker.effective_ref_power_dbm - TX_POWER_1M_DBM
    winner_src = tracker.closest_scanner.strip().upper() if tracker.closest_scanner else ""
    area_id = resolve_scanner_area_id(tracker.hass, src) or ""
    area_obj = area_reg.async_get_area(area_id) if area_id else None
    offset_db = round(tracker._get_scanner_offset(src), 1)
    st = tracker._scanner_states.get(src)

    obs_sample: tuple[int, float, float] | None = None
    if st is not None and st.packet_count > 0:
        obs_sample = (int(st.raw_rssi), st.x_dbm, max(0.0, now - st.last_obs_time))
    elif src in tracker._unmapped_rssi:
        un_raw, un_ts = tracker._unmapped_rssi[src]
        obs_sample = (int(un_raw), float(un_raw), max(0.0, now - un_ts))

    raw_rssi: int | None = None
    effective_rssi: int | None = None
    dist_m: float | None = None
    age_s: int | None = None
    is_fresh = False
    packet_count = int(st.packet_count) if st is not None else 0
    packet_rate_hz: float | None = None
    if obs_sample is not None and obs_sample[2] <= SURVEY_RETENTION_SECONDS:
        raw_rssi, x_val, elapsed = obs_sample
        norm_dbm = x_val + offset_db - ref_shift
        effective_rssi = round(norm_dbm)
        dist_m = rssi_to_distance_m(norm_dbm, attenuation=tracker._attenuation)
        age_s = round(elapsed)
        is_fresh = elapsed <= STALE_PROXY_SECONDS
        if st is not None and st.ring_buffer:
            recent_ts = [
                ts
                for ts, _val in st.ring_buffer
                if (now - ts) <= SIGNATURE_CAPTURE_WINDOW_SECONDS
            ]
            if len(recent_ts) >= _MIN_PAIR_SCANNERS:
                span_s = max(1.0, recent_ts[-1] - recent_ts[0])
                packet_rate_hz = round(len(recent_ts) / span_s, 2)
            elif len(recent_ts) == 1:
                packet_rate_hz = round(1.0 / max(1.0, now - recent_ts[0]), 2)
            else:
                packet_rate_hz = 0.0

    return {
        "scanner_source": src,
        "scanner_name": resolve_scanner_display_name(tracker, src, registered_names),
        "area_id": area_id,
        "area_name": area_obj.name if area_obj else "",
        "raw_rssi": raw_rssi,
        "offset_db": offset_db,
        "effective_rssi": effective_rssi,
        "distance_m": dist_m,
        "age_seconds": age_s,
        "packet_count": packet_count,
        "packet_rate_hz": packet_rate_hz,
        "is_fresh": is_fresh,
        "is_winner": bool(is_fresh and tracker.current_area_id and src == winner_src),
    }


def capture_area_signature_vector(
    tracker: LatterNativeBleTracker, now: float
) -> dict[str, dict[str, float | int]]:
    """Capture normalized 1 m-equivalent multi-scanner RSSI vector across recent scanners (`<= 15 s`)."""
    ref_shift = tracker.effective_ref_power_dbm - TX_POWER_1M_DBM
    captured: dict[str, dict[str, float | int]] = {}
    for src, st in tracker._scanner_states.items():
        if st.packet_count <= 0 or (now - st.last_obs_time) > SIGNATURE_CAPTURE_WINDOW_SECONDS:
            continue
        shift = tracker._get_scanner_offset(src) - ref_shift
        samples = (
            [f + shift for ts, f in st.ring_buffer if (now - ts) <= SIGNATURE_RING_WINDOW_SECONDS]
            or [f + shift for ts, f in st.ring_buffer if (now - ts) <= SIGNATURE_CAPTURE_WINDOW_SECONDS]
            or [st.x_dbm + shift]
        )
        n_cnt = len(samples)
        mean_val = sum(samples) / float(n_cnt)
        variance = sum((v - mean_val) ** 2 for v in samples) / float(n_cnt) if n_cnt > 1 else 0.0
        captured[src] = {"mean": round(mean_val, 1), "std": round(max(2.5, math.sqrt(variance)), 1), "n": n_cnt}
    return captured
