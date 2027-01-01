"""Shared Studio domain helpers: command error, entity lookups, locale overlays, logs, and validators."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from dataclasses import dataclass
from datetime import UTC, datetime
import json
import logging
from pathlib import Path
from typing import Any, Final, Protocol

from homeassistant.components.system_log.const import DOMAIN as SYSTEM_LOG_DOMAIN
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from ...audit_log import iter_audit_stores
from ...const import (
    CONF_BROADCAST_SPEAKER_ENTITIES,
    CONF_CAMERA_CAROUSEL_ENTITIES,
    CONF_CAMERA_PINNED_ENTITY,
    CONF_CAMERA_VISIBLE_ENTITIES,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_SCREENSAVER_CAMERA_ENTITY,
    CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
    DEFAULT_DEVICE_REMOTE_GROUP,
)
from ...coordinator import LatterCoordinator
from ...hub_registry import (
    get_domain_data,
    get_latter_system,
    get_system_config_rev,
    iter_coordinators,
    peek_domain_data,
)
from ...protocol_specs import SHORTCUT_SUPPORTED_DOMAINS
from ..settings_cleaners import system_settings_view
from ..state_gates import (
    SENSITIVE_PERIMETER_CONFIG_KEYS,
    ActorContext,
    find_by_subentry_id,
)

_LOGGER = logging.getLogger(__name__)

MAX_INTERNAL_LOGS: Final = 150
_MAX_SYSLOG_SCAN: Final = 200
_MAX_SYSLOG_MSG_CHARS: Final = 600

STUDIO_BULK_CONTROL_DOMAINS: Final[frozenset[str]] = frozenset(
    {"select", "switch", "number"}
)

_SYSLOG_KEYWORDS: Final[tuple[str, ...]] = (
    "latter",
    "esphome",
    "aioesphomeapi",
    "sendspin",
    "music_assistant",
    "assist_satellite",
)

CATALOG_DOMAINS: Final[tuple[str, ...]] = (
    "media_player",
    "remote",
    "number",
    "input_number",
    "alarm_control_panel",
    "camera",
    "climate",
    "lock",
    "cover",
    "vacuum",
    "weather",
    "calendar",
    "person",
    "tts",
)

CATALOG_RELEVANT_DOMAINS: Final[frozenset[str]] = frozenset(CATALOG_DOMAINS) | frozenset(
    SHORTCUT_SUPPORTED_DOMAINS
)

_CONN_SENSOR_SUFFIXES: Final[tuple[str, ...]] = (
    "_wi_fi_signal",
    "_ip_address",
)


class CommandHandler(Protocol):
    """Protocol for domain command handlers invoked by `CommandBus`."""

    def __call__(
        self,
        hass: HomeAssistant,
        coordinator: LatterCoordinator | None,
        body: dict[str, Any],
        global_cfg: dict[str, Any],
        extra: dict[str, Any],
        actor: ActorContext = ...,
        /,
    ) -> Awaitable[None]: ...


class StudioCommandError(Exception):
    """A Studio command rejected its input; sent to the caller with a structured `code`."""

    def __init__(self, code: str, message: str) -> None:
        """Store the error code alongside the human-readable message."""
        super().__init__(message)
        self.code = code


@dataclass(slots=True)
class _DeviceEntityLookup:
    """Per-push index of a bound ESPHome device's registry entries grouped by domain."""

    all_entries: list[er.RegistryEntry]
    by_domain: dict[str, list[er.RegistryEntry]]

    @classmethod
    def for_device(
        cls, ent_reg: er.EntityRegistry, esphome_device_id: str | None
    ) -> _DeviceEntityLookup:
        """Build a per-push domain index with a single `er.async_entries_for_device` scan."""
        if not esphome_device_id:
            return cls([], {})
        all_entries = list(er.async_entries_for_device(ent_reg, esphome_device_id))
        by_domain: dict[str, list[er.RegistryEntry]] = {}
        for entry in all_entries:
            if not entry.disabled_by:
                by_domain.setdefault(entry.domain, []).append(entry)
        return cls(all_entries, by_domain)

    def find_entity(self, domain: str, *suffixes: str) -> str | None:
        """Find the first enabled entity in `domain` matching any suffix in order."""
        entries = self.by_domain.get(domain)
        if not entries:
            return None
        for sfx in suffixes:
            for entry in entries:
                if not sfx or entry.entity_id.endswith(sfx):
                    return str(entry.entity_id)
        return None

    def find_state(self, hass: HomeAssistant, domain: str, *suffixes: str) -> Any:
        """Return live `State` for the first matching enabled entity in `domain`, else `None`."""
        eid = self.find_entity(domain, *suffixes)
        return hass.states.get(eid) if eid else None


def build_device_entity_lookups(
    hass: HomeAssistant,
    coords: list[LatterCoordinator],
    ent_reg: er.EntityRegistry | None = None,
    *,
    lookup_cache: dict[tuple[int, str], _DeviceEntityLookup] | None = None,
    registry_rev: int = -1,
) -> dict[str, _DeviceEntityLookup]:
    """Build per-coordinator `_DeviceEntityLookup` maps with at most one registry scan per device."""
    reg = ent_reg if ent_reg is not None else er.async_get(hass)
    out: dict[str, _DeviceEntityLookup] = {}
    for c in coords:
        if c.is_ble_tag:
            continue
        dev_id = c.esphome_device_id or ""
        if lookup_cache is not None and registry_rev >= 0 and dev_id:
            cache_key = (registry_rev, dev_id)
            cached = lookup_cache.get(cache_key)
            if cached is None:
                if len(lookup_cache) >= 128:
                    lookup_cache.clear()
                cached = _DeviceEntityLookup.for_device(reg, dev_id)
                lookup_cache[cache_key] = cached
            out[c.subentry_id] = cached
        else:
            out[c.subentry_id] = _DeviceEntityLookup.for_device(reg, c.esphome_device_id)
    return out


def load_studio_locales_sync() -> dict[str, dict[str, str]]:
    """Read optional `<lang>.json` Studio translation overlays from `studio/locales/` (executor)."""
    locales_dir = Path(__file__).resolve().parent.parent / "locales"
    loaded: dict[str, dict[str, str]] = {}
    if locales_dir.is_dir():
        for path in sorted(locales_dir.glob("*.json")):
            code = path.stem.strip().lower().replace("_", "-")
            if not code or code == "en":
                continue
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(raw, dict):
                loaded[code] = {
                    str(k): str(v)
                    for k, v in raw.items()
                    if isinstance(k, str) and isinstance(v, str)
                }
    return loaded


def _store_loaded_studio_locales(
    hass: HomeAssistant, loaded: dict[str, dict[str, str]]
) -> None:
    """Apply loaded Studio locale overlays onto `LatterDomainData`."""
    domain_data = get_domain_data(hass)
    domain_data.studio_locale_overlays.clear()
    domain_data.studio_locale_overlays.update(loaded)
    domain_data.studio_locales_loaded = True


async def async_preload_studio_locales(hass: HomeAssistant) -> None:
    """Populate `LatterDomainData.studio_locale_overlays` on the executor without blocking the loop."""
    domain_data = get_domain_data(hass)
    try:
        loaded = await hass.async_add_executor_job(load_studio_locales_sync)
        _store_loaded_studio_locales(hass, loaded)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Studio locale overlay preload skipped: %s", err)
    finally:
        cur_task = asyncio.current_task()
        if cur_task is not None:
            domain_data.studio_locales_preload_tasks.discard(cur_task)
        if not domain_data.studio_locales_preload_tasks:
            domain_data.studio_locales_preload_scheduled = False


def _schedule_locale_preload_if_needed(hass: HomeAssistant) -> None:
    """Ensure Studio locale overlays load off the event loop when not yet cached."""
    domain_data = get_domain_data(hass)
    try:
        running_loop = asyncio.get_running_loop()
    except RuntimeError:
        _store_loaded_studio_locales(hass, load_studio_locales_sync())
        return

    if domain_data.studio_locales_preload_scheduled:
        return
    domain_data.studio_locales_preload_scheduled = True
    if hasattr(hass, "async_create_task"):
        task: Any = hass.async_create_task(
            async_preload_studio_locales(hass),
            "latter_studio_locales_preload",
        )
    else:
        task = running_loop.create_task(async_preload_studio_locales(hass))
    if isinstance(task, asyncio.Task):
        tasks = domain_data.studio_locales_preload_tasks
        tasks.add(task)
        task.add_done_callback(tasks.discard)


def studio_language(hass: HomeAssistant) -> str:
    """Return the normalized Home Assistant language code for Studio localization."""
    return (
        str(getattr(getattr(hass, "config", None), "language", "") or "en")
        .strip()
        .lower()
        .replace("_", "-")
    )


def studio_locales_loaded(hass: HomeAssistant) -> bool:
    """Return True once non-English Studio locale overlays have been loaded on `hass`."""
    domain_data = peek_domain_data(hass)
    return bool(domain_data.studio_locales_loaded) if domain_data is not None else False


def resolve_studio_locale_strings(hass: HomeAssistant) -> dict[str, str]:
    """Return cached non-English Studio translation strings for `hass.config.language`, or `{}`."""
    lang = studio_language(hass)
    if not lang or lang == "en" or lang.startswith("en-"):
        return {}
    domain_data = get_domain_data(hass)
    if not domain_data.studio_locales_loaded:
        _schedule_locale_preload_if_needed(hass)
        if not domain_data.studio_locales_loaded:
            return {}
    exact = domain_data.studio_locale_overlays.get(lang)
    if exact is not None:
        return dict(exact)
    base = lang.split("-", 1)[0]
    fallback = domain_data.studio_locale_overlays.get(base)
    return dict(fallback) if fallback is not None else {}


def log_studio_event(
    hass: HomeAssistant, level: str, source: str, message: str
) -> None:
    """Append a diagnostic event (UTC ISO timestamp) to the Studio ring buffer."""
    logs = get_domain_data(hass).internal_logs
    ts = dt_util.utcnow().isoformat(timespec="seconds")
    logs.insert(
        0,
        {
            "ts": ts,
            "level": level.upper(),
            "source": source,
            "message": str(message),
        },
    )
    del logs[MAX_INTERNAL_LOGS:]


def _extract_system_log_entry(rec: Any) -> dict[str, str] | None:
    """Convert one Home Assistant `system_log` record into a `StudioLogEntry` if Latter-related."""
    d = rec if isinstance(rec, dict) else (rec.to_dict() if hasattr(rec, "to_dict") else {})
    logger_name = str(d.get("name") or "")
    msgs = d.get("message")
    msg_str = str(msgs[0] if isinstance(msgs, list) and msgs else (msgs or ""))
    exc_str = str(d.get("exception") or "").strip()
    haystack = f"{logger_name} {msg_str} {exc_str}".lower()
    if not any(k in haystack for k in _SYSLOG_KEYWORDS):
        return None
    ts_val = d.get("timestamp")
    ts_str = (
        datetime.fromtimestamp(float(ts_val), tz=UTC).isoformat(timespec="seconds")
        if ts_val
        else ""
    )
    full_msg = f"{msg_str}\n{exc_str}".strip() if exc_str else msg_str
    return {
        "ts": ts_str,
        "level": str(d.get("level") or "ERROR").upper(),
        "source": f"ha:{logger_name}",
        "message": full_msg[:_MAX_SYSLOG_MSG_CHARS],
    }


def get_combined_system_and_studio_logs(
    hass: HomeAssistant, *, site_id: str | None = None
) -> list[dict[str, str]]:
    """Combine Studio events, persisted security/admin audit rows, and HA `system_log` records."""
    domain_data = peek_domain_data(hass)
    combined: list[dict[str, str]] = (
        list(domain_data.internal_logs) if domain_data is not None else []
    )
    for audit_store in iter_audit_stores(hass, site_id=site_id):
        combined.extend(audit_store.as_internal_log_rows())
    try:
        sys_log = hass.data.get(SYSTEM_LOG_DOMAIN)
        records = getattr(sys_log, "records", None)
        if records is not None:
            raw_list = (
                list(records.values())
                if hasattr(records, "values")
                else list(records)
            )
            for rec in reversed(raw_list[-_MAX_SYSLOG_SCAN:]):
                entry = _extract_system_log_entry(rec)
                if entry is not None:
                    combined.append(entry)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Reading system_log records skipped: %s", err)

    combined.sort(key=lambda x: x.get("ts") or "", reverse=True)
    return combined[:MAX_INTERNAL_LOGS]


def resolve_target_coordinator(
    hass: HomeAssistant, subentry_id: str | None
) -> LatterCoordinator | None:
    """Return the Device coordinator whose `subentry_id` equals `subentry_id` exactly, else `None`."""
    return find_by_subentry_id(iter_coordinators(hass), subentry_id)


def payload_device(
    hass: HomeAssistant, body: dict[str, Any], purpose: str
) -> LatterCoordinator:
    """Return the Device a System command names in its payload (`subentry_id`), else fail."""
    coords: list[LatterCoordinator] = list(iter_coordinators(hass))
    coord = find_by_subentry_id(coords, str(body.get("subentry_id") or ""))
    if coord is None:
        raise StudioCommandError("not_found", f"Choose {purpose}")
    return coord


def _probe_conn_sensor_online(
    hass: HomeAssistant, lookup: _DeviceEntityLookup
) -> bool | None:
    """Check Wi-Fi/IP sensors in `lookup`; return True/False if any exist, else None."""
    saw_conn = False
    for sfx in _CONN_SENSOR_SUFFIXES:
        ent_id = lookup.find_entity("sensor", sfx)
        if not ent_id:
            continue
        saw_conn = True
        st = hass.states.get(ent_id)
        if st is not None and st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
            return True
    return False if saw_conn else None


def is_coordinator_online_for_studio(
    hass: HomeAssistant,
    coord: LatterCoordinator,
    *,
    lookup: _DeviceEntityLookup | None = None,
) -> bool:
    """Return True when `coord` is online using Studio's unified connection state check."""
    if coord.is_ble_tag:
        tracker = coord.presence.ble_tracker
        return bool(
            tracker is not None
            and tracker.packets_seen > 0
            and coord.transport.is_online
        )
    if coord.transport.is_transport_unavailable() or coord.transport.entered_hibernate:
        return False
    if lookup is not None:
        conn_probe = _probe_conn_sensor_online(hass, lookup)
        if conn_probe is not None:
            return conn_probe
    return coord.transport.is_online


async def evaluate_bedtime_if_ready(hass: HomeAssistant) -> None:
    """Re-evaluate hub bedtime schedules when `LatterSystemHub` is initialized."""
    sys_obj = get_latter_system(hass)
    if sys_obj is not None:
        await sys_obj.async_evaluate_bedtime_schedules()


def check_expected_system_rev_locked(
    hass: HomeAssistant, body: dict[str, Any]
) -> None:
    """Raise `conflict` when `body['expected_config_rev']` mismatches the live System rev (under lock)."""
    expected_rev = body.get("expected_config_rev")
    if expected_rev is not None and int(expected_rev) != get_system_config_rev(hass):
        raise StudioCommandError(
            "conflict",
            "Settings changed in another session; refreshed latest state.",
        )


def strip_sensitive_keys_inplace(cfg: dict[str, Any]) -> None:
    """Remove perimeter security policy keys from a mutable device-config dict."""
    for skey in SENSITIVE_PERIMETER_CONFIG_KEYS:
        cfg.pop(skey, None)


def validate_remote_group_choice(
    updates: dict[str, Any], global_cfg: dict[str, Any]
) -> None:
    """Verify `CONF_DEVICE_REMOTE_GROUP` references a known System remote group."""
    if CONF_DEVICE_REMOTE_GROUP not in updates:
        return
    valid_groups = {DEFAULT_DEVICE_REMOTE_GROUP, "all"} | {
        f"group:{g['id']}"
        for g in system_settings_view(global_cfg)["remote_groups"]
    }
    if updates[CONF_DEVICE_REMOTE_GROUP] not in valid_groups:
        raise StudioCommandError(
            "not_found", "Unknown remote group: save the System settings first"
        )


def validate_device_camera_lists(
    updates: dict[str, Any], global_cfg: dict[str, Any]
) -> None:
    """Ensure per-Device camera and broadcast speaker selections reference configured System entities."""
    sys_view = system_settings_view(global_cfg)
    if (
        CONF_CAMERA_VISIBLE_ENTITIES in updates
        or CONF_CAMERA_CAROUSEL_ENTITIES in updates
        or CONF_CAMERA_PINNED_ENTITY in updates
        or CONF_SCREENSAVER_CAMERA_ENTITY in updates
        or CONF_SCREENSAVER_CAMERA_GRID_ENTITIES in updates
    ):
        system_cameras = set(sys_view["camera_entities"])
        for key in (
            CONF_CAMERA_VISIBLE_ENTITIES,
            CONF_CAMERA_CAROUSEL_ENTITIES,
            CONF_SCREENSAVER_CAMERA_GRID_ENTITIES,
        ):
            if key not in updates:
                continue
            for cam_id in updates[key]:
                if cam_id not in system_cameras:
                    raise StudioCommandError(
                        "not_found",
                        f"Camera '{cam_id}' is not configured in System shared entities",
                    )
        for cam_key in (CONF_CAMERA_PINNED_ENTITY, CONF_SCREENSAVER_CAMERA_ENTITY):
            cam_ent = str(updates.get(cam_key) or "").strip()
            if cam_ent and cam_ent not in system_cameras:
                raise StudioCommandError(
                    "not_found",
                    f"Camera '{cam_ent}' is not configured in System shared entities",
                )
    if CONF_BROADCAST_SPEAKER_ENTITIES in updates:
        system_speakers = set(sys_view["broadcast_speakers"])
        for spk_id in updates[CONF_BROADCAST_SPEAKER_ENTITIES]:
            if spk_id not in system_speakers:
                raise StudioCommandError(
                    "not_found",
                    f"Broadcast speaker '{spk_id}' is not configured in System shared entities",
                )
