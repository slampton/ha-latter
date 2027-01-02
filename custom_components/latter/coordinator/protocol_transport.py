"""Protocol v1 payload packing, dirty-domain push transport, reconnects, signed URLs, and device commands."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta
import ipaddress
import logging
import time
from typing import TYPE_CHECKING, Any, Final

from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from ..const import (
    CONF_BLE_BEACON_ENABLED,
    CONF_THEME_COLOR_HEX,
    DOMAIN,
    MIN_PROTOCOL_REV,
)
from ..feeds import async_fetch_calendar_window
from ..http.signing import UrlSigner
from ..hub_registry import resolve_entity_display_name
from ..identity import (
    esphome_config_entry_for_device,
    esphome_service,
    resolve_esphome_noise_psk,
)
from ..intercom.call_hub import peek_call_hub
from ..mdi_pack import (
    get_mdi_catalog,
    mdi_icon_hash,
    resolve_non_core_icon_bytecodes,
    warm_mdi_catalog,
)
from ..media.playback import enforce_local_speaker_if_remote_idle
from ..presence.ble_registry import coerce_uint16, normalize_uuid_hex
from ..protocol_codec import (
    DomainPayloadPacker,
    bind_proto_truncation_tracker,
    build_device_prefs_map,
    pack_calendar_window_chunks,
    pack_device_prefs_fields,
    pack_weather_forecast_fields,
    record_proto_truncation,
)
from ..protocol_policy import derive_pin_session_key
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
from ..site_runtime import get_site_runtime
from .timer_sync import async_cancel_all_bound_timers

if TYPE_CHECKING:
    from .core import LatterCoordinator

_LOGGER = logging.getLogger(__name__)
_MAX_PREFS_PATCH_KEYS: Final = 12
_FIRMWARE_ICON_CACHE_MAX_SLOTS: Final = 64
_FIRMWARE_ICON_CACHE_MAX_BYTES: Final = 24576


def esphome_runtime_entry_data(
    hass: HomeAssistant, esphome_device_id: str | None
) -> tuple[bool | None, Any]:
    """Return `(available, runtime_data)` from the bound ESPHome `ConfigEntry`, or `(None, None)`."""
    if not esphome_device_id:
        return None, None
    ce = esphome_config_entry_for_device(hass, esphome_device_id)
    rt = getattr(ce, "runtime_data", None) if ce is not None else None
    avail = getattr(rt, "available", None) if rt is not None else None
    if isinstance(avail, bool):
        return avail, rt
    return None, None


def _clean_ipv4_literal(raw: object) -> str | None:
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        addr = ipaddress.IPv4Address(text)
    except ValueError:
        return None
    if addr.is_loopback or addr.is_unspecified or addr.is_multicast:
        return None
    return str(addr)


def resolve_shortcut_wire_items(
    hass: HomeAssistant,
    items: list[dict[str, Any]],
    *,
    max_len: int,
) -> list[dict[str, Any]]:
    """Resolve live HA entity states, labels, and MDI icons for shortcut wire items."""
    if len(items) > max_len:
        record_proto_truncation("shortcuts.items", len(items) - max_len)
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
                str(st.attributes.get("device_class") or "")
                if st is not None
                else ""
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


def build_shortcuts_payload_with_icons(
    coord: LatterCoordinator,
    packer: DomainPayloadPacker,
) -> tuple[tuple[int, tuple[str, ...]], tuple[str, ...]]:
    """Build and pack the Protocol v1 `shortcuts` domain frames alongside extracted icon slugs."""
    dock_wire = resolve_shortcut_wire_items(
        coord.hass, coord.cfg.dock_items, max_len=MAX_DOCK_ITEMS
    )
    pinned_wire = resolve_shortcut_wire_items(
        coord.hass, coord.cfg.pinned_items, max_len=MAX_PINNED_ITEMS
    )
    dock_recs = shortcut_records(dock_wire, max_records=MAX_DOCK_ITEMS)
    pinned_recs = shortcut_records(pinned_wire, max_records=MAX_PINNED_ITEMS)
    title_recs = pinned_page_title_records(coord.cfg.pinned_page_titles)
    icon_slugs = tuple(
        icon
        for recs in (dock_recs, pinned_recs)
        for rec in recs
        if (icon := str(rec.get("i") or "").strip())
    )
    return (
        packer.pack_shortcuts(
            dock_recs, pinned_recs, pinned_page_titles=title_recs
        ),
        icon_slugs,
    )


def build_device_prefs_payload(
    coord: LatterCoordinator,
    *,
    raw_subentry_data: Mapping[str, Any],
    acked_boot_id: int,
    acked_client_seq: int,
) -> tuple[int, dict[str, Any]]:
    """Build and pack the Protocol v1 `device_prefs` domain payload."""
    eff_seq = max(1, coord.prefs.prefs_seq)
    eff_cfg = {
        **raw_subentry_data,
        CONF_BLE_BEACON_ENABLED: coord.presence.native_ble_tracking_enabled,
        CONF_THEME_COLOR_HEX: coord.cfg.device_custom_color,
    }
    fields = pack_device_prefs_fields(
        eff_seq,
        eff_cfg,
        supports_hw_jpeg=coord.supports_hw_jpeg,
        do_not_disturb=coord.prefs.do_not_disturb,
        acked_boot_id=acked_boot_id,
        acked_client_seq=acked_client_seq,
    )
    cur_rev, packed = coord.transport.pack_domain_payload("device_prefs", *fields)
    return (
        eff_seq,
        {
            "prefs_seq": eff_seq,
            "device_group": coord.device_group,
            "wake_word_mode": coord.get_device_pref("wake_word_mode"),
            "alert_volume": coord.get_device_pref("alert_volume"),
            "ble_beacon_enabled": coord.presence.native_ble_tracking_enabled,
            "rev": cur_rev,
            "payload": packed,
        },
    )


def repack_cached_weather_domain(coord: LatterCoordinator) -> None:
    """Re-pack cached weather attributes into a fresh Protocol v1 `weather_forecast` frame."""
    wa = coord.domain_cache.weather_attributes
    if not wa or "condition" not in wa:
        return
    wa["rev"], wa["payload"] = coord.transport.pack_domain_payload(
        "weather_forecast",
        *pack_weather_forecast_fields(
            wa.get("condition"),
            wa.get("temperature"),
            wa.get("humidity"),
            wa.get("wind_speed"),
            wa.get("wind_bearing"),
            wa.get("high"),
            wa.get("low"),
            coord.domain_cache.forecast_records,
            wa.get("sun_state"),
            wa.get("sun_elevation"),
            wa.get("sun_azimuth"),
            wa.get("sun_next_rising"),
            wa.get("sun_next_setting"),
            wa.get("moon_phase"),
            wa.get("temp_unit", ""),
        ),
    )


def collect_priority_chunked_domains(
    coord: LatterCoordinator,
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Collect chunked catalog Protocol v1 domains (pushed strictly before live counterparts)."""
    cache = coord.domain_cache
    return (
        (
            "home_hub_catalog",
            tuple(cache.get_home_hub_catalog_payload()[1].get("frames") or ()),
        ),
        (
            "cameras_catalog",
            tuple(cache.get_cameras_catalog_payload()[1].get("frames") or ()),
        ),
        (
            "remote_catalog",
            tuple(cache.get_remote_catalog_payload()[1].get("frames") or ()),
        ),
    )


def collect_priority_domain_pairs(
    coord: LatterCoordinator,
) -> tuple[tuple[str, str], ...]:
    """Collect priority single-frame Protocol v1 domain payloads (after catalogs)."""
    cache = coord.domain_cache
    return (
        (
            "area_telemetry",
            str(cache.get_area_telemetry_payload()[1].get("payload") or ""),
        ),
        (
            "device_media_urls",
            str(cache.get_device_media_urls_payload()[1].get("payload") or ""),
        ),
        (
            "device_runtime_config",
            str(cache.get_device_runtime_config_payload()[1].get("payload") or ""),
        ),
        (
            "home_hub_live",
            str(cache.get_home_hub_live_payload()[1].get("payload") or ""),
        ),
        (
            "intercom_call",
            str(cache.get_intercom_call_payload()[1].get("payload") or ""),
        ),
        (
            "intercom_peers",
            str(cache.get_intercom_peers_payload()[1].get("payload") or ""),
        ),
        (
            "remote_live",
            str(cache.get_remote_live_payload()[1].get("payload") or ""),
        ),
    )


def collect_feed_domain_pairs(
    coord: LatterCoordinator,
) -> tuple[tuple[str, str], ...]:
    """Collect secondary telemetry/feed Protocol v1 domain payloads."""
    cache = coord.domain_cache
    return (
        ("weather_forecast", str(cache.weather_attributes.get("payload") or "")),
        (
            "calendar_agenda",
            str(cache.get_calendar_agenda_payload()[1].get("payload") or ""),
        ),
        (
            "active_media",
            str(cache.get_active_media_payload()[1].get("payload") or ""),
        ),
    )


def _collect_cached_persistent_icon_slugs(coord: LatterCoordinator) -> list[str]:
    """Collect persistent `mdi:*` slugs cached on `DomainCacheStore` (zero JSON re-parsing)."""
    cache = coord.domain_cache
    slugs: list[str] = []
    if cache.area_icon_slug:
        slugs.append(cache.area_icon_slug)
    if cache.shortcuts_icon_slugs:
        slugs.extend(cache.shortcuts_icon_slugs)
    return slugs


async def async_push_domain_pairs(
    coord: LatterCoordinator,
    svc: str,
    pairs: tuple[tuple[str, str], ...],
    last_pushed: dict[str, str],
) -> bool:
    """Push dirty `(domain, payload)` frames to `esphome.<svc>`, aborting on disconnect."""
    for dom, payload in pairs:
        if coord.transport.is_transport_unavailable():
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
            if coord.transport.is_transport_unavailable():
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
            if coord.transport.is_transport_unavailable():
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


class CoordinatorTransport:
    """Owns Protocol v1 packing, push serialization, reconnects, HKDF PIN keys, and URL signing."""

    def __init__(
        self,
        coord: LatterCoordinator,
        secret_bytes: bytes,
        *,
        rpc_receiver_factory: Callable[[HomeAssistant, Any], Any] | None = None,
    ) -> None:
        """Initialize transport, packer, URL signer, and RPC receiver for `coord`."""
        self._coord = coord
        self.packer = DomainPayloadPacker()
        self.url_signer = UrlSigner(coord.hass, coord.subentry_id, secret_bytes)
        self.proto_push_lock = asyncio.Lock()
        self.slots_push_lock = asyncio.Lock()
        self.lyrics_push_lock = asyncio.Lock()
        self.cal_view_push_lock = asyncio.Lock()
        self.slots_push_seq: int = 0
        self.lyrics_push_seq: int = 0
        self.cal_view_push_seq: int = 0
        self.last_pushed_proto: dict[str, str] = {}
        self.pushed_icon_hashes: OrderedDict[int, int] = OrderedDict()
        self._ephemeral_icon_bytes: OrderedDict[int, int] = OrderedDict()
        self.last_pushed_beacon_uuid: tuple[str, str, int, int] | None = None
        self._ota_quarantine_active: bool = False
        self.last_pushed_area_slots_sig: tuple[Any, ...] | None = None
        self.deferred_area_slots_dirty: bool = False
        self.pin_key_id: str = ""
        self.pin_key_bytes: bytes = b""
        self.pin_last_nonce: int = 0
        self._persisted_pin_key_id: str = ""
        self._persisted_pin_last_nonce: int = 0
        self.entered_hibernate: bool = False
        self.transport_reconnect_sync_mono: float = 0.0
        self.last_reconnect_snapshot: tuple[str | None, str] | None = None
        self._unsub_reconnect_post_delay: Callable[[], None] | None = None
        self.last_cal_window: tuple[date, date] | None = None

        self._rpc_receiver_factory = rpc_receiver_factory
        self.rpc_receiver: Any = None

    @property
    def epoch(self) -> int:
        return self.packer.epoch

    @property
    def is_hibernating(self) -> bool:
        return self.entered_hibernate

    @property
    def is_ota_quarantined(self) -> bool:
        """Return True while OTA-Safe Quarantine is engaged for outdated firmware."""
        return self._ota_quarantine_active

    def check_ota_quarantine(self, action: str = "latter_push_v1") -> bool:
        """Return True (logging once per quarantine transition) when outdated firmware must be quarantined."""
        if bool(getattr(self._coord, "is_ble_tag", False)):
            return False
        was_quarantined = bool(getattr(self, "_ota_quarantine_active", False))
        if bool(getattr(self._coord, "firmware_outdated", False)):
            if not was_quarantined:
                self._ota_quarantine_active = True
                _LOGGER.warning(
                    "OTA-Safe Quarantine active for '%s' (protocol_rev=%s < min_protocol_rev=%d); "
                    "suppressing %s while keeping OTA update, ping, and factory reset active",
                    getattr(self._coord, "device_slug", ""),
                    getattr(self._coord, "firmware_protocol_rev", 0),
                    MIN_PROTOCOL_REV,
                    action,
                )
            return True
        if was_quarantined:
            self._ota_quarantine_active = False
            _LOGGER.info(
                "OTA-Safe Quarantine cleared for '%s' (protocol_rev=%s >= min_protocol_rev=%d)",
                getattr(self._coord, "device_slug", ""),
                getattr(self._coord, "firmware_protocol_rev", 0),
                MIN_PROTOCOL_REV,
            )
        return False

    @callback
    def attach_rpc_receiver(self, receiver: Any) -> None:
        """Attach an explicit `LatterRpcReceiver` instance."""
        self.rpc_receiver = receiver

    @callback
    def ensure_rpc_receiver(self) -> None:
        """Lazily instantiate the RPC receiver from constructor DI if not attached."""
        if self.rpc_receiver is not None:
            return
        if self._rpc_receiver_factory is not None:
            self.rpc_receiver = self._rpc_receiver_factory(
                self._coord.hass, self._coord
            )

    def next_slots_push_seq(self) -> int:
        self.slots_push_seq += 1
        return self.slots_push_seq

    def next_lyrics_push_seq(self) -> int:
        self.lyrics_push_seq += 1
        return self.lyrics_push_seq

    def next_cal_view_push_seq(self) -> int:
        self.cal_view_push_seq += 1
        return self.cal_view_push_seq

    def pack_domain_payload(self, domain: str, *fields: Any) -> tuple[int, str]:
        """Pack a Protocol v1 domain payload and advance its domain revision."""
        return self.packer.pack(domain, *fields)

    def pack_home_hub_catalog_frames(
        self,
        alarms_meta: Sequence[Mapping[str, Any]],
        thermostats_meta: Sequence[Mapping[str, Any]],
        locks_meta: Sequence[Mapping[str, Any]],
        garages_meta: Sequence[Mapping[str, Any]],
        vacuums_meta: Sequence[Mapping[str, Any]],
        broadcast_phrases: Sequence[str] | None = None,
    ) -> tuple[int, tuple[str, ...]]:
        """Pack chunked `home_hub_catalog` frames."""
        return self.packer.pack_home_hub_catalog(
            alarms_meta,
            thermostats_meta,
            locks_meta,
            garages_meta,
            vacuums_meta,
            broadcast_phrases,
        )

    def pack_cameras_catalog_frames(
        self,
        camera_snapshot_url: str,
        camera_stream_url: str,
        cameras_summary: Sequence[Mapping[str, Any]],
        doorbell_reply_phrases: Sequence[str] | None = None,
        screensaver_cameras: Mapping[str, Any] | None = None,
        *,
        camera_grid_url: str = "",
    ) -> tuple[int, tuple[str, ...]]:
        """Pack chunked `cameras_catalog` frames."""
        return self.packer.pack_cameras_catalog(
            camera_snapshot_url,
            camera_stream_url,
            cameras_summary,
            doorbell_reply_phrases,
            screensaver_cameras,
            camera_grid_url=camera_grid_url,
        )

    def pack_remote_catalog_frames(
        self,
        slots_meta: Sequence[Mapping[str, Any]],
    ) -> tuple[int, tuple[str, ...]]:
        """Pack chunked `remote_catalog` frames."""
        return self.packer.pack_remote_catalog(slots_meta)

    @callback
    def clear_last_pushed_beacon_uuid(self) -> None:
        self.last_pushed_beacon_uuid = None

    @callback
    def clear_last_pushed_area_slots_sig(self) -> None:
        self.last_pushed_area_slots_sig = None

    @callback
    def clear_last_pushed_proto(self) -> None:
        """Clear last-pushed Protocol v1 domain digest cache."""
        self.last_pushed_proto.clear()
        self.pushed_icon_hashes.clear()
        self._ephemeral_icon_bytes.clear()
        self._coord.prefs.clear_sent_prefs_state()

    @callback
    def take_reconnect_sync_mono(self) -> float:
        prev = self.transport_reconnect_sync_mono
        self.transport_reconnect_sync_mono = 0.0
        return prev

    @callback
    def update_hmac_secret(self, new_secret: bytes) -> None:
        self.url_signer = UrlSigner(
            self._coord.hass, self._coord.subentry_id, new_secret
        )
        self._coord.media.last_art_proxy_url = ""

    def sign_payload_resource(self, resource: str) -> str:
        return self.url_signer.sign_payload_resource(resource)

    def sign_on_demand_resource(self, resource: str) -> str:
        return self.url_signer.sign_on_demand_resource(resource)

    def verify_resource(self, resource: str, sig: str | None = None) -> bool:
        return self.url_signer.verify_resource(resource, sig)

    def resolve_device_ip(self) -> str | None:
        """Return the Device's observed IPv4 address from telemetry, IP sensor, or bound ESPHome entry."""
        if self._coord.is_ble_tag:
            return None
        telem = self._coord.prefs.device_telemetry
        raw_link = telem.get("link")
        if isinstance(raw_link, Mapping):
            for k in ("wifi_ip", "ip"):
                if ip_lit := _clean_ipv4_literal(raw_link.get(k)):
                    return ip_lit
        for k in ("wifi_ip", "ip"):
            if ip_lit := _clean_ipv4_literal(telem.get(k)):
                return ip_lit
        ip_st = self._coord.device_state("sensor", "_ip_address")
        if ip_st is not None and (ip_lit := _clean_ipv4_literal(ip_st.state)):
            return ip_lit
        if self._coord.esphome_device_id:
            ce = esphome_config_entry_for_device(
                self._coord.hass, self._coord.esphome_device_id
            )
            ce_data = getattr(ce, "data", None) if ce is not None else None
            if isinstance(ce_data, Mapping) and (
                ip_lit := _clean_ipv4_literal(ce_data.get("host"))
            ):
                return ip_lit
        return None

    def get_lan_base_url(self) -> str:
        return self.url_signer.get_lan_base_url(
            device_ip=self.resolve_device_ip()
        )

    def build_camera_snapshot_url(
        self, camera_entity_id: str | None = None, cache_bust: str = ""
    ) -> str:
        width, height = self._coord.wallpaper_dimensions
        return self.url_signer.build_camera_snapshot_url(
            self._coord.device_slug,
            (camera_entity_id or self._coord.cfg.camera_entity or "").strip(),
            width,
            height,
            self._coord.display_shape,
            cache_bust=cache_bust,
            device_ip=self.resolve_device_ip(),
        )

    def build_camera_allowlist_snapshot_url(
        self, camera_entity_id: str | None = None, cache_bust: str = ""
    ) -> str:
        width, height = self._coord.wallpaper_dimensions
        return self.url_signer.build_camera_allowlist_snapshot_url(
            self._coord.device_slug,
            self._coord.cfg.visible_camera_entities,
            (camera_entity_id or self._coord.cfg.camera_entity or "").strip(),
            width,
            height,
            self._coord.display_shape,
            cache_bust=cache_bust,
            device_ip=self.resolve_device_ip(),
        )

    def build_camera_stream_url(self) -> str:
        max_w, max_h = self._coord.video_max_dims
        return self.url_signer.build_camera_stream_url(
            self._coord.device_slug,
            self._coord.cfg.visible_camera_entities,
            max_w,
            max_h,
            self._coord.video_max_fps,
            device_ip=self.resolve_device_ip(),
        )

    def build_camera_grid_url(self) -> str:
        max_w, max_h = self._coord.video_max_dims
        grid_fps = min(self._coord.video_max_fps, self._coord.video_grid_fps)
        return self.url_signer.build_camera_grid_url(
            self._coord.device_slug,
            self._coord.cfg.visible_camera_entities,
            max_w,
            max_h,
            grid_fps,
            device_ip=self.resolve_device_ip(),
        )

    def build_intercom_ws_url(self, call_id: str) -> str:
        return self.url_signer.build_intercom_ws_url(
            self._coord.device_slug,
            call_id,
            device_ip=self.resolve_device_ip(),
        )

    def build_intercom_doorbell_tx_url(self, call_id: str) -> str:
        return self.url_signer.build_intercom_doorbell_tx_url(
            call_id,
            device_ip=self.resolve_device_ip(),
        )

    def build_proxy_art_url(self, cache_bust: str) -> str:
        width, height = self._coord.art_dimensions
        return self.url_signer.build_proxy_art_url(
            self._coord.device_slug,
            width,
            height,
            self._coord.display_shape,
            cache_bust,
            device_ip=self.resolve_device_ip(),
        )

    def _esphome_runtime_available(self) -> bool | None:
        rt_avail, _rt = esphome_runtime_entry_data(
            self._coord.hass, self._coord.esphome_device_id
        )
        return rt_avail

    def is_transport_unavailable(self) -> bool:
        """Return True when the bound ESPHome API transport reports unavailable."""
        if self.rpc_receiver is not None and hasattr(
            self.rpc_receiver, "is_device_unavailable"
        ):
            return bool(self.rpc_receiver.is_device_unavailable())
        rt_avail = self._esphome_runtime_available()
        if rt_avail is not None:
            return not rt_avail
        return bool(self._coord.esphome_device_id)

    def is_device_online(self) -> bool:
        """Return True when the bound ESPHome Device has an active connection in Home Assistant."""
        if self._coord.is_ble_tag or self.is_transport_unavailable():
            return False
        rt_avail = self._esphome_runtime_available()
        if rt_avail is not None:
            return rt_avail and not self.entered_hibernate
        return not self.entered_hibernate and (
            self._coord.prefs.has_device_telemetry
            or bool(self._coord.runtime.last_boot_id)
        )

    @property
    def is_online(self) -> bool:
        """Single canonical online predicate across ESPHome Devices and BLE Tags."""
        if self._coord.is_ble_tag:
            return not self._coord.presence.is_device_away()
        return self.is_device_online()

    @property
    def radio_connected(self) -> bool:
        """Return True when the bound ESPHome Device has an active online API connection and is not hibernating."""
        return (
            not self._coord.is_ble_tag
            and not self.entered_hibernate
            and self.is_device_online()
        )

    @callback
    def restore_persisted_pin_nonce(self, key_id: str, last_nonce: int) -> None:
        """Seed persisted `(pin_key_id, pin_last_nonce)` before `refresh_pin_session_key()`."""
        clean_id = str(key_id or "").strip()
        clean_nonce = max(0, int(last_nonce or 0))
        self._persisted_pin_key_id = clean_id
        self._persisted_pin_last_nonce = clean_nonce
        if clean_id and clean_id == self.pin_key_id and clean_nonce > self.pin_last_nonce:
            self.pin_last_nonce = clean_nonce

    @callback
    def refresh_pin_session_key(self) -> bool:
        """Derive per-boot HMAC PIN session key in RAM from ESPHome Noise PSK + `last_boot_id`."""
        if self._coord.is_ble_tag or self._coord.is_cleaned_up:
            self.pin_key_id = ""
            self.pin_key_bytes = b""
            return False
        boot_id = self._coord.runtime.last_boot_id
        psk = resolve_esphome_noise_psk(
            self._coord.hass, self._coord.esphome_device_id
        )
        if not boot_id or psk is None:
            self.pin_key_id = ""
            self.pin_key_bytes = b""
            return False
        key_id, key_bytes = derive_pin_session_key(psk, boot_id)
        if key_id != self.pin_key_id or key_bytes != self.pin_key_bytes:
            self.pin_key_id = key_id
            self.pin_key_bytes = key_bytes
            if self._persisted_pin_key_id == key_id:
                self.pin_last_nonce = max(0, self._persisted_pin_last_nonce)
            else:
                self.pin_last_nonce = 0
                self._persisted_pin_key_id = ""
                self._persisted_pin_last_nonce = 0
        return True

    @callback
    def record_pin_nonce(self, nonce: int) -> None:
        self.pin_last_nonce = max(self.pin_last_nonce, int(nonce))
        if self.pin_key_id:
            self._persisted_pin_key_id = self.pin_key_id
            self._persisted_pin_last_nonce = self.pin_last_nonce
        sched = getattr(self._coord, "schedule_persist_runtime_state", None)
        if callable(sched):
            try:
                sched(urgent=True)
            except TypeError:
                sched()

    @callback
    def on_transport_disconnected(self) -> None:
        """Handle bound ESPHome transport transitioning to unavailable."""
        self.transport_reconnect_sync_mono = 0.0
        self.last_reconnect_snapshot = None
        self._coord.cancel_notify_debouncer()
        self._coord.presence.replace_area_debounce_unsub(None)
        self._coord.media.cancel_browse_tasks()
        if self._unsub_reconnect_post_delay is not None:
            self._unsub_reconnect_post_delay()
            self._unsub_reconnect_post_delay = None
        hub = peek_call_hub(self._coord.hass, self._coord.site_id)
        if hub is not None:
            if hub.has_active_call(self._coord.subentry_id):
                self._coord.create_background_task(
                    hub.async_handle_device_disconnect(self._coord.subentry_id),
                    f"latter_intercom_disc_{self._coord.device_slug}",
                )
            hub.invalidate_site_peers()
        self._coord.async_update_listeners()

    @callback
    def on_transport_reconnected(self) -> None:
        """Handle bound ESPHome transport recovering without a simultaneous `device_hello`."""
        self.transport_reconnect_sync_mono = time.monotonic()
        self.clear_last_pushed_proto()
        self.clear_last_pushed_beacon_uuid()
        self.clear_last_pushed_area_slots_sig()
        self.refresh_pin_session_key()
        self._coord.domain_cache.force_republish_all()
        if (hub := peek_call_hub(self._coord.hass, self._coord.site_id)) is not None:
            hub.invalidate_site_peers()
        self._coord.async_update_listeners()

    async def async_finish_reconnect_post_delay(self) -> None:
        """Reconcile speaker/BLE area after reconnect grace period."""
        if (
            self._coord.is_cleaned_up
            or self.is_transport_unavailable()
            or self.entered_hibernate
        ):
            return
        prev_snap = self.last_reconnect_snapshot
        self.last_reconnect_snapshot = None
        enforce_local_speaker_if_remote_idle(
            self._coord, "device_reconnect_post_delay"
        )
        pres = self._coord.presence
        bt = pres.ble_tracker
        if (
            pres.ble_auto_switch_enabled
            and bt is not None
            and not bt.awaiting_fresh_wake_lock
            and bt.current_area_id
            and bt.current_area_id != pres.active_area_id
        ):
            pres.set_active_area(
                bt.current_area_id,
                handoff_media=False,
                sync_device_registry=True,
                ble_driven=True,
            )
        cur_snap = (pres.active_area_id, self._coord.media.active_speaker)
        changed = prev_snap is None or cur_snap != prev_snap
        if changed:
            self._coord.async_notify_listeners()
        if pres.on_area_changed_push_slots is not None and (
            changed or self.last_pushed_area_slots_sig is None
        ):
            await pres.on_area_changed_push_slots(self._coord)

    async def async_handle_reconnect(self) -> None:
        """Reset wake BLE state and schedule or immediately execute post-reconnect sync."""
        if self._unsub_reconnect_post_delay is not None:
            self._unsub_reconnect_post_delay()
            self._unsub_reconnect_post_delay = None
        enforce_local_speaker_if_remote_idle(self._coord, "device_reconnect")
        pres = self._coord.presence
        if pres.ble_tracker is not None:
            pres.ble_tracker.reset_for_device_wake()
        self.last_reconnect_snapshot = (
            pres.active_area_id,
            self._coord.media.active_speaker,
        )
        self._coord.async_update_listeners()
        if pres.ble_tracker is None:
            await self.async_finish_reconnect_post_delay()
            return

        @callback
        def _on_post_delay(_now: datetime) -> None:
            self._unsub_reconnect_post_delay = None
            self._coord.create_background_task(
                self.async_finish_reconnect_post_delay(),
                f"latter_reconnect_post_delay_{self._coord.device_slug}",
            )

        self._unsub_reconnect_post_delay = async_call_later(
            self._coord.hass, 1.5, _on_post_delay
        )

    @callback
    def maybe_finish_reconnect_post_delay_early(self) -> bool:
        """Cancel the 1.5s BLE reconnect grace timer and push fresh area/media state immediately."""
        if self._unsub_reconnect_post_delay is None or self._coord.is_cleaned_up:
            return False
        self._unsub_reconnect_post_delay()
        self._unsub_reconnect_post_delay = None
        self._coord.create_background_task(
            self.async_finish_reconnect_post_delay(),
            f"latter_reconnect_post_delay_{self._coord.device_slug}",
        )
        return True

    async def async_flush_deferred_display_off_state(self) -> None:
        """Flush domains and area slots deferred while a battery Device's display was off."""
        if (
            self._coord.is_cleaned_up
            or self._coord.is_ble_tag
            or self.is_transport_unavailable()
            or self._coord.prefs.is_battery_display_off_deferral_active()
        ):
            return
        await self.async_push_dirty_proto_domains()
        if (
            self.deferred_area_slots_dirty
            and self._coord.presence.on_area_changed_push_slots is not None
        ):
            self.deferred_area_slots_dirty = False
            await self._coord.presence.on_area_changed_push_slots(self._coord)

    async def async_push_device_prefs_or_patch(
        self, svc: str, *, force_full: bool = False
    ) -> bool:
        """Push either a full `device_prefs` snapshot or a compact `device_prefs_patch` delta."""
        if self.is_transport_unavailable() or CoordinatorTransport.check_ota_quarantine(
            self, "latter_push_v1"
        ):
            return False

        prefs = self._coord.prefs
        eff_seq = max(1, prefs.prefs_seq)
        ack_pair = prefs.get_prefs_ack_pair()
        eff_cfg = {
            **self._coord.live_subentry_data(),
            CONF_BLE_BEACON_ENABLED: self._coord.presence.native_ble_tracking_enabled,
            CONF_THEME_COLOR_HEX: self._coord.cfg.device_custom_color,
        }
        cur_map = build_device_prefs_map(
            eff_cfg,
            supports_hw_jpeg=self._coord.supports_hw_jpeg,
            do_not_disturb=prefs.do_not_disturb,
        )
        prev_map = prefs.last_sent_prefs_map
        prev_epoch = prefs.last_sent_prefs_epoch
        prev_ack = prefs.last_sent_prefs_ack
        prev_seq = prefs.last_sent_prefs_seq

        can_patch = (
            not force_full
            and "device_prefs" in self.last_pushed_proto
            and prev_map is not None
            and prev_epoch == self.packer.epoch
        )
        if can_patch and prev_map is not None:
            diff = {k: v for k, v in cur_map.items() if prev_map.get(k) != v}
            if not diff and ack_pair == prev_ack and eff_seq == prev_seq:
                return True
            if len(diff) <= _MAX_PREFS_PATCH_KEYS:
                _, patch_payload = self.packer.pack_device_prefs_patch(
                    eff_seq, ack_pair[0], ack_pair[1], diff
                )
                try:
                    await self._coord.hass.services.async_call(
                        "esphome",
                        svc,
                        {"domain": "device_prefs_patch", "payload": patch_payload},
                        blocking=True,
                    )
                    prefs.record_sent_prefs_state(
                        cur_map, self.packer.epoch, ack_pair, eff_seq
                    )
                    self.last_pushed_proto["device_prefs_patch"] = patch_payload
                    return True
                except Exception as err:  # noqa: BLE001
                    prefs.clear_sent_prefs_state()
                    self.last_pushed_proto.pop("device_prefs", None)
                    self.last_pushed_proto.pop("device_prefs_patch", None)
                    _LOGGER.debug(
                        "esphome.%s (device_prefs_patch) failed: %s", svc, err
                    )
                    return not self.is_transport_unavailable()

        full_payload = str(
            self._coord.domain_cache.get_device_prefs_payload()[1].get("payload")
            or ""
        )
        if not full_payload:
            return True
        if (
            not force_full
            and self.last_pushed_proto.get("device_prefs") == full_payload
        ):
            prefs.record_sent_prefs_state(
                cur_map, self.packer.epoch, ack_pair, eff_seq
            )
            return True
        try:
            await self._coord.hass.services.async_call(
                "esphome",
                svc,
                {"domain": "device_prefs", "payload": full_payload},
                blocking=True,
            )
            self.last_pushed_proto["device_prefs"] = full_payload
            prefs.record_sent_prefs_state(
                cur_map, self.packer.epoch, ack_pair, eff_seq
            )
            return True
        except Exception as err:  # noqa: BLE001
            prefs.clear_sent_prefs_state()
            self.last_pushed_proto.pop("device_prefs", None)
            _LOGGER.debug("esphome.%s (device_prefs) failed: %s", svc, err)
            return not self.is_transport_unavailable()

    async def async_push_beacon_uuid(self) -> None:
        """Push the shared Site BLE Beacon UUID and deterministic `(major, minor)` to ESPHome."""
        if (
            self._coord.is_ble_tag
            or self.entered_hibernate
            or self.is_transport_unavailable()
        ):
            return
        svc = esphome_service(
            self._coord.hass,
            self._coord.esphome_device_id,
            "latter_set_beacon_uuid",
        )
        if not svc:
            return
        beacon_uuid = self._coord.presence.ble_beacon_uuid
        major = int(self._coord.presence.ble_beacon_major)
        minor = int(self._coord.presence.ble_beacon_minor)
        uuid_key = (self._coord.runtime.last_boot_id, beacon_uuid, major, minor)
        if self.last_pushed_beacon_uuid == uuid_key:
            return
        hw_beacon = self._coord.hardware_manifest.get("beacon")
        if (
            isinstance(hw_beacon, Mapping)
            and normalize_uuid_hex(str(hw_beacon.get("uuid") or ""))
            == normalize_uuid_hex(beacon_uuid)
            and coerce_uint16(hw_beacon.get("major")) == major
            and coerce_uint16(hw_beacon.get("minor")) == minor
        ):
            self.last_pushed_beacon_uuid = uuid_key
            if self._coord.presence.ble_tracker is not None:
                self._coord.presence.ble_tracker.update_manifest_beacon(
                    dict(hw_beacon)
                )
            return
        try:
            await self._coord.hass.services.async_call(
                "esphome",
                svc,
                {"uuid": beacon_uuid, "major": major, "minor": minor},
                blocking=True,
            )
            self.last_pushed_beacon_uuid = uuid_key
        except Exception as err:  # noqa: BLE001
            self.clear_last_pushed_beacon_uuid()
            _LOGGER.debug("esphome.%s failed: %s", svc, err)

    def _touch_pushed_icon_lru(self, slug_list: list[str]) -> None:
        cache = self.pushed_icon_hashes
        if not isinstance(cache, OrderedDict):
            return
        for raw_slug in slug_list:
            clean = str(raw_slug or "").strip().lower()
            if clean.startswith("mdi:"):
                clean = clean[4:]
            if not clean:
                continue
            for cand in (
                clean,
                clean[:-8] if clean.endswith("-outline") else f"{clean}-outline",
            ):
                h_cand = mdi_icon_hash(cand)
                if h_cand in cache:
                    cache.move_to_end(h_cand)

    @staticmethod
    def _decoded_b64_byte_len(b64_str: str) -> int:
        s = str(b64_str or "").strip()
        if not s:
            return 1
        pad = (1 if s.endswith("=") else 0) + (1 if s.endswith("==") else 0)
        return max(1, (len(s) * 3) // 4 - pad)

    def _get_ephemeral_icon_bytes(self) -> OrderedDict[int, int]:
        eph = getattr(self, "_ephemeral_icon_bytes", None)
        if not isinstance(eph, OrderedDict):
            eph = OrderedDict()
            self._ephemeral_icon_bytes = eph
        return eph

    def _record_pushed_icon_map(
        self, icon_map: Mapping[str, str], *, ephemeral: bool = False
    ) -> None:
        cache = self.pushed_icon_hashes
        eph = CoordinatorTransport._get_ephemeral_icon_bytes(self)
        for hex_h, b64_bc in icon_map.items():
            h_val = int(hex_h, 16)
            bc_len = CoordinatorTransport._decoded_b64_byte_len(b64_bc)
            if not isinstance(cache, OrderedDict):
                if not ephemeral:
                    cache.add(h_val)
                continue
            if ephemeral:
                if h_val not in cache:
                    eph[h_val] = bc_len
                    eph.move_to_end(h_val)
                continue
            eph.pop(h_val, None)
            cache[h_val] = bc_len
            cache.move_to_end(h_val)
            total_bytes = sum(cache.values())
            while (
                len(cache) > _FIRMWARE_ICON_CACHE_MAX_SLOTS
                or total_bytes > _FIRMWARE_ICON_CACHE_MAX_BYTES
            ) and len(cache) > 1:
                _, evicted_len = cache.popitem(last=False)
                total_bytes -= evicted_len

        if isinstance(cache, OrderedDict) and eph:
            combined_slots = len(cache) + len(eph)
            combined_bytes = sum(cache.values()) + sum(eph.values())
            if (
                combined_slots > _FIRMWARE_ICON_CACHE_MAX_SLOTS
                or combined_bytes > _FIRMWARE_ICON_CACHE_MAX_BYTES
            ):
                # Ephemeral browse icons overflowed firmware's shared dynamic cache;
                # clear HA's persistent tracking so shortcuts/area_icon re-verify on next push.
                cache.clear()
                eph.clear()

    async def async_push_non_core_icons(
        self,
        slugs: Iterable[str],
        *,
        svc: str | None = None,
        ephemeral: bool = False,
    ) -> bool:
        """Push uncached non-core MDI bytecodes to `esphome.<svc>` (`domain='icon_pack'`)."""
        if (
            self._coord.is_cleaned_up
            or self._coord.is_ble_tag
            or self.entered_hibernate
            or self.is_transport_unavailable()
            or not self._coord.supports_icon_cache
        ):
            return True
        if CoordinatorTransport.check_ota_quarantine(self, "latter_push_v1"):
            return False
        if not get_mdi_catalog().is_loaded:
            await self._coord.hass.async_add_executor_job(warm_mdi_catalog)
        slug_list = list(slugs)
        already: set[int] | OrderedDict[int, int]
        if not ephemeral:
            CoordinatorTransport._touch_pushed_icon_lru(self, slug_list)
            already = self.pushed_icon_hashes
        else:
            already = (
                set(self.pushed_icon_hashes)
                | set(CoordinatorTransport._get_ephemeral_icon_bytes(self))
                if isinstance(self.pushed_icon_hashes, OrderedDict)
                else self.pushed_icon_hashes
            )
        icon_map = resolve_non_core_icon_bytecodes(
            slug_list, already_pushed=already
        )
        if not icon_map:
            return True
        eff_svc = svc or esphome_service(
            self._coord.hass, self._coord.esphome_device_id, "latter_push_v1"
        )
        if not eff_svc:
            return False
        _, frames = self.packer.pack_icon_pack(icon_map)
        for frame in frames:
            if self.is_transport_unavailable():
                return False
            try:
                await self._coord.hass.services.async_call(
                    "esphome",
                    eff_svc,
                    {"domain": "icon_pack", "payload": frame},
                    blocking=True,
                )
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("esphome.%s (icon_pack) failed: %s", eff_svc, err)
                if self.is_transport_unavailable():
                    return False
                return False
        CoordinatorTransport._record_pushed_icon_map(
            self, icon_map, ephemeral=ephemeral
        )
        return True

    async def async_push_dirty_proto_domains(
        self, *, force_domains: set[str] | None = None
    ) -> None:
        """Push dirty Protocol v1 domain frames serialized per Device, aborting on disconnect."""
        if (
            self._coord.is_cleaned_up
            or self._coord.is_ble_tag
            or self.entered_hibernate
            or not (
                svc := esphome_service(
                    self._coord.hass,
                    self._coord.esphome_device_id,
                    "latter_push_v1",
                )
            )
        ):
            return
        if self.is_transport_unavailable():
            return
        if CoordinatorTransport.check_ota_quarantine(self, "latter_push_v1"):
            return
        if self.rpc_receiver is not None and self.rpc_receiver.is_reconnect_deferred:
            return

        async with self.proto_push_lock:
            if (
                self._coord.is_cleaned_up
                or self.entered_hibernate
                or self.is_transport_unavailable()
                or CoordinatorTransport.check_ota_quarantine(self, "latter_push_v1")
            ):
                return
            with bind_proto_truncation_tracker(
                get_site_runtime(
                    self._coord.hass, self._coord.site_id
                ).proto_truncations
            ):
                force_full_prefs = False
                if force_domains:
                    for dom in force_domains:
                        self.packer.bump_domain_rev(dom)
                        self.last_pushed_proto.pop(dom, None)
                        if dom in ("device_prefs", "device_prefs_patch"):
                            force_full_prefs = True
                            self._coord.prefs.clear_sent_prefs_state()
                            self._coord.domain_cache.clear("device_prefs")

                if self._coord.prefs.is_battery_display_off_deferral_active():
                    await self.async_push_device_prefs_or_patch(
                        svc, force_full=force_full_prefs
                    )
                    ic_payload = str(
                        self._coord.domain_cache.get_intercom_call_payload()[1].get(
                            "payload"
                        )
                        or ""
                    )
                    if ic_payload:
                        await async_push_domain_pairs(
                            self._coord,
                            svc,
                            (("intercom_call", ic_payload),),
                            self.last_pushed_proto,
                        )
                    return

                if not await self.async_push_device_prefs_or_patch(
                    svc, force_full=force_full_prefs
                ):
                    return

                for cat_dom, cat_frames in collect_priority_chunked_domains(
                    self._coord
                ):
                    if not await async_push_chunked_domain_frames(
                        self._coord, svc, cat_dom, cat_frames, self.last_pushed_proto
                    ):
                        return

                priority_pairs = collect_priority_domain_pairs(self._coord)
                _, shortcuts_frames = self._coord.domain_cache.get_shortcuts_payload()
                area_payload = next(
                    (p for dom, p in priority_pairs if dom == "area_telemetry"), ""
                )
                shortcuts_sig = "\n".join(shortcuts_frames)
                icons_possibly_dirty = (
                    not self.pushed_icon_hashes
                    or (
                        bool(area_payload)
                        and self.last_pushed_proto.get("area_telemetry") != area_payload
                    )
                    or (
                        bool(shortcuts_sig)
                        and self.last_pushed_proto.get("shortcuts") != shortcuts_sig
                    )
                )
                if icons_possibly_dirty:
                    icon_slugs = _collect_cached_persistent_icon_slugs(self._coord)
                    if icon_slugs and not await self.async_push_non_core_icons(
                        icon_slugs, svc=svc, ephemeral=False
                    ):
                        return

                if not await async_push_domain_pairs(
                    self._coord, svc, priority_pairs, self.last_pushed_proto
                ):
                    return

                if not await async_push_chunked_domain_frames(
                    self._coord,
                    svc,
                    "shortcuts",
                    shortcuts_frames,
                    self.last_pushed_proto,
                ):
                    return
                await async_push_domain_pairs(
                    self._coord,
                    svc,
                    collect_feed_domain_pairs(self._coord),
                    self.last_pushed_proto,
                )

    async def async_push_calendar_window(
        self,
        *,
        req_id: int = 0,
        start_date_raw: str = "",
        end_date_raw: str = "",
        days: int = 30,
        prefetched_events: Sequence[Mapping[str, Any]] | None = None,
    ) -> None:
        """Fetch a bounded date window of calendar events and push chunks to `latter_set_calendar_view`."""
        if (
            self._coord.is_cleaned_up
            or self._coord.is_ble_tag
            or self.entered_hibernate
            or self.is_transport_unavailable()
            or CoordinatorTransport.check_ota_quarantine(self, "latter_set_calendar_view")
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
        self.last_cal_window = (start_d, end_d)

        esphome_action = esphome_service(
            self._coord.hass,
            self._coord.esphome_device_id,
            "latter_set_calendar_view",
        )
        if esphome_action is None:
            return
        push_seq = self.next_cal_view_push_seq()
        window_events: Sequence[Mapping[str, Any]] = (
            prefetched_events
            if prefetched_events is not None
            else await async_fetch_calendar_window(
                self._coord.hass,
                self._coord.cfg.calendar_entities,
                start_d,
                end_d,
            )
        )
        if push_seq != self.cal_view_push_seq or self._coord.is_cleaned_up:
            return
        with bind_proto_truncation_tracker(
            get_site_runtime(
                self._coord.hass, self._coord.site_id
            ).proto_truncations
        ):
            chunks = pack_calendar_window_chunks(
                window_events,
                start_d.isoformat(),
                end_d.isoformat(),
                req_id=req_id,
                push_seq=push_seq,
            )
        async with self.cal_view_push_lock:
            for chunk in chunks:
                if (
                    push_seq != self.cal_view_push_seq
                    or self._coord.is_cleaned_up
                    or self.entered_hibernate
                    or self.is_transport_unavailable()
                ):
                    break
                try:
                    await self._coord.hass.services.async_call(
                        "esphome", esphome_action, chunk, blocking=True
                    )
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("esphome.%s failed: %s", esphome_action, err)
                    break

    async def async_send_device_command(
        self, command: str, *, raise_if_offline: bool = False
    ) -> bool:
        """Send an immediate action (`restart`, `find_my`, `activate_screensaver`, `trigger_va`, etc.) to the Device."""
        cmd = str(command or "").strip().lower()
        if self._coord.is_ble_tag:
            if raise_if_offline:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="ble_tag_no_commands",
                )
            return False

        wifi_st = self._coord.device_state(
            "sensor", "_wi_fi_signal", "_ip_address"
        )
        wifi_offline = wifi_st is not None and wifi_st.state == STATE_UNAVAILABLE
        svc = esphome_service(
            self._coord.hass,
            self._coord.esphome_device_id,
            "latter_device_command",
        )

        if not wifi_offline and not self.is_transport_unavailable():
            if svc:
                try:
                    await self._coord.hass.services.async_call(
                        "esphome", svc, {"command": cmd}, blocking=True
                    )
                    self._coord.prefs.apply_device_command_side_effects(cmd)
                    if cmd == "cancel_timer":
                        await async_cancel_all_bound_timers(self._coord)
                    return True
                except Exception as err:
                    if raise_if_offline:
                        raise HomeAssistantError(
                            translation_domain=DOMAIN,
                            translation_key="device_command_failed",
                            translation_placeholders={
                                "command": cmd,
                                "device": self._coord.device_title,
                                "error": str(err),
                            },
                        ) from err
                    return False
            if cmd == "restart" and (
                restart_ent := self._coord.device_entity(
                    "button", "_actions_restart_device"
                )
            ):
                rst_st = self._coord.hass.states.get(restart_ent)
                if rst_st is None or rst_st.state != STATE_UNAVAILABLE:
                    await self._coord.hass.services.async_call(
                        "button",
                        "press",
                        {ATTR_ENTITY_ID: restart_ent},
                        blocking=True,
                    )
                    return True

        if raise_if_offline:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="device_offline_or_sleeping",
                translation_placeholders={"device": self._coord.device_title},
            )
        return False

    @callback
    def cleanup(self) -> None:
        """Stop RPC receiver and cancel reconnect post-delay timer."""
        if self.rpc_receiver is not None:
            self.rpc_receiver.stop()
        if self._unsub_reconnect_post_delay is not None:
            self._unsub_reconnect_post_delay()
            self._unsub_reconnect_post_delay = None
