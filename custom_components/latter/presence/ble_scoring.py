"""BLE Kalman RSSI filtering, pairwise-differential vector signature scoring, and fabric port."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Mapping
import math
from typing import Any, Final, Protocol

from homeassistant.core import HomeAssistant

from ..hub_registry import peek_domain_data
from ..identity import (
    ESPRESSIF_BT_FROM_DEV_OFFSETS,
    device_mac_candidates,
    get_bound_esphome_device,
)
from ..protocol_codec import parse_float
from .ble_math import (
    CROSS_FLOOR_ATTENUATION_DB,
    KALMAN_MEASUREMENT_VAR,
    SIGNATURE_CAPTURE_WINDOW_SECONDS,
    SIGNATURE_ERR_SLOPE,
    SIGNATURE_MATCH_BONUS_DB,
    SIGNATURE_MAX_COMBINED_ERR_DB,
    SIGNATURE_PEAK_SCORE_DBM,
    SIGNATURE_RING_MAX_SAMPLES,
    SILENCE_DECAY_DB_PER_S,
    SILENCE_GRACE_SECONDS,
    STALE_PROXY_SECONDS,
    ScannerObservationState,
    continuous_distance_m,
    distance_m_to_norm_dbm,
)

_MEDIAN_WINDOW_LEN: Final = 3
_INITIAL_KALMAN_VAR: Final = 6.0
_MIN_OBS_DT_S: Final = 0.05
_CLOCK_SKEW_RESET_S: Final = -1.0
_SPIKE_THRESHOLD_DB: Final = 6.0
_MAX_SPIKE_Q_VAR: Final = 36.0
_MIN_CONT_DIST_M: Final = 0.05
_APPROACH_VELOCITY_MULTIPLIER: Final = 2.5
_LOS_BREAK_BYPASS_DBM: Final = -68.0
_LOS_BREAK_CONSECUTIVE_PKTS: Final = 2
_MIN_PAIR_SCANNERS: Final = 2
_SIG_MISSING_MIN_MU_DBM: Final = -78.0
_SIG_UNEXPECTED_MIN_DBM: Final = -75.0
_SCORE_ROUND_DIGITS: Final = 6


class BleFabricPort(Protocol):
    """Port implemented by `LatterBleFabric` without introducing a tracker -> fabric import cycle."""

    def has_tracker(self, tracker: Any) -> bool:
        """Return True if `tracker` is currently registered on the fabric."""

    def register_tracker(self, tracker: Any) -> None:
        """Register `tracker` with the shared passive BLE scanner fabric."""

    def unregister_tracker(self, tracker: Any) -> None:
        """Unregister `tracker` from the shared BLE scanner fabric."""

    def sync_tracker_addresses(self) -> None:
        """Refresh per-MAC advertisement subscriptions across active trackers."""

    def seed_tracker_from_scanners_once(
        self, tracker: Any, *, only_address: str = ""
    ) -> None:
        """Seed `tracker` from live Home Assistant Bluetooth scanner state."""

    def notify_occupancy_listeners(self) -> None:
        """Notify subscribed Area and person occupancy entities."""

    def notify_distance_listeners(self) -> None:
        """Notify subscribed diagnostic distance sensors on same-Area RSSI changes."""

    def emit_survey_delta(self, tracker: Any) -> None:
        """Push live survey telemetry for `tracker` to active Studio subscribers."""


_DEFAULT_BLE_FABRIC_FACTORY: Callable[[HomeAssistant], BleFabricPort] | None = None


def register_ble_fabric_factory(
    factory: Callable[[HomeAssistant], BleFabricPort],
) -> None:
    """Register the `LatterBleFabric` constructor without a `ble_scoring -> ble_fabric` cycle."""
    global _DEFAULT_BLE_FABRIC_FACTORY
    _DEFAULT_BLE_FABRIC_FACTORY = factory


def get_active_ble_fabric(
    hass: HomeAssistant, *, create: bool = False
) -> BleFabricPort | None:
    """Return the active `LatterBleFabric` (creating it via registered factory when `create=True`)."""
    domain_data = peek_domain_data(hass)
    if domain_data is not None and domain_data.ble_fabric is not None:
        fabric_existing: BleFabricPort = domain_data.ble_fabric
        return fabric_existing
    if create and _DEFAULT_BLE_FABRIC_FACTORY is not None:
        return _DEFAULT_BLE_FABRIC_FACTORY(hass)
    return None


def discover_target_device_macs(
    hass: HomeAssistant, esphome_device_id: str | None
) -> set[int]:
    """Find directed Wi-Fi/BLE MAC address integers (`STA + (0, 1, 2)`) for a bound ESPHome device."""
    dev = get_bound_esphome_device(hass, esphome_device_id)
    if dev is None:
        return set()

    return {
        m_int + offset
        for _mac_str, m_int in device_mac_candidates(dev)
        for offset in ESPRESSIF_BT_FROM_DEV_OFFSETS
    }


def _median_of_recent_samples(samples: deque[tuple[float, float]]) -> float:
    n = len(samples)
    if n == 1:
        return samples[0][1]
    if n == 2:
        return 0.5 * (samples[0][1] + samples[1][1])
    a, b, c = samples[0][1], samples[1][1], samples[2][1]
    if a > b:
        a, b = b, a
    if b > c:
        b, c = c, b
    return a if a > b else b


def _apply_asymmetric_velocity_gate(
    *,
    prev_x_dbm: float,
    pre_dbm: float,
    offset_db: float,
    ref_shift: float,
    attenuation: float,
    max_step_m: float,
    los_break_bypass: bool = False,
) -> float:
    """Clamp receding multipath fades at `1.0x` velocity while allowing `2.5x` approach + LOS-break bypass."""
    prev_norm = prev_x_dbm + offset_db - ref_shift
    cand_norm = pre_dbm + offset_db - ref_shift
    prev_dist = continuous_distance_m(prev_norm, attenuation)
    cand_dist = continuous_distance_m(cand_norm, attenuation)
    if pre_dbm < prev_x_dbm:
        max_allowed_dist = prev_dist + max_step_m
        if cand_dist > max_allowed_dist:
            return distance_m_to_norm_dbm(max_allowed_dist, attenuation) - offset_db + ref_shift
        return pre_dbm
    if pre_dbm > prev_x_dbm:
        if los_break_bypass:
            return pre_dbm
        min_allowed_dist = max(
            _MIN_CONT_DIST_M,
            prev_dist - (_APPROACH_VELOCITY_MULTIPLIER * max_step_m),
        )
        if cand_dist < min_allowed_dist:
            return distance_m_to_norm_dbm(min_allowed_dist, attenuation) - offset_db + ref_shift
        return pre_dbm
    return pre_dbm


def update_scanner_kalman_state(
    scanner_states: dict[str, ScannerObservationState],
    norm_source: str,
    raw_rssi: int,
    obs_time: float,
    scanner_name: str,
    *,
    offset_db: float,
    ref_shift: float,
    attenuation: float,
    max_velocity_mps: float,
) -> ScannerObservationState:
    """Update per-scanner 3-sample median, symmetric velocity-gated Kalman filter, and ring buffer."""
    st = scanner_states.get(norm_source)
    raw_f = float(raw_rssi)
    if st is None:
        st = ScannerObservationState(
            source=norm_source,
            scanner_name=scanner_name or norm_source,
            raw_rssi=int(raw_rssi),
            recent_raw=deque(((obs_time, raw_f),), maxlen=_MEDIAN_WINDOW_LEN),
            x_dbm=raw_f,
            p_var=_INITIAL_KALMAN_VAR,
            last_obs_time=obs_time,
            packet_count=1,
            ring_buffer=deque(((obs_time, raw_f),), maxlen=SIGNATURE_RING_MAX_SAMPLES),
        )
        scanner_states[norm_source] = st
        return st

    if scanner_name and scanner_name.upper() != norm_source:
        st.scanner_name = scanner_name
    st.raw_rssi = int(raw_rssi)
    dt_raw = obs_time - st.last_obs_time

    if st.packet_count <= 0 or dt_raw > STALE_PROXY_SECONDS or dt_raw < _CLOCK_SKEW_RESET_S:
        st.recent_raw.clear()
        st.recent_raw.append((obs_time, raw_f))
        st.x_dbm = raw_f
        st.p_var = _INITIAL_KALMAN_VAR
        st.last_obs_time = obs_time
        st.packet_count = 1
    else:
        dt = max(_MIN_OBS_DT_S, dt_raw)
        while st.recent_raw and (obs_time - st.recent_raw[0][0]) > STALE_PROXY_SECONDS:
            st.recent_raw.popleft()
        st.recent_raw.append((obs_time, raw_f))

        pre_dbm = _median_of_recent_samples(st.recent_raw)
        los_break = (
            len(st.recent_raw) >= _LOS_BREAK_CONSECUTIVE_PKTS
            and st.recent_raw[-1][1] > _LOS_BREAK_BYPASS_DBM
            and st.recent_raw[-2][1] > _LOS_BREAK_BYPASS_DBM
        )
        gated_dbm = _apply_asymmetric_velocity_gate(
            prev_x_dbm=st.x_dbm,
            pre_dbm=pre_dbm,
            offset_db=offset_db,
            ref_shift=ref_shift,
            attenuation=attenuation,
            max_step_m=max_velocity_mps * dt,
            los_break_bypass=los_break,
        )

        q_var = 2.5 * dt
        delta_gated = abs(gated_dbm - st.x_dbm)
        if delta_gated > _SPIKE_THRESHOLD_DB:
            q_var += min(_MAX_SPIKE_Q_VAR, 0.25 * (delta_gated**2))
        p_pred = st.p_var + q_var
        kalman_gain = p_pred / (p_pred + KALMAN_MEASUREMENT_VAR)
        st.x_dbm = st.x_dbm + kalman_gain * (gated_dbm - st.x_dbm)
        st.p_var = (1.0 - kalman_gain) * p_pred
        st.last_obs_time = max(st.last_obs_time, obs_time)
        st.packet_count += 1

    while st.ring_buffer and (obs_time - st.ring_buffer[0][0]) > SIGNATURE_CAPTURE_WINDOW_SECONDS:
        st.ring_buffer.popleft()
    st.ring_buffer.append((obs_time, st.x_dbm))
    return st


def _compute_pairwise_diff_rmse(
    src_meta: list[tuple[str, float, float, float, float]],
    fallback_rmse: float,
) -> float:
    pair_sq_err = 0.0
    pair_weight = 0.0
    for idx_a, (_src_a, mu_a, sig_a, w_a, eff_a) in enumerate(src_meta):
        for _src_b, mu_b, sig_b, w_b, eff_b in src_meta[idx_a + 1 :]:
            pw = math.sqrt(w_a * w_b)
            obs_delta = eff_a - eff_b
            sig_delta = mu_a - mu_b
            sigma_pair = math.hypot(sig_a, sig_b)
            p_err = abs(obs_delta - sig_delta) * (4.24264 / sigma_pair)
            pair_sq_err += pw * (p_err**2)
            pair_weight += pw
    return math.sqrt(pair_sq_err / pair_weight) if pair_weight > 0.0 else fallback_rmse


def score_signature_vector(
    area_id: str,
    sig: Mapping[str, Any],
    *,
    fresh_norm: Mapping[str, float],
    fresh_ages: Mapping[str, float],
    resolve_scanner_area: Callable[[str], str | None],
    is_cross_floor: Callable[[str], bool],
) -> tuple[float, str] | None:
    """Score `area_id` using joint multi-scanner Gaussian + pairwise-differential vector matching."""
    sig_scanners = sig.get("scanners")
    if not isinstance(sig_scanners, Mapping) or not sig_scanners or not fresh_norm:
        return None

    matched_srcs = [src for src in sig_scanners if src in fresh_norm]
    if not matched_srcs:
        return None

    weighted_sq_err = 0.0
    total_weight = 0.0
    missing_penalty = 0.0
    src_meta: list[tuple[str, float, float, float, float]] = []

    for src, stats in sig_scanners.items():
        if not isinstance(stats, Mapping):
            continue
        mu = float(stats.get("mean", -75.0))
        sigma = max(2.5, float(stats.get("std", 3.5)))
        w = max(0.25, min(2.0, (mu - (-95.0)) / 25.0))
        if src in fresh_norm:
            diff = fresh_norm[src] - mu
            if diff > 0.0 and resolve_scanner_area(src) == area_id:
                diff *= 0.15
            eff_err = abs(diff) * (3.0 / sigma)
            weighted_sq_err += w * (eff_err**2)
            total_weight += w
            src_meta.append((src, mu, sigma, w, mu + diff))
        elif mu >= _SIG_MISSING_MIN_MU_DBM:
            missing_penalty += 6.0 + 0.65 * (mu - _SIG_MISSING_MIN_MU_DBM)

    if total_weight <= 0.0 or not src_meta:
        return None

    unexpected_penalty = sum(
        0.75 * (obs_val - _SIG_MISSING_MIN_MU_DBM)
        for obs_src, obs_val in fresh_norm.items()
        if obs_src not in sig_scanners and obs_val >= _SIG_UNEXPECTED_MIN_DBM
    )
    abs_rmse_db = math.sqrt(weighted_sq_err / total_weight)

    if len(src_meta) >= _MIN_PAIR_SCANNERS:
        diff_rmse_db = _compute_pairwise_diff_rmse(src_meta, abs_rmse_db)
        combined_err_db = (
            0.45 * abs_rmse_db
            + 0.55 * diff_rmse_db
            + missing_penalty
            + unexpected_penalty
        )
    else:
        single_pen = 3.0 if len(sig_scanners) >= _MIN_PAIR_SCANNERS else 0.0
        combined_err_db = (
            abs_rmse_db + missing_penalty + unexpected_penalty + single_pen
        )

    if combined_err_db > SIGNATURE_MAX_COMBINED_ERR_DB:
        return None

    max_spot_mu = max(
        (
            float(st.get("mean", -75.0))
            for st in sig_scanners.values()
            if isinstance(st, Mapping)
        ),
        default=-75.0,
    )
    spot_peak_dbm = min(
        SIGNATURE_PEAK_SCORE_DBM,
        max_spot_mu + SIGNATURE_MATCH_BONUS_DB,
    )
    min_age_s = min(fresh_ages[s] for s in matched_srcs)
    decay_db = SILENCE_DECAY_DB_PER_S * max(0.0, min_age_s - SILENCE_GRACE_SECONDS)
    score = spot_peak_dbm - (SIGNATURE_ERR_SLOPE * combined_err_db) - decay_db
    if is_cross_floor(area_id):
        score -= CROSS_FLOOR_ATTENUATION_DB

    best_src = min(
        matched_srcs,
        key=lambda s: (-round(fresh_norm[s], _SCORE_ROUND_DIGITS), s),
    )
    return score, best_src


def score_signature_area(
    area_id: str,
    sig: Mapping[str, Any],
    *,
    fresh_norm: Mapping[str, float],
    fresh_ages: Mapping[str, float],
    resolve_scanner_area: Callable[[str], str | None],
    is_cross_floor: Callable[[str], bool],
) -> tuple[float, str, Mapping[str, Any]] | None:
    """Evaluate all saved training spots for `area_id` and return the highest-scoring spot."""
    spots = sig.get("spots")
    if not isinstance(spots, list) or not spots:
        return None
    best: tuple[float, str, Mapping[str, Any]] | None = None
    for spot in spots:
        if not isinstance(spot, Mapping):
            continue
        res = score_signature_vector(
            area_id,
            spot,
            fresh_norm=fresh_norm,
            fresh_ages=fresh_ages,
            resolve_scanner_area=resolve_scanner_area,
            is_cross_floor=is_cross_floor,
        )
        if res is None:
            continue
        sp_score, sp_best_src = res
        sp_scanners = spot.get("scanners")
        if not isinstance(sp_scanners, Mapping):
            continue
        if best is None or sp_score > best[0]:
            best = (sp_score, sp_best_src, sp_scanners)
    return best


def _clamp_float_param(val: object, low: float, high: float, default: float) -> float:
    return max(low, min(high, parse_float(val, default)))
