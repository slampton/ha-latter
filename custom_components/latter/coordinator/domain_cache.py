"""Per-Device Protocol v1 domain payload cache store (`CachedDomain` + `DomainCacheStore`)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import callback

from ..areas.telemetry import (
    build_area_telemetry_payload,
    build_cameras_catalog_payload,
    build_device_media_urls_payload,
    build_device_runtime_config_payload,
    build_home_hub_catalog_payload,
    build_home_hub_live_payload,
    build_intercom_call_payload,
    build_intercom_peers_payload,
)
from ..feeds import (
    apply_coordinator_calendar_snapshot,
    apply_coordinator_weather_snapshot,
    async_refresh_coordinator_calendar,
    async_refresh_coordinator_weather,
    build_calendar_agenda_payload,
    init_weather_attributes,
)
from ..media.state_payload import build_active_media_payload
from ..protocol_codec import bind_proto_truncation_tracker
from ..remotes import build_remote_catalog_payload, build_remote_live_payload
from ..site_runtime import get_site_runtime
from .protocol_transport import (
    build_device_prefs_payload,
    build_shortcuts_payload_with_icons,
    repack_cached_weather_domain,
)

if TYPE_CHECKING:
    from .core import LatterCoordinator

DOMAIN_CACHE_NAMES: Final[tuple[str, ...]] = (
    "active_media",
    "area_telemetry",
    "device_media_urls",
    "device_runtime_config",
    "home_hub_catalog",
    "home_hub_live",
    "cameras_catalog",
    "intercom_call",
    "intercom_peers",
    "remote_catalog",
    "remote_live",
    "device_prefs",
    "shortcuts",
)


@dataclass(slots=True)
class CachedDomain:
    """Cached Protocol v1 payload entry for one domain."""

    payload: Any = None


class DomainCacheStore:
    """Owns cached Protocol v1 domain payloads, weather/calendar snapshots, and invalidation."""

    def __init__(self, coord: LatterCoordinator) -> None:
        """Initialize empty domain cache entries and default weather/calendar feed state."""
        self._coord = coord
        self.domains: dict[str, CachedDomain] = {
            name: CachedDomain() for name in DOMAIN_CACHE_NAMES
        }
        self.shortcuts_icon_slugs: tuple[str, ...] = ()
        self.area_icon_slug: str = ""
        self.cached_media_anchor: tuple[tuple[Any, ...], float] | None = None
        self.last_ambient_light: tuple[str, int | None, dict[str, Any] | None] = (
            "",
            None,
            None,
        )
        self.forecast_records: list[dict[str, Any]] = []
        self.weather_attributes: dict[str, Any] = init_weather_attributes(
            coord.transport.pack_domain_payload
        )
        self.calendar_records: list[dict[str, Any]] = []
        self.calendar_events: list[dict[str, Any]] = []

    def get_payload(self, domain: str) -> Any:
        """Return the cached payload tuple for `domain`, or `None` when dirty/empty."""
        entry = self.domains.get(domain)
        return entry.payload if entry is not None else None

    @callback
    def set_payload(
        self, domain: str, value: Any, *, rev: int | None = None
    ) -> None:
        """Store or clear the cached payload for `domain`."""
        _ = rev
        entry = self.domains.get(domain)
        if entry is None:
            entry = CachedDomain()
            self.domains[domain] = entry
        entry.payload = value

    @callback
    def clear(self, domain: str) -> None:
        """Clear a single cached domain payload."""
        entry = self.domains.get(domain)
        if entry is not None:
            entry.payload = None
        if domain == "shortcuts":
            self.shortcuts_icon_slugs = ()
        elif domain == "area_telemetry":
            self.area_icon_slug = ""

    @callback
    def clear_all(self, *, clear_media_anchor: bool = False) -> None:
        """Clear every cached Protocol v1 domain payload."""
        for entry in self.domains.values():
            entry.payload = None
        self.shortcuts_icon_slugs = ()
        self.area_icon_slug = ""
        if clear_media_anchor:
            self.cached_media_anchor = None

    @callback
    def invalidate(
        self,
        *domains: str,
        persist: bool = False,
        immediate: bool = False,
    ) -> None:
        """Invalidate only the specified Protocol v1 domains and schedule or trigger a push."""
        for dom in domains:
            if dom == "home_hub_catalog":
                self.clear("home_hub_catalog")
                self.clear("device_runtime_config")
            elif dom in ("device_prefs", "device_prefs_patch"):
                self.clear("device_prefs")
            else:
                self.clear(dom)
        if persist:
            self._coord.schedule_persist_runtime_state()
        if immediate:
            if self._coord.is_cleaned_up:
                return
            self._coord.async_update_listeners()
            if not self._coord.is_ble_tag:
                self._coord.create_background_task(
                    self._coord.transport.async_push_dirty_proto_domains(),
                    f"latter_push_v1_immediate_{self._coord.device_slug}",
                )
            return
        self._coord.schedule_debounced_notify()

    @callback
    def force_republish_all(self) -> None:
        """Bump packer epoch, invalidate all cached frames, and push a full Protocol v1 resync."""
        self._coord.cancel_notify_debouncer()
        self._coord.transport.packer.force_republish_all_domains()
        self._coord.transport.clear_last_pushed_proto()
        self.clear_all(clear_media_anchor=True)
        repack_cached_weather_domain(self._coord)
        self._coord.async_update_listeners()
        if not self._coord.is_ble_tag:
            self._coord.create_background_task(
                self._coord.transport.async_push_dirty_proto_domains(),
                f"latter_push_v1_republish_{self._coord.device_slug}",
            )

    def _trunc_tracker(self) -> Any:
        return get_site_runtime(
            self._coord.hass, self._coord.site_id
        ).proto_truncations

    def get_shortcuts_payload(self) -> tuple[int, tuple[str, ...]]:
        """Return cached or freshly packed `shortcuts` domain frames."""
        cached: tuple[int, tuple[str, ...]] | None = self.get_payload("shortcuts")
        if cached is not None:
            return cached
        with bind_proto_truncation_tracker(self._trunc_tracker()):
            res, icon_slugs = build_shortcuts_payload_with_icons(
                self._coord, self._coord.transport.packer
            )
        self.set_payload("shortcuts", res)
        self.shortcuts_icon_slugs = icon_slugs
        return res

    def get_device_prefs_payload(self) -> tuple[int, dict[str, Any]]:
        """Return cached or freshly packed `device_prefs` domain payload."""
        cached: tuple[int, dict[str, Any]] | None = self.get_payload("device_prefs")
        if cached is not None:
            return cached
        res = build_device_prefs_payload(
            self._coord,
            raw_subentry_data=self._coord.live_subentry_data(),
            acked_boot_id=self._coord.prefs.acked_boot_id,
            acked_client_seq=self._coord.prefs.acked_client_seq,
        )
        self.set_payload("device_prefs", res, rev=int(res[1].get("rev") or 0))
        return res

    def get_remote_catalog_payload(self) -> tuple[str | None, dict[str, Any]]:
        """Build or return cached `remote_catalog` domain payload."""
        with bind_proto_truncation_tracker(self._trunc_tracker()):
            return build_remote_catalog_payload(self._coord)

    def get_remote_live_payload(self) -> tuple[str | None, dict[str, Any]]:
        """Build or return cached `remote_live` domain payload."""
        return build_remote_live_payload(self._coord)

    def get_area_telemetry_payload(self) -> tuple[str, dict[str, Any]]:
        """Build or return cached `area_telemetry` domain payload."""
        with bind_proto_truncation_tracker(self._trunc_tracker()):
            res = build_area_telemetry_payload(self._coord)
        self.area_icon_slug = str(res[1].get("area_icon") or "").strip()
        return res

    def get_device_media_urls_payload(self) -> tuple[str, dict[str, Any]]:
        """Build or return cached `device_media_urls` domain payload."""
        return build_device_media_urls_payload(self._coord)

    def get_device_runtime_config_payload(self) -> tuple[str, dict[str, Any]]:
        """Build or return cached `device_runtime_config` domain payload."""
        return build_device_runtime_config_payload(self._coord)

    def get_home_hub_catalog_payload(self) -> tuple[str, dict[str, Any]]:
        """Build or return cached `home_hub_catalog` domain payload."""
        with bind_proto_truncation_tracker(self._trunc_tracker()):
            return build_home_hub_catalog_payload(self._coord)

    def get_home_hub_live_payload(self) -> tuple[str, dict[str, Any]]:
        """Build or return cached `home_hub_live` domain payload."""
        with bind_proto_truncation_tracker(self._trunc_tracker()):
            return build_home_hub_live_payload(self._coord)

    def get_cameras_catalog_payload(self) -> tuple[str, dict[str, Any]]:
        """Build or return cached `cameras_catalog` domain payload."""
        with bind_proto_truncation_tracker(self._trunc_tracker()):
            return build_cameras_catalog_payload(self._coord)

    def get_intercom_call_payload(self) -> tuple[str, dict[str, Any]]:
        """Build or return cached `intercom_call` domain payload."""
        return build_intercom_call_payload(self._coord)

    def get_intercom_peers_payload(self) -> tuple[str, dict[str, Any]]:
        """Build or return cached `intercom_peers` domain payload."""
        return build_intercom_peers_payload(self._coord)

    def get_active_media_payload(self) -> tuple[str | None, dict[str, Any]]:
        """Build or return cached `active_media` domain payload."""
        return build_active_media_payload(self._coord)

    def get_calendar_agenda_payload(self) -> tuple[int, dict[str, Any]]:
        """Build or return cached `calendar_agenda` domain payload."""
        return build_calendar_agenda_payload(self._coord)

    @callback
    def apply_calendar_snapshot(
        self, records: list[dict[str, Any]], raw_rows: list[dict[str, Any]]
    ) -> None:
        """Apply a shared System calendar snapshot to this Device."""
        apply_coordinator_calendar_snapshot(self._coord, records, raw_rows)

    async def async_refresh_calendar_agenda(
        self, days: int = 30, *, exclude_subentry_id: str | None = None
    ) -> None:
        """Refresh calendar agenda for this Device."""
        await async_refresh_coordinator_calendar(
            self._coord, days=days, exclude_subentry_id=exclude_subentry_id
        )

    @callback
    def apply_weather_snapshot(
        self,
        weather_ent: str | None,
        snap: tuple[list[dict[str, Any]], dict[str, Any]] | None,
    ) -> None:
        """Apply a shared System weather snapshot to this Device."""
        apply_coordinator_weather_snapshot(self._coord, weather_ent, snap)

    async def async_refresh_weather_forecast(self) -> None:
        """Refresh weather forecast for this Device."""
        await async_refresh_coordinator_weather(self._coord)
