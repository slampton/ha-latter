"""Site-scoped runtime container (`SiteRuntime`) owning caches, photo library state, budgets, and telemetry.

Eliminates process-global mutable caches and locks (`wallpapers/store.py`, `media_cache.py`,
`protocol_codec.py`) by keying all Site-level runtime state on `site_id` (`"primary"` today,
multi-site ready tomorrow) inside `LatterDomainData.sites`.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
import threading
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DEFAULT_SITE_ID
from .hub_registry import get_domain_data, peek_domain_data
from .media_cache import (
    ImageCacheStore,
    MediaBudgetManager,
    transcode_to_baseline_jpeg,
)
from .protocol_codec import ProtoTruncationTracker
from .wallpapers.models import PhotoLibrarySnapshot


@dataclass(slots=True)
class PhotoLibraryRuntime:
    """Site-scoped photo library lock, immutable snapshot, and loaded root path."""

    lock: threading.RLock = field(default_factory=threading.RLock)
    snapshot: PhotoLibrarySnapshot = field(default_factory=PhotoLibrarySnapshot)
    loaded_root: Path | None = None

    @property
    def token(self) -> int:
        """Return an O(1) identity token for the current immutable photo library snapshot."""
        return id(self.snapshot)

    def reset(self) -> None:
        """Reset snapshot and loaded root under `self.lock`."""
        with self.lock:
            self.snapshot = PhotoLibrarySnapshot()
            self.loaded_root = None


def build_site_media_budget(
    *, total_ram_bytes: int | None = None, auto_detect: bool = True
) -> MediaBudgetManager:
    """Construct a host-RAM-adaptive `MediaBudgetManager` for a `SiteRuntime`."""
    if total_ram_bytes is None and auto_detect:
        return MediaBudgetManager()
    return MediaBudgetManager(total_ram_bytes=total_ram_bytes)


@dataclass(slots=True)
class SiteRuntime:
    """Per-Site runtime container owned by `LatterDomainData.sites[site_id]`."""

    site_id: str = DEFAULT_SITE_ID
    media_budget: MediaBudgetManager = field(default_factory=build_site_media_budget)
    image_cache: ImageCacheStore = field(default_factory=ImageCacheStore)
    photo_library: PhotoLibraryRuntime = field(default_factory=PhotoLibraryRuntime)
    proto_truncations: ProtoTruncationTracker = field(
        default_factory=ProtoTruncationTracker
    )
    inflight_wallpaper_transcodes: dict[Any, Any] = field(default_factory=dict)
    ma_capability_report: Any = None
    ma_probed_client_id: int = 0
    ma_logged_degraded_keys: set[str] = field(default_factory=set)
    lyrics_bio_cache: OrderedDict[str, dict[str, Any]] = field(
        default_factory=OrderedDict
    )
    inflight_lyrics: dict[str, Any] = field(default_factory=dict)
    audit_store: Any = None
    call_hub: Any = None

    def reset(self) -> None:
        """Clear transient caches, cancel in-flight tasks, and reset counters on unload/HA stop."""
        self.image_cache.clear()
        for task in list(self.inflight_wallpaper_transcodes.values()):
            done_fn = getattr(task, "done", None)
            cancel_fn = getattr(task, "cancel", None)
            if callable(done_fn) and callable(cancel_fn) and not done_fn():
                cancel_fn()
        self.inflight_wallpaper_transcodes.clear()
        self.proto_truncations.reset()
        self.ma_capability_report = None
        self.ma_probed_client_id = 0
        self.ma_logged_degraded_keys.clear()
        self.lyrics_bio_cache.clear()
        for task in list(self.inflight_lyrics.values()):
            done_fn = getattr(task, "done", None)
            cancel_fn = getattr(task, "cancel", None)
            if callable(done_fn) and callable(cancel_fn) and not done_fn():
                cancel_fn()
        self.inflight_lyrics.clear()
        self.audit_store = None


def normalize_site_id(site_id: str | None) -> str:
    """Normalize a site identifier, defaulting to `DEFAULT_SITE_ID` (`'primary'`)."""
    clean = str(site_id or "").strip().lower()
    return clean or DEFAULT_SITE_ID


def get_site_runtime(
    hass: HomeAssistant, site_id: str = DEFAULT_SITE_ID
) -> SiteRuntime:
    """Return (or lazily create) the `SiteRuntime` for `site_id` on `LatterDomainData`."""
    key = normalize_site_id(site_id)
    domain_data = get_domain_data(hass)
    site = domain_data.sites.get(key)
    if not isinstance(site, SiteRuntime):
        site = SiteRuntime(site_id=key)
        domain_data.sites[key] = site
    return site


def peek_site_runtime(
    hass: HomeAssistant, site_id: str = DEFAULT_SITE_ID
) -> SiteRuntime | None:
    """Return the initialized `SiteRuntime` for `site_id`, or `None`."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return None
    site = domain_data.sites.get(normalize_site_id(site_id))
    return site if isinstance(site, SiteRuntime) else None


def iter_site_runtimes(hass: HomeAssistant) -> list[SiteRuntime]:
    """Return all initialized `SiteRuntime` instances sorted deterministically by `site_id`."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return []
    return [
        site
        for _key, site in sorted(domain_data.sites.items())
        if isinstance(site, SiteRuntime)
    ]


def clear_site_http_caches(
    hass: HomeAssistant, site_id: str | None = None
) -> None:
    """Clear LRU image caches for one `site_id` or all Sites on `hass`."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    if site_id is not None:
        site = domain_data.sites.get(normalize_site_id(site_id))
        if isinstance(site, SiteRuntime):
            site.image_cache.clear()
        return
    for site in domain_data.sites.values():
        if isinstance(site, SiteRuntime):
            site.image_cache.clear()


async def async_transcode_to_baseline_jpeg(
    hass: HomeAssistant,
    raw_bytes: bytes,
    width: int,
    height: int,
    circular_mask: bool = False,
    darken: float = 1.0,
    *,
    site_id: str = DEFAULT_SITE_ID,
) -> bytes:
    """Acquire the Site's unified `MediaBudgetManager` image slot and transcode in the executor."""
    site = get_site_runtime(hass, site_id)
    async with site.media_budget.acquire_async("image"):
        out: bytes = await hass.async_add_executor_job(
            lambda: transcode_to_baseline_jpeg(
                raw_bytes,
                width,
                height,
                circular_mask,
                darken,
                budget=site.media_budget,
                image_cache=site.image_cache,
            )
        )
        return out
