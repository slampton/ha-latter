"""Admin-gated WebSocket API endpoints and scope-based command dispatch router for Latter Studio.

The websocket type is the scope (`studio/state_gates.py`): `latter/system/*` commands never act on the
Studio's selected Device (a System command that acts on one Device names it in its own payload), and
`latter/device/*` commands act on the Device named by the message's required `subentry_id`.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field
import logging
import math
import time
from typing import Any, Final
from weakref import WeakKeyDictionary

from homeassistant.components.websocket_api import async_register_command
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import (
    async_response,
    require_admin,
    websocket_command,
)
from homeassistant.components.websocket_api.messages import event_message
from homeassistant.const import (
    EVENT_HOMEASSISTANT_STOP,
    EVENT_SERVICE_REGISTERED,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
    issue_registry as ir,
)
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
import probatio as vol

from ..areas.registry import format_ambient_lux, get_tracked_illuminance_entity_ids
from ..backup import (
    BackupConflictError,
    async_restore_backup_bundle,
    build_backup_bundle,
)
from ..const import (
    ADMIN_UI_ONLY_STUDIO_COMMANDS,
    DOMAIN,
    INTEGRATION_VERSION,
    STUDIO_REV,
)
from ..coordinator import LatterCoordinator
from ..groups.device_groups import async_reset_device
from ..hub_registry import (
    get_area_state_index,
    get_domain_data,
    get_latter_system,
    get_system_config_rev,
    is_irrelevant_registry_update,
    is_own_area_write_event,
    iter_coordinators,
    peek_domain_data,
    peek_global_config,
    register_studio_subscriber,
)
from ..identity import LATTER_CONTRACT_ACTION_SUFFIXES, device_entities
from ..presence.ble_fabric import (
    build_survey_delta_payload,
    get_all_areas_presence_summary,
    get_ble_fabric,
)
from ..presence.ble_registry import get_ble_proxy_area_ids
from ..wallpapers.store import wallpaper_snapshot_token
from .device_commands import (
    DEVICE_COMMAND_HANDLERS,
    DEVICE_COMMAND_SCHEMAS,
    CommandHandler,
    evaluate_bedtime_if_ready,
)
from .payload import (
    CATALOG_RELEVANT_DOMAINS,
    STUDIO_BULK_CONTROL_DOMAINS,
    StudioCommandError,
    build_base_entity_catalog,
    build_partial_studio_state_payload,
    build_studio_state_payload,
    build_system_section,
    compute_controls_signature,
    log_studio_event,
    resolve_target_coordinator,
    studio_language,
    studio_locales_loaded,
    tailor_catalog_for_coordinator,
)
from .schema_helpers import non_bool_int as _non_bool_int
from .settings_cleaners import SettingsScopeError
from .state_gates import (
    HASH_GATED_SECTIONS,
    HEAVY_SUBSCRIPTION_SECTIONS,
    SENSITIVE_PERIMETER_CONFIG_KEYS,
    TOKEN_GATED_SECTIONS,
    CatalogGate,
    Scope,
    SectionHashGate,
    SectionTokenGate,
    SubscriptionTokenSnapshot,
    TargetNotAllowed,
    UnknownStudioCommand,
    command_scope,
    is_catalog_relevant_registry_event,
    quantize_rssi_bucket,
)
from .system_commands import SYSTEM_COMMAND_HANDLERS, SYSTEM_COMMAND_SCHEMAS

_LOGGER = logging.getLogger(__name__)
_SURVEY_COALESCE_INTERVAL_S: Final = 0.25
_PUSH_DEBOUNCE_S: Final = 0.4
_SHARED_SNAPSHOT_TTL_S: Final = 0.25
_MAX_MEMO_ENTRIES: Final = 16
_SECONDS_PER_DAY: Final = 86400
_BLE_DISCOVERY_BUCKET_S: Final = 10

_STUDIO_STATUS_WATCH_SUFFIXES: Final[tuple[str, ...]] = (
    "_wi_fi_signal",
    "_ip_address",
    "_battery_level",
    "_battery_charging",
    "_usb_power_connected",
    "_project_firmware",
)

_COMMAND_BASE_SKIP_SECTIONS: Final[frozenset[str]] = frozenset(
    (*HEAVY_SUBSCRIPTION_SECTIONS, "device_photo_previews")
)

_COMMAND_KEEP_SECTIONS: Final[dict[str, frozenset[str]]] = {
    "save_device_config": frozenset({"system_controls"}),
    "device_action": frozenset({"system_controls"}),
    "set_device_photo_pool": frozenset({"device_photo_previews", "system_controls"}),
    "copy_pinned_from_device": frozenset({"system_controls"}),
    "save_system_config": frozenset({"system_controls"}),
    "create_device_group": frozenset({"system_controls"}),
    "delete_device_group": frozenset({"system_controls"}),
    "update_group_baseline": frozenset({"system_controls", "device_photo_previews"}),
    "apply_batch_device_setting": frozenset({"system_controls", "device_photo_previews"}),
    "capture_ble_area_signature": frozenset({"ble_area_signatures"}),
    "clear_ble_area_signature": frozenset({"ble_area_signatures"}),
    "set_ble_scanner_offset": frozenset({"ble_area_signatures"}),
    "ignore_discovered_device": frozenset(
        {"discovered_latter_devices", "ignored_latter_devices"}
    ),
    "unignore_discovered_device": frozenset(
        {"discovered_latter_devices", "ignored_latter_devices"}
    ),
    "add_latter_device": frozenset(
        {
            "discovered_latter_devices",
            "ignored_latter_devices",
            "system_controls",
            "device_photo_previews",
        }
    ),
    "add_ble_device": frozenset({"discovered_ble_devices"}),
    "remove_device": frozenset(
        {
            "discovered_latter_devices",
            "discovered_ble_devices",
            "system_controls",
        }
    ),
    "create_photo_collection": frozenset({"photo_collections", "system_controls"}),
    "rename_photo_collection": frozenset({"photo_collections", "system_controls"}),
    "delete_photo_collection": frozenset(
        {"photo_collections", "device_photo_previews", "system_controls"}
    ),
    "update_photo_metadata": frozenset(
        {"photo_collections", "device_photo_previews", "system_controls"}
    ),
    "bulk_update_photos": frozenset(
        {"photo_collections", "device_photo_previews", "system_controls"}
    ),
    "delete_photo": frozenset(
        {"photo_collections", "device_photo_previews", "system_controls"}
    ),
    "import_media_photos": frozenset(
        {"photo_collections", "device_photo_previews", "system_controls"}
    ),
    "rotate_signing_key": frozenset({"device_photo_previews"}),
}

_WALLPAPER_CONFIG_KEYS: Final[frozenset[str]] = frozenset(
    {
        "device_group",
        "wallpaper_mode",
        "wallpaper_source",
        "wallpaper_collection",
        "wallpaper_favorites",
        "screensaver_photo_mode",
        "screensaver_photo_source",
        "screensaver_photo_collection",
        "screensaver_photo_favorites",
    }
)

_RESTORE_OR_RESET_SKIP_SECTIONS: Final[frozenset[str]] = frozenset(
    {
        "locale_strings",
        "discovered_ble_devices",
        "discovered_latter_devices",
        "ignored_latter_devices",
    }
)


_ALLOWED_GET_STATE_SECTIONS: Final[frozenset[str]] = frozenset(
    {
        "discovered_ble_devices",
        "discovered_latter_devices",
        "ignored_latter_devices",
        "system_log",
        "internal_logs",
        "system_devices",
        "system_controls",
        "photo_collections",
        "photo_library_counts",
        "device_photo_previews",
        "ble_area_signatures",
        "locale_strings",
        "device_groups",
        "system_config",
        "issues",
        "catalog",
        "area_presence_grid",
    }
)

_TOKEN_GATED_SECTION_SET: Final[frozenset[str]] = frozenset(TOKEN_GATED_SECTIONS)


@dataclass(slots=True)
class _SharedSystemMemo:
    """Per-`hass` short-lived memo sharing System/Catalog builds across concurrent Studio tabs."""

    generation: int = 0
    registry_rev: int = 0
    last_effective_registry_rev: int = -1
    last_registry_event: Any = None
    system_cache: dict[tuple[Any, ...], tuple[float, dict[str, Any]]] = field(
        default_factory=dict
    )
    presence_cache: dict[tuple[Any, ...], tuple[float, list[dict[str, Any]]]] = field(
        default_factory=dict
    )
    catalog_cache: dict[tuple[Any, ...], dict[str, Any]] = field(
        default_factory=dict
    )
    lookup_cache: dict[tuple[int, str], Any] = field(default_factory=dict)

    def invalidate_if_populated(self) -> None:
        """Invalidate volatile System/Presence caches on entity ticks without wiping `catalog_cache`."""
        if self.system_cache or self.presence_cache:
            self.generation += 1
            self.system_cache.clear()
            self.presence_cache.clear()

    def invalidate(self) -> None:
        """Invalidate all memo caches (System, Presence, and Catalog) on commands or registry changes."""
        self.generation += 1
        self.system_cache.clear()
        self.presence_cache.clear()
        self.catalog_cache.clear()

    def sync_effective_registry_rev(self, effective_rev: int) -> None:
        """Clear lookup & catalog caches if `AreaStateIndex.registry_rev` advanced while Studio was closed."""
        if effective_rev != self.last_effective_registry_rev:
            self.last_effective_registry_rev = effective_rev
            self.lookup_cache.clear()
            self.invalidate()

    def record_registry_event(
        self, event: Any, *, catalog_relevant: bool = True
    ) -> None:
        if event is not self.last_registry_event:
            self.last_registry_event = event
            self.registry_rev += 1
            self.lookup_cache.clear()
            if catalog_relevant:
                self.invalidate()
            else:
                self.invalidate_if_populated()


_SHARED_SYSTEM_MEMOS: WeakKeyDictionary[HomeAssistant, _SharedSystemMemo] = (
    WeakKeyDictionary()
)


def _get_shared_memo(hass: HomeAssistant) -> _SharedSystemMemo:
    memo = _SHARED_SYSTEM_MEMOS.get(hass)
    if memo is None:
        memo = _SharedSystemMemo()
        _SHARED_SYSTEM_MEMOS[hass] = memo
    return memo


def _command_response_skip_sections(
    cmd: str, body: Mapping[str, Any]
) -> frozenset[str]:
    """Return heavy unmutated sections to skip in a command response while keeping D-064 revs."""
    keep = _COMMAND_KEEP_SECTIONS.get(cmd, frozenset())
    if cmd == "save_device_config":
        raw_cfg = body.get("config")
        if isinstance(raw_cfg, Mapping) and (raw_cfg.keys() & _WALLPAPER_CONFIG_KEYS):
            keep = keep | {"device_photo_previews"}
    return _COMMAND_BASE_SKIP_SECTIONS - keep


def _check_studio_rev(
    connection: ActiveConnection, msg: dict[str, Any]
) -> bool:
    """Validate mandatory `studio_rev`; send `studio_rev_mismatch` and return False on mismatch."""
    rev = msg.get("studio_rev")
    if rev != STUDIO_REV:
        connection.send_error(
            msg["id"],
            "studio_rev_mismatch",
            f"Studio client revision ({rev}) does not match backend revision ({STUDIO_REV}); reload Latter Studio.",
        )
        return False
    return True


async def _async_dispatch_scoped_command(
    hass: HomeAssistant,
    scope: Scope,
    coordinator: LatterCoordinator | None,
    cmd: str,
    body: dict[str, Any],
    *,
    allow_sensitive: bool = True,
) -> dict[str, Any]:
    """Validate payload schema and dispatch `cmd` to `system_commands` or `device_commands`."""
    handlers: dict[str, CommandHandler] = (
        DEVICE_COMMAND_HANDLERS if scope == "device" else SYSTEM_COMMAND_HANDLERS
    )
    schemas: dict[str, vol.Schema] = (
        DEVICE_COMMAND_SCHEMAS if scope == "device" else SYSTEM_COMMAND_SCHEMAS
    )
    handler = handlers.get(cmd)
    if handler is None:
        raise StudioCommandError("unknown_command", f"Unsupported Studio command: {cmd}")
    schema = schemas.get(cmd)
    if schema is not None:
        try:
            body = dict(schema(body))
        except vol.Invalid as err:
            raise StudioCommandError("invalid_format", str(err)) from err
    if not allow_sensitive:
        body["_allow_sensitive"] = False
    extra: dict[str, Any] = {}
    global_cfg = peek_global_config(hass)
    await handler(hass, coordinator, body, global_cfg, extra)
    return extra


_READ_ONLY_STUDIO_COMMANDS: Final[frozenset[str]] = frozenset(
    {"mint_camera_preview_url", "browse_media_folder", "browse_photo_library"}
)


_SENSITIVE_PERIMETER_CONFIG_KEYS: Final[frozenset[str]] = (
    SENSITIVE_PERIMETER_CONFIG_KEYS
)
_PERIMETER_MUTATION_COMMANDS: Final[frozenset[str]] = frozenset(
    {
        "save_device_config",
        "apply_batch_device_setting",
        "update_group_baseline",
        "create_device_group",
    }
)


def _check_sensitive_command_policy(
    cmd: str, payload: Mapping[str, Any] | None
) -> None:
    """Reject admin-UI-only commands and perimeter-policy mutations when allow_sensitive=False."""
    if cmd in ADMIN_UI_ONLY_STUDIO_COMMANDS:
        raise StudioCommandError(
            "not_allowed",
            f"Studio command '{cmd}' is restricted to interactive admin sessions",
        )
    if cmd not in _PERIMETER_MUTATION_COMMANDS or not isinstance(payload, Mapping):
        return
    for container_key in ("config", "baseline", "settings"):
        sub = payload.get(container_key)
        if isinstance(sub, Mapping) and (
            _SENSITIVE_PERIMETER_CONFIG_KEYS & sub.keys()
        ):
            raise StudioCommandError(
                "not_allowed",
                "Perimeter security policy cannot be modified by automated sessions",
            )
    raw_copy_keys = payload.get("copy_keys")
    if isinstance(raw_copy_keys, (list, tuple, set)) and any(
        str(k or "").strip() in _SENSITIVE_PERIMETER_CONFIG_KEYS
        for k in raw_copy_keys
    ):
        raise StudioCommandError(
            "not_allowed",
            "Perimeter security policy cannot be modified by automated sessions",
        )
    raw_per_dev = payload.get("per_device_patches")
    if isinstance(raw_per_dev, Mapping):
        for patch in raw_per_dev.values():
            if isinstance(patch, Mapping) and (
                _SENSITIVE_PERIMETER_CONFIG_KEYS & patch.keys()
            ):
                raise StudioCommandError(
                    "not_allowed",
                    "Perimeter security policy cannot be modified by automated sessions",
                )


async def async_execute_studio_command(
    hass: HomeAssistant,
    command: str,
    payload: Mapping[str, Any] | None = None,
    *,
    scope: Scope | None = None,
    subentry_id: str | None = None,
    coordinator: LatterCoordinator | None = None,
    allow_sensitive: bool = True,
) -> dict[str, Any]:
    """Validate scope, target, and schema and execute a transport-agnostic Studio command."""
    cmd = str(command or "").strip()
    try:
        cmd_scope = command_scope(cmd)
    except UnknownStudioCommand:
        raise StudioCommandError(
            "unknown_command", f"Unsupported Studio command: {cmd}"
        ) from None
    if scope is not None and cmd_scope != scope:
        raise StudioCommandError(
            "wrong_scope", f"'{cmd}' is a {cmd_scope} command, not a {scope} command"
        )
    if not allow_sensitive:
        _check_sensitive_command_policy(cmd, payload)
    target = coordinator
    if cmd_scope == "device" and target is None:
        target = resolve_target_coordinator(hass, subentry_id)
    if cmd_scope == "device" and target is None:
        raise StudioCommandError(
            "not_found", f"No Latter Device with subentry_id '{subentry_id}'"
        )
    try:
        extra = await _async_dispatch_scoped_command(
            hass,
            cmd_scope,
            target if cmd_scope == "device" else None,
            cmd,
            dict(payload or {}),
            allow_sensitive=allow_sensitive,
        )
    except TargetNotAllowed as err:
        raise StudioCommandError("not_allowed", str(err)) from err
    except SettingsScopeError as err:
        raise StudioCommandError("invalid_format", str(err)) from err
    if cmd not in _READ_ONLY_STUDIO_COMMANDS:
        _get_shared_memo(hass).invalidate()
        extra.setdefault("system_config_rev", get_system_config_rev(hass))
        if target is not None:
            extra.setdefault("device_config_rev", target.device_config_rev)
    return extra


@require_admin
@websocket_command({
    vol.Required("type"): "latter/system/get_state",
    vol.Optional("subentry_id"): vol.Any(str, None),
    vol.Optional("include_logs", default=False): bool,
    vol.Optional("include_catalog"): bool,
    vol.Optional("sections"): [str],
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_get_state(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the full or scoped-partial Latter Studio state payload."""
    if not _check_studio_rev(connection, msg):
        return
    coord = resolve_target_coordinator(hass, msg.get("subentry_id"))
    raw_sections = msg.get("sections")
    if isinstance(raw_sections, list) and raw_sections:
        clean_sections = [str(s or "").strip() for s in raw_sections if str(s or "").strip()]
        unknown = [s for s in clean_sections if s not in _ALLOWED_GET_STATE_SECTIONS]
        if unknown:
            connection.send_error(
                msg["id"],
                "invalid_format",
                f"Unknown get_state section(s): {', '.join(unknown)}",
            )
            return
        include_logs = bool(msg.get("include_logs", False)) or (
            "system_log" in clean_sections
        ) or ("internal_logs" in clean_sections)
        include_catalog = bool(
            msg.get("include_catalog", "catalog" in clean_sections)
        )
        connection.send_result(
            msg["id"],
            build_partial_studio_state_payload(
                hass,
                coord,
                clean_sections,
                include_logs=include_logs,
                include_catalog=include_catalog,
            ),
        )
        return
    connection.send_result(
        msg["id"],
        build_studio_state_payload(
            hass,
            coord,
            include_catalog=bool(msg.get("include_catalog", True)),
            include_logs=bool(msg.get("include_logs", False)),
            survey_subentry_id="",
        ),
    )


def _register_ble_survey_listener(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg_id: int,
    survey_sub_id: str,
    ble_fabric: Any,
) -> tuple[Callable[[], None], Callable[[], None]]:
    """Attach a scoped 4 Hz coalesced BLE survey listener and return `(unsub, cancel_timer)`."""
    survey_timer_cancel: list[Any] = [None]
    pending_tracker: list[Any] = [None]

    @callback
    def _flush_pending_survey(_now: Any = None) -> None:
        survey_timer_cancel[0] = None
        tracker = pending_tracker[0]
        pending_tracker[0] = None
        if tracker is None or hass.is_stopping:
            return
        delta = build_survey_delta_payload(tracker)
        connection.send_message(event_message(msg_id, delta))

    @callback
    def _on_survey_delta(tracker: Any) -> None:
        if hass.is_stopping:
            return
        pending_tracker[0] = tracker
        if survey_timer_cancel[0] is None:
            survey_timer_cancel[0] = async_call_later(
                hass, _SURVEY_COALESCE_INTERVAL_S, _flush_pending_survey
            )

    @callback
    def _cancel_timer() -> None:
        if callable(survey_timer_cancel[0]):
            survey_timer_cancel[0]()
            survey_timer_cancel[0] = None
        pending_tracker[0] = None

    return (
        ble_fabric.register_survey_listener(
            _on_survey_delta, subentry_id=survey_sub_id
        ),
        _cancel_timer,
    )


def _memo_get[T](
    cache: Mapping[tuple[Any, ...], tuple[float, T]],
    key: tuple[Any, ...],
    now: float,
) -> T | None:
    """Return a cached value when still within `_SHARED_SNAPSHOT_TTL_S`."""
    hit = cache.get(key)
    if hit is not None and (now - hit[0]) <= _SHARED_SNAPSHOT_TTL_S:
        return hit[1]
    return None


def _memo_put[T](
    cache: dict[tuple[Any, ...], tuple[float, T]],
    key: tuple[Any, ...],
    now: float,
    value: T,
) -> T:
    """Store `value` in a bounded short-lived memo cache."""
    if len(cache) >= _MAX_MEMO_ENTRIES:
        cache.clear()
    cache[key] = (now, value)
    return value


def _volume_overrides_signature(
    hass: HomeAssistant,
) -> tuple[tuple[str, str], ...]:
    """Return an O(1)-comparable signature of System `volume_overrides` for catalog gating."""
    raw = peek_global_config(hass).get("volume_overrides")
    if not isinstance(raw, list):
        return ()
    return tuple(
        sorted(
            (str(ov.get("speaker") or "").strip(), str(ov.get("target") or "").strip())
            for ov in raw
            if isinstance(ov, Mapping)
            and str(ov.get("speaker") or "").strip()
            and str(ov.get("target") or "").strip()
        )
    )


def _illuminance_states_signature(
    hass: HomeAssistant,
) -> tuple[tuple[str, str | None], ...]:
    """Return a compact display-formatted signature of tracked Area illuminance sensors."""
    return tuple(
        (eid, _illuminance_state_display_key(hass.states.get(eid)))
        for eid in sorted(get_tracked_illuminance_entity_ids(hass))
    )


def _coordinator_capabilities_signature(
    target: LatterCoordinator | None,
) -> tuple[Any, ...]:
    """Return a compact hashable signature of `target`'s hardware capabilities."""
    if target is None:
        return ()
    return (
        target.has_imu,
        target.is_round_display,
        target.has_battery,
        target.has_ble_beacon,
        target.is_roaming_device,
        target.supports_hw_jpeg,
        target.screen_width,
        target.screen_height,
        target.screen_corner_r,
        target.grid_cols,
        target.grid_rows,
    )


def _capture_token_snapshot(
    hass: HomeAssistant,
    all_coords: list[LatterCoordinator],
    target: LatterCoordinator | None,
    *,
    memo: _SharedSystemMemo,
) -> tuple[SubscriptionTokenSnapshot, dict[str, bool], dict[str, Any]]:
    """Capture O(1) section invalidation tokens and reusable per-device lookups."""
    cur_sys = get_latter_system(hass)
    domain_data = peek_domain_data(hass)
    ble_dirty_rev = domain_data.studio_ble_dirty_rev if domain_data is not None else 0
    ble_occ_rev = get_ble_fabric(hass).ble_occupancy_rev
    effective_reg_rev = get_area_state_index(hass).registry_rev + memo.registry_rev
    memo.sync_effective_registry_rev(effective_reg_rev)
    controls_sig, online_by_sub, lookups = compute_controls_signature(
        hass,
        all_coords,
        lookup_cache=memo.lookup_cache,
        registry_rev=effective_reg_rev,
    )
    snap = SubscriptionTokenSnapshot(
        wallpaper_token=wallpaper_snapshot_token(),
        hmac_secret=cur_sys.hmac_secret if cur_sys is not None else b"",
        utc_day=int(time.time() // _SECONDS_PER_DAY),
        system_config_rev=get_system_config_rev(hass),
        subentry_id=target.subentry_id if target is not None else "",
        display_shape=target.display_shape if target is not None else "",
        language=studio_language(hass),
        locales_loaded=studio_locales_loaded(),
        registry_rev=effective_reg_rev,
        ble_dirty_rev=ble_dirty_rev,
        coordinator_ids=tuple(c.subentry_id for c in all_coords),
        controls_signature=controls_sig,
        ble_discovery_bucket=int(time.monotonic() // _BLE_DISCOVERY_BUCKET_S),
        volume_overrides_sig=_volume_overrides_signature(hass),
        ble_proxy_areas=frozenset(get_ble_proxy_area_ids(hass)),
        device_config_rev=target.device_config_rev if target is not None else 0,
        ble_occupancy_rev=ble_occ_rev,
        lux_sig=_illuminance_states_signature(hass),
        capabilities_sig=_coordinator_capabilities_signature(target),
        active_wallpaper_id=target.wallpaper_source if target is not None else "",
    )
    return snap, online_by_sub, lookups


def _build_shared_subscribe_payload(
    hass: HomeAssistant,
    target: LatterCoordinator | None,
    *,
    all_coords: list[LatterCoordinator],
    snap: SubscriptionTokenSnapshot,
    memo: _SharedSystemMemo,
    include_catalog: bool,
    include_logs: bool,
    skip_sections: Collection[str],
    online_by_sub: Mapping[str, bool],
    lookups_by_sub: Mapping[str, Any],
    survey_subentry_id: str = "",
) -> dict[str, Any]:
    """Build a subscription state payload sharing System/Catalog sections across concurrent tabs."""
    now = time.monotonic()
    skip_set = frozenset(skip_sections)
    sys_skip = frozenset(
        s
        for s in skip_set
        if s
        not in {
            "device_photo_previews",
            "capabilities",
            "config",
            "device_prefs",
            "area_presence_grid",
        }
    )
    include_discovered_ble = "discovered_ble_devices" not in sys_skip
    include_ble_sigs = "ble_area_signatures" not in sys_skip
    sys_key = (
        memo.generation,
        snap.system_config_rev,
        snap.wallpaper_token,
        snap.hmac_secret,
        snap.utc_day,
        snap.ble_dirty_rev,
        snap.ble_discovery_bucket if include_discovered_ble else 0,
        snap.ble_proxy_areas if include_ble_sigs else frozenset(),
        include_discovered_ble,
        snap.registry_rev,
        snap.coordinator_ids,
        snap.controls_signature,
        snap.language,
        snap.locales_loaded,
        include_logs,
        sys_skip,
        survey_subentry_id,
    )
    sys_section = _memo_get(memo.system_cache, sys_key, now)
    if sys_section is None:
        built_sys = build_system_section(
            hass,
            target.subentry_id if target is not None else "",
            all_coords=all_coords,
            include_logs=include_logs,
            skip_sections=sys_skip,
            online_by_sub=online_by_sub,
            lookups_by_sub=lookups_by_sub,
            survey_subentry_id=survey_subentry_id,
        )
        now = time.monotonic()
        sys_section = _memo_put(memo.system_cache, sys_key, now, built_sys)

    presence_grid: list[dict[str, Any]] | None = None
    if "area_presence_grid" not in skip_set:
        pres_key = (
            memo.generation,
            snap.ble_occupancy_rev,
            snap.registry_rev,
            snap.system_config_rev,
            snap.coordinator_ids,
            snap.lux_sig,
        )
        presence_grid = _memo_get(memo.presence_cache, pres_key, now)
        if presence_grid is None:
            built_presence = get_all_areas_presence_summary(hass)
            now = time.monotonic()
            presence_grid = _memo_put(
                memo.presence_cache, pres_key, now, built_presence
            )

    catalog_override: dict[str, Any] | None = None
    if include_catalog:
        base_cat_key = (snap.registry_rev, snap.volume_overrides_sig)
        base_catalog = memo.catalog_cache.get(base_cat_key)
        if base_catalog is None:
            if len(memo.catalog_cache) >= _MAX_MEMO_ENTRIES:
                memo.catalog_cache.clear()
            base_catalog = build_base_entity_catalog(hass)
            memo.catalog_cache[base_cat_key] = base_catalog
        catalog_override = tailor_catalog_for_coordinator(hass, base_catalog, target)

    return build_studio_state_payload(
        hass,
        target,
        include_catalog=include_catalog,
        include_logs=include_logs,
        skip_sections=skip_set,
        online_by_sub=online_by_sub,
        lookups_by_sub=lookups_by_sub,
        system_section_override=sys_section,
        presence_grid_override=presence_grid,
        catalog_override=catalog_override,
    )


def _sync_subscribed_coordinators(
    hass: HomeAssistant,
    coord_unsubs: dict[int, Any],
    schedule_push: Callable[[], None],
) -> bool:
    """Reconcile coordinator listeners in `coord_unsubs`, returning True when roster changed."""
    current = list(iter_coordinators(hass))
    current_ids = {id(c) for c in current}
    changed = False
    for cid in list(coord_unsubs):
        if cid not in current_ids:
            changed = True
            u = coord_unsubs.pop(cid)
            if callable(u):
                u()
    for c in current:
        cid = id(c)
        if cid not in coord_unsubs:
            changed = True
            coord_unsubs[cid] = c.async_add_listener(schedule_push)
    return changed


def _wifi_signal_bucket_from_state(state_obj: Any) -> int | None:
    if state_obj is None or state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
        return None
    try:
        val = float(state_obj.state)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val):
        return None
    return quantize_rssi_bucket(round(val))


def _rebind_subscribed_entity_states(
    hass: HomeAssistant,
    sub_id: str | None,
    state_unsub: list[Any],
    schedule_push: Callable[[], None],
) -> None:
    """Rebind `async_track_state_change_event` across watched Device entities."""
    if callable(state_unsub[0]):
        state_unsub[0]()
        state_unsub[0] = None
    target = resolve_target_coordinator(hass, sub_id) if sub_id else None
    entity_ids = sorted({
        e.entity_id
        for c in iter_coordinators(hass)
        for e in device_entities(hass, c.esphome_device_id)
        if (
            (target is not None and c is target)
            or e.domain in STUDIO_BULK_CONTROL_DOMAINS
            or e.domain == "update"
            or e.entity_id.endswith(_STUDIO_STATUS_WATCH_SUFFIXES)
        )
    })

    @callback
    def _entity_changed(event: Any) -> None:
        data = getattr(event, "data", None)
        if isinstance(data, Mapping):
            eid = str(data.get("entity_id") or "")
            if eid.endswith("_wi_fi_signal") and _wifi_signal_bucket_from_state(
                data.get("old_state")
            ) == _wifi_signal_bucket_from_state(data.get("new_state")):
                return
        schedule_push()

    if entity_ids:
        state_unsub[0] = async_track_state_change_event(
            hass, entity_ids, _entity_changed
        )


def _illuminance_state_display_key(state_obj: Any) -> str | None:
    """Return formatted lux display string for `state_obj`, or `None` when unavailable/invalid."""
    if state_obj is None or state_obj.state in (STATE_UNAVAILABLE, STATE_UNKNOWN, ""):
        return None
    try:
        val = float(state_obj.state)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val < 0.0:
        return None
    return format_ambient_lux(val)


def _rebind_subscribed_illuminance_states(
    hass: HomeAssistant,
    lux_unsub: list[Any],
    schedule_push: Callable[[], None],
) -> None:
    """Rebind lightweight targeted illuminance listeners across tracked Area lux sensors."""
    if callable(lux_unsub[0]):
        lux_unsub[0]()
        lux_unsub[0] = None
    entity_ids = sorted(get_tracked_illuminance_entity_ids(hass))
    if not entity_ids:
        return

    @callback
    def _lux_changed(event: Any) -> None:
        if _illuminance_state_display_key(
            event.data.get("old_state")
        ) != _illuminance_state_display_key(event.data.get("new_state")):
            schedule_push()

    lux_unsub[0] = async_track_state_change_event(hass, entity_ids, _lux_changed)


def _cleanup_subscription_handles(
    debounce_cancel: list[Any],
    state_unsub: list[Any],
    coord_unsubs: dict[int, Any],
    unsubs: list[Any],
) -> None:
    """Cancel all timers and listeners attached to a Studio WebSocket subscription."""
    for slot in (debounce_cancel, state_unsub):
        if callable(slot[0]):
            slot[0]()
            slot[0] = None
    for u in coord_unsubs.values():
        if callable(u):
            u()
    coord_unsubs.clear()
    for u in unsubs:
        if callable(u):
            u()
    unsubs.clear()


@callback
def _bind_subscription_cleanup(
    hass: HomeAssistant,
    debounce_cancel: list[Any],
    state_unsub: list[Any],
    coord_unsubs: dict[int, Any],
    unsubs: list[Any],
) -> Callable[[], None]:
    """Build an idempotent subscription cleanup callback that also fires on HA stop."""
    stop_unsub: list[Any] = [None]

    @callback
    def _cleanup_all() -> None:
        if callable(stop_unsub[0]):
            unsub_fn = stop_unsub[0]
            stop_unsub[0] = None
            if not hass.is_stopping:
                unsub_fn()
        _cleanup_subscription_handles(
            debounce_cancel, state_unsub, coord_unsubs, unsubs
        )

    @callback
    def _on_ha_stop(_ev: Any) -> None:
        stop_unsub[0] = None
        _cleanup_subscription_handles(
            debounce_cancel, state_unsub, coord_unsubs, unsubs
        )

    stop_unsub[0] = hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _on_ha_stop)
    return _cleanup_all


def _attach_subscription_listeners(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg_id: int,
    survey_sub_id: str,
    schedule_push: Callable[[], None],
    registry_changed: Callable[[Any], None],
    unsubs: list[Any],
) -> None:
    """Attach occupancy, Studio subscriber, optional 4 Hz BLE survey, and registry listeners."""
    ble_fabric = get_ble_fabric(hass)
    unsubs.append(ble_fabric.register_occupancy_listener(schedule_push))
    unsubs.append(register_studio_subscriber(hass, schedule_push))
    if survey_sub_id:
        unsubs.extend(
            _register_ble_survey_listener(
                hass, connection, msg_id, survey_sub_id, ble_fabric
            )
        )
    @callback
    def _on_repairs_updated(event: Any) -> None:
        data = getattr(event, "data", None)
        if isinstance(data, Mapping) and data.get("domain") not in (None, DOMAIN):
            return
        schedule_push()

    @callback
    def _on_service_registered(event: Any) -> None:
        data = getattr(event, "data", None)
        if not isinstance(data, Mapping) or data.get("domain") != "esphome":
            return
        svc = str(data.get("service") or "")
        if any(svc.endswith(sfx) for sfx in LATTER_CONTRACT_ACTION_SUFFIXES):
            registry_changed(event)

    unsubs.extend(
        (
            hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, registry_changed),
            hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, registry_changed),
            hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, registry_changed),
            hass.bus.async_listen(fr.EVENT_FLOOR_REGISTRY_UPDATED, registry_changed),
            hass.bus.async_listen(
                ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED, _on_repairs_updated
            ),
            hass.bus.async_listen(EVENT_SERVICE_REGISTERED, _on_service_registered),
        )
    )


def _parse_subscribe_initial_skip(
    msg: Mapping[str, Any],
    *,
    include_discovered_ble: bool,
    include_controls: bool,
) -> tuple[set[str], set[str], bool]:
    raw_skip_init = msg.get("skip_initial_sections") or []
    clean_skip_init = {
        str(s or "").strip()
        for s in raw_skip_init
        if str(s or "").strip() in _TOKEN_GATED_SECTION_SET
    }
    want_init_catalog = bool(msg.get("include_catalog", True)) and (
        "catalog" not in raw_skip_init
    )
    init_skip = set(clean_skip_init)
    if not include_discovered_ble:
        init_skip.add("discovered_ble_devices")
    if not include_controls:
        init_skip.add("system_controls")
    return clean_skip_init, init_skip, want_init_catalog


@require_admin
@websocket_command({
    vol.Required("type"): "latter/system/subscribe",
    vol.Optional("subentry_id"): vol.Any(str, None),
    vol.Optional("survey_subentry_id"): vol.Any(str, None),
    vol.Optional("include_logs", default=False): bool,
    vol.Optional("include_catalog", default=True): bool,
    vol.Optional("include_discovered_ble", default=False): bool,
    vol.Optional("include_controls", default=False): bool,
    vol.Optional("skip_initial_sections"): [str],
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_subscribe(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Subscribe to live Latter Studio state and scoped 4 Hz BLE survey updates."""
    if not _check_studio_rev(connection, msg):
        return
    sub_id = msg.get("subentry_id")
    survey_sub_id = str(msg.get("survey_subentry_id") or "").strip()
    include_logs = bool(msg.get("include_logs", False))
    include_discovered_ble = bool(msg.get("include_discovered_ble", False))
    include_controls = bool(msg.get("include_controls", False))
    clean_skip_init, init_skip, want_init_catalog = _parse_subscribe_initial_skip(
        msg,
        include_discovered_ble=include_discovered_ble,
        include_controls=include_controls,
    )
    unsubs: list[Any] = []
    debounce_cancel: list[Any] = [None]
    state_unsub: list[Any] = [None]
    lux_unsub: list[Any] = [None]
    coord_unsubs: dict[int, Any] = {}
    memo = _get_shared_memo(hass)
    catalog_gate = CatalogGate()
    token_gate = SectionTokenGate(
        include_discovered_ble=include_discovered_ble,
        include_controls=include_controls,
    )
    section_gate = SectionHashGate()

    init_coords = list(iter_coordinators(hass))
    init_target = resolve_target_coordinator(hass, sub_id)
    init_snap, init_online, init_lookups = _capture_token_snapshot(
        hass, init_coords, init_target, memo=memo
    )
    initial_payload = _build_shared_subscribe_payload(
        hass,
        init_target,
        all_coords=init_coords,
        snap=init_snap,
        memo=memo,
        include_catalog=want_init_catalog,
        include_logs=include_logs,
        skip_sections=init_skip,
        online_by_sub=init_online,
        lookups_by_sub=init_lookups,
        survey_subentry_id=survey_sub_id,
    )
    token_gate.record_initial(
        init_snap, initial_payload, skipped_initial=clean_skip_init
    )
    section_gate.record_initial(initial_payload, keys=HASH_GATED_SECTIONS)
    section_gate.record_initial_live_key(initial_payload, "area_presence_grid")
    last_vol_ov_sig: list[tuple[tuple[str, str], ...]] = [
        init_snap.volume_overrides_sig
    ]
    last_sys_cfg_rev: list[int] = [init_snap.system_config_rev]

    @callback
    def _push_now(_now: Any = None) -> None:
        debounce_cancel[0] = None
        if _sync_subscribed_coordinators(hass, coord_unsubs, _schedule_push):
            _rebind_subscribed_entity_states(hass, sub_id, state_unsub, _schedule_push)
        all_coords = list(iter_coordinators(hass))
        target = resolve_target_coordinator(hass, sub_id)
        snap, online_by_sub, lookups_by_sub = _capture_token_snapshot(
            hass, all_coords, target, memo=memo
        )
        if snap.system_config_rev != last_sys_cfg_rev[0]:
            last_sys_cfg_rev[0] = snap.system_config_rev
            _rebind_subscribed_illuminance_states(hass, lux_unsub, _schedule_push)
        if snap.volume_overrides_sig != last_vol_ov_sig[0]:
            last_vol_ov_sig[0] = snap.volume_overrides_sig
            catalog_gate.mark_dirty()
        skip = token_gate.compute_skip_sections(snap)
        payload = _build_shared_subscribe_payload(
            hass,
            target,
            all_coords=all_coords,
            snap=snap,
            memo=memo,
            include_catalog=catalog_gate.take(),
            include_logs=include_logs,
            skip_sections=skip,
            online_by_sub=online_by_sub,
            lookups_by_sub=lookups_by_sub,
            survey_subentry_id=survey_sub_id,
        )
        section_gate.filter_sections(payload, keys=HASH_GATED_SECTIONS)
        section_gate.filter_live_key(payload, "area_presence_grid")
        token_gate.commit(snap, skip)
        connection.send_message(event_message(msg["id"], payload))

    @callback
    def _schedule_push() -> None:
        if hass.is_stopping:
            return
        memo.invalidate_if_populated()
        if debounce_cancel[0] is None:
            debounce_cancel[0] = async_call_later(hass, _PUSH_DEBOUNCE_S, _push_now)

    @callback
    def _track_coordinators() -> None:
        _sync_subscribed_coordinators(hass, coord_unsubs, _schedule_push)

    @callback
    def _track_device_states() -> None:
        _rebind_subscribed_entity_states(hass, sub_id, state_unsub, _schedule_push)

    @callback
    def _track_illuminance_states() -> None:
        _rebind_subscribed_illuminance_states(hass, lux_unsub, _schedule_push)

    @callback
    def _cleanup_lux() -> None:
        if callable(lux_unsub[0]):
            lux_unsub[0]()
            lux_unsub[0] = None

    unsubs.append(_cleanup_lux)

    @callback
    def _registry_changed(event: Any) -> None:
        ev_type = str(getattr(event, "event_type", "") or "")
        ev_data = getattr(event, "data", None)
        if is_own_area_write_event(hass, event) or is_irrelevant_registry_update(
            ev_type,
            ev_data,
        ):
            return
        cat_relevant = is_catalog_relevant_registry_event(
            ev_type,
            ev_data if isinstance(ev_data, Mapping) else None,
            CATALOG_RELEVANT_DOMAINS,
        )
        memo.record_registry_event(event, catalog_relevant=cat_relevant)
        if cat_relevant:
            catalog_gate.mark_dirty()
        _track_coordinators()
        _track_device_states()
        _track_illuminance_states()
        _schedule_push()

    _track_coordinators()
    _track_device_states()
    _track_illuminance_states()
    _attach_subscription_listeners(
        hass, connection, msg["id"], survey_sub_id, _schedule_push, _registry_changed, unsubs
    )

    connection.subscriptions[msg["id"]] = _bind_subscription_cleanup(
        hass, debounce_cancel, state_unsub, coord_unsubs, unsubs
    )
    connection.send_result(msg["id"], {"subscribed": True})
    connection.send_message(event_message(msg["id"], initial_payload))


def _resolve_post_command_target(
    hass: HomeAssistant,
    selected: LatterCoordinator | None,
    extra: dict[str, Any],
) -> LatterCoordinator | None:
    """Resolve the post-command selected coordinator after device removal or adoption."""
    removed_id = extra.pop("removed_subentry_id", None)
    if selected is not None and removed_id == selected.subentry_id:
        return None
    if selected is None and extra.get("adopted_subentry_id"):
        return resolve_target_coordinator(hass, str(extra["adopted_subentry_id"]))
    return selected


async def _async_handle_ws_command_impl(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
    scope: Scope,
) -> None:
    """Run a Studio command on its own websocket type and answer with the Studio state."""
    if not _check_studio_rev(connection, msg):
        return
    cmd = str(msg["command"]).strip()
    body = dict(msg.get("payload") or {})
    selected = resolve_target_coordinator(hass, msg.get("subentry_id"))
    try:
        extra = await async_execute_studio_command(
            hass,
            cmd,
            body,
            scope=scope,
            subentry_id=msg.get("subentry_id"),
            coordinator=selected,
        )
    except StudioCommandError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    except Exception as err:
        _LOGGER.exception("Latter Studio command '%s' failed: %s", cmd, err)
        connection.send_error(msg["id"], "command_failed", str(err))
        return

    if cmd in _READ_ONLY_STUDIO_COMMANDS:
        connection.send_result(msg["id"], extra)
        return

    post_selected = _resolve_post_command_target(hass, selected, extra)
    skip_sections = _command_response_skip_sections(cmd, body)
    if post_selected is not selected:
        skip_sections = skip_sections - {"device_photo_previews"}
    connection.send_result(
        msg["id"],
        {
            **build_studio_state_payload(
                hass,
                post_selected,
                include_catalog=False,
                include_logs=(cmd == "clear_internal_logs"),
                skip_sections=skip_sections,
                survey_subentry_id=(
                    None if cmd == "set_ble_scanner_offset" else ""
                ),
            ),
            **extra,
        },
    )


@require_admin
@websocket_command({
    vol.Required("type"): "latter/system/command",
    vol.Required("command"): str,
    vol.Optional("subentry_id"): vol.Any(str, None),
    vol.Optional("payload", default={}): dict,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_system_command(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Execute an admin-gated System command from Latter Studio."""
    await _async_handle_ws_command_impl(hass, connection, msg, "system")


@require_admin
@websocket_command({
    vol.Required("type"): "latter/device/command",
    vol.Required("command"): str,
    vol.Required("subentry_id"): str,
    vol.Optional("payload", default={}): dict,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_device_command(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Execute an admin-gated Device command from Latter Studio."""
    await _async_handle_ws_command_impl(hass, connection, msg, "device")


@require_admin
@websocket_command({
    vol.Required("type"): "latter/system/export",
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_system_export(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Export the System's non-secret settings and every Device's settings as JSON."""
    if not _check_studio_rev(connection, msg):
        return
    bundle = build_backup_bundle(
        hass=hass, scope="system", coordinators=iter_coordinators(hass)
    )
    connection.send_result(msg["id"], {"bundle": bundle})


@require_admin
@websocket_command({
    vol.Required("type"): "latter/device/export",
    vol.Required("subentry_id"): str,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_device_export(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Export one Device's non-secret settings as JSON."""
    if not _check_studio_rev(connection, msg):
        return
    coord = resolve_target_coordinator(hass, msg["subentry_id"])
    if coord is None:
        connection.send_error(
            msg["id"],
            "not_found",
            f"No Latter Device with subentry_id '{msg['subentry_id']}'",
        )
        return
    bundle = build_backup_bundle(
        hass=hass,
        scope="device",
        coordinators=iter_coordinators(hass),
        target_coordinator=coord,
    )
    connection.send_result(msg["id"], {"bundle": bundle})


async def _async_restore_bundle(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
    target: LatterCoordinator | None,
) -> None:
    """Restore a backup bundle and answer with the Studio state."""
    expected_rev = msg.get("expected_config_rev")
    try:
        await async_restore_backup_bundle(
            hass,
            bundle=msg["bundle"],
            coordinators=iter_coordinators(hass),
            target_coordinator=target,
            expected_system_rev=expected_rev if target is None else None,
            expected_device_rev=expected_rev if target is not None else None,
        )
    except BackupConflictError as err:
        connection.send_error(msg["id"], "conflict", str(err))
        return
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    await evaluate_bedtime_if_ready(hass)
    _get_shared_memo(hass).invalidate()
    connection.send_result(
        msg["id"],
        build_studio_state_payload(
            hass,
            resolve_target_coordinator(hass, msg.get("subentry_id")),
            include_catalog=False,
            skip_sections=_RESTORE_OR_RESET_SKIP_SECTIONS,
            survey_subentry_id="",
        ),
    )


@require_admin
@websocket_command({
    vol.Required("type"): "latter/system/import",
    vol.Optional("subentry_id"): vol.Any(str, None),
    vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    vol.Required("bundle"): dict,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_system_import(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Restore a System backup (System settings and every Device it names)."""
    if not _check_studio_rev(connection, msg):
        return
    if str(msg["bundle"].get("scope") or "") != "system":
        connection.send_error(
            msg["id"],
            "invalid_format",
            "This is a Device backup: choose the Device to restore it onto",
        )
        return
    await _async_restore_bundle(hass, connection, msg, None)


@require_admin
@websocket_command({
    vol.Required("type"): "latter/device/import",
    vol.Required("subentry_id"): str,
    vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    vol.Required("bundle"): dict,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_device_import(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Restore a Device backup onto the Device named by `subentry_id`."""
    if not _check_studio_rev(connection, msg):
        return
    if str(msg["bundle"].get("scope") or "") != "device":
        connection.send_error(
            msg["id"],
            "invalid_format",
            "This is a System backup: restore it without choosing a Device",
        )
        return
    coord = resolve_target_coordinator(hass, msg["subentry_id"])
    if coord is None:
        connection.send_error(
            msg["id"],
            "not_found",
            f"No Latter Device with subentry_id '{msg['subentry_id']}'",
        )
        return
    await _async_restore_bundle(hass, connection, msg, coord)


@require_admin
@websocket_command({
    vol.Required("type"): "latter/device/reset",
    vol.Required("subentry_id"): str,
    vol.Optional("device_settings", default=True): bool,
    vol.Optional("latter_options", default=True): bool,
    vol.Required("studio_rev"): int,
})
@async_response
async def ws_handle_device_reset(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Reset a Device to defaults through the same path as `latter.reset_device`."""
    if not _check_studio_rev(connection, msg):
        return
    coord = resolve_target_coordinator(hass, msg["subentry_id"])
    if coord is None:
        connection.send_error(
            msg["id"],
            "not_found",
            f"No Latter Device with subentry_id '{msg['subentry_id']}'",
        )
        return
    try:
        await async_reset_device(
            hass,
            coord,
            device_settings=msg["device_settings"],
            latter_options=msg["latter_options"],
        )
    except ServiceValidationError as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "command_failed", str(err))
        return
    parts = [
        p
        for p, on in (
            ("device settings", msg["device_settings"]),
            ("Latter options", msg["latter_options"]),
        )
        if on
    ]
    log_studio_event(
        hass, "INFO", coord.device_slug, f"Reset to defaults ({', '.join(parts)})"
    )
    _get_shared_memo(hass).invalidate()
    connection.send_result(
        msg["id"],
        build_studio_state_payload(
            hass,
            coord,
            include_catalog=False,
            skip_sections=_RESTORE_OR_RESET_SKIP_SECTIONS,
            survey_subentry_id="",
        ),
    )


@callback
def async_register_studio_ws_commands(hass: HomeAssistant) -> None:
    """Register all Latter Studio WebSocket API commands."""
    domain_data = get_domain_data(hass)
    if domain_data.studio_ws_registered_version == INTEGRATION_VERSION:
        return
    domain_data.studio_ws_registered_version = INTEGRATION_VERSION
    for handler in (
        ws_handle_get_state,
        ws_handle_subscribe,
        ws_handle_system_command,
        ws_handle_device_command,
        ws_handle_system_export,
        ws_handle_device_export,
        ws_handle_system_import,
        ws_handle_device_import,
        ws_handle_device_reset,
    ):
        async_register_command(hass, handler)


__all__ = [
    "STUDIO_REV",
    "StudioCommandError",
    "_async_dispatch_scoped_command",
    "async_execute_studio_command",
    "async_register_studio_ws_commands",
    "ws_handle_device_command",
    "ws_handle_device_export",
    "ws_handle_device_import",
    "ws_handle_device_reset",
    "ws_handle_get_state",
    "ws_handle_subscribe",
    "ws_handle_system_command",
    "ws_handle_system_export",
    "ws_handle_system_import",
]
