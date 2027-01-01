"""Local-only signed artwork transcoder HTTP view."""

from __future__ import annotations

import asyncio
import hashlib
from http import HTTPStatus
import ipaddress
import logging
from pathlib import Path
import time
from typing import Any, Final, TypedDict, Unpack

from aiohttp import ClientTimeout, web
from homeassistant.components.media_player.const import (
    DATA_COMPONENT as MEDIA_PLAYER_DATA_COMPONENT,
)
from homeassistant.const import STATE_IDLE, STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.http import HomeAssistantView
from homeassistant.helpers.network import NoURLAvailableError, get_url

from ..const import API_ARTWORK_PROXY_PATH, DEFAULT_SITE_ID
from ..coordinator import LatterCoordinator, resolve_coordinator
from ..hub_registry import get_domain_data
from ..media.linking import resolve_ma_counterpart_entity
from ..media_cache import (
    MAX_ART_CACHE_ENTRIES,
    MAX_UPSTREAM_IMAGE_BYTES,
)
from ..site_runtime import async_transcode_to_baseline_jpeg, get_site_runtime

_LOGGER = logging.getLogger(__name__)

_DEFAULT_MIN_DIM = 32
_DEFAULT_MAX_DIM = 1920
_LOCAL_FETCH_CHUNK_BYTES = 65536
_UPSTREAM_TIMEOUT_S = 3.0


class _RenderDimOpts(TypedDict, total=False):
    """Keyword bounds and circle-mask defaults for `parse_dimensions_and_shape`."""

    min_dim: int
    max_dim: int
    default_circle: bool | None


def parse_dimensions_and_shape(
    request: web.Request,
    default_w: int,
    default_h: int,
    **opts: Unpack[_RenderDimOpts],
) -> tuple[int, int, bool, str]:
    """Parse and clamp `(width, height, is_circle, shape_str)` query parameters."""
    min_dim = opts.get("min_dim", _DEFAULT_MIN_DIM)
    max_dim = opts.get("max_dim", _DEFAULT_MAX_DIM)
    default_circle = opts.get("default_circle")
    try:
        width = max(min_dim, min(max_dim, int(request.query.get("w") or default_w)))
        height = max(min_dim, min(max_dim, int(request.query.get("h") or default_h)))
    except ValueError:
        width, height = default_w, default_h

    if default_circle is None:
        is_circle = request.query.get("shape") == "circle"
    else:
        is_circle = default_circle
        if request.query.get("shape") in ("circle", "square"):
            is_circle = request.query.get("shape") == "circle"
    return width, height, is_circle, ("circle" if is_circle else "square")


def parse_render_params(
    request: web.Request,
    coordinator: LatterCoordinator,
    **opts: Unpack[_RenderDimOpts],
) -> tuple[int, int, bool, str]:
    """Parse and clamp render params for a Device coordinator."""
    default_w, default_h = coordinator.art_dimensions
    return parse_dimensions_and_shape(request, default_w, default_h, **opts)


_PRIVATE_V4_NETS: tuple[ipaddress.IPv4Network, ...] = (
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
    ipaddress.IPv4Network("100.64.0.0/10"),
    ipaddress.IPv4Network("127.0.0.0/8"),
    ipaddress.IPv4Network("169.254.0.0/16"),
)
_PRIVATE_V6_NETS: tuple[ipaddress.IPv6Network, ...] = (
    ipaddress.IPv6Network("::1/128"),
    ipaddress.IPv6Network("fc00::/7"),
    ipaddress.IPv6Network("fe80::/10"),
)


def _is_private_or_loopback_ip(raw_host: str) -> bool:
    """Return True when `raw_host` parses as an RFC 1918/ULA, CGNAT, loopback, or link-local IP."""
    host_str = raw_host.strip()
    if not host_str:
        return False
    if host_str.startswith("[") and "]" in host_str:
        host_str = host_str[1 : host_str.index("]")]
    elif host_str.count(":") == 1 and "." in host_str:
        host_str = host_str.split(":", 1)[0]
    if "%" in host_str:
        host_str = host_str.split("%", 1)[0]
    try:
        ip = ipaddress.ip_address(host_str)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if isinstance(ip, ipaddress.IPv4Address):
        return any(ip in net for net in _PRIVATE_V4_NETS)
    return any(ip in net for net in _PRIVATE_V6_NETS)


_SINGLE_PROXY_IP_HEADERS: Final[tuple[str, ...]] = (
    "X-Real-IP",
    "CF-Connecting-IP",
    "True-Client-IP",
)


def _get_all_header_values(headers: Any, name: str) -> list[str]:
    """Return every header value matching `name` (case-insensitively)."""
    getall = getattr(headers, "getall", None)
    if callable(getall):
        vals = getall(name, None)
        if vals is not None:
            return [str(v) for v in vals]
    low = name.lower()
    val = headers.get(name)
    if val is None:
        val = headers.get(low)
    return [str(val)] if val is not None else []


def _parse_forwarded_for_hosts(raw_forwarded: str) -> list[str]:
    """Extract all `for=` node values from an RFC 7239 `Forwarded` header."""
    hosts: list[str] = []
    for element in raw_forwarded.split(","):
        for param in element.split(";"):
            k, sep, v = param.partition("=")
            if not sep or k.strip().lower() != "for":
                continue
            cleaned = v.strip()
            if len(cleaned) >= 2 and cleaned[0] == '"' and cleaned[-1] == '"':
                cleaned = cleaned[1:-1].strip()
            hosts.append(cleaned)
    return hosts


def is_private_or_loopback_client(request: web.Request) -> bool:
    """Fail-closed check requiring `request.remote` and ALL forwarded client hops to be local/LAN."""
    host_str = str(getattr(request, "remote", None) or "").strip()
    if not host_str or not _is_private_or_loopback_ip(host_str):
        return False
    headers = getattr(request, "headers", None)
    if not headers:
        return True

    for raw_xff in _get_all_header_values(headers, "X-Forwarded-For"):
        if not raw_xff.strip():
            continue
        hops = [h.strip() for h in raw_xff.split(",")]
        if not hops or any(not h or not _is_private_or_loopback_ip(h) for h in hops):
            return False

    for hdr_name in _SINGLE_PROXY_IP_HEADERS:
        for raw_val in _get_all_header_values(headers, hdr_name):
            clean_val = raw_val.strip()
            if clean_val and not _is_private_or_loopback_ip(clean_val):
                return False

    for raw_fwd in _get_all_header_values(headers, "Forwarded"):
        if not raw_fwd.strip():
            continue
        fwd_hosts = _parse_forwarded_for_hosts(raw_fwd)
        if any(not h or not _is_private_or_loopback_ip(h) for h in fwd_hosts):
            return False
    return True


def _if_none_match_matches(request: web.Request, etag: str) -> bool:
    """Return True when request's `If-None-Match` header matches `etag` (strong, weak, or `*`)."""
    headers = getattr(request, "headers", None)
    if not headers:
        return False
    raw = headers.get("If-None-Match") or headers.get("if-none-match")
    if not raw:
        return False
    for token in str(raw).split(","):
        candidate = token.strip()
        if candidate == "*":
            return True
        if candidate.startswith(("W/", "w/")):
            candidate = candidate[2:].strip()
        if candidate == etag:
            return True
    return False


def build_cached_jpeg_response(
    request: web.Request, jpeg_bytes: bytes, *, hit: bool
) -> web.Response:
    """Build a cached `image/jpeg` response with strong `ETag` and `304 Not Modified` support."""
    etag = f'"{hashlib.blake2s(jpeg_bytes, digest_size=8).hexdigest()}"'
    headers = {
        "Cache-Control": "private, max-age=300",
        "ETag": etag,
        "X-Latter-Cache": "HIT" if hit else "MISS",
    }
    if _if_none_match_matches(request, etag):
        return web.Response(status=HTTPStatus.NOT_MODIFIED, headers=headers)
    return web.Response(
        body=jpeg_bytes,
        content_type="image/jpeg",
        headers=headers,
    )


def _effective_artwork_speaker(
    hass: HomeAssistant, coordinator: LatterCoordinator
) -> str:
    """Return the speaker to read artwork from, avoiding stale target queues mid-transfer."""
    media = coordinator.media
    active = media.active_speaker
    src = media.transfer_hold_source_speaker
    hold_key = media.transfer_hold_track_key
    now_m = time.monotonic()
    if not (
        src
        and src != active
        and hold_key
        and now_m < float(media.transfer_hold_until)
        and (
            media.transfer_hold_in_flight
            or now_m < float(media.transfer_hold_spinup_until)
        )
    ):
        return active
    st_obj = hass.states.get(active)
    if st_obj is None:
        return src
    attrs = st_obj.attributes
    title = str(attrs.get("media_title") or "")
    artist = str(
        attrs.get("media_artist")
        or attrs.get("media_series_title")
        or attrs.get("media_album_artist")
        or ""
    )
    album = str(attrs.get("media_album_name") or "")
    cur_key = f"{title}|{artist}|{album}" if title else ""
    if cur_key != hold_key and (
        st_obj.state in (STATE_IDLE, STATE_OFF) or media.transfer_hold_in_flight
    ):
        return src
    return active


def _resolve_artwork_candidates_and_path(
    hass: HomeAssistant, coordinator: LatterCoordinator
) -> tuple[list[str], str | None]:
    """Return `(candidate_speakers, fallback_pic_path)` for `coordinator`."""
    eff_speaker = _effective_artwork_speaker(hass, coordinator)
    ma_counterpart = resolve_ma_counterpart_entity(hass, eff_speaker)
    candidates: list[str] = []
    for spk in (eff_speaker, ma_counterpart):
        if spk and spk not in candidates:
            candidates.append(spk)

    pic_path: str | None = None
    for spk in candidates:
        st_obj = hass.states.get(spk)
        if st_obj is None:
            continue
        attrs = st_obj.attributes
        cand_pic = (
            attrs.get("entity_picture_local")
            or attrs.get("entity_picture")
            or attrs.get("media_image_url")
        )
        if cand_pic:
            pic_path = str(cand_pic)
            break
    if not pic_path and coordinator.media.last_valid_raw_pic:
        pic_path = str(coordinator.media.last_valid_raw_pic)
    return candidates, pic_path


async def _async_try_entity_media_image(
    hass: HomeAssistant,
    request: web.Request,
    candidates: list[str],
    dims: tuple[int, int, bool],
    *,
    site_id: str = DEFAULT_SITE_ID,
) -> tuple[bytes | None, tuple[str, int, int, bool, float] | None, web.Response | None]:
    """Query `media_player` entity `async_get_media_image()`, returning `(raw_bytes, cache_key, early_response)`."""
    comp = hass.data.get(MEDIA_PLAYER_DATA_COMPONENT)
    get_entity = getattr(comp, "get_entity", None)
    if not callable(get_entity):
        return None, None, None

    width, height, circular = dims
    for spk in candidates:
        ent = get_entity(spk)
        get_img = getattr(ent, "async_get_media_image", None)
        if not callable(get_img):
            continue
        st_spk = hass.states.get(spk)
        tok = ""
        if st_spk is not None:
            attrs = st_spk.attributes
            tok = str(
                attrs.get("entity_picture_local")
                or attrs.get("entity_picture")
                or attrs.get("media_image_url")
                or ""
            )
            if not tok:
                title = str(attrs.get("media_title") or "").strip()
                artist = str(attrs.get("media_artist") or "").strip()
                album = str(attrs.get("media_album_name") or "").strip()
                if title or artist or album:
                    tok = f"{title}|{artist}|{album}"
        if tok:
            ent_cache_key = (f"ent:{spk}:{tok}", width, height, circular, 1.0)
            img_cache = get_site_runtime(hass, site_id).image_cache
            cached_ent = img_cache.get(img_cache.artwork, ent_cache_key)
            if cached_ent is not None:
                return (
                    None,
                    None,
                    build_cached_jpeg_response(request, cached_ent, hit=True),
                )
        try:
            async with asyncio.timeout(_UPSTREAM_TIMEOUT_S):
                img_data, _mime = await get_img()
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("async_get_media_image(%s) failed: %s", spk, err)
            img_data = None
        if img_data:
            if len(img_data) > MAX_UPSTREAM_IMAGE_BYTES:
                return (
                    None,
                    None,
                    web.Response(
                        status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                        text="Upstream artwork exceeds 8 MB limit",
                    ),
                )
            raw_bytes = bytes(img_data)
            cache_key = (
                (f"ent:{spk}:{tok}", width, height, circular, 1.0) if tok else None
            )
            return raw_bytes, cache_key, None
    return None, None, None


async def _async_download_local_artwork_bytes(
    hass: HomeAssistant, pic_url: str
) -> tuple[bytes | None, web.Response | None]:
    """Download bounded local HA artwork bytes without following redirects."""
    session = async_get_clientsession(hass)
    try:
        async with session.get(
            pic_url,
            timeout=ClientTimeout(total=_UPSTREAM_TIMEOUT_S),
            allow_redirects=False,
        ) as resp:
            if resp.status != HTTPStatus.OK:
                return None, web.Response(
                    status=HTTPStatus.BAD_GATEWAY,
                    text=f"Upstream returned {resp.status}",
                )
            if resp.content_length and resp.content_length > MAX_UPSTREAM_IMAGE_BYTES:
                return None, web.Response(
                    status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                    text="Upstream artwork exceeds 8 MB limit",
                )
            chunks = bytearray()
            async for chunk in resp.content.iter_chunked(_LOCAL_FETCH_CHUNK_BYTES):
                chunks.extend(chunk)
                if len(chunks) > MAX_UPSTREAM_IMAGE_BYTES:
                    return None, web.Response(
                        status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                        text="Upstream artwork exceeds 8 MB limit",
                    )
            return bytes(chunks), None
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Failed fetching local HA artwork from %s: %s", pic_url, err)
        return None, web.Response(
            status=HTTPStatus.BAD_GATEWAY, text="Upstream error"
        )


async def _async_fetch_local_ha_artwork(
    hass: HomeAssistant,
    request: web.Request,
    pic_path: str | None,
    dims: tuple[int, int, bool],
    *,
    site_id: str = DEFAULT_SITE_ID,
) -> tuple[bytes | None, tuple[str, int, int, bool, float] | None, web.Response | None]:
    """Fetch local `/` HA artwork path with redirect blocking and 8 MB byte ceiling."""
    if not pic_path:
        return None, None, web.Response(status=HTTPStatus.NOT_FOUND, text="No artwork")
    raw_pic = str(pic_path).strip()
    if not (raw_pic.startswith("/") and not raw_pic.startswith("//")):
        return (
            None,
            None,
            web.Response(
                status=HTTPStatus.FORBIDDEN,
                text="External artwork URLs are disabled",
            ),
        )
    try:
        base_url = get_url(hass, allow_internal=True, prefer_external=False)
    except (NoURLAvailableError, HomeAssistantError, ValueError):
        base_url = "http://127.0.0.1:8123"
    width, height, circular = dims
    pic_url = f"{base_url.rstrip('/')}{raw_pic}"
    cache_key = (pic_url, width, height, circular, 1.0)
    img_cache = get_site_runtime(hass, site_id).image_cache
    cached_bytes = img_cache.get(img_cache.artwork, cache_key)
    if cached_bytes is not None:
        return None, None, build_cached_jpeg_response(request, cached_bytes, hit=True)
    raw_bytes, err_resp = await _async_download_local_artwork_bytes(hass, pic_url)
    if err_resp is not None or raw_bytes is None:
        return None, None, err_resp
    return raw_bytes, cache_key, None


async def _async_serve_speaker_artwork(
    hass: HomeAssistant,
    request: web.Request,
    coordinator: LatterCoordinator,
) -> web.Response:
    """Fetch active speaker artwork strictly via HA Core `media_player` entity or local `/` HA paths (Zero-WAN)."""
    width, height, circular, shape_str = parse_render_params(
        request, coordinator, default_circle=None
    )
    if not coordinator.transport.verify_resource(
        f"artwork|{width}|{height}|{shape_str}",
        sig=request.query.get("sig"),
    ):
        return web.Response(status=HTTPStatus.FORBIDDEN, text="Invalid signature")

    candidates, pic_path = _resolve_artwork_candidates_and_path(hass, coordinator)
    dims = (width, height, circular)
    site_id = coordinator.site_id
    raw_bytes, cache_key, early_resp = await _async_try_entity_media_image(
        hass, request, candidates, dims, site_id=site_id
    )
    if early_resp is not None:
        return early_resp
    if raw_bytes is None:
        raw_bytes, cache_key, early_resp = await _async_fetch_local_ha_artwork(
            hass, request, pic_path, dims, site_id=site_id
        )
        if early_resp is not None or raw_bytes is None:
            return early_resp or web.Response(
                status=HTTPStatus.NOT_FOUND, text="No artwork"
            )

    try:
        jpeg_bytes = await async_transcode_to_baseline_jpeg(
            hass,
            raw_bytes,
            width,
            height,
            circular,
            1.0,
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Pillow decode/resize failed: %s", err)
        return web.Response(
            status=HTTPStatus.UNPROCESSABLE_ENTITY, text="Image processing error"
        )

    if cache_key is not None:
        img_cache = get_site_runtime(hass, site_id).image_cache
        img_cache.put(img_cache.artwork, cache_key, jpeg_bytes, MAX_ART_CACHE_ENTRIES)
    return build_cached_jpeg_response(request, jpeg_bytes, hit=False)


API_VA_ASSET_PROXY_PATH: Final = "/api/latter/va_asset/{target_device}"
_VA_ASSET_FILES: Final[dict[str, str]] = {"jazzy": "va_jazzy.lpk2"}
_VA_DATA_DIR: Final[Path] = Path(__file__).resolve().parent.parent / "data"


class LatterArtworkTranscoderView(HomeAssistantView):
    """Universal Baseline-JPEG artwork proxy (`/api/latter/artwork/{target_device}`)."""

    requires_auth = False
    url = API_ARTWORK_PROXY_PATH
    name = "api:latter:artwork_proxy"

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the universal artwork transcoder view."""
        self.hass = hass

    async def get(self, request: web.Request, target_device: str) -> web.Response:
        """Handle GET /api/latter/artwork/{target_device}?w=...&h=...&v=..."""
        if not is_private_or_loopback_client(request):
            return web.Response(
                status=HTTPStatus.FORBIDDEN,
                text="Artwork proxy requires local LAN client",
            )
        coordinator = resolve_coordinator(self.hass, target_device)
        if coordinator is None:
            return web.Response(
                status=HTTPStatus.NOT_FOUND, text="Unknown target device"
            )
        return await _async_serve_speaker_artwork(self.hass, request, coordinator)


class LatterVaAssetView(HomeAssistantView):
    """LAN-only signed LPK2 voice-character asset view (`/api/latter/va_asset/{target_device}`)."""

    requires_auth = False
    url = API_VA_ASSET_PROXY_PATH
    name = "api:latter:va_asset"

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the voice-character binary pack view."""
        self.hass = hass

    async def get(self, request: web.Request, target_device: str) -> web.Response:
        """Handle GET /api/latter/va_asset/{target_device}?id=jazzy&sig=..."""
        if not is_private_or_loopback_client(request):
            return web.Response(
                status=HTTPStatus.FORBIDDEN,
                text="Voice asset proxy requires local LAN client",
            )
        coordinator = resolve_coordinator(self.hass, target_device)
        if coordinator is None or coordinator.is_ble_tag:
            return web.Response(
                status=HTTPStatus.NOT_FOUND, text="Unknown target device"
            )
        asset_id = str(request.query.get("id") or "jazzy").strip().lower()
        filename = _VA_ASSET_FILES.get(asset_id)
        if not filename:
            return web.Response(
                status=HTTPStatus.NOT_FOUND, text="Unknown voice asset"
            )
        if not coordinator.transport.verify_resource(
            f"va_asset:{asset_id}",
            sig=request.query.get("sig"),
        ):
            return web.Response(
                status=HTTPStatus.FORBIDDEN, text="Invalid signature"
            )

        domain_data = get_domain_data(self.hass)
        raw_bytes = domain_data.va_asset_cache.get(asset_id)
        hit = raw_bytes is not None
        if raw_bytes is None:
            asset_path = _VA_DATA_DIR / filename
            try:
                raw_bytes = await self.hass.async_add_executor_job(
                    asset_path.read_bytes
                )
            except OSError:
                return web.Response(
                    status=HTTPStatus.NOT_FOUND, text="Voice asset unavailable"
                )
            domain_data.va_asset_cache[asset_id] = raw_bytes

        etag = f'"{hashlib.blake2s(raw_bytes, digest_size=8).hexdigest()}"'
        headers = {
            "Cache-Control": "private, max-age=86400",
            "ETag": etag,
            "X-Latter-Cache": "HIT" if hit else "MISS",
        }
        if _if_none_match_matches(request, etag):
            return web.Response(status=HTTPStatus.NOT_MODIFIED, headers=headers)
        return web.Response(
            body=raw_bytes,
            content_type="application/octet-stream",
            headers=headers,
        )
