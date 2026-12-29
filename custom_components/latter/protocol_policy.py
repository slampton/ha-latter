"""Pure-stdlib perimeter security policy, HKDF-SHA256 PIN wrap/unwrap, and persistent lockout."""

from __future__ import annotations

from collections.abc import Callable, Mapping
import hashlib
import hmac
import re
import secrets
import time
from typing import Any, Final

from .protocol_specs import PROTOCOL_LIMITS

# ---------------------------------------------------------------------------
# 3-Tier Perimeter Security Policy, HKDF-SHA256 PIN Wrap & Brute-Force Lockout
# ---------------------------------------------------------------------------

SECURITY_PIN_POLICIES: Final[tuple[str, ...]] = (
    "auto",
    "allow",
    "require_pin",
    "block",
)
MIN_PIN_LEN: Final[int] = PROTOCOL_LIMITS["pin_min_digits"]
MAX_PIN_LEN: Final[int] = PROTOCOL_LIMITS["pin_max_digits"]
PIN_SESSION_KEY_BYTES: Final[int] = PROTOCOL_LIMITS["pin_session_key_bytes"]
PIN_WRAP_PREFIX: Final[str] = "v1:"
PBKDF2_ITERATIONS: Final[int] = 200_000
_HASH_SCHEME: Final[str] = "pbkdf2_sha256"
_SALT_BYTES: Final[int] = 16
_KEY_ID_HEX_LEN: Final[int] = 8
_NONCE_HEX_LEN: Final[int] = 8
_WIRE_MAC_HEX_LEN: Final[int] = 32
_ENVELOPE_PARTS: Final[int] = 5
_MAX_U32_NONCE: Final[int] = 0xFFFFFFFF
_HASH_PARTS_COUNT: Final[int] = 4
_MIN_PBKDF2_ITERS: Final[int] = 10_000
_MAX_PBKDF2_ITERS: Final[int] = 1_000_000
_MIN_SALT_BYTES: Final[int] = 8
_DK_BYTES: Final[int] = 32
_MAX_BACKOFF_EXP: Final[int] = 20
_MAX_BOOT_ID_LEN: Final[int] = 64

_LOWER_HEX_RE: Final = re.compile(r"^[0-9a-f]+$")
_GARAGE_COVER_CLASSES: Final[frozenset[str]] = frozenset({"garage", "gate", "door"})
_OPENING_COVER_ACTIONS: Final[frozenset[str]] = frozenset(
    {"turn_on", "open", "open_cover", "toggle", "set_level", "step_up"}
)
_LEVEL_CAPABLE_DOMAINS: Final[frozenset[str]] = frozenset(
    {
        "light",
        "fan",
        "cover",
        "climate",
        "humidifier",
        "water_heater",
        "number",
        "input_number",
        "media_player",
    }
)


def normalize_effective_area_action(
    domain: str,
    action: str,
    *,
    has_level: bool = False,
) -> str:
    """Canonical action normalizer shared by perimeter policy and Area action execution."""
    dom = str(domain or "").strip().lower()
    norm = str(action or "").strip().lower()
    if not norm:
        if dom in ("alarm_control_panel", "lock"):
            return ""
        if has_level:
            return "set_level"
        return "press" if dom in ("button", "input_button") else "toggle"
    if has_level:
        if norm == "set_value" and dom in _LEVEL_CAPABLE_DOMAINS:
            return "set_level"
        if norm == "set_volume" and dom == "media_player":
            return "set_level"
        if norm == "set_temperature" and dom == "water_heater":
            return "set_level"
        if norm in ("turn_on", "open", "open_cover") and dom in ("light", "fan", "cover"):
            return "set_level"
    return norm


class PinWrapError(ValueError):
    """Raised when a `v1:` session-key wrapped PIN fails format, key, replay, MAC, or digit validation."""

    def __init__(self, reason: str, message: str = "") -> None:
        """Initialize with machine-readable `reason` and human-readable `message`."""
        super().__init__(message or reason)
        self.reason = reason


def normalize_security_pin_policy(value: str | None) -> str:
    """Return a valid security PIN policy (`auto`, `allow`, `require_pin`, `block`), else `auto`."""
    cleaned = str(value or "").strip().lower()
    return cleaned if cleaned in SECURITY_PIN_POLICIES else "auto"


def effective_security_pin_policy(
    configured_policy: str | None,
    *,
    is_roaming: bool,
    alarm_has_code: bool,
) -> str:
    """Resolve `auto` to `require_pin` on stationary displays or when an alarm code is active."""
    norm = normalize_security_pin_policy(configured_policy)
    if norm in ("allow", "require_pin", "block"):
        return norm
    if (not is_roaming) or alarm_has_code:
        return "require_pin"
    return "allow"


def is_valid_pin_digits(pin: str | None) -> bool:
    """Return True if `pin` is `MIN_PIN_LEN..MAX_PIN_LEN` (`4..12`) ASCII digits."""
    if not isinstance(pin, str):
        return False
    stripped = pin.strip()
    return (
        MIN_PIN_LEN <= len(stripped) <= MAX_PIN_LEN
        and stripped.isascii()
        and stripped.isdigit()
    )


def is_wrapped_pin_code(code: str | None) -> bool:
    """Return True if `code` carries the `v1:` PIN session-key envelope prefix."""
    return isinstance(code, str) and code.strip().startswith(PIN_WRAP_PREFIX)


def _has_forbidden_pin_bind_chars(val: str) -> bool:
    """Return True when `val` contains `|` or ASCII control characters that could spoof MAC fields."""
    return any(ch == "|" or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in val)


def derive_pin_session_key(psk: bytes, boot_id: str) -> tuple[str, bytes]:
    """Derive `(key_id, key_bytes)` via RFC 5869 HKDF-SHA256 from ESPHome's 32-byte Noise PSK and `boot_id`."""
    raw_psk = bytes(psk)
    if len(raw_psk) != PIN_SESSION_KEY_BYTES or not any(raw_psk):
        raise ValueError(
            f"ESPHome Noise PSK must be {PIN_SESSION_KEY_BYTES} non-zero bytes"
        )
    clean_boot = str(boot_id or "").strip()
    if (
        not clean_boot
        or len(clean_boot) > _MAX_BOOT_ID_LEN
        or _has_forbidden_pin_bind_chars(clean_boot)
    ):
        raise ValueError("Device boot_id must be a non-empty valid token")
    salt = f"latter:pin-session:v1|{clean_boot}".encode()
    prk = hmac.new(salt, raw_psk, hashlib.sha256).digest()
    key_bytes = hmac.new(prk, b"key\x01", hashlib.sha256).digest()
    key_id = hmac.new(prk, b"kid\x01", hashlib.sha256).digest()[:4].hex()
    return key_id, key_bytes


def _validate_pin_key_material(key_id: str, key_bytes: bytes) -> tuple[str, bytes]:
    kid = str(key_id or "").strip().lower()
    if len(kid) != _KEY_ID_HEX_LEN or not _LOWER_HEX_RE.fullmatch(kid):
        raise ValueError("PIN session key_id must be 8 lowercase hex characters")
    raw_key = bytes(key_bytes)
    if len(raw_key) != PIN_SESSION_KEY_BYTES:
        raise ValueError(
            f"PIN session key_bytes must be {PIN_SESSION_KEY_BYTES} bytes"
        )
    return kid, raw_key


def wrap_pin_code(
    key_id: str,
    key_bytes: bytes,
    nonce: int,
    entity_id: str,
    action: str,
    code: str,
) -> str:
    """Encrypt-then-MAC wrap a `4..12` digit PIN as `v1:<key_id>:<nonce_hex8>:<ct_hex>:<mac_hex32>`."""
    kid, raw_key = _validate_pin_key_material(key_id, key_bytes)
    nonce_int = int(nonce)
    if nonce_int < 1 or nonce_int > _MAX_U32_NONCE:
        raise ValueError("PIN session nonce must be in 1..0xFFFFFFFF")
    clean_code = str(code or "").strip()
    if not is_valid_pin_digits(clean_code):
        raise ValueError(
            f"PIN code must be {MIN_PIN_LEN} to {MAX_PIN_LEN} ASCII digits"
        )

    nonce_hex8 = f"{nonce_int:08x}"
    ent = str(entity_id or "").strip()
    act = str(action or "").strip()
    if _has_forbidden_pin_bind_chars(ent) or _has_forbidden_pin_bind_chars(act):
        raise ValueError("PIN binding fields must not contain '|' or control characters")
    pt_bytes = clean_code.encode("ascii")
    keystream = hmac.new(
        raw_key,
        f"stream|{kid}|{nonce_hex8}".encode(),
        hashlib.sha256,
    ).digest()[: len(pt_bytes)]
    ct_hex = bytes(b ^ k for b, k in zip(pt_bytes, keystream, strict=True)).hex()
    mac_hex32 = hmac.new(
        raw_key,
        f"latter-pin-v1|{kid}|{nonce_hex8}|{ent}|{act}|{ct_hex}".encode(),
        hashlib.sha256,
    ).hexdigest()[:_WIRE_MAC_HEX_LEN]
    return f"v1:{kid}:{nonce_hex8}:{ct_hex}:{mac_hex32}"


def _parse_wrapped_pin_envelope(wrapped: str) -> tuple[str, str, str, str]:
    parts = str(wrapped or "").strip().split(":")
    if len(parts) != _ENVELOPE_PARTS or parts[0] != "v1":
        raise PinWrapError("malformed", "Invalid v1 PIN envelope format")
    wire_kid, nonce_hex8, ct_hex, wire_mac = parts[1], parts[2], parts[3], parts[4]
    valid_hex = (
        len(wire_kid) == _KEY_ID_HEX_LEN
        and len(nonce_hex8) == _NONCE_HEX_LEN
        and len(wire_mac) == _WIRE_MAC_HEX_LEN
        and len(ct_hex) % 2 == 0
        and (2 * MIN_PIN_LEN <= len(ct_hex) <= 2 * MAX_PIN_LEN)
        and bool(_LOWER_HEX_RE.fullmatch(wire_kid))
        and bool(_LOWER_HEX_RE.fullmatch(nonce_hex8))
        and bool(_LOWER_HEX_RE.fullmatch(ct_hex))
        and bool(_LOWER_HEX_RE.fullmatch(wire_mac))
    )
    if not valid_hex:
        raise PinWrapError("malformed", "Invalid hex field in v1 PIN envelope")
    return wire_kid, nonce_hex8, ct_hex, wire_mac


def unwrap_pin_code(
    key_id: str,
    key_bytes: bytes,
    last_nonce: int,
    entity_id: str,
    action: str,
    wrapped: str,
) -> tuple[str, int]:
    """Verify and decrypt a `v1:` wrapped PIN, returning `(plaintext_pin, nonce)`."""
    expected_kid, raw_key = _validate_pin_key_material(key_id, key_bytes)
    if int(last_nonce) < 0:
        raise ValueError("last_nonce must be >= 0")

    wire_kid, nonce_hex8, ct_hex, wire_mac = _parse_wrapped_pin_envelope(wrapped)
    if not hmac.compare_digest(wire_kid, expected_kid):
        raise PinWrapError("key_mismatch", "PIN session key_id mismatch")

    nonce_int = int(nonce_hex8, 16)
    if nonce_int < 1 or nonce_int <= int(last_nonce):
        raise PinWrapError("replay", "PIN session nonce replay or out-of-order")

    ent = str(entity_id or "").strip()
    act = str(action or "").strip()
    if _has_forbidden_pin_bind_chars(ent) or _has_forbidden_pin_bind_chars(act):
        raise PinWrapError(
            "malformed", "PIN binding fields contain forbidden delimiter or control characters"
        )
    expected_mac = hmac.new(
        raw_key,
        f"latter-pin-v1|{expected_kid}|{nonce_hex8}|{ent}|{act}|{ct_hex}".encode(),
        hashlib.sha256,
    ).hexdigest()[:_WIRE_MAC_HEX_LEN]
    if not hmac.compare_digest(wire_mac, expected_mac):
        raise PinWrapError("bad_mac", "PIN session MAC verification failed")
    ct_bytes = bytes.fromhex(ct_hex)
    keystream = hmac.new(
        raw_key,
        f"stream|{expected_kid}|{nonce_hex8}".encode(),
        hashlib.sha256,
    ).digest()[: len(ct_bytes)]
    pt_bytes = bytes(c ^ k for c, k in zip(ct_bytes, keystream, strict=True))
    try:
        pin = pt_bytes.decode("ascii")
    except UnicodeDecodeError as err:
        raise PinWrapError("invalid_digits", "Decrypted PIN is non-ASCII") from err
    if not is_valid_pin_digits(pin):
        raise PinWrapError(
            "invalid_digits", "Decrypted PIN is not 4 to 12 ASCII digits"
        )
    return pin, nonce_int


class PinLockoutTracker:
    """Pure-stdlib exponential-backoff brute-force lockout tracker with wall-clock persistence."""

    def __init__(
        self,
        *,
        max_failures: int = 5,
        base_cooldown_s: float = 60.0,
        max_cooldown_s: float = 900.0,
        clock: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], float] = time.time,
    ) -> None:
        """Initialize lockout thresholds and monotonic + wall-clock sources."""
        self.max_failures: int = max(1, int(max_failures))
        self.base_cooldown_s: float = max(1.0, float(base_cooldown_s))
        self.max_cooldown_s: float = max(self.base_cooldown_s, float(max_cooldown_s))
        self._clock: Callable[[], float] = clock
        self._wall_clock: Callable[[], float] = wall_clock
        self._failures: dict[str, int] = {}
        self._locked_until: dict[str, float] = {}

    def _now(self, now: float | None) -> float:
        return float(now) if now is not None else float(self._clock())

    def _now_wall(self, now_wall: float | None) -> float:
        return float(now_wall) if now_wall is not None else float(self._wall_clock())

    def remaining_cooldown(
        self, scope: str = "global", *, now: float | None = None
    ) -> float:
        """Return seconds remaining in active lockout for `scope`, or `0.0` when unlocked."""
        key = str(scope or "global")
        until = self._locked_until.get(key, 0.0)
        if until <= 0.0:
            return 0.0
        rem = until - self._now(now)
        if rem <= 0.0:
            self._locked_until.pop(key, None)
            return 0.0
        return rem

    def is_locked_out(
        self, scope: str = "global", *, now: float | None = None
    ) -> bool:
        """Return True if `scope` is currently under an active brute-force cooldown."""
        return self.remaining_cooldown(scope, now=now) > 0.0

    def failure_count(self, scope: str = "global") -> int:
        """Return the consecutive failure count recorded for `scope`."""
        return self._failures.get(str(scope or "global"), 0)

    def record_failure(
        self, scope: str = "global", *, now: float | None = None
    ) -> float:
        """Record a failed PIN attempt for `scope` and return any newly applied cooldown in seconds."""
        key = str(scope or "global")
        t = self._now(now)
        count = self._failures.get(key, 0) + 1
        self._failures[key] = count
        if count < self.max_failures:
            return 0.0
        exponent = min(count - self.max_failures, _MAX_BACKOFF_EXP)
        cooldown = min(self.max_cooldown_s, self.base_cooldown_s * (2**exponent))
        self._locked_until[key] = max(self._locked_until.get(key, 0.0), t + cooldown)
        return self._locked_until[key] - t

    def record_success(self, scope: str = "global") -> None:
        """Clear consecutive failures and cooldown for `scope` after a valid PIN."""
        key = str(scope or "global")
        self._failures.pop(key, None)
        self._locked_until.pop(key, None)

    def reset(self, scope: str | None = None) -> None:
        """Clear lockout state for `scope`, or all scopes when `scope` is None."""
        if scope is None:
            self._failures.clear()
            self._locked_until.clear()
            return
        self.record_success(scope)

    def export_state(
        self, *, now: float | None = None, now_wall: float | None = None
    ) -> dict[str, dict[str, float | int]]:
        """Serialize active failure counts and wall-clock cooldown deadlines for `.storage` persistence."""
        mono_t = self._now(now)
        wall_t = self._now_wall(now_wall)
        out: dict[str, dict[str, float | int]] = {}
        for scope in sorted(set(self._failures) | set(self._locked_until)):
            fails = max(0, int(self._failures.get(scope, 0)))
            rem = self.remaining_cooldown(scope, now=mono_t)
            if fails == 0 and rem <= 0.0:
                continue
            out[scope] = {
                "failures": fails,
                "locked_until_wall": round(wall_t + rem, 3) if rem > 0.0 else 0.0,
            }
        return out

    def load_state(
        self,
        data: Mapping[str, Any] | None,
        *,
        now: float | None = None,
        now_wall: float | None = None,
    ) -> None:
        """Restore persisted lockout state, clamping wall-clock skew safely at `max_cooldown_s`."""
        self._failures.clear()
        self._locked_until.clear()
        if not isinstance(data, Mapping):
            return
        mono_t = self._now(now)
        wall_t = self._now_wall(now_wall)
        for raw_scope, raw_entry in data.items():
            if not isinstance(raw_entry, Mapping):
                continue
            scope = str(raw_scope or "").strip()
            if not scope:
                continue
            raw_fails = raw_entry.get("failures", 0)
            fails = (
                max(0, int(raw_fails))
                if isinstance(raw_fails, int) and not isinstance(raw_fails, bool)
                else 0
            )
            raw_until = raw_entry.get("locked_until_wall", 0.0)
            rem = 0.0
            if isinstance(raw_until, (int, float)) and not isinstance(raw_until, bool):
                delta = float(raw_until) - wall_t
                if delta > 0.0:
                    rem = min(self.max_cooldown_s, delta)
            if fails > 0:
                self._failures[scope] = fails
            if rem > 0.0:
                self._locked_until[scope] = mono_t + rem


def hash_security_pin(pin: str) -> str:
    """Hash a 4-12 digit PIN with PBKDF2-HMAC-SHA256 and a random 128-bit salt."""
    cleaned = str(pin or "").strip()
    if not is_valid_pin_digits(cleaned):
        raise ValueError(
            f"Security PIN must be {MIN_PIN_LEN} to {MAX_PIN_LEN} digits"
        )
    salt = secrets.token_bytes(_SALT_BYTES)
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        cleaned.encode("ascii"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"{_HASH_SCHEME}${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_security_pin(pin: str | None, stored_hash: str | None) -> bool:
    """Verify `pin` against `stored_hash` in constant time."""
    if (
        not is_valid_pin_digits(pin)
        or not stored_hash
        or not isinstance(stored_hash, str)
    ):
        return False
    parts = stored_hash.strip().split("$")
    if len(parts) != _HASH_PARTS_COUNT or parts[0] != _HASH_SCHEME:
        return False
    try:
        iters = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected_dk = bytes.fromhex(parts[3])
    except ValueError:
        return False
    if (
        not (_MIN_PBKDF2_ITERS <= iters <= _MAX_PBKDF2_ITERS)
        or len(salt) < _MIN_SALT_BYTES
        or len(expected_dk) != _DK_BYTES
    ):
        return False
    candidate_dk = hashlib.pbkdf2_hmac(
        "sha256",
        str(pin).strip().encode("ascii"),
        salt,
        iters,
    )
    return hmac.compare_digest(candidate_dk, expected_dk)


def is_sensitive_perimeter_action(
    domain: str,
    action: str,
    *,
    device_class: str = "",
    entity_id: str = "",
    level: int | float | None = None,
    is_configured_unlock_entity: bool = False,
) -> bool:
    """Return True only for perimeter-opening actions; closing/arming actions are always allowed."""
    dom = str(domain or "").strip().lower()
    act = normalize_effective_area_action(dom, action, has_level=(level is not None))
    if dom == "lock":
        return act in ("unlock", "open")
    if dom == "alarm_control_panel":
        return act == "disarm"
    if dom == "cover":
        dclass = str(device_class or "").strip().lower()
        ent_low = str(entity_id or "").strip().lower()
        is_perimeter_cover = (
            is_configured_unlock_entity
            or dclass in _GARAGE_COVER_CLASSES
            or any(tok in ent_low for tok in ("garage", "gate"))
        )
        if not is_perimeter_cover or act not in _OPENING_COVER_ACTIONS:
            return False
        return not (act == "set_level" and level is not None and round(float(level)) <= 0)
    if is_configured_unlock_entity and dom in (
        "switch",
        "button",
        "input_button",
        "input_boolean",
        "script",
    ):
        return act in ("turn_on", "toggle", "press") or (
            dom == "script" and act != "turn_off"
        )
    return False


def check_perimeter_action_allowed(
    policy: str,
    *,
    provided_code: str | None,
    stored_pin_hash: str | None,
    alarm_accepts_passthrough_code: bool = False,
) -> tuple[bool, str]:
    """Check whether a sensitive perimeter action is permitted under `policy`."""
    norm = policy if policy in ("allow", "require_pin", "block") else "require_pin"
    if norm == "allow":
        return True, ""
    if norm == "block":
        return False, "security_action_blocked"

    code = str(provided_code or "").strip()
    if not code:
        return False, "security_pin_required"
    if stored_pin_hash:
        return (True, "") if verify_security_pin(code, stored_pin_hash) else (False, "security_pin_invalid")
    if alarm_accepts_passthrough_code and is_valid_pin_digits(code):
        return True, ""
    return False, "security_pin_not_configured"
