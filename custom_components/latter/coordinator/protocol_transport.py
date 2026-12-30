"""Protocol v1 payload packing, dirty-domain push transport, beacon UUID, and calendar window pushes."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import timedelta
import json
import logging
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from ..feeds import async_fetch_calendar_window
from ..hub_registry import resolve_entity_display_name
from ..identity import esphome_service
from ..mdi_pack import resolve_non_core_icon_bytecodes
from ..protocol_codec import (
    DomainPayloadPacker,
    build_device_prefs_map,
    pack_calendar_window_chunks,
    pack_device_prefs_fields,
    pack_weather_forecast_fields,
)
from ..protocol_shortcuts import (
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


_MAX_PREFS_PATCH_KEYS: Final = 12


def collect_priority_chunked_domains(
    coord: LatterCoordinator,
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Collect chunked catalog Protocol v1 domains (pushed strictly before live counterparts)."""
    return (
        (
            "home_hub_catalog",
            tuple(coord.get_home_hub_catalog_payload()[1].get("frames") or ()),
        ),
        (
            "cameras_catalog",
            tuple(coord.get_cameras_catalog_payload()[1].get("frames") or ()),
        ),
        (
            "remote_catalog",
            tuple(coord.get_remote_catalog_payload()[1].get("frames") or ()),
        ),
    )


def collect_priority_domain_pairs(
    coord: LatterCoordinator,
) -> tuple[tuple[str, str], ...]:
    """Collect priority single-frame Protocol v1 domain payloads (after catalogs)."""
    return (
        (
            "area_telemetry",
            str(coord.get_area_telemetry_payload()[1].get("payload") or ""),
        ),
        (
            "device_media_urls",
            str(coord.get_device_media_urls_payload()[1].get("payload") or ""),
        ),
        (
            "device_runtime_config",
            str(coord.get_device_runtime_config_payload()[1].get("payload") or ""),
        ),
        (
            "home_hub_live",
            str(coord.get_home_hub_live_payload()[1].get("payload") or ""),
        ),
        (
            "cameras_live",
            str(coord.get_cameras_live_payload()[1].get("payload") or ""),
        ),
        (
            "remote_live",
            str(coord.get_remote_live_payload()[1].get("payload") or ""),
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


async def async_push_device_prefs_or_patch(
    coord: LatterCoordinator,
    svc: str,
    packer: DomainPayloadPacker,
    last_pushed: dict[str, str],
    *,
    force_full: bool = False,
) -> bool:
    """Push either a full `device_prefs` snapshot or a compact `device_prefs_patch` delta."""
    if coord.is_transport_unavailable():
        return False

    eff_seq = max(1, coord.prefs_seq)
    ack_pair = coord.get_prefs_ack_pair()
    cur_map = build_device_prefs_map(
        coord.live_subentry_data(),
        native_ble_tracking=coord.native_ble_tracking_enabled,
        custom_color_hex=coord.device_custom_color,
        supports_hw_jpeg=coord.supports_hw_jpeg,
        do_not_disturb=coord.do_not_disturb,
    )
    prev_map = coord.last_sent_prefs_map
    prev_epoch = coord.last_sent_prefs_epoch
    prev_ack = coord.last_sent_prefs_ack
    prev_seq = coord.last_sent_prefs_seq

    can_patch = (
        not force_full
        and "device_prefs" in last_pushed
        and prev_map is not None
        and prev_epoch == packer.epoch
    )
    if can_patch and prev_map is not None:
        diff = {k: v for k, v in cur_map.items() if prev_map.get(k) != v}
        if not diff and ack_pair == prev_ack and eff_seq == prev_seq:
            return True
        if len(diff) <= _MAX_PREFS_PATCH_KEYS:
            _, patch_payload = packer.pack_device_prefs_patch(
                eff_seq, ack_pair[0], ack_pair[1], diff
            )
            try:
                await coord.hass.services.async_call(
                    "esphome",
                    svc,
                    {"domain": "device_prefs_patch", "payload": patch_payload},
                    blocking=True,
                )
                coord.record_sent_prefs_state(cur_map, packer.epoch, ack_pair, eff_seq)
                last_pushed["device_prefs_patch"] = patch_payload
                return True
            except Exception as err:  # noqa: BLE001
                coord.clear_sent_prefs_state()
                last_pushed.pop("device_prefs", None)
                last_pushed.pop("device_prefs_patch", None)
                _LOGGER.debug("esphome.%s (device_prefs_patch) failed: %s", svc, err)
                return not coord.is_transport_unavailable()

    # Full snapshot path (boot, reconnect, epoch change, forced resync, or > 12 changed keys)
    full_payload = str(coord.get_device_prefs_payload()[1].get("payload") or "")
    if not full_payload:
        return True
    if not force_full and last_pushed.get("device_prefs") == full_payload:
        coord.record_sent_prefs_state(cur_map, packer.epoch, ack_pair, eff_seq)
        return True
    try:
        await coord.hass.services.async_call(
            "esphome",
            svc,
            {"domain": "device_prefs", "payload": full_payload},
            blocking=True,
        )
        last_pushed["device_prefs"] = full_payload
        coord.record_sent_prefs_state(cur_map, packer.epoch, ack_pair, eff_seq)
        return True
    except Exception as err:  # noqa: BLE001
        coord.clear_sent_prefs_state()
        last_pushed.pop("device_prefs", None)
        _LOGGER.debug("esphome.%s (device_prefs) failed: %s", svc, err)
        return not coord.is_transport_unavailable()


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
        except Exception as err:  # noqa: BLE001
            last_pushed.pop(dom, None)
            _LOGGER.debug("esphome.%s (%s) failed: %s", svc, dom, err)
            if coord.is_transport_unavailable():
                return False
    return True


async def async_push_chunked_domain_frames(
    coord: LatterCoordinator,
    svc: str,
    domain: str,
    frames: tuple[str, ...],
    last_pushed: dict[str, str],
) -> bool:
    """Push chunked Protocol v1 frames for `domain` to `esphome.<svc>`, aborting on disconnect."""
    sig = "\n".join(frames)
    if not frames or last_pushed.get(domain) == sig:
        return True
    try:
        for frame in frames:
            if coord.is_transport_unavailable():
                return False
            await coord.hass.services.async_call(
                "esphome",
                svc,
                {"domain": domain, "payload": frame},
                blocking=True,
            )
        last_pushed[domain] = sig
    except Exception as err:  # noqa: BLE001
        last_pushed.pop(domain, None)
        _LOGGER.debug("esphome.%s (%s) failed: %s", svc, domain, err)
        return False
    return True


def _collect_dirty_proto_icon_slugs(
    priority_pairs: Sequence[tuple[str, str]],
    shortcuts_frames: Sequence[str],
) -> list[str]:
    """Collect `mdi:*` slugs referenced by `area_telemetry` and `shortcuts` wire frames."""
    slugs: list[str] = []
    for dom, payload in priority_pairs:
        if dom != "area_telemetry" or not payload:
            continue
        try:
            data = json.loads(payload).get("d")
        except ValueError:
            continue
        if isinstance(data, Mapping) and (icon := str(data.get("area_icon") or "").strip()):
            slugs.append(icon)
    for frame in shortcuts_frames:
        if not frame:
            continue
        try:
            data = json.loads(frame).get("d")
        except ValueError:
            continue
        if not isinstance(data, Mapping):
            continue
        for key in ("dock_items", "pinned_items"):
            items = data.get(key)
            if not isinstance(items, list):
                continue
            slugs.extend(
                icon
                for rec in items
                if isinstance(rec, Mapping) and (icon := str(rec.get("i") or "").strip())
            )
    return slugs


async def async_push_non_core_icons(
    coord: LatterCoordinator,
    slugs: Iterable[str],
    *,
    svc: str | None = None,
    packer: DomainPayloadPacker | None = None,
) -> bool:
    """Push uncached non-core MDI bytecodes to `esphome.<svc>` (`domain='icon_pack'`)."""
    if (
        coord.is_ble_tag
        or coord.is_hibernating
        or coord.is_transport_unavailable()
        or not coord.supports_icon_cache
    ):
        return True
    icon_map = resolve_non_core_icon_bytecodes(
        slugs, already_pushed=coord.pushed_icon_hashes
    )
    if not icon_map:
        return True
    eff_svc = svc or esphome_service(
        coord.hass, coord.esphome_device_id, "latter_push_v1"
    )
    if not eff_svc:
        return False
    eff_packer = packer if packer is not None else DomainPayloadPacker()
    _, frames = eff_packer.pack_icon_pack(icon_map)
    for frame in frames:
        if coord.is_transport_unavailable():
            return False
        try:
            await coord.hass.services.async_call(
                "esphome",
                eff_svc,
                {"domain": "icon_pack", "payload": frame},
                blocking=True,
            )
            data = json.loads(frame).get("d")
            icons_obj = data.get("icons") if isinstance(data, Mapping) else None
            if isinstance(icons_obj, Mapping):
                for hex_h in icons_obj:
                    coord.pushed_icon_hashes.add(int(hex_h, 16))
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("esphome.%s (icon_pack) failed: %s", eff_svc, err)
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
        force_full_prefs = False
        if force_domains:
            for dom in force_domains:
                packer.bump_domain_rev(dom)
                last_pushed.pop(dom, None)
                if dom in ("device_prefs", "device_prefs_patch"):
                    force_full_prefs = True
                    coord.clear_sent_prefs_state()
                    invalidate_prefs_cache()

        if coord.is_battery_display_off_deferral_active():
            await async_push_device_prefs_or_patch(
                coord, svc, packer, last_pushed, force_full=force_full_prefs
            )
            return

        if not await async_push_device_prefs_or_patch(
            coord, svc, packer, last_pushed, force_full=force_full_prefs
        ):
            return

        # Push chunked catalog domains strictly BEFORE their paired *_live domains
        for cat_dom, cat_frames in collect_priority_chunked_domains(coord):
            if not await async_push_chunked_domain_frames(
                coord, svc, cat_dom, cat_frames, last_pushed
            ):
                return

        priority_pairs = collect_priority_domain_pairs(coord)
        _, shortcuts_frames = coord.get_shortcuts_payload()
        icon_slugs = _collect_dirty_proto_icon_slugs(priority_pairs, shortcuts_frames)
        if icon_slugs and not await async_push_non_core_icons(
            coord, icon_slugs, svc=svc, packer=packer
        ):
            return

        if not await async_push_domain_pairs(
            coord, svc, priority_pairs, last_pushed
        ):
            return

        if not await async_push_chunked_domain_frames(
            coord, svc, "shortcuts", shortcuts_frames, last_pushed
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
