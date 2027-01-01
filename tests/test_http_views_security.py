"""Tests for Latter HTTP views, HMAC signing, upload/stream limits, SSRF/LAN guards, and StreamHub branches."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
import contextlib
import io
import json
from pathlib import Path
import threading
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch
from urllib.parse import urlsplit

from aiohttp import web
from homeassistant.components import camera as ha_camera, ffmpeg as ha_ffmpeg
from homeassistant.helpers import aiohttp_client as ha_aiohttp_client
from homeassistant.setup import async_setup_component
from PIL import Image, ImageDraw, ImageFont
import pytest

from custom_components.latter.cameras import (
    capabilities as cap_mod,
    ingest_tiers as tiers_mod,
    stream_hub as hub_mod,
    transcode as transcode_mod,
)
from custom_components.latter.cameras.capabilities import (
    _resolve_platform_and_stream_kind,
    resolve_camera_capabilities,
)
from custom_components.latter.cameras.stream_hub import (
    MAX_STREAM_SUBSCRIBERS_PER_DEVICE,
    MAX_TOTAL_STREAM_SUBSCRIBERS,
    LatterCameraStreamHub,
    async_shutdown_camera_stream_hub,
    get_camera_stream_hub,
)
from custom_components.latter.cameras.transcode import (
    CameraFetchError,
    CameraIngest,
    CameraIngestLimitError,
    CameraSubscriber,
    CameraTranscodeError,
    LoopbackMjpegTransport,
    MjpegStreamParser,
    _apply_rotation,
    _draw_centered_line,
    _load_tile_font,
    async_resolve_ffmpeg_binary,
    async_terminate_ffmpeg_process,
    build_ffmpeg_video_cmd,
    compose_grid_frame,
    compute_contain_size,
    format_mjpeg_chunk,
    inspect_jpeg_header,
    is_allowed_stream_url,
    transcode_camera_frame,
)
from custom_components.latter.const import (
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_WALLPAPER_MODE,
    DAY_NIGHT_SKY_NATIVE_URL,
    DAY_NIGHT_SKY_PRESET_ID,
    SUBENTRY_DEVICE,
)
from custom_components.latter.http import (
    proxy_views,
    signing as signing_mod,
    wallpaper_views,
)
from custom_components.latter.http.camera_views import (
    LatterCameraGridView,
    LatterCameraSnapshotView,
    LatterCameraStreamView,
    _async_stream_mjpeg_iterator,
    _clamp_video_query_dim,
    _parse_grid_requested_cameras,
)
from custom_components.latter.http.intercom_views import (
    LatterIntercomDoorbellTxView,
    LatterIntercomWsView,
)
from custom_components.latter.http.proxy_views import (
    LatterArtworkTranscoderView,
    _resolve_artwork_candidates_and_path,
    is_private_or_loopback_client,
    parse_dimensions_and_shape,
)
from custom_components.latter.http.signing import (
    ON_DEMAND_TTL_SECONDS,
    PAYLOAD_TTL_DAYS,
    UrlSigner,
    camera_allowlist_hash,
    day_bucketed_expiry,
    exact_expiry,
    sign,
    verify,
)
from custom_components.latter.http.wallpaper_views import (
    LatterWallpaperProxyView,
    LatterWallpaperUploadView,
    _parse_multipart_float,
    _transcode_media_preview_jpeg,
    _transcode_photo_to_baseline_jpeg,
)
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_global_config,
    peek_domain_data,
    register_studio_subscriber,
)
from custom_components.latter.media_cache import (
    DEFAULT_MAX_IMAGE_SLOTS,
    MAX_MULTIPART_PARTS,
    MAX_UPSTREAM_IMAGE_BYTES,
)
from custom_components.latter.site_runtime import clear_site_http_caches
from custom_components.latter.wallpapers.models import (
    MAX_WALLPAPER_UPLOAD_BYTES,
    get_wallpaper_root,
)
from custom_components.latter.wallpapers.store import (
    async_refresh_wallpaper_cache,
    create_collection,
    delete_photo,
)
from tests.helpers import (
    install_camera_mocks,
    make_jpeg_bytes,
    make_subentry,
    mock_clientsession_get,
    register_entity,
)
from tests.helpers.http_and_media import (
    FakeFfmpegStdout,
    FakeFfmpegSubproc,
    MockHttpResponse,
    MultipartPartMock,
    MultipartRequestMock,
    NestedMultipartMock,
    extract_url_sig,
    make_mock_request,
    mint_camera_preview_url,
    no_mjpeg_stream,
)


def _make_sof0_stub(width: int = 320, height: int = 192) -> bytes:
    """Construct a minimal SOF0 + SOS header body for JPEG scanner boundary tests."""
    sof0 = (
        b"\xff\xc0"
        + (17).to_bytes(2, "big")
        + b"\x08"
        + height.to_bytes(2, "big")
        + width.to_bytes(2, "big")
        + b"\x03"
        + b"\x01\x22\x00"
        + b"\x02\x11\x01"
        + b"\x03\x11\x01"
    )
    sos = b"\xff\xda\x00\x08\x01\x01\x00\x00?\x00\x00"
    return sof0 + sos


# ---------------------------------------------------------------------------
# HMAC signing, HKDF subkeys, LAN IP proxy-hop guards, and ETag caching
# ---------------------------------------------------------------------------


def test_url_signer_hkdf_subkey_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    """UrlSigner caches derived HKDF-SHA256 subkeys per (secret, purpose, epoch) and invalidates on rotation."""
    calls: list[tuple[bytes, bytes, int]] = []
    real_derive = signing_mod.derive_purpose_subkey

    def _spy(secret: bytes, purpose: bytes, epoch: int = 0) -> bytes:
        calls.append((secret, purpose, epoch))
        return real_derive(secret, purpose, epoch)

    monkeypatch.setattr(signing_mod, "derive_purpose_subkey", _spy)
    fake_hass: Any = SimpleNamespace(data={})
    signer = UrlSigner(fake_hass, "entry_test", b"secret-alpha-32-bytes-0123456789")

    tok1 = signer.sign_payload_resource("wp:system|preset:ocean_waves|480|480|square")
    tok2 = signer.sign_payload_resource("wp:system|preset:aurora|480|480|square")
    assert signer.verify_resource("wp:system|preset:ocean_waves|480|480|square", tok1)
    assert signer.verify_resource("wp:system|preset:aurora|480|480|square", tok2)
    assert len(calls) == 1

    signer._hmac_secret = b"secret-beta--32-bytes-9876543210"
    tok3 = signer.sign_payload_resource("wp:system|preset:ocean_waves|480|480|square")
    assert signer.verify_resource("wp:system|preset:ocean_waves|480|480|square", tok3)
    assert len(calls) == 2


@pytest.mark.parametrize(
    ("remote", "headers", "expected"),
    [
        (None, None, False),
        ("", None, False),
        ("not-an-ip", None, False),
        ("93.184.216.34", None, False),
        ("::ffff:8.8.8.8", None, False),
        ("127.0.0.1", None, True),
        ("fe80::1%eth0", None, True),
        ("::ffff:192.168.1.5", None, True),
        ("127.0.0.1", {"X-Forwarded-For": "10.0.20.12, 192.168.1.1"}, True),
        ("127.0.0.1", {"X-Forwarded-For": "192.168.1.42, 127.0.0.1"}, True),
        ("127.0.0.1", {"X-Forwarded-For": "127.0.0.1, 203.0.113.5"}, False),
        ("127.0.0.1", {"X-Forwarded-For": "203.0.113.9, 127.0.0.1"}, False),
        ("127.0.0.1", {"X-Forwarded-For": "not-an-ip"}, False),
        (
            "127.0.0.1",
            [("X-Forwarded-For", "10.0.0.5"), ("X-Forwarded-For", "198.51.100.7")],
            False,
        ),
        ("127.0.0.1", {"X-Real-IP": "198.51.100.9"}, False),
        ("127.0.0.1", {"CF-Connecting-IP": "203.0.113.42"}, False),
        ("127.0.0.1", {"True-Client-IP": "198.51.100.10"}, False),
        ("127.0.0.1", {"Forwarded": "for=127.0.0.1, for=203.0.113.8"}, False),
        ("127.0.0.1", {"Forwarded": "for=_obfuscated"}, False),
        ("127.0.0.1", {"Forwarded": 'for="[fd00::1]:443";proto=https'}, True),
    ],
)
def test_lan_guard_client_ip_and_proxy_hops(remote: str | None, headers: Any, expected: bool) -> None:
    """All client IPs, X-Forwarded-For hops, and single-IP/Forwarded proxy headers must be private."""
    assert is_private_or_loopback_client(make_mock_request("/x", remote=remote, headers=headers)) is expected


async def test_url_signing_edge_branches(hass: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise UrlSigner LAN invalidation, network error fallback, default ports, and empty guards."""
    signer = UrlSigner(hass, "sub_signing_test", b"k" * 32)
    domain_data = get_domain_data(hass)
    domain_data.probed_lan_ip = "192.168.10.42"
    signer._cached_lan_base_url = "http://192.168.10.42:8123"
    signer._cached_lan_base_url_mono = 123.0

    signer.invalidate_lan_base_url()
    assert signer._cached_lan_base_url is None
    assert signer._cached_lan_base_url_mono == 0.0
    assert domain_data.probed_lan_ip == ""

    async def _fail_source_ip(_hass: Any) -> str:
        raise RuntimeError("adapter unavailable")

    monkeypatch.setattr(signing_mod.ha_network, "async_get_source_ip", _fail_source_ip)
    primed = await signer.async_prime_lan_base_url()
    assert primed.startswith("http")

    for raw_url, expected_base in (
        ("http://10.20.30.40:80", "http://10.20.30.40"),
        ("https://10.20.30.40:443", "https://10.20.30.40"),
    ):
        monkeypatch.setattr(signing_mod, "get_url", lambda *_a, _u=raw_url, **_kw: _u)
        signer.invalidate_lan_base_url()
        assert signer.get_lan_base_url() == expected_base

    assert signer.build_camera_snapshot_url("dev", "", 466, 466, "circle") == ""
    assert signer.build_camera_snapshot_url("dev", None, 466, 466, "circle") == ""
    assert signer.build_camera_allowlist_snapshot_url("dev", ["  ", ""], None, 466, 466, "circle") == ""
    assert signer.build_intercom_ws_url("dev", "  ") == ""
    assert signer.build_intercom_doorbell_tx_url("  ") == ""
    assert signer.build_wallpaper_url("dev", "   ", 466, 466, "square") == ""
    assert (
        signer.build_wallpaper_url("dev", DAY_NIGHT_SKY_PRESET_ID, 466, 466, "square", mode="wallpaper")
        == DAY_NIGHT_SKY_NATIVE_URL
    )
    assert signer.build_media_preview_url("", "pic.jpg") == ""
    assert signer.build_media_preview_url("local", "   ") == ""


async def test_hmac_rotation_and_zero_device_system_wallpaper_views(hass: Any, setup_latter_hub: Any) -> None:
    """Verify 48h rotatable HMAC signing and zero-device 'system' wallpaper preview views."""
    assert PAYLOAD_TTL_DAYS == 2
    assert ON_DEMAND_TTL_SECONDS == 600
    assert MAX_WALLPAPER_UPLOAD_BYTES == 15 * 1024 * 1024

    exp_day = day_bucketed_expiry(1_000_000, PAYLOAD_TTL_DAYS)
    sig_day = sign(b"secret_a", "pocket", "wallpaper:preset:aurora|466|466|circle", exp_day)
    assert verify(
        b"secret_a",
        "pocket",
        "wallpaper:preset:aurora|466|466|circle",
        sig_day,
        1_000_060,
    )
    assert not verify(
        b"secret_b",
        "pocket",
        "wallpaper:preset:aurora|466|466|circle",
        sig_day,
        1_000_060,
    )

    exp_short = exact_expiry(1_000_000, ON_DEMAND_TTL_SECONDS)
    sig_ondemand = sign(b"secret_a", "pocket", "camera_audio:camera.front", exp_short)
    assert not verify(b"secret_a", "pocket", "camera_audio:camera.front", sig_ondemand, 1_001_000)

    entry0, sys0, coord0 = await setup_latter_hub(hass, with_device=False)
    assert coord0 is None
    wp_view = LatterWallpaperProxyView(hass)
    sys_sig = sys0.url_signer.sign_payload_resource(
        "wallpaper:preset:forest_mountains|466|466|square|wallpaper"
    )
    resp_sys = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/system?src=preset:forest_mountains&w=466&h=466&mode=wallpaper&sig={sys_sig}"
        ),
        "system",
    )
    assert resp_sys.status == 200
    assert resp_sys.content_type == "image/jpeg"

    for bad_url in (
        f"/api/latter/wallpaper/system?src=preset:forest_mountains&w=466&h=466&mode=screensaver&sig={sys_sig}",
        "/api/latter/wallpaper/system?src=preset:forest_mountains&w=466&h=466&sig=invalid",
    ):
        assert (await wp_view.get(make_mock_request(bad_url), "system")).status == 403

    dns_split_sig = sys0.url_signer.sign_payload_resource(
        f"wallpaper:{DAY_NIGHT_SKY_PRESET_ID}|240|240|square|wallpaper"
    )
    resp_dns_split = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/system?src={DAY_NIGHT_SKY_PRESET_ID}&w=240&h=240&mode=wallpaper&sig={dns_split_sig}"
        ),
        "system",
    )
    assert resp_dns_split.status == 200
    assert resp_dns_split.content_type == "image/jpeg"

    hass.states.async_set("sun.sun", "below_horizon")
    dns_ss_sig = sys0.url_signer.sign_payload_resource(
        f"wallpaper:{DAY_NIGHT_SKY_PRESET_ID}|240|240|square|screensaver"
    )
    resp_dns_ss = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/system?src={DAY_NIGHT_SKY_PRESET_ID}&w=240&h=240&mode=screensaver&sig={dns_ss_sig}"
        ),
        "system",
    )
    assert resp_dns_ss.status == 200
    assert await hass.config_entries.async_unload(entry0.entry_id) is True


async def test_hkdf_subkeys_stream_caps_and_lan_wallpaper(hass: Any, setup_latter_hub: Any) -> None:
    """Verify HKDF assets vs privacy subkeys, stream subscriber caps/revocation, and LAN-only wallpaper."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    secret = bytes.fromhex("ab" * 32)
    signer = UrlSigner(hass, "sub_pocket", secret)

    asset_sig = signer.sign_payload_resource("wallpaper:preset:ocean|466|466|circle|wallpaper")
    cam_sig = signer.sign_payload_resource("camera:camera.porch|466|466|circle")
    assert signer.verify_resource("wallpaper:preset:ocean|466|466|circle|wallpaper", asset_sig) is True
    assert signer.verify_resource("camera:camera.porch|466|466|circle", cam_sig) is True

    get_domain_data(hass).privacy_subkey_epoch += 1
    assert signer.verify_resource("wallpaper:preset:ocean|466|466|circle|wallpaper", asset_sig) is True
    assert signer.verify_resource("camera:camera.porch|466|466|circle", cam_sig) is False

    hub = get_camera_stream_hub(hass)
    assert MAX_STREAM_SUBSCRIBERS_PER_DEVICE == 4
    assert MAX_TOTAL_STREAM_SUBSCRIBERS == 32
    ev1, ev2, ev3, ev4 = (hub._register_stream_handle(coord.subentry_id) for _ in range(4))
    assert not any(ev.is_set() for ev in (ev1, ev2, ev3, ev4))
    ev5 = hub._register_stream_handle(coord.subentry_id)
    assert ev1.is_set()
    assert not any(ev.is_set() for ev in (ev2, ev3, ev4, ev5))
    assert hub.revoke_device_streams(coord.subentry_id) == 4
    assert all(ev.is_set() for ev in (ev2, ev3, ev4, ev5))
    for ev in (ev2, ev3, ev4, ev5):
        hub._unregister_stream_handle(coord.subentry_id, ev)

    view = LatterWallpaperProxyView(hass)
    req_wan_dev = SimpleNamespace(
        remote="8.8.8.8",
        headers={},
        query={"src": "preset:ocean_waves", "sig": "bad"},
        match_info={"target_device": coord.subentry_id},
    )
    assert (await view.get(req_wan_dev, coord.subentry_id)).status == 403
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_etag_and_if_none_match_on_artwork_and_wallpaper_views(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Artwork and wallpaper views emit strong ETag headers and return 304 Not Modified on If-None-Match."""
    clear_site_http_caches(hass)
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        wp_view = LatterWallpaperProxyView(hass)
        wp_src = "preset:forest_mountains"
        wp_sig = coord.transport.sign_payload_resource(f"wallpaper:{wp_src}|120|120|square|wallpaper")
        wp_url = (
            f"/api/latter/wallpaper/{coord.device_slug}"
            f"?src={wp_src}&w=120&h=120&shape=square&mode=wallpaper&sig={wp_sig}"
        )
        r_wp_miss = await wp_view.get(make_mock_request(wp_url), coord.device_slug)
        assert r_wp_miss.status == 200
        assert r_wp_miss.headers.get("X-Latter-Cache") == "MISS"
        wp_etag = r_wp_miss.headers.get("ETag")
        assert wp_etag is not None
        assert wp_etag.startswith('"')
        assert wp_etag.endswith('"')
        assert r_wp_miss.body

        for hdrs in (
            {"If-None-Match": wp_etag},
            {"if-none-match": f"W/{wp_etag}"},
            {"If-None-Match": "*"},
        ):
            r_304 = await wp_view.get(make_mock_request(wp_url, headers=hdrs), coord.device_slug)
            assert r_304.status == 304
            assert r_304.headers.get("ETag") == wp_etag
            assert r_304.headers.get("X-Latter-Cache") == "HIT"
            assert not r_304.body

        r_wp_mismatch = await wp_view.get(
            make_mock_request(wp_url, headers={"If-None-Match": '"0000000000000000"'}),
            coord.device_slug,
        )
        assert r_wp_mismatch.status == 200
        assert r_wp_mismatch.headers.get("X-Latter-Cache") == "HIT"
        assert r_wp_mismatch.body == r_wp_miss.body

        spk = "media_player.etag_speaker"
        coord.media.active_speaker = spk
        hass.states.async_set(
            spk,
            "playing",
            {
                "media_title": "ETag Song",
                "entity_picture": "/api/media_player_proxy/etag",
            },
        )
        art_jpg = make_jpeg_bytes(96, 96, color=(40, 120, 200))

        class _FakeEnt:
            async def async_get_media_image(self) -> tuple[bytes, str]:
                return art_jpg, "image/jpeg"

        hass.data["media_player"] = SimpleNamespace(get_entity=lambda eid: _FakeEnt() if eid == spk else None)
        art_view = LatterArtworkTranscoderView(hass)
        art_sig = coord.transport.sign_payload_resource("artwork|96|96|square")
        art_url = f"/api/latter/artwork/{coord.device_slug}?w=96&h=96&shape=square&sig={art_sig}"

        r_art_miss = await art_view.get(make_mock_request(art_url), coord.device_slug)
        assert r_art_miss.status == 200
        assert r_art_miss.headers.get("X-Latter-Cache") == "MISS"
        art_etag = r_art_miss.headers.get("ETag")
        assert art_etag is not None
        assert art_etag.startswith('"')

        r_art_304 = await art_view.get(
            make_mock_request(art_url, headers={"If-None-Match": art_etag}),
            coord.device_slug,
        )
        assert r_art_304.status == 304
        assert r_art_304.headers.get("ETag") == art_etag
        assert r_art_304.headers.get("X-Latter-Cache") == "HIT"
    finally:
        clear_site_http_caches(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_adversarial_cross_device_replay_and_query_tamper(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject cross-device signature replay and query parameter tampering across all signed HTTP views."""
    install_camera_mocks(monkeypatch)
    entry, _sys_obj_init, _coord_a_init = await setup_latter_hub(hass)
    dev_b, mac_b = make_esphome_device(
        hass, slug="desk_b", mac="aa:bb:cc:dd:ee:02", name="Desk Display", stationary=1
    )
    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            subentry_id="sub_desk_b",
            subentry_type=SUBENTRY_DEVICE,
            title="Desk Display",
            unique_id=mac_b,
            data={
                CONF_ESPHOME_DEVICE_ID: dev_b.id,
                "mac": mac_b,
                CONF_DEVICE_SLUG: "desk_b",
            },
        ),
    )
    await hass.async_block_till_done()
    sys_obj = entry.runtime_data
    coord_a = sys_obj.coordinators["sub_pocket"]
    coord_b = sys_obj.coordinators["sub_desk_b"]

    get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.porch"]
    hass.states.async_set("camera.porch", "streaming", {"friendly_name": "Porch"})

    wp_view = LatterWallpaperProxyView(hass)
    art_view = LatterArtworkTranscoderView(hass)
    snap_view = LatterCameraSnapshotView(hass)
    stream_view = LatterCameraStreamView(hass)
    grid_view = LatterCameraGridView(hass)
    ws_view = LatterIntercomWsView(hass)
    tx_view = LatterIntercomDoorbellTxView(hass)

    sig_wp_a = coord_a.transport.sign_payload_resource(
        "wallpaper:preset:forest_mountains|466|466|circle|wallpaper"
    )
    sig_art_a = coord_a.transport.sign_payload_resource("artwork|466|466|square")
    sig_cam_a = extract_url_sig(
        mint_camera_preview_url(coord_a, "camera.porch", target_device=coord_a.device_slug)
    )
    sig_stream_a = extract_url_sig(coord_a.transport.build_camera_stream_url())
    sig_grid_a = extract_url_sig(coord_a.transport.build_camera_grid_url())
    sig_ws_a = coord_a.transport.sign_on_demand_resource("intercom_ws:ic_99")
    sig_tx_a = coord_a.transport.sign_on_demand_resource("intercom_tx:ic_99")

    # Cross-device replay (coord_a token presented to coord_b) and query-param tampering on coord_a
    rejection_cases: tuple[tuple[Any, str, str], ...] = (
        (
            wp_view,
            f"/api/latter/wallpaper/{coord_b.device_slug}?src=preset:forest_mountains&w=466&h=466&shape=circle&mode=wallpaper&sig={sig_wp_a}",
            coord_b.device_slug,
        ),
        (
            art_view,
            f"/api/latter/artwork/{coord_b.device_slug}?w=466&h=466&shape=square&sig={sig_art_a}",
            coord_b.device_slug,
        ),
        (
            snap_view,
            mint_camera_preview_url(
                coord_b,
                "camera.porch",
                target_device=coord_b.device_slug,
                sig_override=sig_cam_a,
            ),
            coord_b.device_slug,
        ),
        (
            stream_view,
            f"/api/latter/camera_stream/{coord_b.device_slug}?entity_id=camera.porch&sig={sig_stream_a}",
            coord_b.device_slug,
        ),
        (
            grid_view,
            f"/api/latter/camera_grid/{coord_b.device_slug}?cameras=camera.porch&sig={sig_grid_a}",
            coord_b.device_slug,
        ),
        (
            ws_view,
            f"/api/latter/intercom/ws/{coord_b.device_slug}?call_id=ic_99&sig={sig_ws_a}",
            coord_b.device_slug,
        ),
        (
            wp_view,
            f"/api/latter/wallpaper/{coord_a.device_slug}?src=preset:ocean_waves&w=466&h=466&shape=circle&mode=wallpaper&sig={sig_wp_a}",
            coord_a.device_slug,
        ),
        (
            wp_view,
            f"/api/latter/wallpaper/{coord_a.device_slug}?src=preset:forest_mountains&w=480&h=466&shape=circle&mode=wallpaper&sig={sig_wp_a}",
            coord_a.device_slug,
        ),
        (
            art_view,
            f"/api/latter/artwork/{coord_a.device_slug}?w=480&h=466&shape=square&sig={sig_art_a}",
            coord_a.device_slug,
        ),
        (
            snap_view,
            mint_camera_preview_url(
                coord_a,
                "camera.porch",
                target_device=coord_a.device_slug,
                query_width=480,
            ),
            coord_a.device_slug,
        ),
        (
            ws_view,
            f"/api/latter/intercom/ws/{coord_a.device_slug}?call_id=ic_other&sig={sig_ws_a}",
            coord_a.device_slug,
        ),
    )
    for view_obj, req_url, slug in rejection_cases:
        assert (await view_obj.get(make_mock_request(req_url), slug)).status == 403

    r_tx_tamper = await tx_view.get(
        make_mock_request(f"/api/latter/intercom/tx/ic_other?sig={sig_tx_a}"),
        "ic_other",
    )
    assert r_tx_tamper.status in (403, 404)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Wallpaper upload RBAC/limits, Wallpaper proxy scaling/singleflight, VA asset
# ---------------------------------------------------------------------------


async def test_wallpaper_upload_rbac_limits_and_proxy_views(hass: Any, setup_latter_hub: Any) -> None:
    """Verify LatterWallpaperUploadView RBAC, 15 MB cap, crop metadata, LRU cache, and manifest scaling."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    upload_view = LatterWallpaperUploadView(hass)
    wp_view = LatterWallpaperProxyView(hass)
    jpeg_raw = make_jpeg_bytes(120, 120)

    nested_stub = NestedMultipartMock()
    ignored_part = MultipartPartMock("ignored_meta", text_val="noop")

    # RBAC, size, format, and zero-legacy multipart validation matrix
    upload_rejections: tuple[tuple[MultipartRequestMock, int], ...] = (
        (MultipartRequestMock(is_admin=None, parts=[]), 403),
        (MultipartRequestMock(is_admin=False, parts=[]), 403),
        (MultipartRequestMock(is_admin=True, parts=None), 400),
        (
            MultipartRequestMock(is_admin=True, parts=[MultipartPartMock("name", text_val="Empty")]),
            400,
        ),
        (
            MultipartRequestMock(
                is_admin=True,
                parts=[],
                content_length=MAX_WALLPAPER_UPLOAD_BYTES + 200_000,
            ),
            413,
        ),
        (
            MultipartRequestMock(
                is_admin=True,
                parts=[
                    MultipartPartMock(
                        "file",
                        oversize_chunks=(MAX_WALLPAPER_UPLOAD_BYTES // 65536) + 2,
                    )
                ],
            ),
            413,
        ),
        (
            MultipartRequestMock(parts=[MultipartPartMock("crop_x", text_val="9" * 80)]),
            413,
        ),
        (
            MultipartRequestMock(
                is_admin=True,
                parts=[MultipartPartMock("file", file_bytes=b"NOT_AN_IMAGE_PAYLOAD", filename="bad.jpg")],
            ),
            422,
        ),
        (
            MultipartRequestMock(
                is_admin=True,
                parts=[
                    MultipartPartMock("scope", text_val="device"),
                    MultipartPartMock("subentry_id", text_val="sub_unknown_ghost"),
                    MultipartPartMock("file", file_bytes=jpeg_raw, filename="ghost.jpg"),
                ],
            ),
            400,
        ),
        (
            MultipartRequestMock(
                parts=[
                    MultipartPartMock("device_slug", text_val="ghost_panel"),
                    MultipartPartMock("file", file_bytes=jpeg_raw, filename="g.jpg"),
                ]
            ),
            400,
        ),
        (
            MultipartRequestMock(
                parts=[MultipartPartMock("extra", text_val="x") for _ in range(MAX_MULTIPART_PARTS + 1)]
            ),
            400,
        ),
        (
            MultipartRequestMock(
                parts=[
                    nested_stub,
                    MultipartPartMock("file", file_bytes=jpeg_raw, filename="nested.jpg"),
                ]
            ),
            400,
        ),
        (
            MultipartRequestMock(
                parts=[
                    ignored_part,
                    MultipartPartMock("file", file_bytes=jpeg_raw, filename="unk.jpg"),
                ]
            ),
            400,
        ),
        (
            MultipartRequestMock(
                parts=[
                    MultipartPartMock("file", file_bytes=jpeg_raw, filename="a.jpg"),
                    MultipartPartMock("file", file_bytes=jpeg_raw, filename="b.jpg"),
                ]
            ),
            400,
        ),
    )
    for req_mock, expected_status in upload_rejections:
        assert (await upload_view.post(req_mock)).status == expected_status  # type: ignore[arg-type]
    assert nested_stub.released is True
    assert ignored_part.released is True

    # Valid System Photo Library upload with crop, name, and collection metadata (200)
    col_rec = create_collection(hass, "Uploads")
    r_200_lib = await upload_view.post(
        MultipartRequestMock(
            is_admin=True,
            parts=[
                MultipartPartMock("crop_x", text_val="0.3"),
                MultipartPartMock("crop_y", text_val="0.7"),
                MultipartPartMock("crop_zoom", text_val="1.5"),
                MultipartPartMock("name", text_val="Golden Sunset"),
                MultipartPartMock("collection_id", text_val=col_rec["id"]),
                MultipartPartMock("file", file_bytes=jpeg_raw, filename="sunset.jpg"),
            ],
        )  # type: ignore[arg-type]
    )
    assert r_200_lib.status == 200
    body_dev = json.loads(r_200_lib.body.decode("utf-8"))
    assert body_dev["ok"] is True
    assert "wallpapers" not in body_dev
    assert "system_wallpapers" not in body_dev
    assert body_dev["id"] == body_dev["photo_id"]
    assert isinstance(body_dev["wallpaper_token"], int)
    assert body_dev["photo"]["orig_url"]
    assert body_dev["photo"]["thumb_url"]
    uploaded_src = body_dev["photo_id"]
    assert uploaded_src.startswith("photo:")
    assert body_dev["photo"]["name"] == "Golden Sunset"
    assert body_dev["photo"]["crop"] == {"x": 0.3, "y": 0.7, "zoom": 1.5}
    assert body_dev["photo"]["collections"] == [col_rec["id"]]

    # Upload without collection_id rebinds coordinators using virtual collections (__all__) and notifies Studio
    coord.prefs.update_device_config(
        {
            **coord.device_data,
            "wallpaper_mode": "collection",
            "wallpaper_collection": "__all__",
        },
        mark_applied=True,
    )
    studio_pushes: list[int] = []
    unsub_studio = register_studio_subscriber(hass, lambda: studio_pushes.append(1))
    try:
        with patch.object(coord.visuals, "bind_wallpaper_cycle_timer") as rebind_spy:
            r_200_uncat = await upload_view.post(
                MultipartRequestMock(
                    is_admin=True,
                    parts=[
                        MultipartPartMock("name", text_val="Virtual Pool Photo"),
                        MultipartPartMock("file", file_bytes=jpeg_raw, filename="virtual.jpg"),
                    ],
                )  # type: ignore[arg-type]
            )
    finally:
        unsub_studio()
    assert r_200_uncat.status == 200
    assert rebind_spy.call_count == 1
    assert len(studio_pushes) == 1
    uncat_id = json.loads(r_200_uncat.body.decode("utf-8"))["photo_id"]
    assert delete_photo(hass, uncat_id) is True

    # Proxy serves the uploaded wallpaper & hits LRU cache on second request
    dev_sig = coord.transport.sign_payload_resource(f"wallpaper:{uploaded_src}|466|466|circle|wallpaper")
    wp_req_url = (
        f"/api/latter/wallpaper/{coord.device_slug}"
        f"?src={uploaded_src}&w=466&h=466&mode=wallpaper&sig={dev_sig}"
    )
    r_wp_miss = await wp_view.get(make_mock_request(wp_req_url), coord.device_slug)
    assert r_wp_miss.status == 200
    assert r_wp_miss.headers["X-Latter-Cache"] == "MISS"

    r_wp_hit = await wp_view.get(make_mock_request(wp_req_url), coord.device_slug)
    assert r_wp_hit.status == 200
    assert r_wp_hit.headers["X-Latter-Cache"] == "HIT"

    # Screensaver mode (darken=1.0) serves brighter pixels than wallpaper mode (darken=0.78)
    ss_sig = coord.transport.sign_payload_resource(f"wallpaper:{uploaded_src}|466|466|square|screensaver")
    r_ss = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/{coord.device_slug}?src={uploaded_src}&w=466&h=466&shape=square&mode=screensaver&sig={ss_sig}"
        ),
        coord.device_slug,
    )
    assert r_ss.status == 200
    with (
        Image.open(io.BytesIO(r_wp_miss.body)) as im_wp,
        Image.open(io.BytesIO(r_ss.body)) as im_ss,
    ):
        assert sum(im_ss.getpixel((233, 233))) > sum(im_wp.getpixel((233, 233)))

    orig_sig = coord.transport.sign_payload_resource(f"wallpaper:{uploaded_src}|1200|1200|square|original")
    r_orig = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/{coord.device_slug}?src={uploaded_src}&w=1200&h=1200&shape=square&mode=original&sig={orig_sig}"
        ),
        coord.device_slug,
    )
    assert r_orig.status == 200

    # Signed `/media` preview thumbnail + traversal rejection
    media_dir = Path(hass.config.config_dir) / "media_test"
    media_dir.mkdir(parents=True, exist_ok=True)
    (media_dir / "sample.jpg").write_bytes(make_jpeg_bytes(1280, 960))
    hass.config.media_dirs = {"local": str(media_dir)}
    m_url = sys_obj.url_signer.build_media_preview_url("local", "sample.jpg", 160, 160)
    r_media_ok = await wp_view.get(make_mock_request(m_url), "system")
    assert r_media_ok.status == 200
    assert r_media_ok.content_type == "image/jpeg"
    with Image.open(io.BytesIO(r_media_ok.body)) as im_thumb:
        assert im_thumb.size == (160, 160)

    bad_m_sig = sys_obj.url_signer.sign_on_demand_resource(
        "media_preview:local|../secret.jpg|160|160", ttl_s=600
    )
    r_media_trav = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/system?media_root=local&media_path=../secret.jpg&w=160&h=160&sig={bad_m_sig}"
        ),
        "system",
    )
    assert r_media_trav.status == 404

    # Manifest dimension matrix across 720x720, 1280x800, 320x480, 1024x600, 1920x1200, 1920x1920
    coord.prefs.update_device_config(
        {
            **coord.device_data,
            "wallpaper_mode": "single",
            "wallpaper_source": uploaded_src,
        }
    )
    coord.runtime.hello_manifest = {
        "v": 2,
        "contract": 1,
        "w": 720,
        "h": 720,
        "shape": "square",
        "display": 1,
    }
    assert coord.art_dimensions == (720, 720)
    assert coord.wallpaper_dimensions == (720, 720)
    wp_720_url = coord.visuals.build_wallpaper_url()
    assert "w=720&h=720&shape=square&mode=wallpaper" in wp_720_url
    r_wp_720 = await wp_view.get(make_mock_request(wp_720_url), coord.device_slug)
    assert r_wp_720.status == 200
    with Image.open(io.BytesIO(r_wp_720.body)) as img_720:
        assert img_720.size == (720, 720)

    sig_720 = extract_url_sig(wp_720_url)
    r_wp_720_default = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/{coord.device_slug}?src={uploaded_src}&shape=square&mode=wallpaper&sig={sig_720}"
        ),
        coord.device_slug,
    )
    assert r_wp_720_default.status == 200
    with Image.open(io.BytesIO(r_wp_720_default.body)) as img_720_def:
        assert img_720_def.size == (720, 720)

    coord.runtime.hello_manifest = {
        "v": 2,
        "contract": 1,
        "w": 1280,
        "h": 800,
        "shape": "rect",
        "art_edge": 800,
        "display": 1,
    }
    assert coord.display_shape == "square"
    assert coord.art_dimensions == (800, 800)
    assert coord.wallpaper_dimensions == (1280, 800)
    wp_1280_url = coord.visuals.build_wallpaper_url()
    assert "w=1280&h=800&shape=square&mode=wallpaper" in wp_1280_url
    r_wp_1280 = await wp_view.get(make_mock_request(wp_1280_url), coord.device_slug)
    assert r_wp_1280.status == 200
    with Image.open(io.BytesIO(r_wp_1280.body)) as img_1280:
        assert img_1280.size == (1280, 800)

    for manifest_spec, expected_art, expected_wp in (
        (
            {
                "v": 2,
                "contract": 1,
                "w": 320,
                "h": 480,
                "shape": "rect",
                "art_edge": 320,
                "display": 1,
            },
            (320, 320),
            (320, 480),
        ),
        (
            {"v": 2, "contract": 1, "w": 1024, "h": 600, "shape": "rect", "display": 1},
            (600, 600),
            (1024, 600),
        ),
        (
            {
                "v": 2,
                "contract": 1,
                "w": 1920,
                "h": 1200,
                "shape": "rect",
                "display": 1,
            },
            (800, 800),
            (1280, 800),
        ),
        (
            {
                "v": 2,
                "contract": 1,
                "w": 1920,
                "h": 1920,
                "shape": "square",
                "display": 1,
            },
            (1280, 1280),
            (1280, 1280),
        ),
    ):
        coord.runtime.hello_manifest = manifest_spec
        assert coord.art_dimensions == expected_art
        assert coord.wallpaper_dimensions == expected_wp

    assert delete_photo(hass, uploaded_src) is True
    await async_refresh_wallpaper_cache(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wallpaper_views_proxy_and_singleflight_edge_branches(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise wallpaper proxy error/cache paths, original aspect downscale, singleflight, and Semaphore(2)."""
    clear_site_http_caches(hass)
    wp_view = LatterWallpaperProxyView(hass)

    for uninit_url in (
        "/api/latter/wallpaper/system?media_root=local&media_path=a.jpg&sig=bad",
        "/api/latter/wallpaper/system?src=preset:forest_mountains&sig=bad",
    ):
        assert (await wp_view.get(make_mock_request(uninit_url), "system")).status == 404

    wide_jpeg = make_jpeg_bytes(400, 200)
    downscaled_orig = _transcode_photo_to_baseline_jpeg(wide_jpeg, 128, 128, original_aspect=True)
    with Image.open(io.BytesIO(downscaled_orig)) as im_down:
        assert im_down.size == (128, 64)

    media_dir = Path(hass.config.config_dir) / "media_cov_test"
    media_dir.mkdir(parents=True, exist_ok=True)
    empty_file = media_dir / "empty.jpg"
    empty_file.write_bytes(b"")
    with pytest.raises(ValueError, match="15 MB"):
        _transcode_media_preview_jpeg(empty_file, 160, 160)

    assert _parse_multipart_float("not-a-float", 0.5) == 0.5
    assert _parse_multipart_float("nan", 0.5) == 0.5

    entry, sys_obj, coord = await setup_latter_hub(hass)
    try:
        (media_dir / "ok.jpg").write_bytes(wide_jpeg)
        hass.config.media_dirs = {"local": str(media_dir)}

        for url_str, slug, expected_status in (
            (
                f"/api/latter/wallpaper/{coord.device_slug}?media_root=local&media_path=ok.jpg&sig=x",
                coord.device_slug,
                403,
            ),
            (
                "/api/latter/wallpaper/system?media_root=local&media_path=ok.jpg&sig=bad",
                "system",
                403,
            ),
            (
                sys_obj.url_signer.build_media_preview_url("local", "empty.jpg", 160, 160),
                "system",
                422,
            ),
        ):
            assert (await wp_view.get(make_mock_request(url_str), slug)).status == expected_status

        ok_m_url = sys_obj.url_signer.build_media_preview_url("local", "ok.jpg", 160, 160)
        r_m_miss = await wp_view.get(make_mock_request(ok_m_url), "system")
        assert r_m_miss.status == 200
        assert r_m_miss.headers["X-Latter-Cache"] == "MISS"
        r_m_hit = await wp_view.get(make_mock_request(ok_m_url), "system")
        assert r_m_hit.status == 200
        assert r_m_hit.headers["X-Latter-Cache"] == "HIT"

        # Singleflight coalescing + Semaphore(2) bounded concurrency for concurrent `/media` previews
        for idx in range(5):
            (media_dir / f"batch_{idx}.jpg").write_bytes(wide_jpeg)

        orig_preview_fn = wallpaper_views._transcode_media_preview_jpeg
        singleflight_calls = 0
        sf_gate = threading.Event()
        sf_entered = threading.Event()

        def _gated_singleflight(fp: Path, w: int, h: int, *, budget: Any = None) -> bytes:
            nonlocal singleflight_calls
            singleflight_calls += 1
            sf_entered.set()
            sf_gate.wait(timeout=2.0)
            return orig_preview_fn(fp, w, h, budget=budget)

        sf_url = sys_obj.url_signer.build_media_preview_url("local", "batch_0.jpg", 160, 160)
        with monkeypatch.context() as mp:
            mp.setattr(wallpaper_views, "_transcode_media_preview_jpeg", _gated_singleflight)
            tasks = [asyncio.create_task(wp_view.get(make_mock_request(sf_url), "system")) for _ in range(3)]
            await asyncio.to_thread(sf_entered.wait, 2.0)
            await asyncio.sleep(0.02)
            sf_gate.set()
            res_sf = await asyncio.gather(*tasks)
        assert singleflight_calls == 1
        assert all(r.status == 200 for r in res_sf)
        assert res_sf[0].body == res_sf[1].body == res_sf[2].body

        active_conc = 0
        peak_conc = 0
        conc_lock = threading.Lock()

        def _tracked_preview(fp: Path, w: int, h: int, *, budget: Any = None) -> bytes:
            nonlocal active_conc, peak_conc
            with conc_lock:
                active_conc += 1
                peak_conc = max(peak_conc, active_conc)
            try:
                time.sleep(0.03)
                return orig_preview_fn(fp, w, h, budget=budget)
            finally:
                with conc_lock:
                    active_conc -= 1

        distinct_urls = [
            sys_obj.url_signer.build_media_preview_url("local", f"batch_{i}.jpg", 160, 160)
            for i in range(1, 5)
        ]
        with monkeypatch.context() as mp:
            mp.setattr(wallpaper_views, "_transcode_media_preview_jpeg", _tracked_preview)
            res_conc = await asyncio.gather(
                *(wp_view.get(make_mock_request(u), "system") for u in distinct_urls)
            )
        assert all(r.status == 200 for r in res_conc)
        assert peak_conc <= DEFAULT_MAX_IMAGE_SLOTS

        # Wallpaper proxy validation & disk/preset error branches
        coord.prefs.update_device_config({**coord.device_data, CONF_WALLPAPER_MODE: "off"})
        orig_dir = get_wallpaper_root(hass) / "originals"
        orig_dir.mkdir(parents=True, exist_ok=True)
        corrupt_path = orig_dir / "corrupt_1234.jpg"
        corrupt_path.write_bytes(b"NOT_JPEG_DATA")
        missing_sig = sys_obj.url_signer.sign_payload_resource(
            "wallpaper:photo:missing_1234|240|240|square|wallpaper"
        )
        corrupt_sig = sys_obj.url_signer.sign_payload_resource(
            "wallpaper:photo:corrupt_1234|240|240|square|wallpaper"
        )
        bad_src_sig = sys_obj.url_signer.sign_payload_resource(
            "wallpaper:ftp://unsupported|240|240|square|wallpaper"
        )

        for req_url, slug, expected_status in (
            (
                "/api/latter/wallpaper/system?mode=bogus&src=preset:forest_mountains",
                "system",
                400,
            ),
            ("/api/latter/wallpaper/system?mode=wallpaper", "system", 404),
            (
                "/api/latter/wallpaper/nonexistent_dev?src=preset:forest_mountains",
                "nonexistent_dev",
                404,
            ),
            (f"/api/latter/wallpaper/{coord.device_slug}", coord.device_slug, 404),
            (
                f"/api/latter/wallpaper/system?src=photo:missing_1234&w=240&h=240&sig={missing_sig}",
                "system",
                404,
            ),
            (
                f"/api/latter/wallpaper/system?src=photo:corrupt_1234&w=240&h=240&sig={corrupt_sig}",
                "system",
                422,
            ),
            (
                f"/api/latter/wallpaper/system?src=ftp://unsupported&w=240&h=240&sig={bad_src_sig}",
                "system",
                403,
            ),
        ):
            assert (await wp_view.get(make_mock_request(req_url), slug)).status == expected_status
        corrupt_path.unlink(missing_ok=True)

        bad_preset_sig = sys_obj.url_signer.sign_payload_resource(
            "wallpaper:preset:forest_mountains|240|240|square|wallpaper"
        )
        with monkeypatch.context() as mp:
            mp.setattr(
                wallpaper_views,
                "render_builtin_preset_image",
                lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("render fail")),
            )
            r_preset_422 = await wp_view.get(
                make_mock_request(
                    f"/api/latter/wallpaper/system?src=preset:forest_mountains&w=240&h=240&sig={bad_preset_sig}"
                ),
                "system",
            )
            assert r_preset_422.status == 422
    finally:
        await async_refresh_wallpaper_cache(hass)
        clear_site_http_caches(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_va_asset_view_lpk2_streaming_media_urls_and_site_id_upload(
    hass: Any,
    setup_latter_hub: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify signed LAN-only `/api/latter/va_asset/{target_device}` serving `va_jazzy.lpk2`, `va_asset_url` minting, and `site_id` upload."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    view = proxy_views.LatterVaAssetView(hass)

    try:
        _rev0, media0 = coord.domain_cache.get_device_media_urls_payload()
        assert json.loads(str(media0["payload"]))["d"].get("va_asset_url", "") == ""

        await coord.prefs.async_update_device_prefs({"va_visual_profile": "jazzy"})
        _rev1, media1 = coord.domain_cache.get_device_media_urls_payload()
        va_url = str(json.loads(str(media1["payload"]))["d"]["va_asset_url"])
        assert f"/api/latter/va_asset/{coord.device_slug}?" in va_url
        assert "id=jazzy" in va_url
        assert "sig=" in va_url

        dd = get_domain_data(hass)
        dd.va_asset_cache.clear()
        resp_miss = await view.get(make_mock_request(va_url), coord.device_slug)
        assert resp_miss.status == 200
        assert resp_miss.content_type == "application/octet-stream"
        assert resp_miss.headers["X-Latter-Cache"] == "MISS"
        assert resp_miss.body is not None
        assert resp_miss.body[:4] == b"LPK2"
        assert len(resp_miss.body) == 38217

        etag = resp_miss.headers["ETag"]
        resp_hit = await view.get(make_mock_request(va_url), coord.device_slug)
        assert resp_hit.status == 200
        assert resp_hit.headers["X-Latter-Cache"] == "HIT"
        assert resp_hit.body == resp_miss.body

        resp_304 = await view.get(
            make_mock_request(va_url, headers={"If-None-Match": etag}),
            coord.device_slug,
        )
        assert resp_304.status == 304

        bad_sig_url = va_url.rsplit("sig=", 1)[0] + "sig=0.deadbeef"
        for req_obj, slug, expected_status in (
            (make_mock_request(va_url, remote="8.8.8.8"), coord.device_slug, 403),
            (make_mock_request(bad_sig_url), coord.device_slug, 403),
            (
                make_mock_request("/api/latter/va_asset/x?id=unknown_pack&sig=1.abc"),
                coord.device_slug,
                404,
            ),
            (make_mock_request(va_url), "sub_tag", 404),
        ):
            assert (await view.get(req_obj, slug)).status == expected_status

        dd.va_asset_cache.clear()
        with monkeypatch.context() as mp:
            mp.setattr(proxy_views, "_VA_DATA_DIR", Path("/nonexistent_latter_va_dir"))
            assert (await view.get(make_mock_request(va_url), coord.device_slug)).status == 404

        await coord.prefs.async_update_device_prefs({"va_visual_profile": "nebula"})
        _rev2, media2 = coord.domain_cache.get_device_media_urls_payload()
        assert json.loads(str(media2["payload"]))["d"].get("va_asset_url", "") == ""

        upload_view = LatterWallpaperUploadView(hass)
        up_resp = await upload_view.post(
            MultipartRequestMock(
                parts=[
                    MultipartPartMock("site_id", text_val="primary"),
                    MultipartPartMock("name", text_val="Jazzy Test Photo"),
                    MultipartPartMock(
                        "file",
                        file_bytes=make_jpeg_bytes(48, 48),
                        filename="jazzy_bg.jpg",
                    ),
                ]
            )  # type: ignore[arg-type]
        )
        assert up_resp.status == 200
        assert up_resp.body is not None
        up_id = str(json.loads(up_resp.body.decode("utf-8"))["photo"]["id"])
        delete_photo(hass, up_id)
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Artwork transcoder, Camera snapshot/stream/grid HTTP views, and real wire E2E
# ---------------------------------------------------------------------------


async def test_artwork_camera_views_and_ssrf_blocking(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify 8 MB artwork cap, SSRF host blocking, camera allow-list, and live feed shutdown."""
    assert MAX_UPSTREAM_IMAGE_BYTES == 8 * 1024 * 1024

    install_camera_mocks(monkeypatch)
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    art_view = LatterArtworkTranscoderView(hass)
    art_sig = coord.transport.sign_payload_resource("artwork|466|466|square")

    # External HTTP/HTTPS & protocol-relative artwork URLs blocked (403 — Zero-WAN local-only artwork)
    for external_pic in (
        "http://93.184.216.34/cover.jpg",
        "//evil.example.com/cover.jpg",
    ):
        hass.states.async_set(coord.media.active_speaker, "playing", {"entity_picture": external_pic})
        r_ssrf = await art_view.get(
            make_mock_request(f"/api/latter/artwork/{coord.device_slug}?w=466&h=466&sig={art_sig}"),
            coord.device_slug,
        )
        assert r_ssrf.status == 403

    # > 8 MB local HA proxy image rejected (413)
    hass.states.async_set(
        coord.media.active_speaker,
        "playing",
        {"entity_picture": "/api/media_player_proxy/media_player.pocket_assistant_music?token=huge"},
    )
    mock_clientsession_get(
        monkeypatch,
        lambda _url, **_kw: MockHttpResponse(
            status=200, body=b"x", content_length=MAX_UPSTREAM_IMAGE_BYTES + 1024
        ),
    )
    monkeypatch.setattr(
        proxy_views,
        "async_get_clientsession",
        lambda h: ha_aiohttp_client.async_get_clientsession(h),
    )
    r_8mb = await art_view.get(
        make_mock_request(f"/api/latter/artwork/{coord.device_slug}?w=466&h=466&sig={art_sig}"),
        coord.device_slug,
    )
    assert r_8mb.status == 413

    # Valid local HA proxy artwork transcoded & cached (allow_redirects=False)
    valid_jpeg = make_jpeg_bytes(100, 100)
    seen_art_kwargs: list[dict[str, Any]] = []
    hass.states.async_set(
        coord.media.active_speaker,
        "playing",
        {"entity_picture": "/api/media_player_proxy/media_player.pocket_assistant_music?token=ok1"},
    )

    def _local_art_get(_url: str, **kw: Any) -> MockHttpResponse:
        seen_art_kwargs.append(dict(kw))
        return MockHttpResponse(status=200, body=valid_jpeg, content_length=len(valid_jpeg))

    mock_clientsession_get(monkeypatch, _local_art_get)
    art_url = f"/api/latter/artwork/{coord.device_slug}?w=466&h=466&sig={art_sig}"
    r_art_ok = await art_view.get(make_mock_request(art_url), coord.device_slug)
    assert r_art_ok.status == 200
    assert r_art_ok.headers["X-Latter-Cache"] == "MISS"
    assert seen_art_kwargs
    assert seen_art_kwargs[0].get("allow_redirects") is False

    r_art_hit = await art_view.get(make_mock_request(art_url), coord.device_slug)
    assert r_art_hit.status == 200
    assert r_art_hit.headers["X-Latter-Cache"] == "HIT"

    art_1280_sig = coord.transport.sign_payload_resource("artwork|1280|800|square")
    r_art_1280 = await art_view.get(
        make_mock_request(f"/api/latter/artwork/{coord.device_slug}?w=1280&h=800&sig={art_1280_sig}"),
        coord.device_slug,
    )
    assert r_art_1280.status == 200
    with Image.open(io.BytesIO(r_art_1280.body)) as img_art_1280:
        assert img_art_1280.size == (1280, 800)

    # Camera Snapshot, Stream, and 2x2 Grid allow-list, bad-sig, and rotation checks
    cam_view = LatterCameraSnapshotView(hass)
    stream_view = LatterCameraStreamView(hass)
    grid_view = LatterCameraGridView(hass)
    get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.porch"]
    hass.states.async_set("camera.porch", "streaming", {"friendly_name": "Porch"})

    stream_url = coord.transport.build_camera_stream_url()
    assert "/api/latter/camera_stream/" in stream_url
    stream_sig = extract_url_sig(stream_url)
    grid_sig = extract_url_sig(coord.transport.build_camera_grid_url())

    for view_obj, req_url, expected_status in (
        (
            cam_view,
            mint_camera_preview_url(coord, "camera.hidden", target_device=coord.device_slug),
            404,
        ),
        (
            cam_view,
            mint_camera_preview_url(coord, "camera.porch", target_device=coord.device_slug, query_rot=45),
            400,
        ),
        (
            stream_view,
            f"/api/latter/camera_stream/{coord.device_slug}?entity_id=camera.porch&sig=bad.sig",
            403,
        ),
        (
            stream_view,
            f"/api/latter/camera_stream/{coord.device_slug}?entity_id=camera.hidden&sig={stream_sig}",
            403,
        ),
        (
            stream_view,
            f"/api/latter/camera_stream/{coord.device_slug}?entity_id=camera.porch&rot=45&sig={stream_sig}",
            400,
        ),
        (
            grid_view,
            f"/api/latter/camera_grid/{coord.device_slug}?cameras=camera.porch&sig=bad.sig",
            403,
        ),
        (
            grid_view,
            f"/api/latter/camera_grid/{coord.device_slug}?cameras=camera.porch&sig={stream_sig}",
            403,
        ),
        (
            grid_view,
            f"/api/latter/camera_grid/{coord.device_slug}?cameras=camera.porch,camera.hidden&sig={grid_sig}",
            403,
        ),
    ):
        assert (await view_obj.get(make_mock_request(req_url), coord.device_slug)).status == expected_status

    r_cam_ok = await cam_view.get(
        make_mock_request(
            mint_camera_preview_url(coord, "camera.porch", target_device=coord.device_slug, rot=90)
        ),
        coord.device_slug,
    )
    assert r_cam_ok.status == 200
    assert r_cam_ok.content_type == "image/jpeg"
    assert r_cam_ok.body.startswith(b"\xff\xd8")

    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert (dd := peek_domain_data(hass)) is None or dd.camera_hub is None


async def test_proxy_views_artwork_entity_and_upstream_error_branches(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise query parsing, entity `async_get_media_image` cache/limits, and upstream HTTP error paths."""
    clear_site_http_caches(hass)
    assert parse_dimensions_and_shape(make_mock_request("/x?w=not_int&h=bad"), 466, 466) == (
        466,
        466,
        False,
        "square",
    )

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        view = LatterArtworkTranscoderView(hass)
        art_sig = coord.transport.sign_payload_resource("artwork|466|466|square")

        assert (
            await view.get(
                make_mock_request("/api/latter/artwork/unknown_dev?w=466&h=466"),
                "unknown_dev",
            )
        ).status == 404
        assert (
            await view.get(
                make_mock_request(f"/api/latter/artwork/{coord.device_slug}?w=466&h=466&sig=bad"),
                coord.device_slug,
            )
        ).status == 403

        hass.states.async_remove(coord.media.active_speaker)
        coord.media.last_valid_raw_pic = ""
        art_url = f"/api/latter/artwork/{coord.device_slug}?w=466&h=466&sig={art_sig}"
        assert (await view.get(make_mock_request(art_url), coord.device_slug)).status == 404

        coord.media.last_valid_raw_pic = "/api/media_player_proxy/fallback_art?t=1"
        cands, pic_path = _resolve_artwork_candidates_and_path(hass, coord)
        assert coord.media.active_speaker in cands
        assert pic_path == "/api/media_player_proxy/fallback_art?t=1"

        valid_jpeg = make_jpeg_bytes(120, 120)
        ent_mode: dict[str, Any] = {"mode": "no_method"}

        class _FakeEntityNoMethod:
            pass

        class _FakeMediaEntity:
            async def async_get_media_image(self) -> tuple[bytes | None, str | None]:
                mode = ent_mode["mode"]
                if mode == "raise":
                    raise RuntimeError("media_image failed")
                if mode == "oversize":
                    return (b"\xff" * (MAX_UPSTREAM_IMAGE_BYTES + 1), "image/jpeg")
                if mode == "valid":
                    return (valid_jpeg, "image/jpeg")
                return (None, None)

        fake_mp_comp = SimpleNamespace(
            get_entity=lambda eid: (
                _FakeEntityNoMethod()
                if ent_mode["mode"] == "no_method"
                else (_FakeMediaEntity() if eid == coord.media.active_speaker else None)
            )
        )

        with monkeypatch.context() as mp:
            mp.setitem(hass.data, "media_player", fake_mp_comp)

            ent_mode["mode"] = "oversize"
            hass.states.async_set(coord.media.active_speaker, "playing", {"media_title": "Big Cover"})
            assert (await view.get(make_mock_request(art_url), coord.device_slug)).status == 413

            ent_mode["mode"] = "valid"
            r_ent_miss = await view.get(make_mock_request(art_url), coord.device_slug)
            assert r_ent_miss.status == 200
            assert r_ent_miss.headers["X-Latter-Cache"] == "MISS"

            r_ent_hit = await view.get(make_mock_request(art_url), coord.device_slug)
            assert r_ent_hit.status == 200
            assert r_ent_hit.headers["X-Latter-Cache"] == "HIT"

            hass.states.async_set(coord.media.active_speaker, "playing", {})
            r_ent_notok = await view.get(make_mock_request(art_url), coord.device_slug)
            assert r_ent_notok.status == 200
            assert r_ent_notok.headers["X-Latter-Cache"] == "MISS"

            mp.setattr(
                proxy_views,
                "async_get_clientsession",
                lambda *a, **kw: ha_aiohttp_client.async_get_clientsession(*a, **kw),
            )
            big_chunk = b"\x00" * (1024 * 1024)

            def _raise_get(_u: str, **_kw: Any) -> Any:
                raise RuntimeError("connection dropped")

            for mode_val, pic_token, get_fn, expected_status in (
                (
                    "raise",
                    "/api/media_player_proxy/status500",
                    lambda _u, **_kw: MockHttpResponse(status=500, chunks=[]),
                    502,
                ),
                (
                    "no_method",
                    "/api/media_player_proxy/stream_oversize",
                    lambda _u, **_kw: MockHttpResponse(
                        status=200, chunks=[big_chunk] * 9, content_length=None
                    ),
                    413,
                ),
                ("no_method", "/api/media_player_proxy/net_err", _raise_get, 502),
                (
                    "no_method",
                    "/api/media_player_proxy/corrupt_img",
                    lambda _u, **_kw: MockHttpResponse(
                        status=200, chunks=[b"NOT_AN_IMAGE"], content_length=12
                    ),
                    422,
                ),
            ):
                ent_mode["mode"] = mode_val
                hass.states.async_set(coord.media.active_speaker, "playing", {"entity_picture": pic_token})
                mock_clientsession_get(mp, get_fn)
                assert (
                    await view.get(make_mock_request(art_url), coord.device_slug)
                ).status == expected_status
    finally:
        clear_site_http_caches(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_camera_views_snapshot_stream_grid_and_intercom_guards(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise camera view URL validation, FFmpeg process cleanup, system snapshots, and MJPEG errors."""
    for bad_stream in (None, "", "   ", "-i rtsp://10.0.0.1/s", "file:///etc/passwd"):
        assert is_allowed_stream_url(bad_stream) is False
    for ok_stream in ("rtsp://10.0.0.1/s", "https://10.0.0.1/s"):
        assert is_allowed_stream_url(ok_stream) is True

    assert _clamp_video_query_dim("invalid", 480) == 480
    assert _parse_grid_requested_cameras("", ["camera.a", "camera.b"]) == [
        "camera.a",
        "camera.b",
    ]

    # async_terminate_ffmpeg_process: exited, normal, timeout->kill, ProcessLookupError on terminate & kill
    p_done = FakeFfmpegSubproc(returncode=0)
    await async_terminate_ffmpeg_process(p_done, 0.05)  # type: ignore[arg-type]
    assert p_done.terminated is False

    p_ok = FakeFfmpegSubproc()
    await async_terminate_ffmpeg_process(p_ok, 0.2)  # type: ignore[arg-type]
    assert p_ok.terminated is True
    assert p_ok.killed is False

    p_hang = FakeFfmpegSubproc(hang_terminate=True)
    await async_terminate_ffmpeg_process(p_hang, 0.01)  # type: ignore[arg-type]
    assert p_hang.terminated is True
    assert p_hang.killed is True

    await async_terminate_ffmpeg_process(FakeFfmpegSubproc(raise_lookup=True), 0.05)  # type: ignore[arg-type]
    await async_terminate_ffmpeg_process(
        FakeFfmpegSubproc(hang_terminate=True, raise_kill_lookup=True),
        0.01,
        kill_wait_s=0.02,  # type: ignore[arg-type]
    )

    snap_view = LatterCameraSnapshotView(hass)
    for uninit_slug in ("ghost_dev", "system"):
        assert (
            await snap_view.get(
                make_mock_request(f"/api/latter/camera/{uninit_slug}?entity_id=camera.a"),
                uninit_slug,
            )
        ).status == 404

    # _async_stream_mjpeg_iterator error & mid-stream disconnect branches
    async def _empty_iter() -> AsyncIterator[bytes]:
        if False:
            yield b""

    async def _limit_iter() -> AsyncIterator[bytes]:
        raise CameraIngestLimitError("saturated")
        yield b""

    async def _fetch_err_iter() -> AsyncIterator[bytes]:
        raise CameraFetchError("offline")
        yield b""

    assert (
        await _async_stream_mjpeg_iterator(make_mock_request("/"), _empty_iter(), "no frames", "t")
    ).status == 502
    assert (
        await _async_stream_mjpeg_iterator(make_mock_request("/"), _limit_iter(), "no frames", "t")
    ).status == 429
    assert (
        await _async_stream_mjpeg_iterator(make_mock_request("/"), _fetch_err_iter(), "no frames", "t")
    ).status == 502

    for exc_cls in (ConnectionResetError, RuntimeError):

        async def _two_chunks() -> AsyncIterator[bytes]:
            yield b"chunk1"
            yield b"chunk2"

        writes: list[bytes] = []

        async def _fake_prepare(_self: Any, _req: Any) -> None:
            return None

        async def _failing_write(
            _self: Any,
            data: bytes,
            _exc_cls: type[Exception] = exc_cls,
            _writes: list[bytes] = writes,
        ) -> None:
            _writes.append(data)
            if len(_writes) == 2:
                raise _exc_cls("client gone")

        with monkeypatch.context() as mp:
            mp.setattr(web.StreamResponse, "prepare", _fake_prepare)
            mp.setattr(web.StreamResponse, "write", _failing_write)
            resp_mjpeg = await _async_stream_mjpeg_iterator(
                make_mock_request("/"), _two_chunks(), "no frames", "test"
            )
            assert resp_mjpeg.status == 200
            assert writes == [b"chunk1", b"chunk2"]

    install_camera_mocks(
        monkeypatch,
        images={
            "camera.porch": make_jpeg_bytes(320, 240),
            "camera.broken": RuntimeError("down"),
            "camera.corrupt": b"NOT_A_JPEG",
        },
        streams={"camera.porch": "rtsp://10.0.0.10/porch"},
    )
    entry, sys_obj, coord = await setup_latter_hub(hass)
    try:
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = [
            "camera.porch",
            "camera.broken",
            "camera.corrupt",
        ]
        hass.states.async_set("camera.porch", "streaming", {"friendly_name": "Porch"})
        hass.states.async_set("camera.broken", "idle", {"friendly_name": "Broken"})
        hass.states.async_set("camera.corrupt", "idle", {"friendly_name": "Corrupt"})

        # Device & System snapshot error/tamper matrix via mint_camera_preview_url
        for url_str, target_slug, expected_status in (
            (
                f"/api/latter/camera/{coord.device_slug}?entity_id=light.desk",
                coord.device_slug,
                404,
            ),
            (
                mint_camera_preview_url(
                    coord,
                    "camera.porch",
                    target_device=coord.device_slug,
                    sig_override="invalid",
                ),
                coord.device_slug,
                403,
            ),
            (
                mint_camera_preview_url(coord, "camera.broken", target_device=coord.device_slug),
                coord.device_slug,
                502,
            ),
            (
                mint_camera_preview_url(coord, "camera.corrupt", target_device=coord.device_slug),
                coord.device_slug,
                422,
            ),
            ("/api/latter/camera/system?entity_id=light.bad", "system", 404),
            (
                mint_camera_preview_url(sys_obj, "camera.porch", sig_override="bad"),
                "system",
                403,
            ),
            (mint_camera_preview_url(sys_obj, "camera.absent"), "system", 404),
            (
                mint_camera_preview_url(sys_obj, "camera.porch", query_rot=90),
                "system",
                403,
            ),
            (
                mint_camera_preview_url(sys_obj, "camera.porch", query_fit="fill"),
                "system",
                403,
            ),
        ):
            assert (await snap_view.get(make_mock_request(url_str), target_slug)).status == expected_status

        r_sys_ok = await snap_view.get(
            make_mock_request(mint_camera_preview_url(sys_obj, "camera.porch")),
            "system",
        )
        assert r_sys_ok.status == 200
        assert r_sys_ok.body.startswith(b"\xff\xd8")

        # Stream, Grid, and Intercom WAN/unknown/empty/headless rejections
        stream_view = LatterCameraStreamView(hass)
        grid_view = LatterCameraGridView(hass)
        ws_view = LatterIntercomWsView(hass)
        tx_view = LatterIntercomDoorbellTxView(hass)

        get_global_config(hass)[CONF_CAMERA_ENTITIES] = []
        coord.intercom.active_carousel_camera = ""
        max_w, max_h = coord.video_max_dims
        empty_sig = coord.transport.sign_payload_resource(
            f"camera_stream:{camera_allowlist_hash([])}|{max_w}|{max_h}|{coord.video_max_fps}"
        )
        empty_grid_sig = coord.transport.sign_payload_resource(
            f"camera_grid:{camera_allowlist_hash([])}|{max_w}|{max_h}|{coord.video_grid_fps}"
        )

        for view_obj, req_obj, slug, expected_status in (
            (
                stream_view,
                make_mock_request(
                    f"/api/latter/camera_stream/{coord.device_slug}?sig=x",
                    remote="93.184.216.34",
                ),
                coord.device_slug,
                403,
            ),
            (
                stream_view,
                make_mock_request("/api/latter/camera_stream/ghost_dev?sig=x"),
                "ghost_dev",
                404,
            ),
            (
                stream_view,
                make_mock_request(f"/api/latter/camera_stream/{coord.device_slug}?sig={empty_sig}"),
                coord.device_slug,
                404,
            ),
            (
                grid_view,
                make_mock_request(f"/api/latter/camera_grid/{coord.device_slug}?sig={empty_grid_sig}"),
                coord.device_slug,
                404,
            ),
            (
                ws_view,
                make_mock_request(
                    f"/api/latter/intercom/ws/{coord.device_slug}?call_id=ic_1&sig=x",
                    remote="93.184.216.34",
                ),
                coord.device_slug,
                403,
            ),
            (
                tx_view,
                make_mock_request("/api/latter/intercom/tx/ic_1?sig=x", remote="93.184.216.34"),
                "ic_1",
                403,
            ),
        ):
            assert (await view_obj.get(req_obj, slug)).status == expected_status

        orig_hello_manifest = coord.runtime.hello_manifest
        coord.runtime.hello_manifest = {"v": 1, "video": None, "w": 466, "h": 466}
        headless_max_w, headless_max_h = coord.video_max_dims
        assert (headless_max_w, headless_max_h) == (0, 0)
        headless_sig = coord.transport.sign_payload_resource(
            f"camera_stream:{camera_allowlist_hash(coord.cfg.visible_camera_entities)}"
            f"|{headless_max_w}|{headless_max_h}|{coord.video_max_fps}"
        )
        r_headless = await stream_view.get(
            make_mock_request(f"/api/latter/camera_stream/{coord.device_slug}?sig={headless_sig}"),
            coord.device_slug,
        )
        assert r_headless.status == 400
        coord.runtime.hello_manifest = orig_hello_manifest

        # Cached off-loop shutil.which lookup when ffmpeg manager raises
        with monkeypatch.context() as mp:
            which_calls = 0

            def _raise_mgr(_h: Any) -> Any:
                raise RuntimeError("no ffmpeg manager")

            def _spy_which(_bin: str) -> str:
                nonlocal which_calls
                which_calls += 1
                return "/usr/local/bin/ffmpeg"

            mp.setattr(ha_ffmpeg, "get_ffmpeg_manager", _raise_mgr)
            mp.setattr(transcode_mod.shutil, "which", _spy_which)
            domain_data = get_domain_data(hass)
            domain_data.ffmpeg_bin_checked = False
            domain_data.cached_ffmpeg_bin = None
            assert await async_resolve_ffmpeg_binary(hass) == "/usr/local/bin/ffmpeg"
            assert await async_resolve_ffmpeg_binary(hass) == "/usr/local/bin/ffmpeg"
            assert which_calls == 1
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_real_aiohttp_client_http_and_mjpeg_views_end_to_end(
    hass: Any,
    setup_latter_hub: Any,
    aiohttp_client: Any,
    socket_enabled: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify registered HomeAssistantViews over real aiohttp_client HTTP wire for wallpapers, MJPEG, and 2x2 grid."""
    _ = socket_enabled
    assert await async_setup_component(hass, "http", {}) is True
    install_camera_mocks(
        monkeypatch,
        images={"camera.porch": make_jpeg_bytes(320, 240)},
        streams={},
    )
    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.porch"]
        get_global_config(hass)[CONF_CAMERA_CONFIGS] = {"camera.porch": {"label": "Front Entry"}}
        hass.states.async_set("camera.porch", "idle", {"friendly_name": "Porch"})
        client = await aiohttp_client(hass.http.app)

        resp_forbid = await client.get(
            f"/api/latter/wallpaper/{coord.device_slug}?src=preset:forest_mountains&w=466&h=466&sig=tampered"
        )
        assert resp_forbid.status == 403

        wp_url = coord.transport.url_signer.build_wallpaper_url(
            coord.device_slug,
            "preset:forest_mountains",
            466,
            466,
            "circle",
            mode="wallpaper",
        )
        wp_parsed = urlsplit(wp_url)
        resp_wp = await client.get(f"{wp_parsed.path}?{wp_parsed.query}")
        assert resp_wp.status == 200
        assert resp_wp.content_type == "image/jpeg"
        assert (await resp_wp.read()).startswith(b"\xff\xd8")

        stream_sig = extract_url_sig(coord.transport.build_camera_stream_url())
        async with client.get(
            f"/api/latter/camera_stream/{coord.device_slug}?entity_id=camera.porch&fps=15&sig={stream_sig}"
        ) as resp_s:
            assert resp_s.status == 200
            assert b"--latterframe\r\n" in await resp_s.content.read(1024)

        grid_sig = extract_url_sig(coord.transport.build_camera_grid_url())
        async with client.get(f"/api/latter/camera_grid/{coord.device_slug}?fps=15&sig={grid_sig}") as resp_g:
            assert resp_g.status == 200
            assert b"--latterframe\r\n" in await resp_g.content.read(1024)

        await asyncio.sleep(0.12)
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
        await hass.async_block_till_done()


# ---------------------------------------------------------------------------
# Camera capabilities, transcode edge branches, and StreamHub internal loops
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("entity_id", "attrs", "expected_audio", "expected_kind"),
    [
        ("camera.aud_bool_true", {"has_audio": True}, True, "snapshot"),
        ("camera.aud_bool_false", {"audio": False}, False, "snapshot"),
        ("camera.aud_str_yes", {"has_audio": "yes"}, True, "snapshot"),
        ("camera.aud_str_no", {"audio": "0"}, False, "snapshot"),
        (
            "camera.bad_features",
            {"supported_features": "not-an-int"},
            False,
            "snapshot",
        ),
    ],
)
async def test_camera_capabilities_edge_branches(
    hass: Any,
    entity_id: str,
    attrs: dict[str, Any],
    expected_audio: bool,
    expected_kind: str,
) -> None:
    """Exercise registry platform lookup, bool/string audio attrs, and invalid supported_features."""
    register_entity(hass, "camera.mjpeg_reg", platform="mjpeg")
    assert _resolve_platform_and_stream_kind(hass, "camera.mjpeg_reg", "", {}, has_stream=False) == "mjpeg"
    assert (
        _resolve_platform_and_stream_kind(hass, "camera.unregistered", "", {}, has_stream=False) == "snapshot"
    )
    assert cap_mod._CAMERA_FEATURE_STREAM == 2

    hass.states.async_set(entity_id, "idle", attrs)
    resolved = resolve_camera_capabilities(hass, entity_id)
    assert resolved["has_audio"] is expected_audio
    assert resolved["stream_kind"] == expected_kind


def test_camera_transcode_edge_branches(monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise JPEG header scanner, rotation/quality paths, grid fallbacks, FFmpeg args, and MJPEG buffers."""
    assert compute_contain_size(0, 100, 466, 466) == (464, 464)
    assert compute_contain_size(100, -1, 320, 240) == (320, 240)

    sof_body = _make_sof0_stub(320, 192)
    for raw_hdr, expected_hdr in (
        (b"tiny", (False, 0, 0)),
        (b"NOT_JPEG_DATA_AT_ALL", (False, 0, 0)),
        (b"\xff\xd8\x00\xff\xd0" + sof_body + b"\xff\xd9", (True, 320, 192)),
        (b"\xff\xd8" + b"\xff" * 20, (False, 0, 0)),
        (b"\xff\xd8\xff\xda" + b"\x00" * 20, (False, 0, 0)),
        (b"\xff\xd8\xff\xe0\x00\x01" + b"\x00" * 20, (False, 0, 0)),
        (b"\xff\xd8\xff\xe0\x00\x10" + b"\x00" * 16, (False, 0, 0)),
    ):
        assert inspect_jpeg_header(raw_hdr) == expected_hdr

    sample_img = Image.new("RGB", (64, 32), (10, 20, 30))
    assert _apply_rotation(sample_img, 0) is sample_img
    assert _apply_rotation(sample_img, 180).size == (64, 32)
    assert _apply_rotation(sample_img, 270).size == (32, 64)

    raw_rect = make_jpeg_bytes(320, 192)
    out_180 = transcode_camera_frame(raw_rect, 320, 240, rot=180, quality=75)
    assert inspect_jpeg_header(out_180)[1:] == (320, 192)
    out_270 = transcode_camera_frame(raw_rect, 320, 320, rot=270, fast_live=False, quality=120)
    assert inspect_jpeg_header(out_270)[1:] == (192, 320)

    orig_load_default = ImageFont.load_default

    def _no_size_load_default(*args: Any, **kwargs: Any) -> Any:
        if kwargs:
            raise TypeError("size kwarg unsupported")
        return orig_load_default(*args)

    _load_tile_font.cache_clear()
    try:
        with monkeypatch.context() as mp:
            mp.setattr(transcode_mod.ImageFont, "load_default", _no_size_load_default)
            assert _load_tile_font(16) is not None
    finally:
        _load_tile_font.cache_clear()

    canvas = Image.new("RGB", (120, 80), (0, 0, 0))
    real_draw = ImageDraw.Draw(canvas)
    fallback_texts: list[tuple[Any, ...]] = []

    class _DrawNoBbox:
        def textbbox(self, *_args: Any, **_kwargs: Any) -> Any:
            raise TypeError("textbbox unsupported")

        def text(self, pos: tuple[int, int], txt: str, **kw: Any) -> None:
            fallback_texts.append((pos, txt, kw))
            real_draw.text(pos, txt, **kw)

    _draw_centered_line(_DrawNoBbox(), 60, 40, "Offline", ImageFont.load_default())  # type: ignore[arg-type]
    assert len(fallback_texts) == 1
    assert fallback_texts[0][1] == "Offline"

    grid_fill = compose_grid_frame([raw_rect, None], ["Porch", ""], 466, 466, fit="fill")
    assert inspect_jpeg_header(grid_fill)[1:] == (464, 464)

    cmd_180 = build_ffmpeg_video_cmd("ffmpeg", "rtsp://10.0.0.1/s", 320, 240, 10, rot=180)
    assert "hflip,vflip" in cmd_180[cmd_180.index("-vf") + 1]
    cmd_270 = build_ffmpeg_video_cmd("ffmpeg", "rtsp://10.0.0.1/s", 320, 240, 10, rot=270)
    assert "transpose=2" in cmd_270[cmd_270.index("-vf") + 1]
    for invalid_url in ("file:///etc/passwd", "-i rtsp://10.0.0.1/s"):
        with pytest.raises(ValueError, match="Unsupported camera stream URL scheme"):
            build_ffmpeg_video_cmd("ffmpeg", invalid_url, 320, 240, 10)

    parser = MjpegStreamParser(max_frame_bytes=64)
    assert parser.feed(b"") == []
    assert parser.feed(b"X" * 5000) == []
    assert len(parser._buf) == 64

    mini_frame = b"\xff\xd8" + sof_body + b"\xff\xd9"
    assert MjpegStreamParser().feed(b"garbage_prefix" + mini_frame) == [mini_frame]

    parser_big = MjpegStreamParser(max_frame_bytes=32)
    assert parser_big.feed(b"\xff\xd8" + b"\x00" * 64) == []
    assert len(parser_big._buf) == 0

    q: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=1)
    transport = LoopbackMjpegTransport(q)
    assert transport.is_closing() is False
    transport.write(b"first")
    transport.write(b"second")
    assert q.qsize() == 1
    transport.close()
    assert transport.is_closing() is True
    assert q.get_nowait() is None
    assert CameraIngest(entity_id="camera.empty").desired_profile() == (
        480,
        320,
        10,
        "contain",
        0,
    )


async def test_stream_hub_rtsp_and_lifecycle_branches(hass: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise stream_hub FFmpeg lookup, stream source cache, RTSP loops, and lifecycle edges."""
    await async_shutdown_camera_stream_hub(hass)

    hub = LatterCameraStreamHub(hass, max_concurrent_ingests=2, idle_timeout_s=5.0)
    try:
        with monkeypatch.context() as mp:
            mp.setattr(
                ha_ffmpeg,
                "get_ffmpeg_manager",
                lambda _h: SimpleNamespace(binary="/opt/bin/ffmpeg"),
            )
            assert await async_resolve_ffmpeg_binary(hass) == "/opt/bin/ffmpeg"

        async def _flaky_source(_h: Any, eid: str) -> str | None:
            if eid == "camera.err_src":
                raise RuntimeError("source error")
            if eid == "camera.blank_src":
                return "   "
            return "  rtsp://10.0.0.5/live  "

        with monkeypatch.context() as mp:
            mp.setattr(ha_camera, "async_get_stream_source", _flaky_source)
            assert await hub._async_get_stream_source("camera.err_src") is None
            assert await hub._async_get_stream_source("camera.blank_src") is None
            assert await hub._async_get_stream_source("camera.ok_src") == "rtsp://10.0.0.5/live"

        # Re-subscribe cancels pending idle_task and upgrades profile -> sets restart_event
        install_camera_mocks(monkeypatch, images={"camera.reattach": make_jpeg_bytes(320, 240)})
        monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", no_mjpeg_stream)
        ing1, sub1 = await hub._subscribe("camera.reattach", 320, 240, 5, fit="fill")
        hub._unsubscribe(ing1, sub1)
        assert ing1.idle_task is not None
        assert not ing1.idle_task.done()

        ing2, sub2 = await hub._subscribe("camera.reattach", 480, 320, 10, fit="contain")
        assert ing2 is ing1
        assert ing1.idle_task is None
        assert ing1.restart_event.is_set() is True
        await asyncio.sleep(0)
        hub._unsubscribe(ing2, sub2)
        await hub._async_stop_ingest(ing1)

        # _async_stop_ingest releases video budget slot directly when _task is None
        assert await hub._media_budget.async_acquire("video") is True
        orphan = CameraIngest(entity_id="camera.orphan", sem_acquired=True)
        hub._ingests["camera.orphan"] = orphan
        await hub._async_stop_ingest(orphan)
        assert orphan.sem_acquired is False
        assert "camera.orphan" not in hub._ingests
        assert hub._media_budget.snapshot()["active"]["video"] == 0

        # _async_prime_snapshot: missing async_get_image, empty content, and CancelledError
        prime_ing = CameraIngest(entity_id="camera.prime")
        with monkeypatch.context() as mp:
            mp.setattr(ha_camera, "async_get_image", None, raising=False)
            await hub._async_prime_snapshot(prime_ing, (320, 240, "contain", 0))
            assert prime_ing.latest_seq == 0

            async def _empty_img(*_a: Any, **_kw: Any) -> Any:
                return SimpleNamespace(content=b"")

            mp.setattr(ha_camera, "async_get_image", _empty_img)
            await hub._async_prime_snapshot(prime_ing, (320, 240, "contain", 0))
            assert prime_ing.latest_seq == 0

            gate = asyncio.Event()

            async def _slow_img(*_a: Any, **_kw: Any) -> Any:
                await gate.wait()
                return SimpleNamespace(content=make_jpeg_bytes(64, 64))

            mp.setattr(ha_camera, "async_get_image", _slow_img)
            t_prime = asyncio.create_task(hub._async_prime_snapshot(prime_ing, (320, 240, "contain", 0)))
            await asyncio.sleep(0.005)
            t_prime.cancel()
            with pytest.raises(asyncio.CancelledError):
                await t_prime

        # _async_read_rtsp_stdout_loop: immediate restart, timeout, mid-read restart, prime_task cancel + close
        frame_bytes = make_jpeg_bytes(320, 192)
        profile = (320, 240, "contain", 0)

        ing_rst = CameraIngest(entity_id="camera.rtsp1")
        ing_rst.restart_event.set()
        assert (
            await hub._async_read_rtsp_stdout_loop(
                ing_rst,
                FakeFfmpegStdout([]),
                MjpegStreamParser(),
                profile,  # type: ignore[arg-type]
            )
            is True
        )

        stall = asyncio.Event()
        with monkeypatch.context() as mp:
            mp.setattr(tiers_mod, "FFMPEG_READ_TIMEOUT_SECONDS", 0.02)
            assert (
                await hub._async_read_rtsp_stdout_loop(
                    CameraIngest(entity_id="camera.rtsp2"),
                    FakeFfmpegStdout([], stall_event=stall),  # type: ignore[arg-type]
                    MjpegStreamParser(),
                    profile,
                )
                is False
            )

        ing_mid = CameraIngest(entity_id="camera.rtsp3")

        async def _trigger_restart() -> None:
            await asyncio.sleep(0.01)
            ing_mid.restart_event.set()

        trig = asyncio.create_task(_trigger_restart())
        assert (
            await hub._async_read_rtsp_stdout_loop(
                ing_mid,
                FakeFfmpegStdout([], stall_event=stall),  # type: ignore[arg-type]
                MjpegStreamParser(),
                profile,
            )
            is True
        )
        await trig

        ing_close = CameraIngest(entity_id="camera.rtsp4")
        prime_ref = asyncio.create_task(stall.wait())
        ing_close.prime_tasks.add(prime_ref)

        def _mark_closed() -> None:
            ing_close.closed = True

        assert (
            await hub._async_read_rtsp_stdout_loop(
                ing_close,
                FakeFfmpegStdout([format_mjpeg_chunk(frame_bytes)], on_read=_mark_closed),  # type: ignore[arg-type]
                MjpegStreamParser(),
                profile,
            )
            is False
        )
        assert not ing_close.prime_tasks
        assert ing_close.live_seq == 1
        with contextlib.suppress(asyncio.CancelledError):
            await prime_ref
        stall.set()

        # _async_run_rtsp_tier: proc.stdout is None & subprocess exec raises OSError
        ing_rt = CameraIngest(entity_id="camera.rtsp5")
        with monkeypatch.context() as mp:

            async def _no_stdout_proc(*_cmd: str, **_kw: Any) -> FakeFfmpegSubproc:
                return FakeFfmpegSubproc(has_stdout=False)

            mp.setattr(asyncio, "create_subprocess_exec", _no_stdout_proc)
            assert (
                await hub._async_run_rtsp_tier(
                    ing_rt, "ffmpeg", "rtsp://10.0.0.1/s", (320, 240, 5, "contain", 0)
                )
                is False
            )

            async def _exec_oserror(*_cmd: str, **_kw: Any) -> Any:
                raise OSError("cannot spawn ffmpeg")

            mp.setattr(asyncio, "create_subprocess_exec", _exec_oserror)
            assert (
                await hub._async_run_rtsp_tier(
                    ing_rt, "ffmpeg", "rtsp://10.0.0.1/s", (320, 240, 5, "contain", 0)
                )
                is False
            )

        # _async_try_rtsp_ingest_step closed & restarted returns, plus _async_run_ingest control flow
        with monkeypatch.context() as mp:
            mp.setattr(
                hub,
                "_async_get_stream_source",
                lambda _e: asyncio.sleep(0, result="rtsp://10.0.0.1/s"),
            )
            mp.setattr(
                hub_mod,
                "async_resolve_ffmpeg_binary",
                lambda _h: asyncio.sleep(0, result="/usr/bin/ffmpeg"),
            )

            ing_s1 = CameraIngest(entity_id="camera.step1")
            ing_s1.latest_frame = frame_bytes

            async def _tier_closes(ing: CameraIngest, *_a: Any) -> bool:
                ing.closed = True
                return False

            mp.setattr(hub, "_async_run_rtsp_tier", _tier_closes)
            assert await hub._async_try_rtsp_ingest_step(ing_s1, 1) == (True, 1)

            ing_s2 = CameraIngest(entity_id="camera.step2")
            ing_s2.latest_frame = frame_bytes
            mp.setattr(hub, "_async_run_rtsp_tier", lambda *_a: asyncio.sleep(0, result=True))
            assert await hub._async_try_rtsp_ingest_step(ing_s2, 2) == (True, 0)

        with monkeypatch.context() as mp:
            mp.setattr(tiers_mod, "_TIER_RETRY_BACKOFF_S", 0.001)

            ing_r1 = CameraIngest(entity_id="camera.run1")

            async def _step_close(ing: CameraIngest, _a: int) -> tuple[bool, int]:
                ing.closed = True
                return False, 0

            mp.setattr(hub, "_async_try_rtsp_ingest_step", _step_close)
            await hub._async_run_ingest(ing_r1)

            ing_r2 = CameraIngest(entity_id="camera.run2")
            mp.setattr(
                hub,
                "_async_try_rtsp_ingest_step",
                lambda _i, _a: asyncio.sleep(0, result=(False, 0)),
            )

            async def _mjpeg_close(ing: CameraIngest) -> bool:
                ing.closed = True
                return False

            mp.setattr(hub, "_async_run_mjpeg_tier", _mjpeg_close)
            await hub._async_run_ingest(ing_r2)

            ing_r3 = CameraIngest(entity_id="camera.run3")
            mjpeg_calls = 0

            async def _mjpeg_once(ing: CameraIngest) -> bool:
                nonlocal mjpeg_calls
                mjpeg_calls += 1
                if mjpeg_calls == 1:
                    return True
                ing.closed = True
                return False

            mp.setattr(hub, "_async_run_mjpeg_tier", _mjpeg_once)
            await hub._async_run_ingest(ing_r3)
            assert mjpeg_calls == 2

            ing_r4 = CameraIngest(entity_id="camera.run4")
            mp.setattr(hub, "_async_run_mjpeg_tier", lambda _i: asyncio.sleep(0, result=False))

            async def _snap_close(ing: CameraIngest) -> None:
                ing.closed = True

            mp.setattr(hub, "_async_run_snapshot_tier", _snap_close)
            await hub._async_run_ingest(ing_r4)
            assert ing_r4.source_tier == "snapshot"

            ing_r5 = CameraIngest(entity_id="camera.run5")
            hub._ingests["camera.run5"] = ing_r5

            async def _step_crash(_i: CameraIngest, _a: int) -> tuple[bool, int]:
                raise RuntimeError("loop exploded")

            mp.setattr(hub, "_async_try_rtsp_ingest_step", _step_crash)
            await hub._async_run_ingest(ing_r5)
            assert isinstance(ing_r5.latest_error, RuntimeError)
            assert "camera.run5" not in hub._ingests
    finally:
        await hub.async_shutdown()


async def test_stream_hub_mjpeg_snapshot_waiter_and_grid_branches(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Exercise MJPEG consumer/queue paths, snapshot transcode errors, keepalive waiters, and grid timing."""
    hub = LatterCameraStreamHub(hass, max_concurrent_ingests=4, idle_timeout_s=0.1)
    try:
        ing_up = CameraIngest(entity_id="camera.up", stream_w=320, stream_h=240, stream_fit="contain")
        await hub._async_publish_upstream_jpeg(ing_up, make_jpeg_bytes(640, 360))
        assert ing_up.latest_frame is not None
        assert inspect_jpeg_header(ing_up.latest_frame)[1:] == (320, 176)

        seq_before = ing_up.latest_seq
        await hub._async_publish_upstream_jpeg(ing_up, b"\xff\xd8CORRUPT\xff\xd9")
        assert ing_up.latest_seq == seq_before

        # _async_consume_mjpeg_return_value: None, object, __aiter__, and MockHttpResponse.content.iter_chunked
        small_chunk = format_mjpeg_chunk(make_jpeg_bytes(160, 128))
        ing_con = CameraIngest(entity_id="camera.con", stream_w=320, stream_h=240)
        for non_stream in (None, object()):
            assert (
                await hub._async_consume_mjpeg_return_value(ing_con, MjpegStreamParser(), non_stream) is False
            )

        class _AsyncIterStream:
            async def __aiter__(self) -> AsyncIterator[bytes]:
                yield small_chunk
                ing_con.restart_event.set()
                yield small_chunk

        assert (
            await hub._async_consume_mjpeg_return_value(ing_con, MjpegStreamParser(), _AsyncIterStream())
            is True
        )

        # Exercise both early-exit break on restart_event and full chunk consumption via MockHttpResponse
        assert (
            await hub._async_consume_mjpeg_return_value(
                ing_con, MjpegStreamParser(), MockHttpResponse(chunks=[small_chunk])
            )
            is False
        )
        ing_con.restart_event.clear()
        assert (
            await hub._async_consume_mjpeg_return_value(
                ing_con, MjpegStreamParser(), MockHttpResponse(chunks=[small_chunk])
            )
            is True
        )

        # _async_run_mjpeg_tier & _async_step_mjpeg_queue
        ing_push = CameraIngest(entity_id="camera.push", stream_w=320, stream_h=240)

        async def _push_mjpeg(_h: Any, req: Any, _eid: str) -> None:
            req.transport.write(small_chunk)
            await asyncio.sleep(0.01)

        with monkeypatch.context() as mp:
            mp.setattr(ha_camera, "async_get_mjpeg_stream", _push_mjpeg)
            assert await hub._async_run_mjpeg_tier(ing_push) is True
            assert ing_push.source_tier == "mjpeg"

        hang_gate = asyncio.Event()

        async def _hang_mjpeg(_h: Any, _req: Any, _eid: str) -> None:
            await hang_gate.wait()

        with monkeypatch.context() as mp:
            mp.setattr(ha_camera, "async_get_mjpeg_stream", _hang_mjpeg)
            mp.setattr(tiers_mod, "FFMPEG_READ_TIMEOUT_SECONDS", 0.02)
            assert await hub._async_run_mjpeg_tier(CameraIngest(entity_id="camera.hang_mjpeg")) is False

        async def _boom_mjpeg(_h: Any, _req: Any, _eid: str) -> None:
            raise RuntimeError("mjpeg failed")

        with monkeypatch.context() as mp:
            mp.setattr(ha_camera, "async_get_mjpeg_stream", _boom_mjpeg)
            assert await hub._async_run_mjpeg_tier(CameraIngest(entity_id="camera.boom_mjpeg")) is False

        with monkeypatch.context() as mp:
            mp.setattr(ha_camera, "async_get_mjpeg_stream", _hang_mjpeg)
            t_mjpeg = asyncio.create_task(
                hub._async_run_mjpeg_tier(CameraIngest(entity_id="camera.cancel_mjpeg"))
            )
            await asyncio.sleep(0.01)
            t_mjpeg.cancel()
            with pytest.raises(asyncio.CancelledError):
                await t_mjpeg

        cancelled_prod: asyncio.Task[Any] = asyncio.create_task(hang_gate.wait())
        cancelled_prod.cancel()
        with pytest.raises(asyncio.CancelledError):
            await cancelled_prod
        assert await hub._async_step_mjpeg_queue(
            CameraIngest(entity_id="camera.cprod"),
            asyncio.Queue(),
            cancelled_prod,
            MjpegStreamParser(),
        ) == (False, False)
        hang_gate.set()

        # _async_poll_single_snapshot cancel & _async_run_snapshot_tier failure retry loop
        snap_gate = asyncio.Event()

        async def _slow_snap(*_a: Any, **_kw: Any) -> Any:
            await snap_gate.wait()
            return SimpleNamespace(content=make_jpeg_bytes(64, 64))

        with monkeypatch.context() as mp:
            mp.setattr(ha_camera, "async_get_image", _slow_snap)
            t_snap = asyncio.create_task(
                hub._async_poll_single_snapshot(
                    CameraIngest(entity_id="camera.snap_cancel"),
                    (320, 240, "contain", 0),
                )
            )
            await asyncio.sleep(0.005)
            t_snap.cancel()
            with pytest.raises(asyncio.CancelledError):
                await t_snap
        snap_gate.set()

        ing_fail_snap = CameraIngest(entity_id="camera.snap_fail")
        orig_sleep = asyncio.sleep

        async def _sleep_and_close(_delay: float) -> None:
            ing_fail_snap.closed = True
            await orig_sleep(0)

        with monkeypatch.context() as mp:
            mp.setattr(
                hub,
                "_async_poll_single_snapshot",
                lambda _i, _p: orig_sleep(0, result=False),
            )
            mp.setattr(hub_mod.asyncio, "sleep", _sleep_and_close)
            await hub._async_run_snapshot_tier(ing_fail_snap)

        # async_get_snapshot CameraTranscodeError on warm hit and cold miss
        warm_bad = CameraIngest(entity_id="camera.warm_bad", stream_w=320, stream_h=240)
        warm_bad.publish(b"CORRUPT_WARM", (320, 240, "contain", 0))
        hub._ingests["camera.warm_bad"] = warm_bad
        with pytest.raises(CameraTranscodeError):
            await hub.async_get_snapshot("camera.warm_bad", 160, 128)
        hub._ingests.pop("camera.warm_bad", None)

        install_camera_mocks(monkeypatch, images={"camera.cold_bad": b"CORRUPT_COLD"})
        with pytest.raises(CameraTranscodeError):
            await hub.async_get_snapshot("camera.cold_bad", 160, 128)

        # _async_wait_next_ingest_frame timeout/error variants & async_iter_stream_frames keepalive + None race
        sub = CameraSubscriber(160, 128, 10, "contain", 0, False)
        ing_w = CameraIngest(entity_id="camera.waiter")
        assert await hub._async_wait_next_ingest_frame(ing_w, sub, 0.01) is None
        ing_w.latest_error = RuntimeError("timeout err")
        with pytest.raises(CameraFetchError):
            await hub._async_wait_next_ingest_frame(ing_w, sub, 0.01)

        ing_w2 = CameraIngest(entity_id="camera.waiter2")

        async def _wake_err() -> None:
            await orig_sleep(0.005)
            ing_w2.publish_error(RuntimeError("woke with err"))

        w_task = asyncio.create_task(_wake_err())
        with pytest.raises(CameraFetchError):
            await hub._async_wait_next_ingest_frame(ing_w2, sub, 0.5)
        await w_task

        ing_ka = CameraIngest(entity_id="camera.keepalive", stream_w=160, stream_h=128)
        ka_frame = make_jpeg_bytes(160, 128)
        ing_ka.publish(ka_frame, (160, 128, "contain", 0))
        hub._ingests["camera.keepalive"] = ing_ka

        gen_ka = hub.async_iter_stream_frames("camera.keepalive", 160, 128, fps=1, wait_timeout_s=0.02)
        assert await anext(gen_ka) == ka_frame
        assert await anext(gen_ka) == ka_frame

        ing_ka.publish(ka_frame, (160, 128, "contain", 0))
        race_fired = False
        repub_handle: asyncio.TimerHandle | None = None

        async def _race_sleep(_delay: float) -> None:
            nonlocal race_fired, repub_handle
            if not race_fired:
                race_fired = True
                ing_ka.latest_frame = None
                repub_handle = asyncio.get_running_loop().call_later(
                    0.005, ing_ka.publish, ka_frame, (160, 128, "contain", 0)
                )
                return
            await orig_sleep(0)

        with monkeypatch.context() as mp:
            mp.setattr(hub_mod.asyncio, "sleep", _race_sleep)
            assert await anext(gen_ka) == ka_frame
            assert race_fired is True
        if repub_handle is not None:
            repub_handle.cancel()
        await gen_ka.aclose()
        await hub._async_stop_ingest(ing_ka)

        # Grid label overrides, unexpected slot error, first-frame waiter cancellation, and 2nd-frame pacing
        assert hub._resolve_grid_labels(
            ["camera.driveway", "camera.patio"], {"camera.driveway": "Driveway Custom"}
        ) == ["Driveway Custom", "Patio"]

        with monkeypatch.context() as mp:

            async def _sub_boom(*_a: Any, **_kw: Any) -> Any:
                raise RuntimeError("subscribe error")

            mp.setattr(hub, "_subscribe", _sub_boom)
            assert await hub._async_try_subscribe_grid_slot("camera.bad", (160, 128, 5), "contain") == (
                None,
                None,
            )

        async def _delayed_grid_img(_h: Any, eid: str, **_kw: Any) -> ha_camera.Image:
            await orig_sleep(0.015 if eid == "camera.g_fast" else 0.25)
            return ha_camera.Image("image/jpeg", make_jpeg_bytes(160, 128))

        with monkeypatch.context() as mp:
            mp.setattr(ha_camera, "async_get_image", _delayed_grid_img)
            mp.setattr(
                ha_camera,
                "async_get_stream_source",
                lambda _h, _e: orig_sleep(0, result=None),
            )
            mp.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)
            grid_gen = hub.async_iter_grid_frames(
                ["camera.g_fast", "camera.g_slow"],
                320,
                240,
                fps=15,
                label_overrides={"camera.g_fast": "Fast Cam"},
            )
            gf1 = await anext(grid_gen)
            gf2 = await anext(grid_gen)
            assert inspect_jpeg_header(gf1)[1:] == (320, 240)
            assert inspect_jpeg_header(gf2)[1:] == (320, 240)
            await grid_gen.aclose()

        err_prod = hub_mod._GridProducer(
            key=(("camera.err",), 320, 240, 5, "contain", ("Err",)),
            cams=("camera.err",),
            labels=("Err",),
            out_w=320,
            out_h=240,
            fps=5,
            fit_mode="contain",
            stale_after_s=5.0,
        )
        err_prod.publish_error(RuntimeError("grid compose failed"))
        with pytest.raises(CameraFetchError, match="grid compose failed"):
            await hub._async_wait_next_grid_frame(err_prod, 0.01)
        tok = object()
        err_prod.subscribers.add(tok)
        await hub._async_unsubscribe_grid(err_prod, tok)
        assert err_prod.closed is True
    finally:
        await hub.async_shutdown()
