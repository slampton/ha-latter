"""Tests for 3-tier security PIN policy, HKDF session wrapping, persistent lockout, and Studio PIN management."""

from __future__ import annotations

import base64
from types import SimpleNamespace
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, issue_registry as ir
import pytest

from custom_components.latter.const import (
    CONF_ALARM_ENTITIES,
    CONF_GARAGE_ENTITIES,
    CONF_LOCK_ENTITIES,
    CONF_PINNED_ITEMS,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    DOMAIN,
    RPC_AREA_ACTION,
    RPC_SHORTCUT_ACTION,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.coordinator.protocol_transport import CoordinatorTransport
from custom_components.latter.coordinator.runtime import (
    apply_stored_runtime,
    build_persisted_snapshot,
)
from custom_components.latter.hub_registry import (
    get_global_config,
    get_system_config_rev,
)
from custom_components.latter.identity import resolve_esphome_noise_psk
from custom_components.latter.protocol_policy import (
    MAX_PIN_LEN,
    MIN_PIN_LEN,
    PinLockoutTracker,
    PinWrapError,
    check_perimeter_action_allowed,
    derive_pin_session_key,
    hash_security_pin,
    is_sensitive_perimeter_action,
    unwrap_pin_code,
    verify_security_pin,
    wrap_pin_code,
)
from custom_components.latter.repairs_keys import (
    ISSUE_INTEGRATION_UPDATE_RECOMMENDED,
    ISSUE_OUTDATED_FIRMWARE,
    device_health_issue_id,
)
from custom_components.latter.services.rpc_dispatcher import (
    async_dispatch_bound_rpc,
    async_enforce_perimeter_security_policy,
)
from custom_components.latter.studio.domains.system import build_studio_state_payload
from tests.helpers import TEST_CORE_REV, get_service_calls, mock_service
from tests.helpers.ha_setup import (
    add_device_subentry,
    make_studio_ws,
    update_subentry_fields,
    wrap_coord_pin,
)


def test_hkdf_pin_derivation_and_session_key_wrap_roundtrip() -> None:
    """Verify HKDF-SHA256 derivation, PBKDF2 hashing, and v1 4..12 digit PIN wrap/unwrap round-trips."""
    assert (MIN_PIN_LEN, MAX_PIN_LEN) == (4, 12)

    pin_hash = hash_security_pin("2580")
    assert verify_security_pin("2580", pin_hash) is True
    assert verify_security_pin("9999", pin_hash) is False
    assert verify_security_pin("abcd", pin_hash) is False
    assert hash_security_pin("987654321012").startswith("pbkdf2_sha256$")

    valid_psk = bytes(range(1, 33))
    kid1, key1 = derive_pin_session_key(valid_psk, "boot_alpha")
    kid2, key2 = derive_pin_session_key(valid_psk, "boot_beta")
    assert len(kid1) == 8 and kid1 == kid1.lower() and len(key1) == 32
    assert (kid1, key1) != (kid2, key2)

    w4 = wrap_pin_code(kid1, key1, 1, "lock.front_door", "unlock", "2468")
    assert w4.startswith(f"v1:{kid1}:00000001:")
    pin4, n1 = unwrap_pin_code(kid1, key1, 0, "lock.front_door", "unlock", w4)
    assert (pin4, n1) == ("2468", 1)

    w12 = wrap_pin_code(kid1, key1, 2, "alarm_control_panel.main", "disarm", "987654321012")
    pin12, n2 = unwrap_pin_code(kid1, key1, n1, "alarm_control_panel.main", "disarm", w12)
    assert (pin12, n2) == ("987654321012", 2)


@pytest.mark.parametrize("bad_psk", [b"", b"\x01" * 16, b"\x00" * 32])
def test_hkdf_rejects_invalid_psks(bad_psk: bytes) -> None:
    """Reject empty, short, or all-zero Noise PSKs during HKDF derivation."""
    with pytest.raises(ValueError):
        derive_pin_session_key(bad_psk, "boot_alpha")


@pytest.mark.parametrize("bad_boot", ["", "   ", "bad|pipe", "a" * 80])
def test_hkdf_rejects_invalid_boot_ids(bad_boot: str) -> None:
    """Reject blank, delimiter-containing, or oversized boot IDs during HKDF derivation."""
    with pytest.raises(ValueError):
        derive_pin_session_key(bytes(range(1, 33)), bad_boot)


@pytest.mark.parametrize("bad_pin", ["12", "123", "1234567890123", "12a4", ""])
def test_pin_bounds_reject_non_digit_or_out_of_range_pins(bad_pin: str) -> None:
    """Reject <4 digit, >12 digit, empty, or non-numeric PINs in both hashing and session wrapping."""
    kid, key = derive_pin_session_key(bytes(range(1, 33)), "boot-sec-1")
    with pytest.raises(ValueError):
        wrap_pin_code(kid, key, 3, "lock.front_door", "unlock", bad_pin)
    with pytest.raises(ValueError):
        hash_security_pin(bad_pin)


@pytest.mark.parametrize(
    ("mode", "expected_reason"),
    [
        ("replay", "replay"),
        ("key_mismatch", "key_mismatch"),
        ("wrong_entity", "bad_mac"),
        ("wrong_action", "bad_mac"),
        ("tampered_mac", "bad_mac"),
        ("plaintext", "malformed"),
    ],
)
def test_unwrap_pin_code_rejects_replay_tamper_and_plaintext(mode: str, expected_reason: str) -> None:
    """Verify unwrap_pin_code enforces anti-replay nonces, key_id match, entity/action MAC binding, and envelope format."""
    psk = bytes(range(1, 33))
    key_id, key_bytes = derive_pin_session_key(psk, "boot-sec-1")
    other_id, other_bytes = derive_pin_session_key(psk, "boot-sec-2")
    wrapped = wrap_pin_code(key_id, key_bytes, 2, "lock.front_door", "unlock", "2468")

    uid, ubytes = (other_id, other_bytes) if mode == "key_mismatch" else (key_id, key_bytes)
    last_nonce = 2 if mode == "replay" else 0
    entity_id = "lock.back_door" if mode == "wrong_entity" else "lock.front_door"
    action = "open" if mode == "wrong_action" else "unlock"
    token = (
        "2468"
        if mode == "plaintext"
        else (wrapped[:-2] + ("00" if wrapped[-2:] != "00" else "ff") if mode == "tampered_mac" else wrapped)
    )
    with pytest.raises(PinWrapError) as exc:
        unwrap_pin_code(uid, ubytes, last_nonce, entity_id, action, token)
    assert exc.value.reason == expected_reason


def test_pin_lockout_tracker_persistence_and_wall_clock_skew_clamping() -> None:
    """Verify PinLockoutTracker persistence across HA restarts and future wall-clock skew clamping."""
    mono_t = [100.0]
    wall_t = [1_700_000_000.0]
    tracker = PinLockoutTracker(
        max_failures=3,
        base_cooldown_s=60.0,
        max_cooldown_s=300.0,
        clock=lambda: mono_t[0],
        wall_clock=lambda: wall_t[0],
    )
    for _ in range(3):
        tracker.record_failure("sub_1")
    tracker.record_failure("sub_2")
    exported = tracker.export_state()
    assert exported["sub_1"]["failures"] == 3
    assert exported["sub_1"]["locked_until_wall"] > wall_t[0]
    assert exported["sub_2"]["failures"] == 1
    assert exported["sub_2"]["locked_until_wall"] == 0.0

    # Simulate HA restart 15s later: lockout survives with ~45s remaining
    mono_t[0] = 5.0
    wall_t[0] = 1_700_000_015.0
    restored = PinLockoutTracker(
        max_failures=3,
        base_cooldown_s=60.0,
        max_cooldown_s=300.0,
        clock=lambda: mono_t[0],
        wall_clock=lambda: wall_t[0],
    )
    restored.load_state(exported)
    assert restored.failure_count("sub_1") == 3
    assert 40.0 <= restored.remaining_cooldown("sub_1") <= 50.0
    assert restored.failure_count("sub_2") == 1
    assert restored.is_locked_out("sub_2") is False

    # Malformed or future-skewed persistence data is clamped cleanly
    restored.load_state(
        {
            "bad_entry": "not-a-dict",
            "": {"failures": 2},
            "skewed": {"failures": True, "locked_until_wall": wall_t[0] + 99_999.0},
        }
    )
    assert restored.remaining_cooldown("skewed") == 300.0
    assert restored.failure_count("skewed") == 0
    restored.load_state(None)
    assert restored.export_state() == {}


def test_pin_lockout_tracker_five_try_threshold_and_exponential_backoff() -> None:
    """Verify deterministic 5-try lockout threshold and 60s..900s exponential backoff cap."""
    fake_now = 1000.0
    backoff = PinLockoutTracker(clock=lambda: fake_now)
    for attempt in range(1, 5):
        assert backoff.record_failure("dev1") == 0.0
        assert backoff.failure_count("dev1") == attempt
        assert backoff.is_locked_out("dev1") is False

    assert backoff.record_failure("dev1") == 60.0
    assert backoff.is_locked_out("dev1") is True
    assert backoff.remaining_cooldown("dev1") == 60.0

    snap = backoff.export_state(now=fake_now)
    reloaded = PinLockoutTracker(clock=lambda: fake_now)
    reloaded.load_state(snap, now=fake_now)
    assert reloaded.failure_count("dev1") == 5
    assert reloaded.is_locked_out("dev1") is True
    assert reloaded.remaining_cooldown("dev1") > 55.0

    fake_now += 61.0
    assert backoff.is_locked_out("dev1") is False
    for expected_cd in (120.0, 240.0, 480.0, 900.0, 900.0):
        assert backoff.record_failure("dev1") == expected_cd
        fake_now += expected_cd + 1.0
    backoff.record_success("dev1")
    assert backoff.failure_count("dev1") == 0


async def test_enforce_perimeter_alarm_code_format_and_non_perimeter_noop(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `async_enforce_perimeter_security_policy` handles `code_arm_required`, `code_format`, and non-perimeter no-ops."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, stationary=1)
    global_cfg = get_global_config(hass)
    global_cfg[CONF_SECURITY_PIN_HASH] = hash_security_pin("2580")
    global_cfg[CONF_ALARM_ENTITIES] = ["alarm_control_panel.main"]

    hass.states.async_set(
        "alarm_control_panel.main",
        "disarmed",
        {"code_format": "number", "code_arm_required": True},
    )
    with pytest.raises(ServiceValidationError) as exc_arm_pin:
        await async_enforce_perimeter_security_policy(
            coord, "alarm_control_panel.main", "arm_away", provided_code=None
        )
    assert exc_arm_pin.value.translation_key == "security_pin_required"

    with pytest.raises(ServiceValidationError) as exc_bad_fmt:
        await async_enforce_perimeter_security_policy(
            coord, "alarm_control_panel.main", "disarm", provided_code="abcd"
        )
    assert exc_bad_fmt.value.translation_key == "security_pin_invalid"
    coord.prefs.pin_lockout.reset()

    await async_enforce_perimeter_security_policy(coord, "nodot", "unlock")
    global_cfg[CONF_ALARM_ENTITIES] = []
    await async_enforce_perimeter_security_policy(coord, "sensor.outdoor_temp", "disarm")

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_three_tier_security_pin_policy_and_pbkdf2_verification(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify auto/allow/require_pin/block policies across locks, alarms, and garage covers."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})
    hass.states.async_set("alarm_control_panel.home_alarm", "armed_away", {"friendly_name": "Home Alarm"})
    hass.states.async_set(
        "cover.garage_door",
        "closed",
        {"device_class": "garage", "friendly_name": "Garage Door"},
    )

    pin_hash = hash_security_pin("2580")
    global_cfg = get_global_config(hass)
    global_cfg[CONF_SECURITY_PIN_HASH] = pin_hash
    global_cfg[CONF_LOCK_ENTITIES] = ["lock.front_door"]
    global_cfg[CONF_ALARM_ENTITIES] = ["alarm_control_panel.home_alarm"]
    global_cfg[CONF_GARAGE_ENTITIES] = ["cover.garage_door"]

    coord.runtime.hello_manifest = {**coord.hardware_manifest, "stationary": 1}
    assert coord.prefs.security_pin_policy == "require_pin"

    assert is_sensitive_perimeter_action("lock", "lock") is False
    assert is_sensitive_perimeter_action("alarm_control_panel", "arm_away") is False
    assert is_sensitive_perimeter_action("cover", "close_cover", device_class="garage") is False
    assert is_sensitive_perimeter_action("lock", "unlock") is True
    assert check_perimeter_action_allowed("require_pin", provided_code="2580", stored_pin_hash=pin_hash) == (
        True,
        "",
    )

    # 1. Area action unlock: missing PIN -> security_pin_required, wrong PIN -> security_pin_invalid, valid PIN -> ok
    assert coord.transport.refresh_pin_session_key() is True
    with pytest.raises(ServiceValidationError) as exc_req:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord, RPC_AREA_ACTION, {"action": "unlock", "entity_id": "lock.front_door"}
        )
    assert exc_req.value.translation_key == "security_pin_required"

    with pytest.raises(ServiceValidationError) as exc_bad:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_AREA_ACTION,
            {
                "action": "unlock",
                "entity_id": "lock.front_door",
                "code": wrap_coord_pin(coord, 1, "lock.front_door", "unlock", "0000"),
            },
        )
    assert exc_bad.value.translation_key == "security_pin_invalid"

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_AREA_ACTION,
        {
            "action": "unlock",
            "entity_id": "lock.front_door",
            "code": wrap_coord_pin(coord, 2, "lock.front_door", "unlock", "2580"),
        },
    )
    assert any(c.domain == "lock" and c.service == "unlock" for c in get_service_calls(hass))

    # 3. Policy = "block" rejects even when valid System PIN is supplied
    update_subentry_fields(hass, entry, coord, {CONF_SECURITY_PIN_POLICY: "block"})
    await coord.prefs.async_apply_options()

    with pytest.raises(ServiceValidationError) as exc_blk:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_AREA_ACTION,
            {
                "action": "open_cover",
                "entity_id": "cover.garage_door",
                "code": wrap_coord_pin(coord, 3, "cover.garage_door", "open_cover", "2580"),
            },
        )
    assert exc_blk.value.translation_key == "security_action_blocked"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_shortcut_action_allowlist_and_perimeter_pin(hass: Any, setup_latter_hub: Any) -> None:
    """Verify `shortcut_action` enforces per-Device `(entity_id, action)` allowlist and wrapped perimeter PIN."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    dispatched_shortcuts: list[tuple[str, str, dict[str, Any]]] = []
    mock_service(
        hass,
        "script",
        "turn_on",
        lambda call: dispatched_shortcuts.append((call.domain, call.service, dict(call.data))),
    )
    mock_service(
        hass,
        "lock",
        "unlock",
        lambda call: dispatched_shortcuts.append((call.domain, call.service, dict(call.data))),
    )
    hass.states.async_set("script.baby_help", "off", {"friendly_name": "Baby Help"})
    hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})

    with pytest.raises(ServiceValidationError) as exc_unconf:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_SHORTCUT_ACTION,
            {"entity_id": "script.baby_help", "action": "turn_on"},
        )
    assert exc_unconf.value.translation_key == "shortcut_not_configured"

    coord.prefs.update_device_config(
        {
            **coord.device_data,
            CONF_PINNED_ITEMS: [
                {
                    "kind": "entity",
                    "target": "script.baby_help",
                    "action": "turn_on",
                    "label": "Baby Help",
                    "icon": "mdi:baby-face-outline",
                    "confirm": False,
                },
                {
                    "kind": "entity",
                    "target": "lock.front_door",
                    "action": "unlock",
                    "label": "Unlock Door",
                    "icon": "mdi:lock-open",
                    "confirm": True,
                },
            ],
            CONF_SECURITY_PIN_POLICY: "require_pin",
            CONF_SECURITY_PIN_HASH: hash_security_pin("4826"),
        }
    )

    # Configured non-perimeter shortcut executes directly
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_SHORTCUT_ACTION,
        {"entity_id": "script.baby_help", "action": "turn_on"},
    )
    assert ("script", "turn_on") in {(d, s) for d, s, _ in dispatched_shortcuts}

    # Wrong verb on configured entity is still rejected by allowlist
    with pytest.raises(ServiceValidationError) as exc_wrong_verb:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_SHORTCUT_ACTION,
            {"entity_id": "script.baby_help", "action": "turn_off"},
        )
    assert exc_wrong_verb.value.translation_key == "shortcut_not_configured"

    # Configured perimeter shortcut requires wrapped PIN when policy == require_pin
    with pytest.raises(ServiceValidationError) as exc_sc_pin:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_SHORTCUT_ACTION,
            {"entity_id": "lock.front_door", "action": "unlock"},
        )
    assert exc_sc_pin.value.translation_key == "security_pin_required"

    assert coord.transport.refresh_pin_session_key() is True
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_SHORTCUT_ACTION,
        {
            "entity_id": "lock.front_door",
            "action": "unlock",
            "code": wrap_coord_pin(coord, 1, "lock.front_door", "unlock", "4826"),
        },
    )
    assert ("lock", "unlock") in {(d, s) for d, s, _ in dispatched_shortcuts}

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_rpc_pin_lockout_enforcement_and_cooldown_recovery(hass: Any, setup_latter_hub: Any) -> None:
    """Verify plaintext rejection, 5-try RPC lockout blocking valid 12-digit PINs, and 60s cooldown recovery."""
    entry, sys_obj, coord = await setup_latter_hub(hass, stationary=1)
    hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})
    unlocked_calls: list[dict[str, Any]] = []
    mock_service(hass, "lock", "unlock", lambda call: unlocked_calls.append(dict(call.data)))

    global_cfg = get_global_config(hass)
    global_cfg[CONF_SECURITY_PIN_HASH] = hash_security_pin("135790123456")
    global_cfg[CONF_LOCK_ENTITIES] = ["lock.front_door"]
    coord.prefs.update_device_config({**coord.device_data, CONF_SECURITY_PIN_POLICY: "require_pin"})

    assert coord.transport.refresh_pin_session_key() is True
    clock_val = 5000.0
    coord.prefs.pin_lockout._clock = lambda: clock_val

    # Plaintext PIN over RPC is rejected (counts as failure 1); attempts 2..4 with wrong wrapped PIN -> invalid
    with pytest.raises(ServiceValidationError) as exc_plain:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_AREA_ACTION,
            {"entity_id": "lock.front_door", "action": "unlock", "code": "135790123456"},
        )
    assert exc_plain.value.translation_key == "security_pin_invalid"

    for nonce in (1, 2, 3):
        with pytest.raises(ServiceValidationError) as exc_bad:
            await sys_obj.rpc_dispatcher.async_dispatch(
                coord,
                RPC_AREA_ACTION,
                {
                    "entity_id": "lock.front_door",
                    "action": "unlock",
                    "code": wrap_coord_pin(coord, nonce, "lock.front_door", "unlock", "0000"),
                },
            )
        assert exc_bad.value.translation_key == "security_pin_invalid"

    # 5th failure triggers security_pin_locked_out and blocks even the valid 12-digit PIN
    for nonce, candidate_pin in ((4, "1111"), (5, "135790123456")):
        with pytest.raises(ServiceValidationError) as exc_locked:
            await sys_obj.rpc_dispatcher.async_dispatch(
                coord,
                RPC_AREA_ACTION,
                {
                    "entity_id": "lock.front_door",
                    "action": "unlock",
                    "code": wrap_coord_pin(coord, nonce, "lock.front_door", "unlock", candidate_pin),
                },
            )
        assert exc_locked.value.translation_key == "security_pin_locked_out"
    assert unlocked_calls == []

    # Advance past 60s cooldown -> valid 12-digit wrapped PIN succeeds and resets failure count
    clock_val += 61.0
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_AREA_ACTION,
        {
            "entity_id": "lock.front_door",
            "action": "unlock",
            "code": wrap_coord_pin(coord, 6, "lock.front_door", "unlock", "135790123456"),
        },
    )
    assert unlocked_calls == [{"entity_id": "lock.front_door"}]
    assert coord.prefs.pin_lockout.failure_count(coord.subentry_id) == 0

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_set_security_pin_ws_inheritance_clear_lockout_reset_and_ble_reject(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify has_device_security_pin vs System fallback, no-op clear, lockout reset, and BLE tag rejection."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    tag_coord = sys_obj.coordinators["sub_tag"]
    ws = make_studio_ws(hass)

    # 1. BLE tag rejected with not_supported
    err_code = await ws.sys_cmd_err("set_security_pin", {"subentry_id": tag_coord.subentry_id, "pin": "1234"})
    assert err_code == "not_supported"

    # 2. No-op clear when already unset does not bump config rev or write ""
    sys_rev_0 = get_system_config_rev(hass)
    dev_rev_0 = coord.prefs.device_config_rev
    await ws.sys_cmd("set_security_pin", {"clear": True})
    assert get_system_config_rev(hass) == sys_rev_0
    assert CONF_SECURITY_PIN_HASH not in get_global_config(hass)

    await ws.sys_cmd("set_security_pin", {"subentry_id": coord.subentry_id, "clear": True})
    assert coord.prefs.device_config_rev == dev_rev_0

    # 3. System PIN set -> device inherits has_security_pin=True while has_device_security_pin=False
    await ws.sys_cmd("set_security_pin", {"pin": "2468"})
    payload_inherited = build_studio_state_payload(hass, coord, include_catalog=False)
    assert payload_inherited["config"]["has_security_pin"] is True
    assert payload_inherited["config"]["has_device_security_pin"] is False

    # 4. Lock out device, then update Device PIN -> lockout cleared & has_device_security_pin=True
    for _ in range(6):
        coord.prefs.pin_lockout.record_failure(coord.subentry_id)
    assert coord.prefs.pin_lockout.is_locked_out(coord.subentry_id) is True

    await ws.sys_cmd("set_security_pin", {"subentry_id": coord.subentry_id, "pin": "1357"})
    assert coord.prefs.pin_lockout.is_locked_out(coord.subentry_id) is False
    payload_override = build_studio_state_payload(hass, coord, include_catalog=False)
    assert payload_override["config"]["has_security_pin"] is True
    assert payload_override["config"]["has_device_security_pin"] is True

    # 5. System PIN clear resets all per-Device trackers too
    for _ in range(6):
        coord.prefs.pin_lockout.record_failure(coord.subentry_id)
    await ws.sys_cmd("set_security_pin", {"clear": True})
    assert coord.prefs.pin_lockout.is_locked_out(coord.subentry_id) is False

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_noise_psk_validation_runtime_snapshot_and_protocol_skew(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [A-12] transactional Noise PSK key derivation, coordinator lockout snapshot, and proto_rev skew repairs."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        assert resolve_esphome_noise_psk(hass, None) is None
        assert resolve_esphome_noise_psk(hass, "nonexistent_dev_id") is None
        assert resolve_esphome_noise_psk(hass, coord.esphome_device_id) is not None

        esp_entry = hass.config_entries.async_get_entry(
            dr.async_get(hass).async_get(coord.esphome_device_id).config_entry_id
        )
        assert esp_entry is not None
        orig_data = dict(esp_entry.data)

        # Missing or invalid Noise PSK fails closed and wipes active PIN session key material ([A-12])
        for bad_data in (
            {"device_name": coord.device_slug},
            {**orig_data, "noise_psk": ""},
            {**orig_data, "noise_psk": "not-base64!!!"},
            {**orig_data, "noise_psk": base64.b64encode(b"\x00" * 32).decode("ascii")},
            {**orig_data, "noise_psk": base64.b64encode(b"\x01" * 16).decode("ascii")},
        ):
            hass.config_entries.async_update_entry(esp_entry, data=bad_data)
            assert resolve_esphome_noise_psk(hass, coord.esphome_device_id) is None
            assert coord.transport.refresh_pin_session_key() is False
            assert coord.transport.pin_key_id == ""
            assert coord.transport.pin_key_bytes == b""

        hass.config_entries.async_update_entry(esp_entry, data=orig_data)
        assert coord.transport.refresh_pin_session_key() is True
        assert len(coord.transport.pin_key_id) == 8
        assert len(coord.transport.pin_key_bytes) == 32

        # Lockout persists via runtime snapshot across coordinator restart
        for _ in range(5):
            coord.prefs.pin_lockout.record_failure(coord.subentry_id)
        snap = build_persisted_snapshot(coord)
        assert coord.subentry_id in snap["pin_lockout"]
        coord.prefs.pin_lockout.reset()
        assert coord.prefs.pin_lockout.is_locked_out(coord.subentry_id) is False
        apply_stored_runtime(coord, snap)
        assert coord.prefs.pin_lockout.is_locked_out(coord.subentry_id) is True

        # Bidirectional protocol_rev skew: newer firmware raises `integration_update_recommended`, compatible clears it
        issue_reg = ir.async_get(hass)
        future_id = device_health_issue_id(ISSUE_INTEGRATION_UPDATE_RECOMMENDED, coord.subentry_id)
        outdated_id = device_health_issue_id(ISSUE_OUTDATED_FIRMWARE, coord.subentry_id)
        await coord.prefs.async_handle_device_hello(
            boot_id="boot_future_proto",
            manifest_raw={
                "v": 2,
                "w": 466,
                "h": 466,
                "shape": "circle",
                "core_rev": TEST_CORE_REV,
                "proto_rev": SUPPORTED_PROTOCOL_REV + 1,
                "proto_caps": 3,
            },
        )
        assert issue_reg.async_get_issue(DOMAIN, future_id) is not None
        assert issue_reg.async_get_issue(DOMAIN, outdated_id) is None

        await coord.prefs.async_handle_device_hello(
            boot_id="boot_matching_proto",
            manifest_raw={
                "v": 2,
                "w": 466,
                "h": 466,
                "shape": "circle",
                "core_rev": TEST_CORE_REV,
                "proto_rev": SUPPORTED_PROTOCOL_REV,
                "proto_caps": 3,
            },
        )
        assert issue_reg.async_get_issue(DOMAIN, future_id) is None
        assert issue_reg.async_get_issue(DOMAIN, outdated_id) is None
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_pin_nonce_persists_across_same_boot_reload(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Persisted (pin_key_id, pin_last_nonce) survives HA reload for same boot_id and resets on new boot_id."""
    monkeypatch.setattr(
        "custom_components.latter.coordinator.protocol_transport.resolve_esphome_noise_psk",
        lambda _h, _d: b"\x11" * 32,
    )
    sched_calls = 0

    def _make_coord(boot_id: str) -> SimpleNamespace:
        nonlocal sched_calls

        def _sched() -> None:
            nonlocal sched_calls
            sched_calls += 1

        c = SimpleNamespace(
            hass=hass,
            subentry_id="sub_1",
            esphome_device_id="esp_1",
            is_ble_tag=False,
            is_cleaned_up=False,
            schedule_persist_runtime_state=_sched,
            intercom=SimpleNamespace(alert_id=0),
            media=SimpleNamespace(
                active_speaker="",
                last_speaker="",
                active_remote_slot=1,
                remote_session_active=False,
                remote_session_area_id="",
                last_media_uri="",
                last_media_type="music",
                last_media_title="",
                last_media_artist="",
                last_media_album="",
                last_media_duration=0.0,
                last_media_position=0.0,
                persisted_media_position=0.0,
                apply_active_speaker_change=lambda *_a, **_k: None,
                restore_remote_session_state=lambda *_a, **_k: None,
            ),
            prefs=SimpleNamespace(
                last_device_health=None,
                prefs_seq=1,
                prefs_key_seq={},
                device_config_rev=1,
                pin_lockout=SimpleNamespace(export_state=lambda: {}, load_state=lambda _s: None),
            ),
            presence=SimpleNamespace(active_area_id="", matched_ble_addresses=[]),
            visuals=SimpleNamespace(current_wallpaper="", current_screensaver_photo=""),
            runtime=SimpleNamespace(hello_manifest={}, last_boot_id=boot_id),
        )
        c.transport = CoordinatorTransport(c, b"\x22" * 32)  # type: ignore[arg-type]
        return c

    c1 = _make_coord("123456")
    assert c1.transport.refresh_pin_session_key()
    c1.transport.record_pin_nonce(42)
    assert sched_calls == 1
    snap = build_persisted_snapshot(c1)  # type: ignore[arg-type]
    assert snap["pin_key_id"] == c1.transport.pin_key_id
    assert snap["pin_last_nonce"] == 42

    c2 = _make_coord("123456")
    apply_stored_runtime(c2, snap)  # type: ignore[arg-type]
    assert c2.transport.refresh_pin_session_key()
    assert c2.transport.pin_last_nonce == 42

    c3 = _make_coord("999999")
    apply_stored_runtime(c3, snap)  # type: ignore[arg-type]
    c3.runtime.last_boot_id = "999999"
    assert c3.transport.refresh_pin_session_key()
    assert c3.transport.pin_last_nonce == 0


async def test_per_device_pin_lockout_isolation_and_native_alarm_failure(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [A-13] per-Device lockout isolation across System PIN devices and native alarm code failure counting."""
    entry, sys_obj, coord_a = await setup_latter_hub(hass)
    try:
        _dev_b, coord_b = await add_device_subentry(
            hass,
            entry,
            slug="hall_panel",
            mac="aa:bb:cc:dd:ee:09",
            area_id="living_room",
            stationary=1,
            subentry_id="sub_hall",
        )
        assert not hasattr(sys_obj, "pin_lockout")

        global_cfg = get_global_config(hass)
        global_cfg[CONF_SECURITY_PIN_HASH] = hash_security_pin("2468")
        global_cfg[CONF_LOCK_ENTITIES] = ["lock.front_door"]
        for c in (coord_a, coord_b):
            c.prefs.update_device_config({**c.device_data, CONF_SECURITY_PIN_POLICY: "require_pin"})
            if not c.runtime.last_boot_id:
                c.runtime.last_boot_id = f"boot_{c.subentry_id}"
            assert c.transport.refresh_pin_session_key() is True

        hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})
        unlocks: list[dict[str, Any]] = []
        mock_service(hass, "lock", "unlock", lambda call: unlocks.append(dict(call.data)))

        # Exhaust lockout on Device A (6 consecutive failures -> locked out)
        for nonce in range(1, 7):
            with pytest.raises(ServiceValidationError):
                await sys_obj.rpc_dispatcher.async_dispatch(
                    coord_a,
                    RPC_AREA_ACTION,
                    {
                        "entity_id": "lock.front_door",
                        "action": "unlock",
                        "code": wrap_coord_pin(coord_a, nonce, "lock.front_door", "unlock", "9999"),
                    },
                )
        assert coord_a.prefs.pin_lockout.is_locked_out(coord_a.subentry_id) is True

        # Device B sharing the exact same System PIN is NOT locked out and unlocks cleanly!
        assert coord_b.prefs.pin_lockout.is_locked_out(coord_b.subentry_id) is False
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord_b,
            RPC_AREA_ACTION,
            {
                "entity_id": "lock.front_door",
                "action": "unlock",
                "code": wrap_coord_pin(coord_b, 1, "lock.front_door", "unlock", "2468"),
            },
        )
        assert len(unlocks) == 1

        # Changing System PIN resets per-Device lockout across all coordinators
        ws = make_studio_ws(hass)
        await ws.sys_cmd("set_security_pin", {"pin": "1357"})
        assert coord_a.prefs.pin_lockout.is_locked_out(coord_a.subentry_id) is False
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_device_pin_override_and_native_alarm_failure_lockout(hass: Any, setup_latter_hub: Any) -> None:
    """Verify [A-13] per-Device PIN failures and native alarm_control_panel rejections increment lockout counter."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert not hasattr(sys_obj, "pin_lockout")
    assert coord.transport.refresh_pin_session_key() is True

    coord.prefs.update_device_config(
        {
            **coord.device_data,
            CONF_SECURITY_PIN_HASH: hash_security_pin("1234"),
            CONF_SECURITY_PIN_POLICY: "require_pin",
        },
        bump_prefs_seq=False,
        mark_applied=True,
    )
    assert coord.cfg.has_device_security_pin is True
    hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})

    with pytest.raises(ServiceValidationError) as err_dev:
        await async_dispatch_bound_rpc(
            hass,
            coord,
            RPC_AREA_ACTION,
            {
                "entity_id": "lock.front_door",
                "action": "unlock",
                "code": wrap_coord_pin(coord, 1, "lock.front_door", "unlock", "9999"),
            },
        )
    assert err_dev.value.translation_key == "security_pin_invalid"
    assert coord.prefs.pin_lockout.failure_count(coord.subentry_id) == 1

    get_global_config(hass)[CONF_ALARM_ENTITIES] = ["alarm_control_panel.home"]
    hass.states.async_set(
        "alarm_control_panel.home",
        "armed_away",
        {"code_format": "number", "supported_features": 3},
    )

    def _reject_alarm(_call: Any) -> None:
        raise HomeAssistantError("Invalid alarm code")

    mock_service(hass, "alarm_control_panel", "alarm_disarm", _reject_alarm)
    with pytest.raises(HomeAssistantError):
        await async_dispatch_bound_rpc(
            hass,
            coord,
            RPC_AREA_ACTION,
            {
                "entity_id": "alarm_control_panel.home",
                "action": "disarm",
                "code": wrap_coord_pin(coord, 2, "alarm_control_panel.home", "disarm", "0000"),
            },
        )
    assert coord.prefs.pin_lockout.failure_count(coord.subentry_id) == 2
    assert await hass.config_entries.async_unload(entry.entry_id) is True
