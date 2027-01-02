"""Studio `backup` domain: bus-routed System & Device JSON export and atomic staged restore."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant
import probatio as vol

from ...backup import (
    BackupConflictError,
    async_restore_backup_bundle,
    build_backup_bundle,
)
from ...coordinator import LatterCoordinator
from ...hub_registry import iter_coordinators
from ...repairs import async_audit_all_health, async_audit_coordinator_health
from ..schema_helpers import (
    non_bool_int as _non_bool_int,
    str_cap as _str_cap,
    strict_schema as _schema,
)
from ..state_gates import DEFAULT_STUDIO_ACTOR, ActorContext
from .common import (
    CommandHandler,
    StudioCommandError,
    evaluate_bedtime_if_ready,
    log_studio_event,
)


async def _cmd_export_system_backup(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    bundle = build_backup_bundle(
        hass=hass,
        scope="system",
        coordinators=list(iter_coordinators(hass)),
        name=str(body.get("name") or ""),
    )
    if _actor.role != "admin" and isinstance(bundle.get("global_config"), dict):
        bundle["global_config"].pop("studio_role_bindings", None)
        bundle["global_config"].pop("lan_media_base_url", None)
    extra["bundle"] = bundle


async def _cmd_export_device_backup(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    bundle = build_backup_bundle(
        hass=hass,
        scope="device",
        coordinators=list(iter_coordinators(hass)),
        target_coordinator=coordinator,
        name=str(body.get("name") or ""),
    )
    extra["bundle"] = bundle


async def _cmd_import_system_backup(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    bundle = body.get("bundle")
    if not isinstance(bundle, dict) or str(bundle.get("scope") or "") != "system":
        raise StudioCommandError(
            "invalid_format",
            "This is a Device backup: choose the Device to restore it onto",
        )
    expected_rev = body.get("expected_config_rev")
    raw_dev_revs = body.get("expected_device_revs")
    expected_dev_revs: dict[str, int] | None = (
        {str(k): int(v) for k, v in raw_dev_revs.items()}
        if isinstance(raw_dev_revs, Mapping)
        else None
    )
    try:
        summary = await async_restore_backup_bundle(
            hass,
            bundle=bundle,
            coordinators=list(iter_coordinators(hass)),
            target_coordinator=None,
            expected_system_rev=int(expected_rev) if expected_rev is not None else None,
            expected_device_revs=expected_dev_revs,
        )
    except BackupConflictError as err:
        raise StudioCommandError("conflict", str(err)) from err
    except ValueError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    await evaluate_bedtime_if_ready(hass)
    async_audit_all_health(hass)
    extra["restore_summary"] = summary
    extra["per_device_outcomes"] = summary.get("per_device_outcomes", [])
    log_studio_event(
        hass,
        "INFO",
        "system",
        f"Restored System backup ({summary.get('restored_devices', 0)} device(s))",
    )


async def _cmd_import_device_backup(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if coordinator is None:
        raise StudioCommandError("not_found", "Device required")
    bundle = body.get("bundle")
    if not isinstance(bundle, dict) or str(bundle.get("scope") or "") != "device":
        raise StudioCommandError(
            "invalid_format",
            "This is a System backup: restore it without choosing a Device",
        )
    expected_rev = body.get("expected_config_rev")
    try:
        summary = await async_restore_backup_bundle(
            hass,
            bundle=bundle,
            coordinators=list(iter_coordinators(hass)),
            target_coordinator=coordinator,
            expected_device_rev=int(expected_rev) if expected_rev is not None else None,
        )
    except BackupConflictError as err:
        raise StudioCommandError("conflict", str(err)) from err
    except ValueError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    await evaluate_bedtime_if_ready(hass)
    async_audit_coordinator_health(hass, coordinator)
    extra["restore_summary"] = summary
    extra["per_device_outcomes"] = summary.get("per_device_outcomes", [])
    log_studio_event(
        hass,
        "INFO",
        coordinator.device_slug,
        f"Restored Device backup onto '{coordinator.device_slug}'",
    )


BACKUP_SYSTEM_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "export_system_backup": _schema({
        vol.Optional("name"): _str_cap(128),
    }),
    "import_system_backup": _schema({
        vol.Required("bundle"): dict,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
        vol.Optional("expected_device_revs"): {_str_cap(128): _non_bool_int},
    }),
}

BACKUP_SYSTEM_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "export_system_backup": _cmd_export_system_backup,
    "import_system_backup": _cmd_import_system_backup,
}

BACKUP_DEVICE_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "export_device_backup": _schema({
        vol.Optional("name"): _str_cap(128),
    }),
    "import_device_backup": _schema({
        vol.Required("bundle"): dict,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

BACKUP_DEVICE_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "export_device_backup": _cmd_export_device_backup,
    "import_device_backup": _cmd_import_device_backup,
}

BACKUP_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    **BACKUP_SYSTEM_COMMAND_SCHEMAS,
    **BACKUP_DEVICE_COMMAND_SCHEMAS,
}

BACKUP_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    **BACKUP_SYSTEM_COMMAND_HANDLERS,
    **BACKUP_DEVICE_COMMAND_HANDLERS,
}
