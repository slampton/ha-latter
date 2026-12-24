"""Device health repairs, telemetry/display parsers, `device_hello`, and preference convergence."""

from __future__ import annotations

from collections.abc import Callable, Coroutine, Mapping
import json
import time
from typing import TYPE_CHECKING, Any, Final

from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from ..config_defaults import compute_hardware_defaults
from ..const import (
    CONF_AUTO_BLE_PENDING,
    CONF_AUTO_GROUP_PENDING,
    CONF_BLE_AUTO_SWITCH,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_CUSTOM_COLOR,
    CONF_DEVICE_GROUP,
    CONF_GAMES_ITEMS,
    CONF_NATIVE_BLE_TRACKING,
    CONF_SYNC_DEVICE_AREA,
    CONF_TOOLS_ITEMS,
    DEFAULT_DEVICE_GROUP,
    DEFAULT_GAMES_ITEMS,
    DEFAULT_NATIVE_BLE_TRACKING,
    DEFAULT_TOOLS_ITEMS,
    DOMAIN,
    MIN_FIRMWARE_CORE_REV,
)
from ..doorbell import async_reset_doorbell_session
from ..groups.device_groups import active_group_keys, get_device_groups
from ..identity import get_bound_esphome_device
from ..presence.ble_fabric import get_ble_fabric
from ..protocol_codec import parse_dirty_prefs_records
from ..protocol_specs import (
    DEVICE_PREF_KEYS,
    normalize_games_items,
    normalize_tools_items,
    resolve_device_pref_value,
)
from ..repairs_keys import (
    ISSUE_OUTDATED_FIRMWARE,
    ISSUE_ROLLED_BACK,
    device_health_issue_id,
    evaluate_device_health,
    outdated_firmware_issue_id,
    parse_device_health,
    parse_firmware_core_rev,
)
from ..studio.settings_cleaners import clean_device_settings

if TYPE_CHECKING:
    from .core import LatterCoordinator
    from .runtime import LatterDeviceRuntime

RECONNECT_SYNC_DEDUP_S: Final = 5.0


def parse_bool_flag(val: Any) -> bool:
    """Parse a flexible RPC boolean flag (`bool` or `'1'`/`'true'`/`'yes'`/`'on'`)."""
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in ("1", "true", "yes", "on")


def parse_opt_bool(val: Any) -> bool | None:
    """Parse an optional RPC boolean flag, returning `None` for empty/missing values."""
    if val is None or str(val).strip() == "":
        return None
    return parse_bool_flag(val)


def parse_kb(val: Any) -> int | None:
    """Parse a non-negative integer KB diagnostic metric, or `None` if invalid."""
    if val is None or isinstance(val, bool) or str(val).strip() == "":
        return None
    try:
        iv = round(float(val))
        return iv if iv >= 0 else None
    except (TypeError, ValueError):
        return None


def compute_changed_pref_keys(
    prev: Mapping[str, Any], merged_data: Mapping[str, Any]
) -> list[str]:
    """Return the preference keys whose semantic values differ between `prev` and `merged_data`."""
    changed: list[str] = [
        key
        for key in DEVICE_PREF_KEYS
        if resolve_device_pref_value(merged_data, key)
        != resolve_device_pref_value(prev, key)
    ]
    if bool(
        merged_data.get(CONF_NATIVE_BLE_TRACKING, DEFAULT_NATIVE_BLE_TRACKING)
    ) != bool(prev.get(CONF_NATIVE_BLE_TRACKING, DEFAULT_NATIVE_BLE_TRACKING)):
        changed.append(CONF_NATIVE_BLE_TRACKING)
    if (
        str(merged_data.get(CONF_DEVICE_CUSTOM_COLOR) or "").strip().upper()
        != str(prev.get(CONF_DEVICE_CUSTOM_COLOR) or "").strip().upper()
    ):
        changed.append(CONF_DEVICE_CUSTOM_COLOR)
    for csv_key, csv_default, csv_norm in (
        (CONF_TOOLS_ITEMS, DEFAULT_TOOLS_ITEMS, normalize_tools_items),
        (CONF_GAMES_ITEMS, DEFAULT_GAMES_ITEMS, normalize_games_items),
    ):
        try:
            new_csv = csv_norm(merged_data.get(csv_key, csv_default))
        except ValueError:
            new_csv = csv_default
        try:
            old_csv = csv_norm(prev.get(csv_key, csv_default))
        except ValueError:
            old_csv = csv_default
        if new_csv != old_csv:
            changed.append(csv_key)
    return changed


def resolve_next_display_power(
    current_power_state: int, power_state: Any, screensaver_active: Any
) -> int:
    """Compute the next canonical display power state (`0`=awake, `1`=screensaver, `2`=off)."""
    next_power = current_power_state
    if power_state is not None and not isinstance(power_state, bool):
        try:
            parsed_p = int(float(power_state))
            if parsed_p in (0, 1, 2):
                next_power = parsed_p
        except (TypeError, ValueError):
            pass
    elif screensaver_active is not None:
        next_power = 1 if parse_bool_flag(screensaver_active) else 0
    if (
        screensaver_active is not None
        and next_power == 0
        and parse_bool_flag(screensaver_active)
    ):
        next_power = 1
    return next_power


def apply_display_state_update(
    coord: LatterCoordinator,
    power_state: Any,
    brightness_pct: Any,
    screensaver_active: Any = None,
    remote_active: Any = None,
) -> None:
    """Apply live `display_state` RPC telemetry (`0`=awake, `1`=screensaver, `2`=off)."""
    next_power = resolve_next_display_power(
        coord.display_power_state, power_state, screensaver_active
    )
    next_bri = coord.display_brightness_pct
    if brightness_pct is not None and not isinstance(brightness_pct, bool):
        try:
            parsed_b = round(float(brightness_pct))
            if parsed_b > 0:
                next_bri = max(1, min(100, parsed_b))
        except (TypeError, ValueError):
            pass

    prev_power = coord.display_power_state
    coord.display_power_state = next_power
    if next_power != 0:
        coord.lyrics_watch_active = False
    coord.display_brightness_pct = next_bri
    will_wake_flush = prev_power == 2 and next_power in (0, 1) and not coord.is_ble_tag
    parsed_remote_active = parse_opt_bool(remote_active)
    if parsed_remote_active is not None:
        coord.set_remote_session_active(
            parsed_remote_active,
            notify=not will_wake_flush,
        )
    coord.async_update_listeners()
    if will_wake_flush:
        coord.create_background_task(
            coord.async_flush_deferred_display_off_state(),
            f"latter_display_wake_flush_{coord.device_slug}",
        )


def apply_device_telemetry_update(
    coord: LatterCoordinator,
    payload: Mapping[str, Any],
    *,
    entered_hibernate: bool,
    set_entered_hibernate: Callable[[bool], None],
) -> None:
    """Apply live `device_telemetry` RPC diagnostics and update hibernate/BLE state."""
    raw_link = payload.get("link_json")
    link_dict: dict[str, Any] = {}
    if isinstance(raw_link, Mapping):
        link_dict = dict(raw_link)
    elif isinstance(raw_link, str) and raw_link.strip().startswith("{"):
        try:
            parsed_link = json.loads(raw_link)
            if isinstance(parsed_link, dict):
                link_dict = parsed_link
        except (TypeError, ValueError):
            link_dict = {}

    link_state = str(link_dict.get("state") or "").strip().lower()
    if link_state == "hibernating":
        if not entered_hibernate:
            set_entered_hibernate(True)
            coord.schedule_persist_runtime_state()
    elif link_dict and entered_hibernate:
        set_entered_hibernate(False)
        coord.schedule_persist_runtime_state()

    prev_ble = coord.device_telemetry.get("ble_active")
    ble_active = parse_opt_bool(payload.get("ble_active"))
    ble_tracker = coord.ble_tracker
    if prev_ble is not True and ble_active is True and ble_tracker is not None:
        ble_tracker.note_ble_radio_active(time.monotonic())

    coord.device_telemetry = {
        "link": link_dict,
        "int_ram_free_kb": parse_kb(payload.get("int_ram_free_kb")),
        "int_ram_min_kb": parse_kb(payload.get("int_ram_min_kb")),
        "int_ram_largest_kb": parse_kb(payload.get("int_ram_largest_kb")),
        "psram_min_kb": parse_kb(payload.get("psram_min_kb")),
        "ble_active": ble_active,
        "profiler_on": bool(parse_opt_bool(payload.get("profiler_on"))),
    }
    coord.has_device_telemetry = True
    coord.async_update_listeners()


def apply_device_health_update(
    coord: LatterCoordinator, manifest: dict[str, Any], boot_id: str
) -> None:
    """Evaluate `device_hello` reset/crash/rollback metadata and sync HA Repairs."""
    if (
        boot_id
        and coord.last_device_health is not None
        and coord.last_device_health.get("boot_id") == boot_id
    ):
        return
    health = parse_device_health(manifest)
    reported_at = dt_util.now().isoformat(timespec="seconds")
    coord.last_device_health = {
        "boot_id": boot_id,
        "core_rev": health.core_rev,
        "reset": health.reset,
        "crash": health.crash,
        "rollback": health.rollback,
        "reported_at": reported_at,
    }
    coord.schedule_persist_runtime_state()
    actions = evaluate_device_health(health)
    for kind in actions.delete_issues:
        ir.async_delete_issue(
            coord.hass,
            DOMAIN,
            device_health_issue_id(kind, coord.subentry_id),
        )
    entry_id = getattr(getattr(coord, "entry", None), "entry_id", None)
    config_entry_id = entry_id if isinstance(entry_id, str) and entry_id else None
    for kind, extra in actions.raise_issues.items():
        ir.async_create_issue(
            coord.hass,
            DOMAIN,
            device_health_issue_id(kind, coord.subentry_id),
            config_entry_id=config_entry_id,
            is_fixable=True,
            severity=(
                ir.IssueSeverity.ERROR
                if kind == ISSUE_ROLLED_BACK
                else ir.IssueSeverity.WARNING
            ),
            translation_key=kind,
            translation_placeholders={
                "device": coord.device_title,
                "time": reported_at,
                **extra,
            },
        )


def sync_outdated_firmware_issue(coord: LatterCoordinator) -> None:
    """Create or auto-clear the non-blocking outdated firmware HA Repair for this Device."""
    if coord.is_ble_tag:
        return
    issue_id = outdated_firmware_issue_id(coord.subentry_id)
    rev = parse_firmware_core_rev(coord.hardware_manifest)
    if rev is not None and 0 < rev < MIN_FIRMWARE_CORE_REV:
        entry_id = getattr(getattr(coord, "entry", None), "entry_id", None)
        ir.async_create_issue(
            coord.hass,
            DOMAIN,
            issue_id,
            config_entry_id=entry_id if isinstance(entry_id, str) and entry_id else None,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_OUTDATED_FIRMWARE,
            translation_placeholders={
                "device": coord.device_title,
                "core_rev": str(rev),
                "min_core_rev": str(MIN_FIRMWARE_CORE_REV),
            },
        )
    else:
        ir.async_delete_issue(coord.hass, DOMAIN, issue_id)


def merge_hello_device_prefs(
    coord: LatterCoordinator,
    dev_seq: int,
    incoming_prefs: dict[str, Any],
    *,
    live_subentry_data: Callable[[], Mapping[str, Any]],
    mark_options_applied: Callable[[], None],
) -> bool:
    """Merge firmware `device_hello` `dirty_prefs` into HA subentry config; return True if BLE changed."""
    ble_tracking_changed = False
    if coord.prefs_seq == 0:
        raw_sub = live_subentry_data()
        seeded = {k: v for k, v in incoming_prefs.items() if k not in raw_sub}
        if seeded:
            cleaned = clean_device_settings(
                seeded,
                current=coord.device_data,
                supports_hw_jpeg=coord.supports_hw_jpeg,
            )
            if cleaned:
                coord.update_device_config(
                    {**coord.device_data, **cleaned},
                    bump_prefs_seq=False,
                    mark_applied=True,
                )
                ble_tracking_changed = CONF_NATIVE_BLE_TRACKING in cleaned
                if not ble_tracking_changed:
                    mark_options_applied()
        coord.prefs_seq = max(
            1, dev_seq + (1 if incoming_prefs and dev_seq > 0 else 0)
        )
        cur_sub = live_subentry_data()
        for key in (
            *DEVICE_PREF_KEYS,
            CONF_NATIVE_BLE_TRACKING,
            CONF_DEVICE_CUSTOM_COLOR,
            CONF_TOOLS_ITEMS,
            CONF_GAMES_ITEMS,
        ):
            if key in cur_sub:
                coord.prefs_key_seq.setdefault(key, coord.prefs_seq)
        return ble_tracking_changed

    if dev_seq <= 0 and not incoming_prefs:
        return False
    if not incoming_prefs:
        coord.prefs_seq = max(coord.prefs_seq, dev_seq)
        return False

    accepted = {
        k: v
        for k, v in incoming_prefs.items()
        if coord.prefs_key_seq.get(k, 0) <= dev_seq
    }
    if not accepted and dev_seq <= 0:
        return False
    new_seq = max(coord.prefs_seq, dev_seq) + 1
    if accepted:
        cleaned = clean_device_settings(
            accepted,
            current=coord.device_data,
            supports_hw_jpeg=coord.supports_hw_jpeg,
        )
        if cleaned:
            coord.update_device_config(
                {**coord.device_data, **cleaned},
                bump_prefs_seq=False,
                mark_applied=True,
            )
            for key in cleaned:
                coord.prefs_key_seq[key] = new_seq
            ble_tracking_changed = CONF_NATIVE_BLE_TRACKING in cleaned
            if not ble_tracking_changed:
                mark_options_applied()
    coord.prefs_seq = new_seq
    return ble_tracking_changed


async def async_apply_hello_manifest(
    coord: LatterCoordinator,
    boot_id: str,
    parsed: dict[str, Any],
    prev_caps: tuple[bool, bool, bool, bool],
    *,
    get_capability_fingerprint: Callable[[], tuple[bool, bool, bool, bool]],
) -> None:
    """Apply parsed `device_hello` hardware manifest, health repairs, and capability pruning."""
    ble_tracker = coord.ble_tracker
    if ble_tracker is not None:
        manifest_beacon = parsed.get("beacon")
        ble_tracker.update_manifest_beacon(
            manifest_beacon if isinstance(manifest_beacon, dict) else None
        )
    apply_device_health_update(coord, parsed, str(boot_id or "").strip())
    sync_outdated_firmware_issue(coord)
    coord.reconcile_capability_entities()
    if any(
        now_has and not prev_has
        for prev_has, now_has in zip(
            prev_caps, get_capability_fingerprint(), strict=True
        )
    ):
        await coord.async_flush_runtime_state()
        coord.hass.config_entries.async_schedule_reload(coord.entry.entry_id)


def _apply_pending_hardware_autodetect(
    coord: LatterCoordinator,
    parsed: Mapping[str, Any],
    incoming_prefs: Mapping[str, Any],
) -> bool:
    """Resolve deferred `auto` Device Group / BLE defaults on the first `device_hello` manifest."""
    cur_data = coord.device_data
    auto_group_pending = bool(cur_data.get(CONF_AUTO_GROUP_PENDING))
    auto_ble_pending = bool(cur_data.get(CONF_AUTO_BLE_PENDING))
    if not auto_group_pending and not auto_ble_pending:
        return False

    esp_dev = get_bound_esphome_device(coord.hass, coord.esphome_device_id)
    esp_area = str(esp_dev.area_id or "").strip() if esp_dev is not None else ""
    hw_defs = compute_hardware_defaults(parsed, esp_area_id=esp_area)
    next_data: dict[str, Any] = dict(cur_data)
    next_data.pop(CONF_AUTO_GROUP_PENDING, None)
    next_data.pop(CONF_AUTO_BLE_PENDING, None)

    if auto_group_pending:
        grp_id = str(hw_defs.get(CONF_DEVICE_GROUP) or DEFAULT_DEVICE_GROUP)
        matched_grp = next(
            (g for g in get_device_groups(coord.hass) if g.get("id") == grp_id),
            None,
        )
        next_data[CONF_DEVICE_GROUP] = (
            str(matched_grp["id"]) if matched_grp is not None else DEFAULT_DEVICE_GROUP
        )
        if matched_grp is not None and isinstance(
            grp_cfg := matched_grp.get("device_config"), Mapping
        ):
            for key in active_group_keys(matched_grp):
                if key in incoming_prefs:
                    continue
                if not auto_ble_pending and key in (
                    CONF_NATIVE_BLE_TRACKING,
                    CONF_BLE_AUTO_SWITCH,
                    CONF_SYNC_DEVICE_AREA,
                ):
                    continue
                if key in grp_cfg and grp_cfg[key] is not None:
                    next_data[key] = grp_cfg[key]
            if not auto_ble_pending and bool(
                next_data.get(CONF_NATIVE_BLE_TRACKING)
            ) != bool(grp_cfg.get(CONF_NATIVE_BLE_TRACKING)):
                next_data[CONF_DEVICE_GROUP] = DEFAULT_DEVICE_GROUP

    if auto_ble_pending:
        has_beacon = "beacon" not in parsed or isinstance(parsed.get("beacon"), Mapping)
        is_roaming = bool(hw_defs.get(CONF_NATIVE_BLE_TRACKING, False)) and has_beacon
        next_data[CONF_NATIVE_BLE_TRACKING] = is_roaming
        next_data[CONF_BLE_AUTO_SWITCH] = is_roaming
        next_data[CONF_SYNC_DEVICE_AREA] = bool(
            hw_defs.get(CONF_SYNC_DEVICE_AREA, False) and has_beacon
        )
        if not next_data.get(CONF_DEFAULT_AREA) and not is_roaming:
            next_data[CONF_DEFAULT_AREA] = esp_area

    coord.update_device_config(
        next_data,
        preserve_group=True,
        bump_prefs_seq=False,
        mark_applied=False,
        defer_apply=True,
    )
    return True


async def async_handle_device_hello(
    coord: LatterCoordinator,
    *,
    runtime: LatterDeviceRuntime,
    boot_id: str,
    manifest_raw: str,
    prefs_seq: int,
    dirty_prefs: str,
    client_seq: int,
    get_capability_fingerprint: Callable[[], tuple[bool, bool, bool, bool]],
    set_entered_hibernate: Callable[[bool], None],
    merge_prefs: Callable[[int, dict[str, Any]], bool],
    mark_options_applied: Callable[[], None],
    invalidate_prefs_cache: Callable[[], None],
    take_transport_reconnect_mono: Callable[[], float],
    handle_reconnect: Callable[[], Coroutine[Any, Any, None]],
    cancel_notify_debouncer: Callable[[], None],
) -> None:
    """Process firmware `device_hello`, reset boot-scoped timers on reboot, and converge prefs."""
    async with coord.config_lock:
        set_entered_hibernate(False)
        prev_caps = get_capability_fingerprint()
        is_new_boot, parsed = runtime.apply_device_hello(boot_id, manifest_raw)
        ack_echo = coord.record_pref_client_ack(boot_id, client_seq)
        if parsed is not None:
            await async_apply_hello_manifest(
                coord,
                boot_id,
                parsed,
                prev_caps,
                get_capability_fingerprint=get_capability_fingerprint,
            )
        if is_new_boot:
            coord.local_needs_cold_resume = True
            coord.set_remote_session_active(False, notify=False)
            coord.slot_timer_ids.clear()
            coord.handle_timer_alarm_state(False, False, 0, False)
        if is_new_boot or coord.doorbell_talk_state != "idle":
            await async_reset_doorbell_session(coord.hass, coord)

        dev_seq = max(0, int(prefs_seq or 0))
        incoming_prefs = parse_dirty_prefs_records(dirty_prefs)
        autodetect_applied = (
            _apply_pending_hardware_autodetect(coord, parsed, incoming_prefs)
            if parsed is not None
            else False
        )
        try:
            prefs_merged = merge_prefs(dev_seq, incoming_prefs)
            if autodetect_applied:
                await coord.async_apply_options()
                if prefs_merged:
                    get_ble_fabric(coord.hass).notify_occupancy_listeners()
            elif prefs_merged:
                coord.sync_ble_tracker()
                mark_options_applied()
                get_ble_fabric(coord.hass).notify_occupancy_listeners()
        finally:
            if autodetect_applied:
                coord.clear_update_listener_suppression()

        invalidate_prefs_cache()
        coord.schedule_persist_runtime_state()
        prev_sync_mono = take_transport_reconnect_mono()
        transport_just_synced = (
            not is_new_boot
            and not incoming_prefs
            and not ack_echo
            and prev_sync_mono > 0.0
            and (time.monotonic() - prev_sync_mono) < RECONNECT_SYNC_DEDUP_S
        )
        await handle_reconnect()
        if is_new_boot:
            cancel_notify_debouncer()
            coord.clear_last_pushed_proto()
            coord.clear_last_pushed_beacon_uuid()
            coord.clear_last_pushed_area_slots_sig()
            coord.force_republish_all_domains()
            await coord.async_provision_pin_session_key()
        else:
            if not coord.pin_key_delivered:
                await coord.async_provision_pin_session_key()
            if not transport_just_synced:
                cancel_notify_debouncer()
                force_doms = (
                    {"device_prefs"}
                    if (ack_echo or prefs_merged or autodetect_applied)
                    else None
                )
                await coord.async_push_dirty_proto_domains(force_domains=force_doms)
        await coord.async_push_beacon_uuid()


async def async_update_device_prefs(
    coord: LatterCoordinator,
    updates: Mapping[str, Any],
    *,
    min_next_seq: int | None,
    force_bump: bool,
    boot_id: str,
    client_seq: int,
    invalidate_prefs_cache: Callable[[], None],
    on_ack_echo: Callable[[], None],
    mark_options_applied: Callable[[], None],
) -> dict[str, Any]:
    """Validate, persist, and push subentry device preferences (sleep-safe when offline)."""
    async with coord.config_lock:
        ack_echo = coord.record_pref_client_ack(boot_id, client_seq)
        cleaned = clean_device_settings(
            dict(updates),
            current=coord.device_data,
            supports_hw_jpeg=coord.supports_hw_jpeg,
        )
        if not cleaned and not force_bump and not ack_echo:
            return {}
        prev_seq = coord.prefs_seq
        needs_apply = False
        if cleaned:
            needs_apply = CONF_NATIVE_BLE_TRACKING in cleaned
            coord.update_device_config(
                {**coord.device_data, **cleaned},
                bump_prefs_seq=True,
                mark_applied=not needs_apply,
                defer_apply=needs_apply,
            )
        try:
            if (force_bump and coord.prefs_seq == prev_seq) or (
                min_next_seq is not None and coord.prefs_seq < min_next_seq
            ):
                target_seq = max(
                    coord.prefs_seq + (1 if coord.prefs_seq == prev_seq else 0),
                    min_next_seq or 1,
                )
                coord.prefs_seq = max(1, target_seq)
                for key in cleaned:
                    coord.prefs_key_seq[key] = coord.prefs_seq
                invalidate_prefs_cache()
                coord.schedule_persist_runtime_state()
            invalidate_prefs_cache()
            if ack_echo:
                on_ack_echo()
            if "screensaver_mode" in cleaned or "screensaver_style" in cleaned:
                coord.bind_screensaver_cycle_timer()
            if needs_apply:
                await coord.async_apply_options()
                coord.async_update_listeners()
            else:
                mark_options_applied()
                coord.async_update_listeners()
                coord.async_notify_listeners()
        finally:
            if needs_apply:
                coord.clear_update_listener_suppression()
        return cleaned


async def async_handle_set_device_prefs(
    coord: LatterCoordinator,
    base_seq: int,
    changes_raw: str,
    *,
    boot_id: str = "",
    client_seq: int = 0,
) -> None:
    """Apply live touchscreen preference edits and echo canonical `device_prefs` back to clear `dirty_mask`."""
    incoming = parse_dirty_prefs_records(changes_raw)
    if not incoming and not (str(boot_id or "").strip() and int(client_seq or 0) > 0):
        return
    await coord.async_update_device_prefs(
        incoming,
        min_next_seq=(
            max(coord.prefs_seq, max(0, int(base_seq or 0))) + 1
            if incoming
            else None
        ),
        force_bump=bool(incoming),
        boot_id=boot_id,
        client_seq=client_seq,
    )
