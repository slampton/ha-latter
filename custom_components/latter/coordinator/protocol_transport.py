"""Protocol v1 payload packing, dirty-domain push transport, beacon UUID, and calendar window pushes."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from ..feeds import async_fetch_calendar_window
from ..hub_registry import resolve_entity_display_name
from ..identity import esphome_service
from ..protocol_codec import (
    DomainPayloadPacker,
    pack_calendar_window_chunks,
    pack_device_prefs_fields,
    pack_weather_forecast_fields,
)
from ..protocol_policy import (
    pinned_page_title_records,
    resolve_shortcut_entity_icon,
    resolve_shortcut_live_state,
    resolve_shortcut_value_text,
    shortcut_records,
)
from ..protocol_specs import (
    MAX_DOCK_ITEMS,
    MAX_PINNED_ITEMS,
    sanitize_shortcut_label,
)

if TYPE_CHECKING:
    from .core import LatterCoordinator

_LOGGER = logging.getLogger(__name__)


def resolve_shortcut_wire_items(
    hass: HomeAssistant,
    items: list[dict[str, Any]],
    *,
    max_len: int,
) -> list[dict[str, Any]]:
    """Resolve live HA entity states, labels, and MDI icons for shortcut wire items."""
    grid_keys = ("page", "col", "row", "col_span", "row_span")
    ent_reg = er.async_get(hass)
    resolved: list[dict[str, Any]] = []
    for item in items[:max_len]:
        grid_extras = {k: item[k] for k in grid_keys if k in item}
        kind = str(item.get("kind") or "")
        if kind in ("route", "page"):
            resolved.append(
                {
                    "kind": kind,
                    "target": str(item.get("target") or ""),
                    "action": "",
                    "label": item.get("label") or "",
                    "icon": item.get("icon") or "",
                    "confirm": False,
                    "state": -1,
                    "badge_style": str(item.get("badge_style") or ""),
                    "accent": str(item.get("accent") or ""),
                    "value_text": "",
                    **grid_extras,
                }
            )
            continue
        target = str(item.get("target") or "").strip().lower()
        domain = target.split(".", 1)[0] if "." in target else ""
        st = hass.states.get(target)
        raw_state = st.state if st is not None else None
        live_state = resolve_shortcut_live_state(
            domain, raw_state, action=str(item.get("action") or "")
        )
        eff_label = str(item.get("label") or "") or sanitize_shortcut_label(
            resolve_entity_display_name(hass, target, st)
        )
        eff_icon = str(item.get("icon") or "") or resolve_shortcut_entity_icon(
            domain,
            device_class=(
                str(st.attributes.get("device_class") or "") if st is not None else ""
            ),
            entity_icon=(
                str(st.attributes.get("icon") or "") if st is not None else ""
            ),
            state=str(raw_state or ""),
        )
        display_precision: int | None = None
        if st is not None and domain == "sensor":
            reg_entry = ent_reg.async_get(target)
            sensor_opts = (
                reg_entry.options.get("sensor") if reg_entry is not None else None
            )
            if isinstance(sensor_opts, Mapping):
                raw_prec = sensor_opts.get("display_precision")
                if raw_prec is None:
                    raw_prec = sensor_opts.get("suggested_display_precision")
                if (
                    isinstance(raw_prec, int)
                    and not isinstance(raw_prec, bool)
                    and raw_prec >= 0
                ):
                    display_precision = raw_prec
        value_text = (
            resolve_shortcut_value_text(
                domain,
                raw_state,
                st.attributes,
                unit=str(st.attributes.get("unit_of_measurement") or ""),
                display_precision=display_precision,
            )
            if st is not None
            else ""
        )
        resolved.append(
            {
                "kind": "entity",
                "target": target,
                "action": item.get("action") or "",
                "label": eff_label,
                "icon": eff_icon,
                "confirm": bool(item.get("confirm", False)),
                "state": live_state,
                "badge_style": str(item.get("badge_style") or ""),
                "accent": str(item.get("accent") or ""),
                "value_text": value_text,
                **grid_extras,
            }
        )
    return resolved


def build_shortcuts_payload(
    coord: LatterCoordinator,
    packer: DomainPayloadPacker,
) -> tuple[int, tuple[str, ...]]:
    """Build and pack the Protocol v1 `shortcuts` domain frames."""
    dock_wire = resolve_shortcut_wire_items(
        coord.hass, coord.dock_items, max_len=MAX_DOCK_ITEMS
    )
    pinned_wire = resolve_shortcut_wire_items(
        coord.hass, coord.pinned_items, max_len=MAX_PINNED_ITEMS
    )
    dock_recs = shortcut_records(dock_wire, max_records=MAX_DOCK_ITEMS)
    pinned_recs = shortcut_records(pinned_wire, max_records=MAX_PINNED_ITEMS)
    title_recs = pinned_page_title_records(coord.pinned_page_titles)
    return packer.pack_shortcuts(
        dock_recs, pinned_recs, pinned_page_titles=title_recs
    )


def build_device_prefs_payload(
    coord: LatterCoordinator,
    *,
    raw_subentry_data: Mapping[str, Any],
    acked_boot_id: int,
    acked_client_seq: int,
) -> tuple[int, dict[str, Any]]:
    """Build and pack the Protocol v1 `device_prefs` domain payload."""
    eff_seq = max(1, coord.prefs_seq)
    fields = pack_device_prefs_fields(
        eff_seq,
        raw_subentry_data,
        native_ble_tracking=coord.native_ble_tracking_enabled,
        custom_color_hex=coord.device_custom_color,
        supports_hw_jpeg=coord.supports_hw_jpeg,
        do_not_disturb=coord.do_not_disturb,
        acked_boot_id=acked_boot_id,
        acked_client_seq=acked_client_seq,
    )
    cur_rev, packed = coord.pack_domain_payload("device_prefs", *fields)
    return (
        eff_seq,
        {
            "prefs_seq": eff_seq,
            "device_group": coord.device_group,
            "wake_word_mode": coord.get_device_pref("wake_word_mode"),
            "alert_volume": coord.get_device_pref("alert_volume"),
            "ble_beacon_enabled": coord.native_ble_tracking_enabled,
            "rev": cur_rev,
            "payload": packed,
        },
    )


def repack_cached_weather_domain(coord: LatterCoordinator) -> None:
    """Re-pack cached weather attributes into a fresh Protocol v1 `weather_forecast` frame."""
    wa = coord.weather_attributes
    if not wa or "condition" not in wa:
        return
    wa["rev"], wa["payload"] = coord.pack_domain_payload(
        "weather_forecast",
        *pack_weather_forecast_fields(
            wa.get("condition"),
            wa.get("temperature"),
            wa.get("humidity"),
            wa.get("wind_speed"),
            wa.get("wind_bearing"),
            wa.get("high"),
            wa.get("low"),
            coord.forecast_records,
            wa.get("sun_state"),
            wa.get("sun_elevation"),
            wa.get("sun_azimuth"),
            wa.get("sun_next_rising"),
            wa.get("sun_next_setting"),
            wa.get("moon_phase"),
            wa.get("temp_unit", ""),
        ),
    )


def collect_priority_domain_pairs(
    coord: LatterCoordinator,
) -> tuple[tuple[str, str], ...]:
    """Collect priority structural Protocol v1 domain payloads."""
    prefs_pair = (
        "device_prefs",
        str(coord.get_device_prefs_payload()[1].get("payload") or ""),
    )
    return (
        prefs_pair,
        (
            "area_context",
            str(coord.get_area_context_payload()[1].get("payload") or ""),
        ),
        (
            "home_hub",
            str(coord.get_home_hub_payload()[1].get("payload") or ""),
        ),
        (
            "cameras",
            str(coord.get_cameras_payload()[1].get("payload") or ""),
        ),
        (
            "remote_config",
            str(coord.get_remote_config_payload()[1].get("payload") or ""),
        ),
    )


def collect_feed_domain_pairs(
    coord: LatterCoordinator,
) -> tuple[tuple[str, str], ...]:
    """Collect secondary telemetry/feed Protocol v1 domain payloads."""
    return (
        ("weather_forecast", str(coord.weather_attributes.get("payload") or "")),
        (
            "calendar_agenda",
            str(coord.get_calendar_agenda_payload()[1].get("payload") or ""),
        ),
        (
            "active_media",
            str(coord.get_active_media_payload()[1].get("payload") or ""),
        ),
    )


async def async_push_beacon_uuid(coord: LatterCoordinator) -> None:
    """Push the configured System/Device BLE Beacon UUID to ESPHome (cached per boot_id)."""
    if (
        coord.is_ble_tag
        or coord.is_hibernating
        or coord.is_transport_unavailable()
        or not (
            svc := esphome_service(
                coord.hass, coord.esphome_device_id, "latter_set_beacon_uuid"
            )
        )
    ):
        return
    uuid_key = (coord.last_boot_id, coord.ble_beacon_uuid)
    if coord.last_pushed_beacon_uuid == uuid_key:
        return
    try:
        await coord.hass.services.async_call(
            "esphome", svc, {"uuid": coord.ble_beacon_uuid}, blocking=True
        )
        coord.last_pushed_beacon_uuid = uuid_key
    except Exception as err:  # noqa: BLE001
        coord.clear_last_pushed_beacon_uuid()
        _LOGGER.debug("esphome.%s failed: %s", svc, err)


async def async_push_domain_pairs(
    coord: LatterCoordinator,
    svc: str,
    pairs: tuple[tuple[str, str], ...],
    last_pushed: dict[str, str],
) -> bool:
    """Push dirty `(domain, payload)` frames to `esphome.<svc>`, aborting on disconnect."""
    for dom, payload in pairs:
        if coord.is_transport_unavailable():
            return False
        if not payload or last_pushed.get(dom) == payload:
            continue
        try:
            await coord.hass.services.async_call(
                "esphome", svc, {"domain": dom, "payload": payload}, blocking=True
            )
            last_pushed[dom] = payload
            if dom == "area_context":
                coord.last_pushed_alert_id = max(
                    coord.last_pushed_alert_id, coord.alert_id
                )
        except Exception as err:  # noqa: BLE001
            last_pushed.pop(dom, None)
            _LOGGER.debug("esphome.%s (%s) failed: %s", svc, dom, err)
            if coord.is_transport_unavailable():
                return False
    return True


async def async_push_shortcuts_frames(
    coord: LatterCoordinator,
    svc: str,
    shortcuts_frames: tuple[str, ...],
    last_pushed: dict[str, str],
) -> bool:
    """Push chunked Protocol v1 `shortcuts` frames to `esphome.<svc>`, aborting on disconnect."""
    shortcuts_sig = "\n".join(shortcuts_frames)
    if not shortcuts_frames or last_pushed.get("shortcuts") == shortcuts_sig:
        return True
    try:
        for frame in shortcuts_frames:
            if coord.is_transport_unavailable():
                return False
            await coord.hass.services.async_call(
                "esphome",
                svc,
                {"domain": "shortcuts", "payload": frame},
                blocking=True,
            )
        last_pushed["shortcuts"] = shortcuts_sig
    except Exception as err:  # noqa: BLE001
        last_pushed.pop("shortcuts", None)
        _LOGGER.debug("esphome.%s (shortcuts) failed: %s", svc, err)
        if coord.is_transport_unavailable():
            return False
    return True


async def async_push_dirty_proto_domains(
    coord: LatterCoordinator,
    *,
    lock: asyncio.Lock,
    packer: DomainPayloadPacker,
    last_pushed: dict[str, str],
    is_cleaned_up: Callable[[], bool],
    invalidate_prefs_cache: Callable[[], None],
    force_domains: set[str] | None = None,
) -> None:
    """Push dirty Protocol v1 domain frames serialized per Device, aborting on disconnect."""
    if (
        is_cleaned_up()
        or coord.is_ble_tag
        or coord.is_hibernating
        or not (
            svc := esphome_service(
                coord.hass, coord.esphome_device_id, "latter_push_v1"
            )
        )
    ):
        return
    if coord.is_transport_unavailable():
        return
    rpc_recv = coord.rpc_receiver
    if rpc_recv is not None and rpc_recv.is_reconnect_deferred:
        return

    async with lock:
        if (
            is_cleaned_up()
            or coord.is_hibernating
            or coord.is_transport_unavailable()
        ):
            return
        if force_domains:
            for dom in force_domains:
                packer.bump_domain_rev(dom)
                last_pushed.pop(dom, None)
                if dom == "device_prefs":
                    invalidate_prefs_cache()

        if coord.is_battery_display_off_deferral_active():
            deferred_pairs: list[tuple[str, str]] = [
                (
                    "device_prefs",
                    str(coord.get_device_prefs_payload()[1].get("payload") or ""),
                )
            ]
            if coord.alert_id > coord.last_pushed_alert_id:
                deferred_pairs.append(
                    (
                        "area_context",
                        str(coord.get_area_context_payload()[1].get("payload") or ""),
                    )
                )
            await async_push_domain_pairs(
                coord, svc, tuple(deferred_pairs), last_pushed
            )
            return

        if not await async_push_domain_pairs(
            coord, svc, collect_priority_domain_pairs(coord), last_pushed
        ):
            return

        _, shortcuts_frames = coord.get_shortcuts_payload()
        if not await async_push_shortcuts_frames(
            coord, svc, shortcuts_frames, last_pushed
        ):
            return
        await async_push_domain_pairs(
            coord, svc, collect_feed_domain_pairs(coord), last_pushed
        )


async def async_push_calendar_window(
    coord: LatterCoordinator,
    *,
    lock: asyncio.Lock,
    is_cleaned_up: Callable[[], bool],
    req_id: int = 0,
    start_date_raw: str = "",
    end_date_raw: str = "",
    days: int = 30,
    prefetched_events: Sequence[Mapping[str, Any]] | None = None,
) -> None:
    """Fetch a bounded date window of calendar events and push chunks to `latter_set_calendar_view`."""
    if (
        is_cleaned_up()
        or coord.is_ble_tag
        or coord.is_hibernating
        or coord.is_transport_unavailable()
    ):
        return
    today = dt_util.now().date()
    start_d = dt_util.parse_date(start_date_raw) if start_date_raw else None
    end_d = dt_util.parse_date(end_date_raw) if end_date_raw else None
    if start_d is None:
        start_d = today - timedelta(days=35)
    if end_d is None or end_d < start_d:
        end_d = today + timedelta(days=max(62, int(days or 30) + 7))
        if end_d < start_d:
            end_d = start_d + timedelta(days=62)
    if (end_d - start_d).days > 180:
        end_d = start_d + timedelta(days=180)
    coord.last_cal_window = (start_d, end_d)

    esphome_action = esphome_service(
        coord.hass, coord.esphome_device_id, "latter_set_calendar_view"
    )
    if esphome_action is None:
        return
    push_seq = coord.next_cal_view_push_seq()
    window_events: Sequence[Mapping[str, Any]] = (
        prefetched_events
        if prefetched_events is not None
        else await async_fetch_calendar_window(
            coord.hass, coord.calendar_entities, start_d, end_d
        )
    )
    if push_seq != coord.cal_view_push_seq or is_cleaned_up():
        return
    chunks = pack_calendar_window_chunks(
        window_events,
        start_d.isoformat(),
        end_d.isoformat(),
        req_id=req_id,
        push_seq=push_seq,
    )
    async with lock:
        for chunk in chunks:
            if (
                push_seq != coord.cal_view_push_seq
                or is_cleaned_up()
                or coord.is_hibernating
                or coord.is_transport_unavailable()
            ):
                break
            try:
                await coord.hass.services.async_call(
                    "esphome", esphome_action, chunk, blocking=True
                )
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("esphome.%s failed: %s", esphome_action, err)
                break
