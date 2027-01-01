"""Studio `security` domain: security PIN management, lockout reset, and signing-key rotation."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
import probatio as vol

from ...const import CONF_SECURITY_PIN, CONF_SECURITY_PIN_HASH
from ...coordinator import LatterCoordinator
from ...hub_registry import (
    async_save_global_config,
    get_global_config,
    get_latter_system,
    get_system_config_lock,
    iter_coordinators,
)
from ...protocol_policy import hash_security_pin
from ...system_hub import async_broadcast_global_config
from ..schema_helpers import (
    non_bool_int as _non_bool_int,
    str_cap as _str_cap,
    strict_schema as _schema,
)
from ..state_gates import (
    DEFAULT_STUDIO_ACTOR,
    ActorContext,
    find_by_subentry_id,
)
from .common import (
    CommandHandler,
    StudioCommandError,
    check_expected_system_rev_locked,
    log_studio_event,
)


def _reset_pin_lockout(
    hass: HomeAssistant, coord: LatterCoordinator | None = None
) -> None:
    """Clear per-Device PIN brute-force lockout state after an admin PIN update or clear."""
    if coord is not None:
        coord.prefs.pin_lockout.reset(coord.subentry_id)
        coord.schedule_persist_runtime_state(urgent=True)
        return
    for c in iter_coordinators(hass):
        c.prefs.pin_lockout.reset()
        c.schedule_persist_runtime_state(urgent=True)


async def _cmd_rotate_signing_key(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    sys_obj = get_latter_system(hass)
    if sys_obj is None:
        raise StudioCommandError("not_ready", "Latter System is not initialized")
    if body.get("expected_config_rev") is not None:
        await sys_obj.async_rotate_hmac_secret(
            on_locked_check=lambda: check_expected_system_rev_locked(hass, body)
        )
    else:
        await sys_obj.async_rotate_hmac_secret()
    log_studio_event(hass, "INFO", "system", "Rotated HTTP resource signing key")


async def _cmd_set_device_security_pin(
    hass: HomeAssistant, target_sub_id: str, body: dict[str, Any]
) -> None:
    target_coord = find_by_subentry_id(iter_coordinators(hass), target_sub_id)
    if target_coord is None:
        raise StudioCommandError(
            "not_found", f"No Latter Device with subentry_id '{target_sub_id}'"
        )
    if target_coord.is_ble_tag:
        raise StudioCommandError(
            "not_supported", "BLE tags do not support a security PIN"
        )
    expected_rev = body.get("expected_config_rev")
    is_clear = bool(body.get("clear"))

    async with target_coord.config_lock:
        if (
            expected_rev is not None
            and int(expected_rev) != target_coord.prefs.device_config_rev
        ):
            raise StudioCommandError(
                "conflict",
                "Settings changed in another session; refreshed latest state.",
            )
        if is_clear:
            pin_hash = ""
            log_msg = f"Cleared security PIN for '{target_coord.device_slug}'"
        else:
            raw_pin = str(body.get("pin") or "").strip()
            try:
                pin_hash = await hass.async_add_executor_job(
                    hash_security_pin, raw_pin
                )
            except ValueError as err:
                raise StudioCommandError("invalid_format", str(err)) from err
            log_msg = f"Updated security PIN for '{target_coord.device_slug}'"

        cur_data = target_coord.device_data
        if (
            is_clear
            and not target_coord.cfg.device_security_pin_hash
            and CONF_SECURITY_PIN not in cur_data
        ):
            _reset_pin_lockout(hass, target_coord)
            return
        merged_pin_cfg: dict[str, Any] = {
            **cur_data,
            CONF_SECURITY_PIN_HASH: pin_hash,
        }
        merged_pin_cfg.pop(CONF_SECURITY_PIN, None)
        target_coord.prefs.update_device_config(merged_pin_cfg)
        await target_coord.prefs.async_apply_options()
    _reset_pin_lockout(hass, target_coord)
    target_coord.transport.refresh_pin_session_key()
    log_studio_event(hass, "INFO", target_coord.device_slug, log_msg)


async def _cmd_set_system_security_pin(
    hass: HomeAssistant, body: dict[str, Any]
) -> None:
    if body.get("clear"):
        changed_keys: set[str] = set()
        async with get_system_config_lock(hass):
            check_expected_system_rev_locked(hass, body)
            live_cfg = get_global_config(hass)
            if not str(live_cfg.get(CONF_SECURITY_PIN_HASH) or "").strip():
                _reset_pin_lockout(hass)
                return
            _, changed_keys = await async_save_global_config(
                hass, {CONF_SECURITY_PIN_HASH: ""}
            )
        _reset_pin_lockout(hass)
        if changed_keys:
            await async_broadcast_global_config(hass, changed_keys)
            for coord in iter_coordinators(hass):
                if not coord.is_ble_tag and not coord.cfg.has_device_security_pin:
                    coord.transport.refresh_pin_session_key()
            log_studio_event(hass, "INFO", "system", "Cleared System security PIN")
        return

    raw_pin = str(body.get("pin") or "").strip()
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        try:
            pin_hash = await hass.async_add_executor_job(
                hash_security_pin, raw_pin
            )
        except ValueError as err:
            raise StudioCommandError("invalid_format", str(err)) from err
        _, changed_keys = await async_save_global_config(
            hass, {CONF_SECURITY_PIN_HASH: pin_hash}
        )
    _reset_pin_lockout(hass)
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
        for coord in iter_coordinators(hass):
            if not coord.is_ble_tag and not coord.cfg.has_device_security_pin:
                coord.transport.refresh_pin_session_key()
        log_studio_event(hass, "INFO", "system", "Updated System security PIN")


async def _cmd_set_security_pin(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    target_sub_id = str(body.get("subentry_id") or "").strip()
    if target_sub_id:
        await _cmd_set_device_security_pin(hass, target_sub_id, body)
        return
    await _cmd_set_system_security_pin(hass, body)


SECURITY_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "rotate_signing_key": _schema({
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "set_security_pin": _schema({
        vol.Optional("subentry_id"): _str_cap(128),
        vol.Optional("pin"): _str_cap(32),
        vol.Optional("clear"): bool,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

SECURITY_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "rotate_signing_key": _cmd_rotate_signing_key,
    "set_security_pin": _cmd_set_security_pin,
}
