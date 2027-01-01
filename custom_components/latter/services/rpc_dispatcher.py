"""Private bound-device `LatterRpcDispatcher` and Perimeter Security Policy."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
import contextlib
import logging
import re
from typing import Final, NoReturn

from homeassistant.core import (
    Event,
    EventStateChangedData,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.event import async_track_state_change_event

from ..areas.actions import async_execute_area_action
from ..areas.catalogs import (
    get_area_available_domains,
    get_area_entities,
    get_area_pinned_entity_ids,
    get_areas_summary,
    get_single_entity_slot,
)
from ..areas.curation import AREA_CONTROL_DOMAINS, is_curated_area_entity
from ..areas.registry import resolve_active_area_entry, resolve_entity_area_id
from ..const import (
    ALL_RPC_METHODS,
    CONF_ALARM_ENTITIES,
    CONF_CUSTOM_COLORS,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_CUSTOM_COLOR,
    DOMAIN,
    RPC_AREA_ACTION,
    RPC_AREA_BROWSE,
    RPC_CALENDAR_CREATE_EVENT,
    RPC_CALENDAR_DELETE_EVENT,
    RPC_CALENDAR_FETCH,
    RPC_DEVICE_HELLO,
    RPC_DEVICE_TELEMETRY,
    RPC_DISPLAY_STATE,
    RPC_INTERCOM_BROADCAST,
    RPC_INTERCOM_CALL,
    RPC_MEDIA_COMMAND,
    RPC_MEDIA_VOLUME,
    RPC_MUSIC_BROWSE,
    RPC_REMOTE_ACTION,
    RPC_SAVE_CUSTOM_COLOR,
    RPC_SET_ACTIVE_AREA,
    RPC_SET_ACTIVE_SPEAKER,
    RPC_SET_DEVICE_PREFS,
    RPC_SHORTCUT_ACTION,
    RPC_TIMER_ACTION,
    RPC_TIMER_ALARM_STATE,
    RPC_VERIFY_SETTINGS_PIN,
)
from ..coordinator import LatterCoordinator
from ..hub_registry import (
    get_area_state_index,
    get_domain_data,
    get_global_config,
    get_latter_system,
    get_system_config_lock,
    peek_domain_data,
)
from ..hub_sync import (
    async_broadcast_global_config,
    async_refresh_hub_calendar,
    async_save_global_config,
)
from ..intercom.call_hub import get_call_hub
from ..media.browse import async_browse_media_items
from ..media.linking import resolve_ma_counterpart_entity
from ..media.lyrics import async_fetch_and_push_music_lyrics
from ..media.volume_control import async_execute_volume_action
from ..protocol_codec import parse_bool, parse_int, parse_opt_float
from ..protocol_policy import (
    PinWrapError,
    check_perimeter_action_allowed,
    is_sensitive_perimeter_action,
    is_valid_pin_digits,
    is_wrapped_pin_code,
    unwrap_pin_code,
)
from ..protocol_specs import (
    DEFAULT_AREA_CATEGORIES,
    DEFAULT_HOME_CATEGORIES,
    PROTOCOL_LIMITS,
    SHORTCUT_DOMAIN_ACTION_SETS,
    STUDIO_LIMITS,
    parse_area_categories,
    parse_home_categories,
)
from ..remotes import async_execute_remote_action
from .rpc_slots import (
    async_execute_calendar_create_event,
    async_execute_calendar_delete_event,
    async_execute_intercom_broadcast,
    async_push_active_area_entities,
    async_push_browse_slots,
)

_LOGGER = logging.getLogger(__name__)

_HEX_COLOR_RE = re.compile(r"#[0-9A-F]{6}")
_EXPECTED_PROTOCOL_CONTRACT = 1
_MIN_QUEUE_OVERRIDE_ITEMS = 2
_MAX_LYRIC_FETCH_LINES = PROTOCOL_LIMITS["lyrics_max_lines"]
_QUEUE_PAGE_STRIDE = 50
_MAX_CUSTOM_COLOR_ENTRIES = int(STUDIO_LIMITS["custom_colors_max"])
_MAX_CALENDAR_FETCH_DAYS = 60
_DEFAULT_CALENDAR_FETCH_DAYS = 30
_AREA_ACTION_STATE_WAIT_S = 0.15

_ALARM_ARM_VERBS: frozenset[str] = frozenset(
    {"arm_home", "arm_away", "arm_night", "arm_vacation"}
)
_ALL_ALARM_VERBS: frozenset[str] = _ALARM_ARM_VERBS | {"disarm"}

_AREA_CAT_TO_DOMAINS: Final[dict[str, tuple[str, ...]]] = {
    "scene": ("scene",),
    "light": ("light",),
    "cover": ("cover",),
    "fan": ("fan",),
    "climate": ("climate",),
    "switch": ("switch", "input_boolean"),
    "media": ("media_player",),
}


def _is_kiosk_area_locked(coord: LatterCoordinator) -> bool:
    """Return True when `coord` is pinned to `kiosk_area_only`."""
    return bool(coord.get_opt("kiosk_area_only", False))


def _can_device_switch_area(coord: LatterCoordinator) -> bool:
    """Return True when `coord` is permitted to switch active Area via `area_action`."""
    return bool(coord.presence.native_ble_tracking_enabled) and not _is_kiosk_area_locked(
        coord
    )


def _enabled_home_hub_tabs(coord: LatterCoordinator) -> set[str]:
    """Return Home Hub category tokens reachable and enabled on `coord`."""
    prefs = coord.prefs
    configured = set(
        parse_home_categories(prefs.home_categories_csv)
        or parse_home_categories(DEFAULT_HOME_CATEGORIES)
    )
    if not configured:
        return set()
    route_targets = {
        str(sc.get("target") or "").strip().lower()
        for sc_list in (prefs.dock_items, prefs.pinned_items)
        for sc in sc_list
        if sc.get("kind") == "route"
    }
    enabled: set[str] = set()
    if "app:home_hub" in route_targets:
        enabled.update(configured)
    for route in route_targets:
        if route.startswith("home_hub:"):
            tab = route.split(":", 1)[1]
            if tab in configured:
                enabled.add(tab)
    return enabled


def _is_shortcut_or_camera_unlock_allowed(
    coord: LatterCoordinator, target_low: str
) -> bool:
    """Check `(d)` dock/pinned entity shortcuts and `(c)` visible/alert camera `unlock_entity`."""
    prefs = coord.prefs
    for sc_list in (prefs.dock_items, prefs.pinned_items):
        for sc in sc_list:
            if (
                sc.get("kind") == "entity"
                and str(sc.get("target") or "").strip().lower() == target_low
            ):
                return True

    visible_cams = set(prefs.visible_camera_entities)
    if active_alert_cam := coord.intercom.active_alert_camera_entity:
        visible_cams.add(active_alert_cam)
    cam_configs = prefs.camera_configs or {}
    for cam_eid in visible_cams:
        cfg = cam_configs.get(cam_eid)
        if (
            isinstance(cfg, Mapping)
            and str(cfg.get("unlock_entity") or "").strip().lower() == target_low
        ):
            return True
    return False


def _is_home_hub_entity_allowed(coord: LatterCoordinator, target_low: str) -> bool:
    """Check `(b)` configured Home Hub entity lists for reachable & enabled Home Hub tabs."""
    enabled_home_tabs = _enabled_home_hub_tabs(coord)
    if not enabled_home_tabs:
        return False
    prefs = coord.prefs
    home_allowed: set[str] = set()
    if "alarm" in enabled_home_tabs:
        raw_alarms = coord.get_opt(CONF_ALARM_ENTITIES) or ()
        if isinstance(raw_alarms, (list, tuple, set)):
            home_allowed.update(
                str(x).strip().lower() for x in raw_alarms if str(x).strip()
            )
    if "thermostat" in enabled_home_tabs:
        home_allowed.update(
            str(x).strip().lower()
            for x in prefs.thermostat_entities
            if str(x).strip()
        )
    if "entry" in enabled_home_tabs:
        home_allowed.update(
            str(x).strip().lower() for x in prefs.lock_entities if str(x).strip()
        )
        home_allowed.update(
            str(x).strip().lower() for x in prefs.garage_entities if str(x).strip()
        )
    if "vacuum" in enabled_home_tabs:
        home_allowed.update(
            str(x).strip().lower() for x in prefs.vacuum_entities if str(x).strip()
        )
    return target_low in home_allowed


def _is_area_action_entity_allowed(
    hass: HomeAssistant, coord: LatterCoordinator, entity_id: str
) -> bool:
    """Verify `entity_id` is authorized for `_rpc_area_action` on `coord`."""
    target_low = entity_id.strip().lower()
    if not target_low or "." not in target_low:
        return False
    if _is_shortcut_or_camera_unlock_allowed(coord, target_low):
        return True
    if _is_home_hub_entity_allowed(coord, target_low):
        return True

    active_area = (
        coord.presence.active_area_id
        or coord.presence.configured_default_area
        or (
            ae.id
            if (ae := resolve_active_area_entry(coord)) is not None
            else ""
        )
    )
    if not active_area:
        return False
    domain = target_low.split(".", 1)[0]
    if domain not in AREA_CONTROL_DOMAINS:
        return False
    idx = get_area_state_index(hass)
    ent_area = (
        (
            idx.resolve_entity_area_id(entity_id)
            if idx.started
            else resolve_entity_area_id(hass, entity_id)
        )
        or ""
    )
    if ent_area != active_area:
        return False
    state_obj = hass.states.get(entity_id)
    if state_obj is None or not is_curated_area_entity(
        hass, state_obj, coord.local_speaker
    ):
        return False
    area_cats = set(
        parse_area_categories(coord.prefs.area_categories_csv)
        or parse_area_categories(DEFAULT_AREA_CATEGORIES)
    )
    allowed_domains = {
        dom
        for cat in area_cats
        for dom in _AREA_CAT_TO_DOMAINS.get(cat, ())
    }
    if domain in allowed_domains:
        return True
    return "pinned" in area_cats and target_low in {
        e.lower() for e in get_area_pinned_entity_ids(hass, active_area)
    }


async def _async_wait_state_change_or_timeout(
    hass: HomeAssistant,
    entity_id: str,
    action_coro: Awaitable[None],
    timeout_s: float = _AREA_ACTION_STATE_WAIT_S,
) -> None:
    """Await `action_coro` and wake as soon as `entity_id` changes state (capped at `timeout_s`)."""
    if not entity_id:
        await action_coro
        return
    changed = asyncio.Event()

    @callback
    def _on_changed(_event: Event[EventStateChangedData]) -> None:
        changed.set()

    unsub = async_track_state_change_event(hass, [entity_id], _on_changed)
    try:
        await action_coro
        if not changed.is_set():
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(changed.wait(), timeout=timeout_s)
    finally:
        unsub()


def _check_pin_not_locked_out(
    _hass: HomeAssistant,
    coord: LatterCoordinator,
    *,
    now_m: float | None = None,
) -> None:
    """Raise `security_pin_locked_out` when this Device's PIN cooldown is active."""
    if coord.prefs.pin_lockout.is_locked_out(coord.subentry_id, now=now_m):
        raise ServiceValidationError(
            "Too many failed security PIN attempts; temporarily locked out.",
            translation_domain=DOMAIN,
            translation_key="security_pin_locked_out",
        )


def _record_pin_failure_and_raise(
    _hass: HomeAssistant,
    coord: LatterCoordinator,
    err_key: str,
    detail: str,
    *,
    now_m: float | None = None,
) -> NoReturn:
    """Record a failed PIN attempt strictly isolated to `coord.subentry_id` and raise."""
    dev_rem = coord.prefs.pin_lockout.record_failure(coord.subentry_id, now=now_m)
    coord.schedule_persist_runtime_state(urgent=True)
    final_key = "security_pin_locked_out" if dev_rem > 0.0 else err_key
    raise ServiceValidationError(
        detail,
        translation_domain=DOMAIN,
        translation_key=final_key,
    )


def _record_pin_success(_hass: HomeAssistant, coord: LatterCoordinator) -> None:
    """Clear the failure streak for `coord.subentry_id`."""
    coord.prefs.pin_lockout.record_success(coord.subentry_id)
    coord.schedule_persist_runtime_state(urgent=True)


async def _async_execute_area_action_with_alarm_lockout(
    hass: HomeAssistant,
    coord: LatterCoordinator,
    *,
    entity_id: str,
    action: str,
    level: int | float | None = None,
    code: str | None = None,
) -> None:
    """Execute an area/shortcut action and track native `alarm_control_panel` code rejections."""
    is_alarm_with_code = entity_id.startswith("alarm_control_panel.") and bool(
        str(code or "").strip()
    )
    try:
        await async_execute_area_action(
            hass,
            entity_id=entity_id,
            action=action,
            level=level,
            code=code,
        )
    except (HomeAssistantError, ServiceValidationError):
        if is_alarm_with_code:
            coord.prefs.pin_lockout.record_failure(coord.subentry_id)
            coord.schedule_persist_runtime_state(urgent=True)
        raise
    if is_alarm_with_code:
        _record_pin_success(hass, coord)


def unwrap_rpc_pin_code(
    coord: LatterCoordinator,
    raw_entity_id: str,
    raw_action: str,
    raw_code: object,
    *,
    now_m: float | None = None,
) -> str | None:
    """Unwrap an authenticated `v1:...` RPC PIN envelope, rejecting plaintext or replayed PINs."""
    hass = coord.hass
    code_str = str(raw_code or "").strip()
    if not code_str:
        return None
    _check_pin_not_locked_out(hass, coord, now_m=now_m)
    key_id = coord.transport.pin_key_id
    key_bytes = coord.transport.pin_key_bytes
    if not is_wrapped_pin_code(code_str) or not key_id or not key_bytes:
        _record_pin_failure_and_raise(
            hass,
            coord,
            "security_pin_invalid",
            f"Rejected unwrapped or unprovisioned security PIN from '{coord.device_slug}'.",
            now_m=now_m,
        )
    try:
        pin_digits, nonce = unwrap_pin_code(
            key_id,
            key_bytes,
            coord.transport.pin_last_nonce,
            raw_entity_id.strip(),
            raw_action.strip(),
            code_str,
        )
    except PinWrapError as err:
        _record_pin_failure_and_raise(
            hass,
            coord,
            "security_pin_invalid",
            f"Rejected wrapped security PIN from '{coord.device_slug}' ({err.reason}): {err}",
            now_m=now_m,
        )
    coord.transport.record_pin_nonce(nonce)
    return pin_digits


def _validate_native_alarm_code_format(
    coord: LatterCoordinator,
    resolved_ent: str,
    act: str,
    code_fmt: str,
    clean_code: str,
) -> None:
    """Validate required native `alarm_control_panel` code format before HA passthrough."""
    hass = coord.hass
    _check_pin_not_locked_out(hass, coord)
    if not clean_code:
        raise ServiceValidationError(
            f"Alarm PIN required for '{act}' on '{resolved_ent}'.",
            translation_domain=DOMAIN,
            translation_key="security_pin_required",
        )
    if code_fmt == "number" and not is_valid_pin_digits(clean_code):
        _record_pin_failure_and_raise(
            hass,
            coord,
            "security_pin_invalid",
            f"Invalid alarm PIN format for '{act}' on '{resolved_ent}'.",
        )


async def _async_verify_stored_policy_pin(
    coord: LatterCoordinator,
    resolved_ent: str,
    act: str,
    eff_policy: str,
    provided_code: str | None,
) -> None:
    """Verify `provided_code` against `coord.security_pin_hash` under `eff_policy` in one shared helper."""
    hass = coord.hass
    if eff_policy != "block":
        _check_pin_not_locked_out(hass, coord)
    stored_hash = coord.prefs.security_pin_hash or None
    allowed, err_key = await hass.async_add_executor_job(
        lambda: check_perimeter_action_allowed(
            eff_policy,
            provided_code=provided_code,
            stored_pin_hash=stored_hash,
        )
    )
    if not allowed:
        if err_key == "security_pin_invalid":
            _record_pin_failure_and_raise(
                hass,
                coord,
                err_key,
                f"Perimeter action '{act}' on '{resolved_ent}' denied ({err_key}).",
            )
        raise ServiceValidationError(
            f"Perimeter action '{act}' on '{resolved_ent}' denied ({err_key}).",
            translation_domain=DOMAIN,
            translation_key=err_key,
        )
    if str(provided_code or "").strip() and stored_hash:
        _record_pin_success(hass, coord)


async def _async_enforce_alarm_panel_policy(
    coord: LatterCoordinator,
    resolved_ent: str,
    act: str,
    st: State | None,
    provided_code: str | None,
) -> None:
    """Enforce `alarm_control_panel` disarm/arm PIN rules and native `code_format` passthrough."""
    eff_policy = coord.prefs.security_pin_policy
    code_fmt = (
        str(st.attributes.get("code_format") or "").strip().lower()
        if st is not None
        else ""
    )
    code_arm_req = (
        bool(st.attributes.get("code_arm_required", False)) if st is not None else False
    )
    clean_code = str(provided_code or "").strip()

    if act == "disarm":
        if eff_policy == "block":
            raise ServiceValidationError(
                f"Perimeter action '{act}' on '{resolved_ent}' denied (security_action_blocked).",
                translation_domain=DOMAIN,
                translation_key="security_action_blocked",
            )
        if code_fmt:
            _validate_native_alarm_code_format(
                coord, resolved_ent, act, code_fmt, clean_code
            )
            return
        await _async_verify_stored_policy_pin(
            coord, resolved_ent, act, eff_policy, provided_code
        )
        return

    if act in _ALARM_ARM_VERBS and code_fmt and code_arm_req:
        _validate_native_alarm_code_format(
            coord, resolved_ent, act, code_fmt, clean_code
        )


async def async_enforce_perimeter_security_policy(
    coord: LatterCoordinator,
    entity_id: str,
    action: str,
    *,
    level: int | float | None = None,
    provided_code: str | None = None,
) -> None:
    """Enforce the Device's Perimeter Security Policy and PIN lockout on sensitive opening actions."""
    hass = coord.hass
    act = action.strip().lower()
    resolved_ent = entity_id.strip()
    if resolved_ent == "home_hub.alarm" or (
        not resolved_ent and act in _ALL_ALARM_VERBS
    ):
        resolved_ent = coord.prefs.primary_alarm_entity or ""
    if not resolved_ent or "." not in resolved_ent:
        return

    dom = resolved_ent.split(".", 1)[0].lower()
    st = hass.states.get(resolved_ent)

    if dom == "alarm_control_panel":
        await _async_enforce_alarm_panel_policy(
            coord, resolved_ent, act, st, provided_code
        )
        return

    dclass = str(st.attributes.get("device_class") or "") if st is not None else ""
    configured_unlocks = {
        str(cfg.get("unlock_entity") or "").strip()
        for cfg in (coord.prefs.camera_configs or {}).values()
        if isinstance(cfg, dict) and str(cfg.get("unlock_entity") or "").strip()
    } | set(coord.prefs.garage_entities or ())
    if not is_sensitive_perimeter_action(
        dom,
        act,
        device_class=dclass,
        entity_id=resolved_ent,
        level=round(float(level)) if level is not None else None,
        is_configured_unlock_entity=(resolved_ent in configured_unlocks),
    ):
        return

    await _async_verify_stored_policy_pin(
        coord, resolved_ent, act, coord.prefs.security_pin_policy, provided_code
    )


class LatterRpcDispatcher:
    """Private in-process dispatcher for all authenticated bound-device RPC methods (`ALL_RPC_METHODS`)."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the private RPC dispatcher."""
        self.hass = hass

    async def async_dispatch(
        self,
        caller_coord: LatterCoordinator,
        rpc_method: str,
        raw_data: Mapping[str, object] | None,
    ) -> object:
        """Validate and execute a single bound-device RPC method directly against `caller_coord`."""
        method = str(rpc_method or "").strip()
        handler = self._RPC_HANDLERS.get(method)
        if handler is None or method not in ALL_RPC_METHODS:
            _LOGGER.warning(
                "Rejected unsupported RPC '%s' from device '%s'",
                method,
                caller_coord.device_slug,
            )
            return None

        data: dict[str, object] = dict(raw_data) if isinstance(raw_data, Mapping) else {}
        return await handler(self, caller_coord, data)

    async def _rpc_device_hello(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        contract = parse_int(data.get("contract"), _EXPECTED_PROTOCOL_CONTRACT)
        if contract != _EXPECTED_PROTOCOL_CONTRACT:
            _LOGGER.warning(
                "Device '%s' reported unsupported Protocol contract %d (expected %d)",
                coord.device_slug,
                contract,
                _EXPECTED_PROTOCOL_CONTRACT,
            )
        await coord.async_handle_device_hello(
            boot_id=str(data.get("boot_id") or "").strip(),
            manifest_raw=str(data.get("manifest") or "").strip(),
            prefs_seq=max(0, parse_int(data.get("prefs_seq"), 0)),
            dirty_prefs=str(data.get("dirty_prefs") or ""),
            client_seq=max(0, parse_int(data.get("client_seq"), 0)),
        )

    async def _rpc_device_telemetry(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        coord.prefs.apply_device_telemetry(data)

    async def _rpc_display_state(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        coord.prefs.apply_display_state(
            data.get("power_state"),
            data.get("brightness_pct"),
            data.get("screensaver_active"),
            data.get("remote_active"),
        )

    async def _rpc_set_active_speaker(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        speaker = str(data.get("entity_id") or "").strip()
        transfer_queue = parse_bool(data.get("transfer_queue"), default=True)
        if speaker:
            coord.async_set_active_speaker(speaker, transfer_queue=transfer_queue)

    async def _rpc_set_active_area(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        area_val = str(data.get("area_id") or "").strip()
        if not area_val:
            return
        if area_val != coord.presence.active_area_id and _is_kiosk_area_locked(coord):
            raise ServiceValidationError(
                f"Area switching is disabled on {coord.device_title}.",
                translation_domain=DOMAIN,
                translation_key="security_action_blocked",
            )
        coord.async_set_active_area(area_val, sync_device_registry=True)

    async def _rpc_remote_action(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        raw_slot = data.get("slot")
        slot_val = parse_int(raw_slot, 1) if raw_slot is not None else None
        hold_val = parse_opt_float(data.get("hold_secs"))
        if hold_val is not None:
            hold_val = max(0.0, min(5.0, hold_val))
        vol_level = parse_opt_float(data.get("volume_level"))
        if vol_level is not None:
            vol_level = None if vol_level < 0.0 else min(100.0, vol_level)
        await async_execute_remote_action(
            self.hass,
            coord,
            slot=slot_val,
            action=str(data.get("action") or ""),
            command=str(data.get("command")) if data.get("command") is not None else None,
            hold_secs=hold_val,
            volume_level=vol_level,
            text=str(data.get("text")) if data.get("text") is not None else None,
        )

    async def _rpc_intercom_broadcast(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> object:
        return await async_execute_intercom_broadcast(
            self.hass,
            {"message": data.get("message")},
            caller_subentry_id=coord.subentry_id,
        )

    async def _rpc_set_device_prefs(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        base_seq = max(0, parse_int(data.get("base_seq"), 0))
        changes = str(data.get("changes") or "")
        boot_id = str(data.get("boot_id") or "").strip()
        client_seq = max(0, parse_int(data.get("client_seq"), 0))
        await coord.async_handle_set_device_prefs(
            base_seq=base_seq,
            changes_raw=changes,
            boot_id=boot_id,
            client_seq=client_seq,
        )

    async def _rpc_timer_alarm_state(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        coord.prefs.handle_timer_alarm_state(
            timer_running=parse_bool(data.get("timer_running"), default=False),
            timer_paused=parse_bool(data.get("timer_paused"), default=False),
            remaining_sec=max(0, parse_int(data.get("remaining_sec"), 0)),
            ringing=parse_bool(data.get("ringing"), default=False),
            stopwatch_running=parse_bool(data.get("stopwatch_running"), default=False),
            stopwatch_paused=parse_bool(data.get("stopwatch_paused"), default=False),
            stopwatch_elapsed_sec=max(
                0, parse_int(data.get("stopwatch_elapsed_sec"), 0)
            ),
        )

    async def _rpc_timer_action(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        await coord.prefs.async_handle_timer_action(
            action=str(data.get("action") or "").strip().lower(),
            slot=max(0, min(5, parse_int(data.get("slot"), 0))),
            timer_id=str(data.get("timer_id") or "").strip(),
            duration_sec=max(0, min(359999, parse_int(data.get("duration_sec"), 0))),
            delta_sec=max(-36000, min(36000, parse_int(data.get("delta_sec"), 0))),
            name=str(data.get("name") or "").strip(),
        )

    async def _rpc_verify_settings_pin(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        """Verify an encrypted Settings PIN submission and reply with `settings_unlock:<status>`."""
        if not coord.prefs.security_pin_hash:
            await coord.async_send_device_command(
                "settings_unlock:no_pin", raise_if_offline=False
            )
            return
        try:
            pin_digits = unwrap_rpc_pin_code(
                coord, "system.settings", "unlock", data.get("code")
            )
            await _async_verify_stored_policy_pin(
                coord, "system.settings", "unlock", "require_pin", pin_digits
            )
        except ServiceValidationError as err:
            tkey = err.translation_key
            if tkey == "security_pin_locked_out":
                reply = "settings_unlock:locked"
            elif tkey == "security_pin_not_configured":
                reply = "settings_unlock:no_pin"
            else:
                reply = "settings_unlock:denied"
            await coord.async_send_device_command(reply, raise_if_offline=False)
            return
        await coord.async_send_device_command(
            "settings_unlock:ok", raise_if_offline=False
        )

    async def _rpc_media_command(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        command = str(data.get("command") or "toggle")
        speaker = data.get("entity_id")
        seek_pos = parse_opt_float(data.get("seek_position"))
        media_id = str(data.get("media_id") or "").strip() or None
        media_type = str(data.get("media_type") or "").strip() or None
        enqueue = str(data.get("enqueue") or "").strip() or None
        radio_mode = parse_bool(data.get("radio_mode"), default=False)
        queue_item_id = str(data.get("queue_item_id") or "").strip() or None
        raw_shift = data.get("pos_shift")
        pos_shift: int | str | None = (
            raw_shift
            if isinstance(raw_shift, (int, str)) and str(raw_shift).strip() != ""
            else None
        )
        raw_gm = data.get("group_members")
        group_members: list[str] | str | None = (
            [str(x) for x in raw_gm]
            if isinstance(raw_gm, list)
            else (raw_gm if isinstance(raw_gm, str) else None)
        )
        await coord.async_execute_media_command(
            command=command,
            speaker=str(speaker) if speaker else None,
            seek_position=seek_pos,
            media_id=media_id,
            media_type=media_type,
            enqueue=enqueue,
            group_members=group_members,
            radio_mode=radio_mode,
            queue_item_id=queue_item_id,
            pos_shift=pos_shift,
        )

    async def _rpc_media_volume(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        speaker = str(data.get("entity_id") or coord.media.active_speaker).strip()
        if not speaker:
            return
        vol_target = coord.prefs.get_volume_target_entity(speaker)
        action = str(data.get("action") or "set").strip().lower()
        parsed_pct = parse_opt_float(data.get("volume_level"))
        if parsed_pct is not None and parsed_pct < 0.0:
            parsed_pct = None
        await async_execute_volume_action(
            self.hass, vol_target, action, volume_pct=parsed_pct, serialize=True
        )

    async def _fetch_music_browse_items(
        self,
        coord: LatterCoordinator,
        data: dict[str, object],
        mode: str,
        offset: int,
        *,
        limit: int = _QUEUE_PAGE_STRIDE,
    ) -> list[dict[str, object]]:
        media = coord.media
        local_speaker = coord.local_speaker
        speaker = str(data.get("speaker") or media.active_speaker or local_speaker)
        last_speaker = str(data.get("last_speaker") or media.last_speaker or speaker)
        return await async_browse_media_items(
            hass=self.hass,
            mode=mode,
            speaker=speaker,
            last_speaker=last_speaker,
            local_speaker=local_speaker,
            search=str(data.get("search") or ""),
            default_speaker=str(coord.get_opt(CONF_DEFAULT_SPEAKER) or ""),
            album_sort=str(data.get("album_sort") or "name"),
            artist_album_sort=str(data.get("artist_album_sort") or "year"),
            podcast_sort=str(data.get("podcast_sort") or "newest"),
            fallback_title=media.last_media_title,
            fallback_artist=media.last_media_artist,
            fallback_album=media.last_media_album,
            offset=offset,
            limit=limit,
        )

    def _resolve_active_queue_total(
        self, speaker: str, items: list[dict[str, object]], *, offset: int = 0
    ) -> int | None:
        ma_target = (
            resolve_ma_counterpart_entity(self.hass, speaker) if speaker else None
        )
        if not ma_target or not items:
            return None
        domain_data = peek_domain_data(self.hass)
        raw_q_total = (
            domain_data.ma_queue_counts.get(ma_target)
            if domain_data is not None
            else None
        )
        if (
            isinstance(raw_q_total, int)
            and raw_q_total > 0
            and (
                offset > 0
                or len(items) > _MIN_QUEUE_OVERRIDE_ITEMS
                or raw_q_total <= len(items)
            )
        ):
            return raw_q_total
        return None

    def _sync_browsed_container(
        self,
        coord: LatterCoordinator,
        mode_norm: str,
        search: str,
        items: list[dict[str, object]],
    ) -> None:
        if mode_norm in ("album_tracks", "current_album_tracks", "podcast_episodes"):
            child_uris = frozenset(
                str(it["id"])
                for it in items
                if isinstance(it, dict)
                and it.get("type") in ("track", "podcast_episode")
                and it.get("id")
            )
            container_id = next(
                (str(it["container_id"]) for it in items if isinstance(it, dict) and it.get("container_id")),
                search.strip() if "://" in search else "",
            )
            container_type = next(
                (str(it["container_type"]) for it in items if isinstance(it, dict) and it.get("container_type")),
                "podcast" if mode_norm == "podcast_episodes" else "album",
            )
            coord.media.browsed_container = (
                (container_id, container_type, child_uris)
                if (container_id and child_uris)
                else None
            )
        elif mode_norm not in ("speakers", "lyrics_fetch", "bio"):
            coord.media.browsed_container = None

    async def _rpc_music_browse(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        req_id = max(0, parse_int(data.get("req_id"), 0))
        mode = str(data.get("mode") or "speakers")
        page = max(1, parse_int(data.get("page"), 1))
        page_size = parse_int(data.get("page_size"), coord.list_slot_capacity)
        speaker = str(
            data.get("speaker")
            or coord.media.active_speaker
            or coord.local_speaker
        )
        search = str(data.get("search") or "")
        mode_norm = mode.strip().lower()

        if mode_norm == "lyrics_fetch":
            max_lines = max(
                1,
                min(
                    _MAX_LYRIC_FETCH_LINES,
                    parse_int(data.get("page_size"), _MAX_LYRIC_FETCH_LINES),
                ),
            )
            await async_fetch_and_push_music_lyrics(
                self.hass,
                coord,
                req_id=req_id,
                speaker=speaker,
                search=search,
                max_lines=max_lines,
            )
            return

        eff_ps = max(1, min(coord.list_slot_capacity, page_size))
        queue_offset = (page - 1) * eff_ps if mode_norm == "active_queue" else 0
        queue_limit = max(eff_ps, _QUEUE_PAGE_STRIDE)
        items = await self._fetch_music_browse_items(
            coord, data, mode, queue_offset, limit=queue_limit
        )
        total_items_override: int | None = None
        if mode_norm == "active_queue":
            if queue_offset > 0 and not items:
                queue_offset = 0
                items = await self._fetch_music_browse_items(
                    coord, data, mode, 0, limit=queue_limit
                )
            total_items_override = self._resolve_active_queue_total(
                speaker, items, offset=queue_offset
            )
        self._sync_browsed_container(coord, mode_norm, search, items)
        if not items and mode != "speakers":
            queue_offset = 0
            items = [{"name": "No items found", "id": "", "type": "text", "active": False}]

        await async_push_browse_slots(
            hass=self.hass,
            coord=coord,
            mode=mode,
            page=page,
            page_size=page_size,
            items=items,
            is_area_slots=False,
            req_id=req_id,
            total_items_override=total_items_override,
            items_offset=queue_offset,
        )

    async def _rpc_area_browse(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        req_id = max(0, parse_int(data.get("req_id"), 0))
        mode = str(data.get("mode") or "entities").strip().lower()
        page = max(1, parse_int(data.get("page"), 1))
        default_ps = (
            coord.list_slot_capacity if mode == "areas" else coord.card_slot_capacity
        )
        page_size = parse_int(data.get("page_size"), default_ps)
        pres = coord.presence
        area_id = str(data.get("area_id") or pres.active_area_id or "")
        domain_filter = str(data.get("domain_filter") or "").strip()
        local_speaker = coord.local_speaker

        if mode == "entity":
            entity_id = domain_filter.lower()
            configured_entities = {
                str(sc.get("target") or "").strip().lower()
                for sc_list in (coord.prefs.pinned_items, coord.prefs.dock_items)
                for sc in sc_list
                if sc.get("kind") == "entity"
            }
            if not entity_id or entity_id not in configured_entities:
                return
            items = get_single_entity_slot(self.hass, entity_id)
            await async_push_browse_slots(
                hass=self.hass,
                coord=coord,
                mode="area_entity",
                page=1,
                page_size=1,
                items=items,
                is_area_slots=True,
                req_id=req_id,
                area_id="",
            )
            return

        if area_id and area_id != pres.active_area_id:
            if _is_kiosk_area_locked(coord):
                area_id = pres.active_area_id or ""
            else:
                coord.async_set_active_area(
                    area_id, handoff_media=False, sync_device_registry=False
                )

        eff_area_id = area_id or pres.active_area_id
        if mode == "entities" and not domain_filter:
            avail = get_area_available_domains(
                self.hass,
                area_id=eff_area_id,
                local_speaker=local_speaker,
                area_categories=coord.prefs.area_categories_csv,
            )
            avail_tokens = [t for t in avail.split(",") if t]
            domain_filter = avail_tokens[0] if avail_tokens else ""

        if mode == "entities":
            pres.last_area_filter = domain_filter
            pres.last_area_page = page

        if mode == "areas":
            items = get_areas_summary(
                self.hass,
                active_area_id=pres.active_area_id,
                local_speaker=local_speaker,
            )
            slot_mode = "areas"
        elif not domain_filter:
            items = []
            slot_mode = "area_empty"
        else:
            items = get_area_entities(
                self.hass,
                area_id=eff_area_id,
                domain_filter=domain_filter,
                local_speaker=local_speaker,
            )
            slot_mode = f"area_{domain_filter}"

        await async_push_browse_slots(
            hass=self.hass,
            coord=coord,
            mode=slot_mode,
            page=page,
            page_size=page_size,
            items=items,
            is_area_slots=(mode != "areas"),
            req_id=req_id,
            area_id="" if mode == "areas" else (eff_area_id or ""),
        )

    async def _rpc_area_action(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        area_id = str(data.get("area_id") or "").strip()
        if area_id and area_id != coord.presence.active_area_id:
            if not _can_device_switch_area(coord):
                raise ServiceValidationError(
                    f"Area switching is disabled on {coord.device_title}.",
                    translation_domain=DOMAIN,
                    translation_key="security_action_blocked",
                )
            coord.async_set_active_area(
                area_id, handoff_media=False, sync_device_registry=False
            )

        raw_entity_id = str(data.get("entity_id") or "").strip()
        raw_action_wire = str(data.get("action") or "").strip()
        raw_action = raw_action_wire.lower()
        action = raw_action

        raw_code = data.get("code")
        code = (
            (str(raw_code).strip() or None if raw_code is not None else None)
            if raw_action == "set_color"
            else unwrap_rpc_pin_code(coord, raw_entity_id, raw_action_wire, raw_code)
        )

        entity_id = raw_entity_id
        if entity_id == "home_hub.alarm" or (
            not entity_id and action in _ALL_ALARM_VERBS
        ):
            entity_id = coord.prefs.primary_alarm_entity or ""
        if not entity_id:
            return

        f_lvl = parse_opt_float(data.get("level"))
        level: int | float | None = None
        if f_lvl is not None:
            level = (
                f_lvl
                if (
                    action == "set_temperature"
                    or entity_id.startswith(
                        ("climate.", "water_heater.", "number.", "input_number.")
                    )
                )
                else round(f_lvl)
            )

        await async_enforce_perimeter_security_policy(
            coord,
            entity_id,
            action,
            level=level,
            provided_code=code,
        )
        if not _is_area_action_entity_allowed(self.hass, coord, entity_id):
            raise ServiceValidationError(
                f"Entity '{entity_id}' is not authorized for area_action on {coord.device_title}.",
                translation_domain=DOMAIN,
                translation_key="security_action_blocked",
            )
        await _async_wait_state_change_or_timeout(
            self.hass,
            entity_id,
            _async_execute_area_action_with_alarm_lockout(
                self.hass,
                coord,
                entity_id=entity_id,
                action=action,
                level=level,
                code=code,
            ),
        )
        coord.presence.replace_area_debounce_unsub(None)
        coord.invalidate_domains(
            "area_telemetry",
            "home_hub_catalog",
            "home_hub_live",
            "active_media",
            "shortcuts",
        )
        await async_push_active_area_entities(self.hass, coord)

    async def _rpc_calendar_fetch(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        req_id = max(0, parse_int(data.get("req_id"), 0))
        days = max(
            1,
            min(
                _MAX_CALENDAR_FETCH_DAYS,
                parse_int(data.get("days"), _DEFAULT_CALENDAR_FETCH_DAYS),
            ),
        )
        sys_obj = get_latter_system(self.hass)
        if sys_obj is not None:
            await async_refresh_hub_calendar(
                sys_obj,
                days=_DEFAULT_CALENDAR_FETCH_DAYS,
                coalesce=True,
                exclude_subentry_id=coord.subentry_id,
            )
        else:
            await coord.async_refresh_calendar_agenda(
                days=_DEFAULT_CALENDAR_FETCH_DAYS,
                exclude_subentry_id=coord.subentry_id,
            )

        await coord.transport.async_push_calendar_window(
            req_id=req_id,
            days=days,
            start_date_raw=str(data.get("start_date") or "").strip(),
            end_date_raw=str(data.get("end_date") or "").strip(),
        )

    async def _rpc_calendar_create_event(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        await async_execute_calendar_create_event(self.hass, coord, data)

    async def _rpc_calendar_delete_event(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        await async_execute_calendar_delete_event(self.hass, coord, data)

    async def _rpc_intercom_call(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> dict[str, object]:
        payload: dict[str, object] = {
            "action": str(data.get("action") or "").strip().lower(),
            "call_id": str(data.get("call_id") or "").strip(),
            "target_id": str(data.get("target_id") or "").strip(),
            "camera_entity": str(data.get("camera_entity") or "").strip(),
            "camera_index": data.get("camera_index"),
            "message": str(data.get("message") or "").strip(),
            "noise_reduction": str(data.get("noise_reduction") or "").strip().lower(),
            "aec_available": data.get("aec_available"),
        }
        hub = get_call_hub(self.hass, coord.site_id)
        info = await hub.async_handle_rpc(coord, payload)
        return {
            "device_slug": coord.device_slug,
            **info,
        }

    async def _rpc_save_custom_color(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        raw_hex = str(data.get("hex_color") or "").strip().upper()
        if not raw_hex.startswith("#"):
            raw_hex = f"#{raw_hex}"
        if not _HEX_COLOR_RE.fullmatch(raw_hex):
            raise ServiceValidationError(
                f"Invalid hex color '{raw_hex}' (expected #RRGGBB).",
                translation_domain=DOMAIN,
                translation_key="invalid_hex_color",
                translation_placeholders={"hex_color": raw_hex},
            )
        name = f"Custom ({raw_hex})"
        boot_id = str(data.get("boot_id") or "").strip()
        client_seq = max(0, parse_int(data.get("client_seq"), 0))

        await coord.async_update_device_prefs(
            {
                CONF_DEVICE_CUSTOM_COLOR: raw_hex,
                "accent_color": "Custom",
            },
            force_bump=True,
            boot_id=boot_id,
            client_seq=client_seq,
        )
        async with get_system_config_lock(self.hass):
            global_cfg = get_global_config(self.hass)
            raw_colors = global_cfg.get(CONF_CUSTOM_COLORS)
            colors: list[dict[str, str]] = [
                {str(k): str(v) for k, v in p.items()}
                for p in (raw_colors if isinstance(raw_colors, list) else ())
                if isinstance(p, dict)
            ]
            existing = next(
                (p for p in colors if str(p.get("hex", "")).upper() == raw_hex),
                None,
            )
            if existing is None:
                colors.insert(0, {"name": name, "hex": raw_hex})
                colors = colors[:_MAX_CUSTOM_COLOR_ENTRIES]
            _, changed_keys = await async_save_global_config(
                self.hass, {CONF_CUSTOM_COLORS: colors}
            )
        if changed_keys:
            await async_broadcast_global_config(self.hass, changed_keys)

    async def _rpc_shortcut_action(
        self, coord: LatterCoordinator, data: dict[str, object]
    ) -> None:
        raw_entity_id = str(data.get("entity_id") or "").strip()
        raw_action_wire = str(data.get("action") or "").strip()
        entity_id = raw_entity_id.lower()
        action = raw_action_wire.lower()
        if action in ("none", "inspect"):
            return
        code = unwrap_rpc_pin_code(
            coord,
            raw_entity_id,
            raw_action_wire,
            data.get("code"),
        )

        allowed_pairs = {
            (str(sc.get("target") or "").lower(), str(sc.get("action") or "").lower())
            for sc_list in (coord.prefs.dock_items, coord.prefs.pinned_items)
            for sc in sc_list
            if sc.get("kind") == "entity"
        }
        domain = entity_id.split(".", 1)[0] if "." in entity_id else ""
        if (
            (entity_id, action) not in allowed_pairs
            or domain not in SHORTCUT_DOMAIN_ACTION_SETS
            or action not in SHORTCUT_DOMAIN_ACTION_SETS[domain]
        ):
            raise ServiceValidationError(
                f"Shortcut ({entity_id}, {action}) is not configured on {coord.device_title}.",
                translation_domain=DOMAIN,
                translation_key="shortcut_not_configured",
                translation_placeholders={
                    "entity_id": entity_id or "(empty)",
                    "action": action or "(empty)",
                },
            )

        await async_enforce_perimeter_security_policy(
            coord,
            entity_id=entity_id,
            action=action,
            provided_code=code,
        )
        await _async_execute_area_action_with_alarm_lockout(
            self.hass,
            coord,
            entity_id=entity_id,
            action=action,
            code=code,
        )

    _RPC_HANDLERS: Final[
        dict[
            str,
            Callable[
                [LatterRpcDispatcher, LatterCoordinator, dict[str, object]],
                Awaitable[object],
            ],
        ]
    ] = {
        RPC_DEVICE_HELLO: _rpc_device_hello,
        RPC_DEVICE_TELEMETRY: _rpc_device_telemetry,
        RPC_DISPLAY_STATE: _rpc_display_state,
        RPC_MUSIC_BROWSE: _rpc_music_browse,
        RPC_SET_ACTIVE_SPEAKER: _rpc_set_active_speaker,
        RPC_MEDIA_COMMAND: _rpc_media_command,
        RPC_MEDIA_VOLUME: _rpc_media_volume,
        RPC_AREA_BROWSE: _rpc_area_browse,
        RPC_AREA_ACTION: _rpc_area_action,
        RPC_SET_ACTIVE_AREA: _rpc_set_active_area,
        RPC_REMOTE_ACTION: _rpc_remote_action,
        RPC_CALENDAR_FETCH: _rpc_calendar_fetch,
        RPC_CALENDAR_CREATE_EVENT: _rpc_calendar_create_event,
        RPC_CALENDAR_DELETE_EVENT: _rpc_calendar_delete_event,
        RPC_INTERCOM_BROADCAST: _rpc_intercom_broadcast,
        RPC_INTERCOM_CALL: _rpc_intercom_call,
        RPC_SAVE_CUSTOM_COLOR: _rpc_save_custom_color,
        RPC_SHORTCUT_ACTION: _rpc_shortcut_action,
        RPC_SET_DEVICE_PREFS: _rpc_set_device_prefs,
        RPC_TIMER_ALARM_STATE: _rpc_timer_alarm_state,
        RPC_TIMER_ACTION: _rpc_timer_action,
        RPC_VERIFY_SETTINGS_PIN: _rpc_verify_settings_pin,
    }


def get_rpc_dispatcher(hass: HomeAssistant) -> LatterRpcDispatcher:
    """Return the active `LatterRpcDispatcher` on `LatterSystemHub` (or a domain-level singleton in unit tests)."""
    sys_obj = get_latter_system(hass)
    if sys_obj is not None:
        existing = getattr(sys_obj, "rpc_dispatcher", None)
        if isinstance(existing, LatterRpcDispatcher):
            return existing
        created = LatterRpcDispatcher(hass)
        sys_obj.rpc_dispatcher = created
        return created
    domain_data = get_domain_data(hass)
    dispatcher = domain_data.rpc_dispatcher
    if not isinstance(dispatcher, LatterRpcDispatcher):
        dispatcher = LatterRpcDispatcher(hass)
        domain_data.rpc_dispatcher = dispatcher
    return dispatcher


async def async_dispatch_bound_rpc(
    hass: HomeAssistant,
    coord: LatterCoordinator,
    service_name: str,
    data: Mapping[str, object] | None,
) -> object:
    """Dispatch a bound `esphome.latter_rpc` call via `LatterRpcDispatcher`."""
    return await get_rpc_dispatcher(hass).async_dispatch(coord, service_name, data)
