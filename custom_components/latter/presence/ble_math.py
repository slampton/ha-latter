"""Pure-stdlib BLE spatial scoring math, path-loss distance, and Voice Follows Me dwell gate."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
import math
import re
from typing import Any, Final

from ..const import DEFAULT_BLE_ATTENUATION
from ..protocol_specs import STUDIO_LIMITS

HYSTERESIS_DB: Final = 5.0
RSSI_HYSTERESIS_DEADBAND_DBM: Final = 3.0
FAST_OVERRIDE_DB: Final = 8.0
CROSS_FLOOR_ATTENUATION_DB: Final = 6.0
STALE_PROXY_SECONDS: Final = 18.0
SILENCE_GRACE_SECONDS: Final = 6.5
SILENCE_DECAY_DB_PER_S: Final = 1.0
MIN_HOLD_SECONDS: Final = 4.0
MIN_WINNING_RSSI_DBM: Final = -88.0
NO_SIGNAL_RSSI_DBM: Final = -100.0
TX_POWER_1M_DBM: Final = -59.0
PATH_LOSS_EXPONENT: Final = DEFAULT_BLE_ATTENUATION
CORROBORATION_BONUS_DB: Final = 1.5
CORROBORATION_MIN_DBM: Final = -82.0
SIGNATURE_PEAK_SCORE_DBM: Final = -45.0
SIGNATURE_MATCH_BONUS_DB: Final = 6.5
SIGNATURE_ERR_SLOPE: Final = 1.75
SIGNATURE_MAX_COMBINED_ERR_DB: Final = 11.0
MAX_SIGNATURE_SPOTS: Final[int] = int(STUDIO_LIMITS["ble_signature_spots_max"])
SIGNATURE_RING_WINDOW_SECONDS: Final = 12.0
SIGNATURE_CAPTURE_WINDOW_SECONDS: Final = 15.0
SIGNATURE_RING_MAX_SAMPLES: Final = 32
WAKE_COALESCE_SECONDS: Final = 0.35
KALMAN_MEASUREMENT_VAR: Final = 9.0
EDDYSTONE_UUID_PREFIX: Final = "0000feaa"
BLE_OFFSET_MAX_DB: Final[float] = float(STUDIO_LIMITS["ble_offset_max_db"])
BLE_OFFSET_ZERO_EPS: Final = 0.1
BLE_REF_MIN_DBM: Final[int] = int(STUDIO_LIMITS["ble_ref_power_min_dbm"])
BLE_REF_MAX_DBM: Final[int] = int(STUDIO_LIMITS["ble_ref_power_max_dbm"])
BLE_ATTEN_MIN: Final[float] = float(STUDIO_LIMITS["ble_attenuation_min"])
BLE_ATTEN_MAX: Final[float] = float(STUDIO_LIMITS["ble_attenuation_max"])
BLE_RADIUS_MIN_M: Final[float] = float(STUDIO_LIMITS["ble_max_radius_min_m"])
BLE_RADIUS_MAX_M: Final[float] = float(STUDIO_LIMITS["ble_max_radius_max_m"])
BLE_VEL_MIN_MPS: Final[float] = float(STUDIO_LIMITS["ble_max_velocity_min_mps"])
BLE_VEL_MAX_MPS: Final[float] = float(STUDIO_LIMITS["ble_max_velocity_max_mps"])
BLE_AWAY_MIN_S: Final[int] = int(STUDIO_LIMITS["ble_away_timeout_min_s"])
BLE_AWAY_MAX_S: Final[int] = int(STUDIO_LIMITS["ble_away_timeout_max_s"])
DWELL_MIN_S: Final[int] = int(STUDIO_LIMITS["area_follow_dwell_min_s"])
DWELL_MAX_S: Final[int] = int(STUDIO_LIMITS["area_follow_dwell_max_s"])
COMPANION_TX_POWER_1M_DBM: Final[dict[str, float]] = {
    "ultralow": -81.0,
    "low": -75.0,
    "medium": -67.0,
    "high": -59.0,
}

NON_AREA_STATES: Final[frozenset[str]] = frozenset(
    {"", "unknown", "unavailable", "none", "away", "not_home"}
)

_MIN_REF_POWER_DBM: Final = -90.0
_MAX_REF_POWER_DBM: Final = -30.0
_DEFAULT_TX_TOLERANCE_DB: Final = 0.5
_MIN_CORROBORATED_PACKETS: Final = 2
_SCORE_ROUND_DIGITS: Final = 6
_PATH_LOSS_SCALE: Final = 10.0
_MIN_REPORTED_DIST_M: Final = 0.2
_MAX_REPORTED_DIST_M: Final = 50.0
_MIN_CONTINUOUS_DIST_M: Final = 0.05
_MAX_CONTINUOUS_DIST_M: Final = 100.0
_CLOCK_TOLERANCE_S: Final = 0.25


def normalize_ble_scanner_offsets(
    raw: object,
    *,
    max_entries: int | None = None,
    max_key_len: int | None = None,
    strict: bool = False,
) -> dict[str, float]:
    """Sanitize per-scanner RSSI calibration offsets (`-25.0..+25.0 dB`, pruning `|val| < 0.1`)."""
    if not isinstance(raw, Mapping):
        if strict:
            raise ValueError("ble_scanner_offsets must be a mapping")
        return {}
    out: dict[str, float] = {}
    if max_entries is not None and len(raw) > max_entries and strict:
        raise ValueError(f"ble_scanner_offsets supports at most {max_entries} entries")
    items = list(raw.items())[:max_entries] if max_entries is not None else raw.items()
    for key, val_raw in items:
        src_k = str(key or "").strip().upper()
        if max_key_len is not None:
            src_k = src_k[:max_key_len]
        if not src_k:
            if strict:
                raise ValueError("ble_scanner_offsets keys cannot be empty")
            continue
        if isinstance(val_raw, bool) or not isinstance(val_raw, (int, float, str)):
            if strict:
                raise ValueError(f"ble_scanner_offsets[{src_k}] must be a number")
            continue
        try:
            parsed = float(val_raw)
        except (TypeError, ValueError):
            if strict:
                raise ValueError(f"ble_scanner_offsets[{src_k}] must be a number") from None
            continue
        if not math.isfinite(parsed):
            if strict:
                raise ValueError(f"ble_scanner_offsets[{src_k}] must be finite")
            continue
        clamped = round(max(-BLE_OFFSET_MAX_DB, min(BLE_OFFSET_MAX_DB, parsed)), 1)
        if abs(clamped) >= BLE_OFFSET_ZERO_EPS:
            out[src_k] = clamped
    return out


def safe_rssi_int(val: object) -> int | None:
    """Coerce raw RSSI to `int`, rejecting booleans, `NaN`/`Inf`, and non-numeric values."""
    if val is None or isinstance(val, bool) or not isinstance(val, (int, float, str)):
        return None
    if isinstance(val, float) and not math.isfinite(val):
        return None
    try:
        parsed = float(val)
        if not math.isfinite(parsed):
            return None
        return int(parsed)
    except (TypeError, ValueError, OverflowError):
        return None


def resolve_companion_tx_ref_power_dbm(
    measured_power: object, tx_power_level: object
) -> float | None:
    """Resolve 1 m reference power for a Home Assistant Companion App BLE Transmitter.

    Android's Companion App defaults `Transmitting power` to `ultraLow` (-21 dBm TX) while
    leaving `Measured power` at the uncalibrated `-59` default (both in entity attributes
    and iBeacon byte 22). When `Measured power` is unset or left at `-59`, compensate using
    the reported `Transmitting power` tier so 1 m path-loss and Area Signatures stay aligned.
    """
    mp_f: float | None = None
    if (
        measured_power is not None
        and not isinstance(measured_power, bool)
        and isinstance(measured_power, (int, float, str))
    ):
        try:
            cand = float(measured_power)
            if math.isfinite(cand) and _MIN_REF_POWER_DBM <= cand <= _MAX_REF_POWER_DBM:
                mp_f = cand
        except (TypeError, ValueError):
            mp_f = None
    tx_key = re.sub(r"[^a-z]", "", str(tx_power_level or "").lower())
    if tx_key in COMPANION_TX_POWER_1M_DBM and (
        mp_f is None or abs(mp_f - TX_POWER_1M_DBM) < _DEFAULT_TX_TOLERANCE_DB
    ):
        return COMPANION_TX_POWER_1M_DBM[tx_key]
    return mp_f


def within_rssi_deadband(prev_rssi: float | None, new_rssi: float) -> bool:
    """Return True when `new_rssi` stays within the 3.0 dBm hysteresis deadband of `prev_rssi`."""
    if prev_rssi is None:
        return False
    return abs(float(new_rssi) - float(prev_rssi)) < RSSI_HYSTERESIS_DEADBAND_DBM


@dataclass(frozen=True)
class AreaDecision:
    """Outcome of one Area evaluation."""

    best_area_id: str
    best_score: float
    current_score: float
    switch: bool


def decide_area(
    scores: Mapping[str, float],
    current_area_id: str | None,
    now: float,
    last_switch: float,
    *,
    challenger_packet_count: int = _MIN_CORROBORATED_PACKETS,
) -> AreaDecision | None:
    """Pick the best-scoring Area and decide whether the Device moves there."""
    if not scores:
        return None
    best_area_id, best_score = min(
        scores.items(),
        key=lambda item: (
            -round(item[1], _SCORE_ROUND_DIGITS),
            item[0] != current_area_id,
            item[0],
        ),
    )
    if best_score < MIN_WINNING_RSSI_DBM:
        return None
    if current_area_id is None:
        return AreaDecision(best_area_id, best_score, NO_SIGNAL_RSSI_DBM, True)
    if best_area_id == current_area_id:
        return AreaDecision(best_area_id, best_score, best_score, False)
    current_score = scores.get(current_area_id, NO_SIGNAL_RSSI_DBM)
    delta_db = best_score - current_score
    fast_override_ok = delta_db >= FAST_OVERRIDE_DB and (
        challenger_packet_count >= _MIN_CORROBORATED_PACKETS
        or current_area_id not in scores
    )
    switch = fast_override_ok or (
        (now - last_switch) >= MIN_HOLD_SECONDS and delta_db >= HYSTERESIS_DB
    )
    return AreaDecision(best_area_id, best_score, current_score, switch)


def rssi_to_distance_m(
    rssi_dbm: float,
    *,
    ref_power_dbm: float = TX_POWER_1M_DBM,
    attenuation: float = PATH_LOSS_EXPONENT,
) -> float:
    """Estimate distance in meters with a log-distance path-loss model."""
    eff_n = max(1.0, float(attenuation))
    raw_dist = math.pow(
        10.0,
        (float(ref_power_dbm) - float(rssi_dbm)) / (_PATH_LOSS_SCALE * eff_n),
    )
    return round(max(_MIN_REPORTED_DIST_M, min(_MAX_REPORTED_DIST_M, raw_dist)), 1)


def continuous_distance_m(norm_dbm: float, attenuation: float) -> float:
    """Return unrounded distance in meters for continuous velocity gating."""
    eff_n = max(1.0, float(attenuation))
    raw_dist = math.pow(
        10.0,
        (TX_POWER_1M_DBM - float(norm_dbm)) / (_PATH_LOSS_SCALE * eff_n),
    )
    return max(_MIN_CONTINUOUS_DIST_M, min(_MAX_CONTINUOUS_DIST_M, raw_dist))


def distance_m_to_norm_dbm(dist_m: float, attenuation: float) -> float:
    """Return the analytical inverse of `continuous_distance_m` in normalized 1 m-equivalent dBm."""
    eff_n = max(1.0, float(attenuation))
    return TX_POWER_1M_DBM - (
        _PATH_LOSS_SCALE * eff_n * math.log10(max(_MIN_CONTINUOUS_DIST_M, float(dist_m)))
    )


@dataclass
class ScannerObservationState:
    """Per-scanner rolling 3-sample median, velocity-gated 1D Kalman filter, and signature ring buffer."""

    source: str
    scanner_name: str = ""
    raw_rssi: int = -100
    recent_raw: deque[tuple[float, float]] = field(
        default_factory=lambda: deque(maxlen=3)
    )
    x_dbm: float = -100.0
    p_var: float = KALMAN_MEASUREMENT_VAR
    last_obs_time: float = 0.0
    packet_count: int = 0
    ring_buffer: deque[tuple[float, float]] = field(
        default_factory=lambda: deque(maxlen=SIGNATURE_RING_MAX_SAMPLES)
    )


def is_area_id(value: str | None) -> bool:
    """Return True if `value` names an Area rather than an away/unknown placeholder."""
    return bool(value) and str(value).strip().lower() not in NON_AREA_STATES


class FollowAction(Enum):
    """What the controller should do with an Area update request."""

    IGNORE = "ignore"
    COMMIT = "commit"
    DWELL = "dwell"
    PENDING = "pending"


class AreaFollowDwell:
    """Dwell gate: BLE-driven moves must stay stable for `dwell_s`; explicit picks apply at once."""

    def __init__(self) -> None:
        """Start with no pending move."""
        self.pending_area_id: str | None = None
        self.due_at: float | None = None

    def cancel(self) -> None:
        """Drop any pending move."""
        self.pending_area_id = None
        self.due_at = None

    def request(
        self,
        target_area_id: str | None,
        *,
        ble_driven: bool,
        dwell_s: float,
        now: float,
    ) -> FollowAction:
        """Register an Area update and return what to do now."""
        if target_area_id is None or not is_area_id(target_area_id):
            self.cancel()
            return FollowAction.IGNORE
        if ble_driven and dwell_s > 0:
            if self.pending_area_id == target_area_id and self.due_at is not None:
                return FollowAction.PENDING
            self.pending_area_id = target_area_id
            self.due_at = now + float(dwell_s)
            return FollowAction.DWELL
        self.cancel()
        return FollowAction.COMMIT

    def take_due(self, target_area_id: str, now: float) -> bool:
        """Return True, and clear the pending move, if `target_area_id` is still pending and its dwell has elapsed."""
        if (
            self.pending_area_id != target_area_id
            or self.due_at is None
            or now + _CLOCK_TOLERANCE_S < self.due_at
        ):
            return False
        self.cancel()
        return True


def _normalize_spot_scanners(raw_sc: object) -> dict[str, dict[str, float | int]]:
    """Normalize a single Area signature spot's `{scanner_source: {mean, std, n}}` map."""
    if not isinstance(raw_sc, Mapping) or not raw_sc:
        return {}
    norm_sc: dict[str, dict[str, float | int]] = {}
    for src, stats in raw_sc.items():
        s_key = str(src or "").strip().upper()
        if not s_key or not isinstance(stats, Mapping):
            continue
        try:
            mean_v = float(stats.get("mean", -75.0))
            std_v = max(2.5, float(stats.get("std", 3.5)))
            n_v = max(1, int(stats.get("n", 1)))
        except (TypeError, ValueError):
            continue
        if math.isfinite(mean_v) and math.isfinite(std_v):
            norm_sc[s_key] = {"mean": round(mean_v, 1), "std": round(std_v, 1), "n": n_v}
    return norm_sc


def extract_signature_spots(
    sig: object, *, strict: bool = False
) -> list[dict[str, object]]:
    """Return up to `MAX_SIGNATURE_SPOTS` normalized multi-scanner spots from an Area signature."""
    if not isinstance(sig, Mapping):
        if strict:
            raise ValueError("Area signature entry must be a mapping")
        return []
    raw_spots = sig.get("spots")
    if not isinstance(raw_spots, list) or not raw_spots:
        if strict:
            raise ValueError("Area signature 'spots' must be a non-empty list")
        return []
    if strict and len(raw_spots) > MAX_SIGNATURE_SPOTS:
        raise ValueError(
            f"Area signature supports at most {MAX_SIGNATURE_SPOTS} spots"
        )
    spots: list[dict[str, object]] = []
    for cand in raw_spots:
        if not isinstance(cand, Mapping):
            if strict:
                raise ValueError("Area signature spot must be a mapping")
            continue
        norm_sc = _normalize_spot_scanners(cand.get("scanners"))
        if not norm_sc:
            if strict:
                raise ValueError("Area signature spot must contain valid scanners")
            continue
        raw_cnt = cand.get("sample_count")
        try:
            sample_count = (
                int(raw_cnt)
                if isinstance(raw_cnt, (int, float, str)) and not isinstance(raw_cnt, bool)
                else 0
            )
        except (TypeError, ValueError):
            if strict:
                raise ValueError("Area signature spot sample_count must be an integer") from None
            sample_count = 0
        if sample_count <= 0:
            sample_count = sum(int(v["n"]) for v in norm_sc.values())
        spots.append(
            {
                "scanners": norm_sc,
                "captured_at": str(cand.get("captured_at") or sig.get("captured_at") or ""),
                "sample_count": sample_count,
            }
        )
    return spots[-MAX_SIGNATURE_SPOTS:]


def normalize_ble_area_signatures(
    raw: object,
    *,
    max_areas: int = 128,
    max_area_id_len: int = 64,
    strict: bool = False,
) -> dict[str, dict[str, Any]]:
    """Normalize `{area_id: signature}` into the canonical multi-spot schema (`spots`, `captured_at`, `sample_count`)."""
    if not isinstance(raw, Mapping):
        if strict:
            raise ValueError("ble_area_signatures must be a mapping")
        return {}
    if strict and len(raw) > max_areas:
        raise ValueError(
            f"ble_area_signatures supports at most {max_areas} Areas"
        )
    out: dict[str, dict[str, Any]] = {}
    for raw_area, raw_sig in list(raw.items())[:max_areas]:
        raw_area_str = str(raw_area or "").strip()
        if strict and (not raw_area_str or len(raw_area_str) > max_area_id_len):
            raise ValueError(
                f"ble_area_signatures Area ID must be 1..{max_area_id_len} characters"
            )
        area_id = raw_area_str[:max_area_id_len]
        if not area_id or not isinstance(raw_sig, Mapping):
            if strict:
                raise ValueError(f"ble_area_signatures[{area_id or raw_area_str}] must be a mapping")
            continue
        spots = extract_signature_spots(raw_sig, strict=strict)
        if not spots:
            continue
        sample_total = sum(
            cnt
            for sp in spots
            if isinstance((cnt := sp.get("sample_count")), int)
            and not isinstance(cnt, bool)
        )
        out[area_id] = {
            "spots": spots,
            "captured_at": str(
                raw_sig.get("captured_at") or spots[-1].get("captured_at") or ""
            ).strip()[:64],
            "sample_count": sample_total,
        }
    return out
