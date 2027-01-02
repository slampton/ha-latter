"""Constant-time HMAC-SHA256 resource signing and LAN URL builders."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
import hashlib
import hmac
import ipaddress
import math
import time
from typing import Any, Final
from urllib.parse import quote, urlparse

from homeassistant.components import network as ha_network
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.network import NoURLAvailableError, get_url

from ..const import (
    CONF_LAN_MEDIA_BASE_URL,
    DAY_NIGHT_SKY_NATIVE_URL,
    DAY_NIGHT_SKY_PRESET_ID,
)
from ..hub_registry import get_domain_data, peek_domain_data, peek_global_config
from ..site_runtime import peek_site_runtime
from ..studio.settings_cleaners import clean_lan_media_base_url

SIG_BUCKET_SECONDS: Final[int] = 86400
PAYLOAD_TTL_DAYS: Final[int] = 2
ON_DEMAND_TTL_SECONDS: Final[int] = 600
LAN_BASE_URL_TTL_SECONDS: Final[float] = 300.0
_MAC_HEX_CHARS: Final[int] = 32
_HTTP_DEFAULT_PORT: Final = 80
_HTTPS_DEFAULT_PORT: Final = 443
_MIN_PREVIEW_DIM: Final = 32
_MAX_PREVIEW_DIM: Final = 240
_HKDF_HASH_LEN: Final = 32
_PRIVACY_RESOURCE_PREFIXES: Final[tuple[str, ...]] = (
    "camera:",
    "camera_allow:",
    "camera_stream:",
    "camera_grid:",
    "intercom_ws:",
    "intercom_tx:",
)


def hkdf_sha256(
    ikm: bytes,
    info: bytes,
    *,
    salt: bytes = b"",
    length: int = _HKDF_HASH_LEN,
) -> bytes:
    """Derive `length` bytes using RFC 5869 HKDF-SHA256 (pure stdlib)."""
    if length <= 0 or length > 255 * _HKDF_HASH_LEN:
        raise ValueError("HKDF output length out of range")
    eff_salt = salt if salt else (b"\x00" * _HKDF_HASH_LEN)
    prk = hmac.new(eff_salt, ikm, hashlib.sha256).digest()
    blocks = math.ceil(length / _HKDF_HASH_LEN)
    okm = bytearray()
    prev = b""
    for idx in range(1, blocks + 1):
        prev = hmac.new(prk, prev + info + bytes((idx,)), hashlib.sha256).digest()
        okm.extend(prev)
    return bytes(okm[:length])


def derive_purpose_subkey(
    master_secret: bytes, purpose: str, epoch: int = 1
) -> bytes:
    """Derive a domain-separated 256-bit HTTP signing subkey for `purpose` and `epoch`."""
    clean_purpose = str(purpose or "assets").strip().lower()
    eff_epoch = max(1, int(epoch))
    info = f"latter-http-v1|{clean_purpose}|e{eff_epoch}".encode()
    return hkdf_sha256(master_secret, info)


def _is_private_ip_literal(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(host.split("%", 1)[0])
    except ValueError:
        return False
    return bool(ip.is_private or ip.is_loopback or ip.is_link_local)


def _format_http_origin(scheme: str, host: str, port: int | None) -> str:
    host_fmt = f"[{host}]" if ":" in host and not host.startswith("[") else host
    if port and not (
        (scheme == "http" and int(port) == _HTTP_DEFAULT_PORT)
        or (scheme == "https" and int(port) == _HTTPS_DEFAULT_PORT)
    ):
        return f"{scheme}://{host_fmt}:{int(port)}"
    return f"{scheme}://{host_fmt}"


def _extract_adapter_ipv4_interfaces(
    adapters: Iterable[Mapping[str, Any]],
) -> list[ipaddress.IPv4Interface]:
    """Extract ordered non-loopback IPv4 interfaces from Home Assistant network adapters."""
    ranked_adapters = sorted(
        (ad for ad in adapters if isinstance(ad, Mapping)),
        key=lambda ad: (
            not bool(ad.get("enabled", True)),
            not bool(ad.get("default", False)),
        ),
    )
    out: list[ipaddress.IPv4Interface] = []
    seen: set[ipaddress.IPv4Interface] = set()
    for adapter in ranked_adapters:
        raw_ipv4 = adapter.get("ipv4")
        if not isinstance(raw_ipv4, Iterable) or isinstance(raw_ipv4, (str, bytes)):
            continue
        for entry in raw_ipv4:
            if not isinstance(entry, Mapping):
                continue
            addr = str(entry.get("address") or "").strip()
            prefix = entry.get("network_prefix")
            if not addr or prefix is None or isinstance(prefix, bool):
                continue
            try:
                iface = ipaddress.IPv4Interface(f"{addr}/{int(prefix)}")
            except (TypeError, ValueError):
                continue
            if (
                iface.ip.is_loopback
                or iface.ip.is_unspecified
                or iface.ip.is_multicast
                or iface in seen
            ):
                continue
            seen.add(iface)
            out.append(iface)
    return out


def _match_adapter_ip_for_device(
    device_ip: str | None,
    interfaces: Sequence[ipaddress.IPv4Interface],
) -> str:
    """Select Home Assistant's exact adapter IPv4 on the most-specific CIDR matching `device_ip`."""
    if not device_ip or not interfaces:
        return ""
    try:
        dev_addr = ipaddress.IPv4Address(str(device_ip).strip())
    except ValueError:
        return ""
    if dev_addr.is_loopback or dev_addr.is_unspecified:
        return ""
    matches = [iface for iface in interfaces if dev_addr in iface.network]
    if not matches:
        return ""
    best = max(matches, key=lambda iface: iface.network.prefixlen)
    return str(best.ip)


def day_bucketed_expiry(now_s: int, ttl_days: int) -> int:
    """Return the first UTC midnight at least `ttl_days` days after `now_s`."""
    if ttl_days < 1:
        raise ValueError("ttl_days must be >= 1")
    return (int(now_s) // SIG_BUCKET_SECONDS + ttl_days + 1) * SIG_BUCKET_SECONDS


def exact_expiry(now_s: int, ttl_s: int) -> int:
    """Return an expiry exactly `ttl_s` seconds after `now_s`."""
    if ttl_s < 1:
        raise ValueError("ttl_s must be >= 1")
    return int(now_s) + int(ttl_s)


def _mac(secret: bytes, scope: str, resource: str, exp: str) -> str:
    msg = f"{scope}|{resource}|{exp}".encode()
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()[:_MAC_HEX_CHARS]


def sign(secret: bytes, scope: str, resource: str, exp: int) -> str:
    """Return the `<exp>.<mac>` signature binding `scope`, `resource`, and `exp`."""
    exp_s = str(int(exp))
    return f"{exp_s}.{_mac(secret, scope, resource, exp_s)}"


def verify(
    secret: bytes, scope: str, resource: str, sig: str | None, now_s: int
) -> bool:
    """Return True if `sig` is an unexpired signature for `scope` + `resource` (constant-time MAC compare)."""
    if not sig or "." not in sig:
        return False
    exp_s, mac = sig.split(".", 1)
    if not exp_s.isascii() or not exp_s.isdigit():
        return False
    if int(exp_s) < int(now_s):
        return False
    expected = _mac(secret, scope, resource, exp_s)
    return hmac.compare_digest(mac.encode("utf-8"), expected.encode("utf-8"))


def camera_allowlist_hash(allowed_cameras: Iterable[str]) -> str:
    """Return an 8-hex-char digest binding a Device's ordered visible camera allow-list."""
    joined = ",".join(str(c).strip() for c in allowed_cameras if str(c).strip())
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:8]


class UrlSigner:
    """Signs and verifies scoped HMAC-SHA256 resource URLs with zero event-loop socket calls."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        hmac_secret: bytes,
        *,
        crop_hash_resolver: Callable[[str], str] | None = None,
    ) -> None:
        """Initialize the URL signer for a specific Latter device subentry or system scope."""
        self.hass = hass
        self.entry_id = entry_id
        self._hmac_secret = hmac_secret
        self._crop_hash_resolver = crop_hash_resolver
        self._subkey_cache: dict[tuple[bytes, str, int], bytes] = {}
        self._cached_lan_base_url: str | None = None
        self._cached_lan_base_url_mono: float = 0.0

    def _resolve_crop_hash(self, source_id: str) -> str:
        if self._crop_hash_resolver is not None:
            return self._crop_hash_resolver(source_id)
        site = peek_site_runtime(self.hass)
        if site is None:
            return ""
        rec = site.photo_library.snapshot.photos.get(source_id)
        return rec.crop.crop_hash() if rec is not None else ""

    def invalidate_lan_base_url(self) -> None:
        """Invalidate the cached numeric LAN base URL when HA network config changes."""
        self._cached_lan_base_url = None
        self._cached_lan_base_url_mono = 0.0
        domain_data = peek_domain_data(self.hass)
        if domain_data is not None:
            domain_data.probed_lan_ip = ""
            domain_data.lan_ipv4_interfaces.clear()

    async def async_prime_lan_base_url(self) -> str:
        """Asynchronously resolve and cache adapter IPv4 CIDRs and numeric LAN IP."""
        domain_data = get_domain_data(self.hass)
        if not domain_data.lan_ipv4_interfaces:
            get_adapters = getattr(ha_network, "async_get_adapters", None)
            if callable(get_adapters):
                try:
                    adapters = await get_adapters(self.hass)
                except (HomeAssistantError, OSError, RuntimeError, TypeError, ValueError):
                    adapters = ()
                if isinstance(adapters, Iterable):
                    domain_data.lan_ipv4_interfaces = _extract_adapter_ipv4_interfaces(
                        adapters
                    )
        if not domain_data.probed_lan_ip:
            try:
                probed = await ha_network.async_get_source_ip(self.hass)
            except (HomeAssistantError, OSError, RuntimeError, ValueError):
                probed = ""
            if probed:
                domain_data.probed_lan_ip = str(probed)
        self._cached_lan_base_url = None
        self._cached_lan_base_url_mono = 0.0
        return self.get_lan_base_url()

    def _signing_key_for_resource(self, resource: str) -> bytes:
        """Select cached HKDF-SHA256 purpose subkey (`privacy` vs `assets`) for `resource`."""
        if str(resource).startswith(_PRIVACY_RESOURCE_PREFIXES):
            domain_data = peek_domain_data(self.hass)
            epoch = domain_data.privacy_subkey_epoch if domain_data is not None else 1
            purpose = "privacy"
        else:
            epoch = 1
            purpose = "assets"
        cache_key = (self._hmac_secret, purpose, epoch)
        subkey = self._subkey_cache.get(cache_key)
        if subkey is None:
            if len(self._subkey_cache) >= 8:
                self._subkey_cache.clear()
            subkey = derive_purpose_subkey(self._hmac_secret, purpose, epoch=epoch)
            self._subkey_cache[cache_key] = subkey
        return subkey

    def sign_payload_resource(
        self, resource: str, ttl_days: int = PAYLOAD_TTL_DAYS
    ) -> str:
        """Sign a resource whose URL is embedded in a payload: day-bucketed, identical all UTC day."""
        exp = day_bucketed_expiry(int(time.time()), ttl_days)
        return sign(self._signing_key_for_resource(resource), self.entry_id, resource, exp)

    def sign_on_demand_resource(
        self, resource: str, ttl_s: int = ON_DEMAND_TTL_SECONDS
    ) -> str:
        """Sign a resource whose URL is minted on demand and never embedded in a payload: exact expiry."""
        exp = exact_expiry(int(time.time()), ttl_s)
        return sign(self._signing_key_for_resource(resource), self.entry_id, resource, exp)

    def verify_resource(self, resource: str, sig: str | None = None) -> bool:
        """Verify a resource-scoped expiring signature (either mode)."""
        return verify(
            self._signing_key_for_resource(resource),
            self.entry_id,
            resource,
            sig,
            int(time.time()),
        )

    def _resolve_local_http_scheme_and_port(self) -> tuple[str, int | None]:
        http_obj = getattr(self.hass, "http", None)
        active_port = getattr(http_obj, "server_port", None)
        has_local_ssl = bool(getattr(http_obj, "ssl_certificate", None))
        if isinstance(active_port, int) and not isinstance(active_port, bool) and active_port > 0:
            return ("https" if has_local_ssl else "http", active_port)
        try:
            raw_url = get_url(self.hass, allow_internal=True, prefer_external=False)
        except (NoURLAvailableError, HomeAssistantError, ValueError):
            raw_url = ""
        parsed = urlparse(raw_url) if raw_url else None
        eff_scheme = "https" if has_local_ssl else "http"
        eff_port = (
            parsed.port
            if (parsed and parsed.port and (parsed.scheme or "http") == eff_scheme)
            else 8123
        )
        return (eff_scheme, eff_port)

    def get_lan_base_url(self, *, device_ip: str | None = None) -> str:
        """Resolve LAN HTTP base URL via Site override, per-Device VLAN CIDR match, or cached fallback."""
        raw_override = peek_global_config(self.hass).get(CONF_LAN_MEDIA_BASE_URL)
        if (
            isinstance(raw_override, str)
            and raw_override.strip()
            and (
                override_origin := clean_lan_media_base_url(
                    raw_override, strict=False
                )
            )
        ):
            return override_origin

        domain_data = peek_domain_data(self.hass)
        if device_ip and domain_data is not None and domain_data.lan_ipv4_interfaces:
            matched_ip = _match_adapter_ip_for_device(
                device_ip, domain_data.lan_ipv4_interfaces
            )
            if matched_ip:
                eff_scheme, eff_port = self._resolve_local_http_scheme_and_port()
                return _format_http_origin(eff_scheme, matched_ip, eff_port)

        now_m = time.monotonic()
        if (
            self._cached_lan_base_url
            and (now_m - self._cached_lan_base_url_mono) < LAN_BASE_URL_TTL_SECONDS
        ):
            return self._cached_lan_base_url

        active_port = getattr(getattr(self.hass, "http", None), "server_port", None)
        try:
            raw_url = get_url(self.hass, allow_internal=True, prefer_external=False)
        except (NoURLAvailableError, HomeAssistantError, ValueError):
            raw_url = ""

        parsed = urlparse(raw_url) if raw_url else None
        host = (parsed.hostname or "") if parsed else ""
        port = parsed.port if (parsed and parsed.port) else active_port
        scheme = (parsed.scheme or "http") if parsed else "http"

        cached_ip = domain_data.probed_lan_ip if domain_data is not None else ""
        if scheme != "https" and (
            not host
            or host.endswith(".local")
            or host == "localhost"
            or (cached_ip and not _is_private_ip_literal(host))
        ):
            host = cached_ip or host or "homeassistant.local"
            scheme = "http"
            port = active_port
        elif not host:
            host = cached_ip or "homeassistant.local"
            scheme = "http"
            port = active_port

        resolved = _format_http_origin(scheme, host, port)
        self._cached_lan_base_url = resolved
        self._cached_lan_base_url_mono = now_m
        return resolved

    def build_camera_snapshot_url(
        self,
        device_slug: str,
        camera_entity_id: str | None,
        width: int,
        height: int,
        shape: str,
        cache_bust: str = "",
        *,
        rotate_deg: int = 0,
        fit_mode: str = "contain",
        device_ip: str | None = None,
    ) -> str:
        """Build the local LAN HTTP Baseline-JPEG camera snapshot URL for ESP32 `online_image`."""
        cam_ent = (camera_entity_id or "").strip()
        if not cam_ent:
            return ""
        rot_val = int(rotate_deg)
        fit_val = "fill" if str(fit_mode or "").strip().lower() == "fill" else "contain"
        base_url = self.get_lan_base_url(device_ip=device_ip)
        sig = self.sign_payload_resource(
            f"camera:{cam_ent}|{width}|{height}|{shape}|{rot_val}|{fit_val}"
        )
        v_tag = cache_bust or sig[:8]
        return (
            f"{base_url}/api/latter/camera/{quote(device_slug, safe='._-')}"
            f"?entity_id={quote(cam_ent, safe='._-')}&w={width}&h={height}"
            f"&shape={quote(shape, safe='._-')}&rot={rot_val}&fit={fit_val}"
            f"&sig={sig}&v={quote(v_tag, safe='._-')}"
        )

    def build_camera_allowlist_snapshot_url(
        self,
        device_slug: str,
        allowed_cameras: Iterable[str],
        camera_entity_id: str | None,
        width: int,
        height: int,
        shape: str,
        cache_bust: str = "",
        *,
        device_ip: str | None = None,
    ) -> str:
        """Build an allowlist-scoped Baseline-JPEG snapshot URL permitting switching across visible cameras."""
        cams = [str(c).strip() for c in allowed_cameras if str(c).strip()]
        if not cams:
            return ""
        cam_ent = (camera_entity_id or cams[0]).strip()
        base_url = self.get_lan_base_url(device_ip=device_ip)
        allow_hash = camera_allowlist_hash(cams)
        sig = self.sign_payload_resource(
            f"camera_allow:{allow_hash}|{width}|{height}|{shape}"
        )
        v_tag = cache_bust or sig[:8]
        return (
            f"{base_url}/api/latter/camera/{quote(device_slug, safe='._-')}"
            f"?entity_id={quote(cam_ent, safe='._-')}&w={width}&h={height}"
            f"&shape={quote(shape, safe='._-')}&sig={sig}&v={quote(v_tag, safe='._-')}"
        )

    def build_camera_stream_url(
        self,
        device_slug: str,
        allowed_cameras: Iterable[str],
        max_w: int,
        max_h: int,
        max_fps: int,
        *,
        device_ip: str | None = None,
    ) -> str:
        """Build the 48h signed base URL for live MJPEG single camera streaming."""
        cams = [str(c).strip() for c in allowed_cameras if str(c).strip()]
        if not cams or int(max_w) <= 0 or int(max_h) <= 0:
            return ""
        base_url = self.get_lan_base_url(device_ip=device_ip)
        allow_hash = camera_allowlist_hash(cams)
        sig = self.sign_payload_resource(
            f"camera_stream:{allow_hash}|{int(max_w)}|{int(max_h)}|{int(max_fps)}"
        )
        return f"{base_url}/api/latter/camera_stream/{quote(device_slug, safe='._-')}?sig={sig}"

    def build_camera_grid_url(
        self,
        device_slug: str,
        allowed_cameras: Iterable[str],
        max_w: int,
        max_h: int,
        grid_fps: int,
        *,
        device_ip: str | None = None,
    ) -> str:
        """Build the 48h signed base URL for live MJPEG 2x2 grid camera streaming (`camera_grid:`)."""
        cams = [str(c).strip() for c in allowed_cameras if str(c).strip()]
        if not cams or int(max_w) <= 0 or int(max_h) <= 0 or int(grid_fps) <= 0:
            return ""
        base_url = self.get_lan_base_url(device_ip=device_ip)
        allow_hash = camera_allowlist_hash(cams)
        sig = self.sign_payload_resource(
            f"camera_grid:{allow_hash}|{int(max_w)}|{int(max_h)}|{int(grid_fps)}"
        )
        return f"{base_url}/api/latter/camera_grid/{quote(device_slug, safe='._-')}?sig={sig}"

    def build_intercom_ws_url(
        self,
        device_slug: str,
        call_id: str,
        *,
        device_ip: str | None = None,
    ) -> str:
        """Build the on-demand LAN WebSocket URL signing `intercom_ws:<call_id>`."""
        clean_id = (call_id or "").strip()
        if not clean_id:
            return ""
        base_url = self.get_lan_base_url(device_ip=device_ip)
        if base_url.startswith("https://"):
            ws_base = "wss://" + base_url[len("https://") :]
        elif base_url.startswith("http://"):
            ws_base = "ws://" + base_url[len("http://") :]
        else:
            ws_base = f"ws://{base_url}"
        sig = self.sign_on_demand_resource(f"intercom_ws:{clean_id}")
        return (
            f"{ws_base}/api/latter/intercom/ws/{quote(device_slug, safe='._-')}"
            f"?call_id={quote(clean_id, safe='._-')}&sig={sig}"
        )

    def build_intercom_doorbell_tx_url(
        self,
        call_id: str,
        *,
        device_ip: str | None = None,
    ) -> str:
        """Build the on-demand LAN streaming WAV URL signing `intercom_tx:<call_id>`."""
        clean_id = (call_id or "").strip()
        if not clean_id:
            return ""
        base_url = self.get_lan_base_url(device_ip=device_ip)
        sig = self.sign_on_demand_resource(f"intercom_tx:{clean_id}")
        return (
            f"{base_url}/api/latter/intercom/tx/{quote(clean_id, safe='._-')}"
            f"?sig={sig}"
        )

    def build_wallpaper_url(
        self,
        device_slug: str,
        wallpaper_source: str,
        width: int,
        height: int,
        shape: str,
        *,
        mode: str = "wallpaper",
        crop_hash: str = "",
        device_ip: str | None = None,
    ) -> str:
        """Build the device-scoped Baseline-JPEG wallpaper or screensaver photo URL."""
        clean_src = (wallpaper_source or "").strip()
        if not clean_src:
            return ""
        clean_mode = (
            "screensaver"
            if str(mode or "").strip().lower() == "screensaver"
            else "wallpaper"
        )
        if clean_mode == "wallpaper" and clean_src == DAY_NIGHT_SKY_PRESET_ID:
            return DAY_NIGHT_SKY_NATIVE_URL
        base_url = self.get_lan_base_url(device_ip=device_ip)
        sig = self.sign_payload_resource(
            f"wallpaper:{clean_src}|{width}|{height}|{shape}|{clean_mode}"
        )
        c_hash = crop_hash or self._resolve_crop_hash(clean_src)
        digest = hashlib.md5(
            f"{clean_src}|{shape}|{width}x{height}|{clean_mode}|{c_hash}".encode(),
            usedforsecurity=False,
        ).hexdigest()[:10]
        return (
            f"{base_url}/api/latter/wallpaper/{device_slug}"
            f"?w={width}&h={height}&shape={shape}&mode={clean_mode}"
            f"&src={quote(clean_src, safe='')}&sig={sig}&v={digest}"
        )

    def build_media_preview_url(
        self,
        root: str,
        relpath: str,
        width: int = 160,
        height: int = 160,
    ) -> str:
        """Build a short-lived (600 s) signed thumbnail URL for an HA `/media` file."""
        clean_root = str(root or "").strip()
        clean_rel = str(relpath or "").strip()
        if not clean_root or not clean_rel:
            return ""
        w = max(_MIN_PREVIEW_DIM, min(_MAX_PREVIEW_DIM, int(width)))
        h = max(_MIN_PREVIEW_DIM, min(_MAX_PREVIEW_DIM, int(height)))
        sig = self.sign_on_demand_resource(
            f"media_preview:{clean_root}|{clean_rel}|{w}|{h}",
            ttl_s=ON_DEMAND_TTL_SECONDS,
        )
        return (
            f"/api/latter/wallpaper/system"
            f"?media_root={quote(clean_root, safe='')}"
            f"&media_path={quote(clean_rel, safe='')}"
            f"&w={w}&h={h}&sig={sig}"
        )

    def build_proxy_art_url(
        self,
        device_slug: str,
        width: int,
        height: int,
        shape: str,
        cache_bust: str,
        *,
        device_ip: str | None = None,
    ) -> str:
        """Build the universal Baseline-JPEG artwork URL."""
        base_url = self.get_lan_base_url(device_ip=device_ip)
        sig = self.sign_payload_resource(f"artwork|{width}|{height}|{shape}")
        digest = hashlib.md5(
            cache_bust.encode("utf-8"), usedforsecurity=False
        ).hexdigest()[:10]
        return (
            f"{base_url}/api/latter/artwork/{device_slug}"
            f"?w={width}&h={height}&shape={shape}&sig={sig}&v={digest}"
        )

    def build_va_asset_url(
        self,
        device_slug: str,
        asset_id: str = "jazzy",
        *,
        device_ip: str | None = None,
    ) -> str:
        """Build the 48h signed LAN HTTP URL for an on-demand LPK2 voice character pack (`va_asset:<asset_id>`)."""
        clean_id = str(asset_id or "").strip().lower()
        if not clean_id:
            return ""
        base_url = self.get_lan_base_url(device_ip=device_ip)
        sig = self.sign_payload_resource(f"va_asset:{clean_id}")
        return (
            f"{base_url}/api/latter/va_asset/{quote(device_slug, safe='._-')}"
            f"?id={quote(clean_id, safe='._-')}&sig={sig}"
        )
