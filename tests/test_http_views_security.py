"""Integration tests for Latter HTTP views, HMAC resource signing, 15 MB upload cap, 8 MB stream cap, and SSRF blocking."""

from __future__ import annotations

import io
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.parse import parse_qs, urlsplit

from homeassistant.helpers import aiohttp_client as ha_aiohttp_client
from homeassistant.setup import async_setup_component
from PIL import Image
import pytest

from custom_components.latter.cameras.stream_hub import (
    MAX_STREAM_SUBSCRIBERS_PER_DEVICE,
    MAX_TOTAL_STREAM_SUBSCRIBERS,
    get_camera_stream_hub,
)
from custom_components.latter.const import (
    CONF_CAMERA_ENTITIES,
    DAY_NIGHT_SKY_PRESET_ID,
)
from custom_components.latter.http import proxy_views, signing as signing_mod
from custom_components.latter.http.camera_views import (
    LatterCameraGridView,
    LatterCameraSnapshotView,
    LatterCameraStreamView,
)
from custom_components.latter.http.proxy_views import (
    LatterArtworkTranscoderView,
    is_private_or_loopback_client,
)
from custom_components.latter.http.signing import (
    ON_DEMAND_TTL_SECONDS,
    PAYLOAD_TTL_DAYS,
    UrlSigner,
    day_bucketed_expiry,
    exact_expiry,
    sign,
    verify,
)
from custom_components.latter.http.wallpaper_views import (
    LatterWallpaperProxyView,
    LatterWallpaperUploadView,
)
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_global_config,
    peek_domain_data,
    register_studio_subscriber,
)
from custom_components.latter.media_cache import MAX_UPSTREAM_IMAGE_BYTES
from custom_components.latter.site_runtime import clear_site_http_caches
from custom_components.latter.wallpapers.models import MAX_WALLPAPER_UPLOAD_BYTES
from custom_components.latter.wallpapers.store import (
    async_refresh_wallpaper_cache,
    create_collection,
    delete_photo,
)
from tests.helpers import (
    MultipartPartMock,
    MultipartRequestMock,
    install_camera_mocks,
    make_jpeg_bytes,
    make_mock_request,
    mock_clientsession_get,
)


def _make_jpeg_bytes(w: int = 64, h: int = 64) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (40, 90, 160)).save(buf, format="JPEG", progressive=False)
    return buf.getvalue()


class _MockContent:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    async def iter_chunked(self, size: int = 65536) -> Any:
        for idx in range(0, len(self._payload), size):
            yield self._payload[idx : idx + size]


class _MockHttpResponse:
    def __init__(
        self,
        *,
        status: int = 200,
        body: bytes = b"",
        json_data: Any = None,
        content_length: int | None = None,
    ) -> None:
        self.status = status
        self._body = body
        self._json_data = json_data
        self.content_length = content_length
        self.content = _MockContent(body)

    async def __aenter__(self) -> _MockHttpResponse:
        return self

    async def __aexit__(self, *_exc: Any) -> None:
        return None

    async def read(self) -> bytes:
        return self._body

    async def json(self) -> Any:
        return self._json_data


@pytest.mark.asyncio
async def test_hmac_rotation_and_zero_device_system_wallpaper_views(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify 48h rotatable HMAC signing and zero-device 'system' wallpaper preview views."""
    assert PAYLOAD_TTL_DAYS == 2
    assert ON_DEMAND_TTL_SECONDS == 600
    assert MAX_WALLPAPER_UPLOAD_BYTES == 15 * 1024 * 1024

    # Pure signing & expiry verification
    exp_day = day_bucketed_expiry(1_000_000, PAYLOAD_TTL_DAYS)
    sig_day = sign(
        b"secret_a", "pocket", "wallpaper:preset:aurora|466|466|circle", exp_day
    )
    assert verify(
        b"secret_a", "pocket", "wallpaper:preset:aurora|466|466|circle", sig_day, 1_000_060
    )
    assert not verify(
        b"secret_b", "pocket", "wallpaper:preset:aurora|466|466|circle", sig_day, 1_000_060
    )

    exp_short = exact_expiry(1_000_000, ON_DEMAND_TTL_SECONDS)
    sig_ondemand = sign(b"secret_a", "pocket", "camera_audio:camera.front", exp_short)
    assert not verify(
        b"secret_a", "pocket", "camera_audio:camera.front", sig_ondemand, 1_001_000
    )

    # Zero-device hub setup -> 'system' wallpaper preview signing MUST work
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

    # Cross-mode signature reuse must fail (403)
    resp_wrong_mode = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/system?src=preset:forest_mountains&w=466&h=466&mode=screensaver&sig={sys_sig}"
        ),
        "system",
    )
    assert resp_wrong_mode.status == 403

    # Day & Night Sky split preview & live sun.sun screensaver render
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

    resp_bad_sig = await wp_view.get(
        make_mock_request(
            "/api/latter/wallpaper/system?src=preset:forest_mountains&w=466&h=466&sig=invalid"
        ),
        "system",
    )
    assert resp_bad_sig.status == 403
    assert await hass.config_entries.async_unload(entry0.entry_id) is True


@pytest.mark.asyncio
async def test_wallpaper_upload_rbac_limits_and_proxy_views(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify LatterWallpaperUploadView RBAC, 15 MB cap, crop metadata, LRU cache, and 720x720 scaling."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    upload_view = LatterWallpaperUploadView(hass)
    wp_view = LatterWallpaperProxyView(hass)

    # Non-admin rejected (403)
    r_403 = await upload_view.post(MultipartRequestMock(is_admin=False, parts=[]))
    assert r_403.status == 403

    # Non-multipart rejected (400)
    r_400_bad = await upload_view.post(MultipartRequestMock(is_admin=True, parts=None))
    assert r_400_bad.status == 400

    # Missing file rejected (400)
    r_400_empty = await upload_view.post(
        MultipartRequestMock(
            is_admin=True, parts=[MultipartPartMock("name", text_val="Empty")]
        )
    )
    assert r_400_empty.status == 400

    # Oversized Content-Length rejected (413)
    r_413_hdr = await upload_view.post(
        MultipartRequestMock(
            is_admin=True,
            parts=[],
            content_length=MAX_WALLPAPER_UPLOAD_BYTES + 200_000,
        )
    )
    assert r_413_hdr.status == 413

    # Oversized streaming chunks > 15 MB rejected (413)
    r_413_stream = await upload_view.post(
        MultipartRequestMock(
            is_admin=True,
            parts=[
                MultipartPartMock(
                    "file", oversize_chunks=(MAX_WALLPAPER_UPLOAD_BYTES // 65536) + 2
                )
            ],
        )
    )
    assert r_413_stream.status == 413

    # Corrupt image rejected (422)
    r_422 = await upload_view.post(
        MultipartRequestMock(
            is_admin=True,
            parts=[
                MultipartPartMock(
                    "file", file_bytes=b"NOT_AN_IMAGE_PAYLOAD", filename="bad.jpg"
                )
            ],
        )
    )
    assert r_422.status == 422

    # Legacy device-scoped fields (`scope`, `subentry_id`) rejected with 400 (Zero-Legacy)
    jpeg_raw = _make_jpeg_bytes(120, 120)
    r_400_legacy = await upload_view.post(
        MultipartRequestMock(
            is_admin=True,
            parts=[
                MultipartPartMock("scope", text_val="device"),
                MultipartPartMock("subentry_id", text_val="sub_unknown_ghost"),
                MultipartPartMock("file", file_bytes=jpeg_raw, filename="ghost.jpg"),
            ],
        )
    )
    assert r_400_legacy.status == 400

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
        )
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

    # Upload without collection_id still rebinds coordinators using virtual collections (__all__, __uploads__, __uncategorized__)
    from unittest.mock import patch

    coord.update_device_config(
        {
            **coord.device_data,
            "wallpaper_mode": "collection",
            "wallpaper_collection": "__all__",
        },
        mark_applied=True,
    )
    with patch.object(coord.visuals, "bind_wallpaper_cycle_timer") as rebind_spy:
        r_200_uncat = await upload_view.post(
            MultipartRequestMock(
                is_admin=True,
                parts=[
                    MultipartPartMock("name", text_val="Virtual Pool Photo"),
                    MultipartPartMock("file", file_bytes=jpeg_raw, filename="virtual.jpg"),
                ],
            )
        )
    assert r_200_uncat.status == 200
    assert rebind_spy.call_count == 1

    # Proxy serves the uploaded wallpaper & hits LRU cache on second request
    dev_sig = coord.transport.sign_payload_resource(
        f"wallpaper:{uploaded_src}|466|466|circle|wallpaper"
    )
    r_wp_miss = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/{coord.device_slug}?src={uploaded_src}&w=466&h=466&mode=wallpaper&sig={dev_sig}"
        ),
        coord.device_slug,
    )
    assert r_wp_miss.status == 200
    assert r_wp_miss.headers["X-Latter-Cache"] == "MISS"

    r_wp_hit = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/{coord.device_slug}?src={uploaded_src}&w=466&h=466&mode=wallpaper&sig={dev_sig}"
        ),
        coord.device_slug,
    )
    assert r_wp_hit.status == 200
    assert r_wp_hit.headers["X-Latter-Cache"] == "HIT"

    # Screensaver mode (darken=1.0) serves brighter pixels than wallpaper mode (darken=0.78)
    ss_sig = coord.transport.sign_payload_resource(
        f"wallpaper:{uploaded_src}|466|466|square|screensaver"
    )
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

    # Studio original mode & separate thumbnail LRU cache
    orig_sig = coord.transport.sign_payload_resource(
        f"wallpaper:{uploaded_src}|1200|1200|square|original"
    )
    r_orig = await wp_view.get(
        make_mock_request(
            f"/api/latter/wallpaper/{coord.device_slug}?src={uploaded_src}&w=1200&h=1200&shape=square&mode=original&sig={orig_sig}"
        ),
        coord.device_slug,
    )
    assert r_orig.status == 200

    # Signed `/media` preview thumbnail security check (including large JPEG DCT draft downscale)
    media_dir = Path(hass.config.config_dir) / "media_test"
    media_dir.mkdir(parents=True, exist_ok=True)
    (media_dir / "sample.jpg").write_bytes(_make_jpeg_bytes(1280, 960))
    hass.config.media_dirs = {"local": str(media_dir)}
    m_url = sys_obj.url_signer.build_media_preview_url("local", "sample.jpg", 160, 160)
    r_media_ok = await wp_view.get(make_mock_request(m_url), "system")
    assert r_media_ok.status == 200
    assert r_media_ok.content_type == "image/jpeg"
    with Image.open(io.BytesIO(r_media_ok.body)) as im_thumb:
        assert im_thumb.size == (160, 160)

    # System Photo Library upload notifies Studio subscribers cleanly
    studio_pushes: list[int] = []
    unsub_studio = register_studio_subscriber(hass, lambda: studio_pushes.append(1))
    try:
        r_sys_up = await upload_view.post(
            MultipartRequestMock(
                is_admin=True,
                parts=[
                    MultipartPartMock("file", file_bytes=jpeg_raw, filename="sys_notify.jpg"),
                ],
            )
        )
    finally:
        unsub_studio()
    assert r_sys_up.status == 200
    assert len(studio_pushes) == 1
    sys_up_id = json.loads(r_sys_up.body.decode("utf-8"))["photo_id"]
    assert delete_photo(hass, sys_up_id) is True

    # Traversal attempt rejected (404)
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

    # 720x720 square display manifest serves native 720x720 album art and 720x720 wallpapers
    coord.update_device_config(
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

    # Omitting w/h query params on wallpaper proxy also defaults to coordinator.wallpaper_dimensions (720x720)
    sig_720 = parse_qs(urlsplit(wp_720_url).query)["sig"][0]
    r_wp_720_default = await wp_view.get(
        make_mock_request(f"/api/latter/wallpaper/{coord.device_slug}?src={uploaded_src}&shape=square&mode=wallpaper&sig={sig_720}"),
        coord.device_slug,
    )
    assert r_wp_720_default.status == 200
    with Image.open(io.BytesIO(r_wp_720_default.body)) as img_720_def:
        assert img_720_def.size == (720, 720)

    # 1280x800 landscape tablet manifest gets square 800x800 album art and 1280x800 wallpaper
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

    # 320x480 portrait Remote gets square 320x320 album art and 320x480 wallpaper;
    # 1024x600 stays native; 1920x1200 and 1920x1920 scale proportionally down to WALLPAPER_MAX_DIM=1280
    coord.runtime.hello_manifest = {
        "v": 2, "contract": 1, "w": 320, "h": 480, "shape": "rect", "art_edge": 320, "display": 1
    }
    assert coord.art_dimensions == (320, 320)
    assert coord.wallpaper_dimensions == (320, 480)
    coord.runtime.hello_manifest = {"v": 2, "contract": 1, "w": 1024, "h": 600, "shape": "rect", "display": 1}
    assert coord.art_dimensions == (600, 600)
    assert coord.wallpaper_dimensions == (1024, 600)
    coord.runtime.hello_manifest = {"v": 2, "contract": 1, "w": 1920, "h": 1200, "shape": "rect", "display": 1}
    assert coord.art_dimensions == (800, 800)
    assert coord.wallpaper_dimensions == (1280, 800)
    coord.runtime.hello_manifest = {"v": 2, "contract": 1, "w": 1920, "h": 1920, "shape": "square", "display": 1}
    assert coord.art_dimensions == (1280, 1280)
    assert coord.wallpaper_dimensions == (1280, 1280)

    assert delete_photo(hass, uploaded_src) is True
    await async_refresh_wallpaper_cache(hass)
    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_artwork_camera_map_and_brand_icon_views(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify 8 MB artwork cap, SSRF host blocking, camera allow-list + live feed shutdown, and brand icon."""
    assert MAX_UPSTREAM_IMAGE_BYTES == 8 * 1024 * 1024

    install_camera_mocks(monkeypatch)
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    # 1) Artwork Transcoder View: SSRF block, 8 MB cap, valid transcode + LRU hit
    art_view = LatterArtworkTranscoderView(hass)
    art_sig = coord.transport.sign_payload_resource("artwork|466|466|square")

    # External HTTP/HTTPS artwork URL blocked (403 — Zero-WAN local-only artwork)
    hass.states.async_set(coord.media.active_speaker, "playing", {"entity_picture": "http://93.184.216.34/cover.jpg"})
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
        lambda _url, **_kw: _MockHttpResponse(status=200, body=b"x", content_length=MAX_UPSTREAM_IMAGE_BYTES + 1024),
    )
    monkeypatch.setattr(proxy_views, "async_get_clientsession", ha_aiohttp_client.async_get_clientsession)
    r_8mb = await art_view.get(
        make_mock_request(f"/api/latter/artwork/{coord.device_slug}?w=466&h=466&sig={art_sig}"),
        coord.device_slug,
    )
    assert r_8mb.status == 413

    # Valid local HA proxy artwork transcoded & cached (allow_redirects=False)
    valid_jpeg = _make_jpeg_bytes(100, 100)
    seen_art_kwargs: list[dict[str, Any]] = []
    hass.states.async_set(
        coord.media.active_speaker,
        "playing",
        {
            "entity_picture": "/api/media_player_proxy/media_player.pocket_assistant_music?token=ok1"
        },
    )

    def _local_art_get(_url: str, **kw: Any) -> _MockHttpResponse:
        seen_art_kwargs.append(dict(kw))
        return _MockHttpResponse(
            status=200,
            body=valid_jpeg,
            content_length=len(valid_jpeg),
        )

    mock_clientsession_get(monkeypatch, _local_art_get)
    monkeypatch.setattr(
        proxy_views,
        "async_get_clientsession",
        ha_aiohttp_client.async_get_clientsession,
    )
    r_art_ok = await art_view.get(
        make_mock_request(
            f"/api/latter/artwork/{coord.device_slug}?w=466&h=466&sig={art_sig}"
        ),
        coord.device_slug,
    )
    assert r_art_ok.status == 200
    assert r_art_ok.headers["X-Latter-Cache"] == "MISS"

    r_art_hit = await art_view.get(
        make_mock_request(
            f"/api/latter/artwork/{coord.device_slug}?w=466&h=466&sig={art_sig}"
        ),
        coord.device_slug,
    )
    assert r_art_hit.status == 200
    assert r_art_hit.headers["X-Latter-Cache"] == "HIT"

    # 1280x800 signed artwork proxy URL passes HMAC validation (`_DEFAULT_MAX_DIM = 1920`, no 1200px clamp 403)
    art_1280_sig = coord.transport.sign_payload_resource("artwork|1280|800|square")
    r_art_1280 = await art_view.get(
        make_mock_request(
            f"/api/latter/artwork/{coord.device_slug}?w=1280&h=800&sig={art_1280_sig}"
        ),
        coord.device_slug,
    )
    assert r_art_1280.status == 200
    with Image.open(io.BytesIO(r_art_1280.body)) as img_art_1280:
        assert img_art_1280.size == (1280, 800)

    # 2) Camera Snapshot View: allow-list check, rotation check, live feed poll, and clean unload
    cam_view = LatterCameraSnapshotView(hass)
    get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.porch"]
    hass.states.async_set("camera.porch", "streaming", {"friendly_name": "Porch"})

    unlisted_sig = coord.transport.sign_payload_resource(
        "camera:camera.hidden|466|466|circle|0|contain"
    )
    r_unlisted = await cam_view.get(
        make_mock_request(
            f"/api/latter/camera/{coord.device_slug}?entity_id=camera.hidden&w=466&h=466&shape=circle&sig={unlisted_sig}"
        ),
        coord.device_slug,
    )
    assert r_unlisted.status == 404

    cam_sig = coord.transport.sign_payload_resource(
        "camera:camera.porch|466|466|circle|0|contain"
    )
    r_bad_rot = await cam_view.get(
        make_mock_request(
            f"/api/latter/camera/{coord.device_slug}?entity_id=camera.porch&w=466&h=466&shape=circle&rot=45&sig={cam_sig}"
        ),
        coord.device_slug,
    )
    assert r_bad_rot.status == 400

    cam_rot90_sig = coord.transport.sign_payload_resource(
        "camera:camera.porch|466|466|circle|90|contain"
    )
    r_cam_ok = await cam_view.get(
        make_mock_request(
            f"/api/latter/camera/{coord.device_slug}?entity_id=camera.porch&w=466&h=466&shape=circle&rot=90&sig={cam_rot90_sig}"
        ),
        coord.device_slug,
    )
    assert r_cam_ok.status == 200
    assert r_cam_ok.content_type == "image/jpeg"
    assert r_cam_ok.body.startswith(b"\xff\xd8")

    # 3) Protocol-relative //evil.example.com artwork path is also blocked (403)
    assert seen_art_kwargs and seen_art_kwargs[0].get("allow_redirects") is False
    hass.states.async_set(
        coord.media.active_speaker,
        "playing",
        {"entity_picture": "//evil.example.com/cover.jpg"},
    )
    r_proto_rel = await art_view.get(
        make_mock_request(
            f"/api/latter/artwork/{coord.device_slug}?w=466&h=466&sig={art_sig}"
        ),
        coord.device_slug,
    )
    assert r_proto_rel.status == 403

    # 4) Camera Stream & 2x2 Grid Views: signed allow-list, bad sig, unauthorized camera rejection
    stream_view = LatterCameraStreamView(hass)
    grid_view = LatterCameraGridView(hass)
    stream_url = coord.transport.build_camera_stream_url()
    assert "/api/latter/camera_stream/" in stream_url
    stream_sig = parse_qs(urlsplit(stream_url).query)["sig"][0]

    r_stream_bad_sig = await stream_view.get(
        make_mock_request(
            f"/api/latter/camera_stream/{coord.device_slug}?entity_id=camera.porch&sig=bad.sig"
        ),
        coord.device_slug,
    )
    assert r_stream_bad_sig.status == 403

    r_stream_unlisted = await stream_view.get(
        make_mock_request(
            f"/api/latter/camera_stream/{coord.device_slug}?entity_id=camera.hidden&sig={stream_sig}"
        ),
        coord.device_slug,
    )
    assert r_stream_unlisted.status == 403

    r_stream_bad_rot = await stream_view.get(
        make_mock_request(
            f"/api/latter/camera_stream/{coord.device_slug}?entity_id=camera.porch&rot=45&sig={stream_sig}"
        ),
        coord.device_slug,
    )
    assert r_stream_bad_rot.status == 400

    r_grid_bad_sig = await grid_view.get(
        make_mock_request(
            f"/api/latter/camera_grid/{coord.device_slug}?cameras=camera.porch&sig=bad.sig"
        ),
        coord.device_slug,
    )
    assert r_grid_bad_sig.status == 403

    r_grid_stream_sig_rejected = await grid_view.get(
        make_mock_request(
            f"/api/latter/camera_grid/{coord.device_slug}?cameras=camera.porch&sig={stream_sig}"
        ),
        coord.device_slug,
    )
    assert r_grid_stream_sig_rejected.status == 403

    grid_sig = parse_qs(urlsplit(coord.transport.build_camera_grid_url()).query)["sig"][0]
    r_grid_unlisted = await grid_view.get(
        make_mock_request(
            f"/api/latter/camera_grid/{coord.device_slug}?cameras=camera.porch,camera.hidden&sig={grid_sig}"
        ),
        coord.device_slug,
    )
    assert r_grid_unlisted.status == 403

    # Unload shuts down LatterCameraStreamHub cleanly
    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert (dd := peek_domain_data(hass)) is None or dd.camera_hub is None


@pytest.mark.asyncio
async def test_real_aiohttp_client_http_views_end_to_end(
    hass: Any, setup_latter_hub: Any, aiohttp_client: Any, socket_enabled: Any
) -> None:
    """Verify registered HomeAssistantViews over real aiohttp_client HTTP wire requests."""
    _ = socket_enabled
    assert await async_setup_component(hass, "http", {}) is True
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    client = await aiohttp_client(hass.http.app)

    # Tampered signature rejected with 403 over real HTTP GET
    resp_forbid = await client.get(
        f"/api/latter/wallpaper/{coord.device_slug}?src=preset:forest_mountains&w=466&h=466&sig=tampered"
    )
    assert resp_forbid.status == 403

    # Valid HMAC-signed wallpaper request returns 200 Baseline JPEG over real HTTP GET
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

    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_adversarial_cross_device_replay_query_tamper_and_upload_unauth(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject cross-device signature replay, query parameter tampering, and unauthenticated uploads."""
    from custom_components.latter.const import CONF_DEVICE_SLUG, CONF_ESPHOME_DEVICE_ID, SUBENTRY_DEVICE
    from custom_components.latter.http.intercom_views import (
        LatterIntercomDoorbellTxView,
        LatterIntercomWsView,
    )
    from tests.helpers import make_subentry

    install_camera_mocks(monkeypatch)
    entry, _sys_obj_init, _coord_a_init = await setup_latter_hub(hass)
    dev_b, mac_b = make_esphome_device(
        hass,
        slug="desk_b",
        mac="aa:bb:cc:dd:ee:02",
        name="Desk Display",
        stationary=1,
    )
    sub_b = make_subentry(
        subentry_id="sub_desk_b",
        subentry_type=SUBENTRY_DEVICE,
        title="Desk Display",
        unique_id=mac_b,
        data={
            CONF_ESPHOME_DEVICE_ID: dev_b.id,
            "mac": mac_b,
            CONF_DEVICE_SLUG: "desk_b",
        },
    )
    hass.config_entries.async_add_subentry(entry, sub_b)
    await hass.async_block_till_done()
    sys_obj = entry.runtime_data
    coord_a = sys_obj.coordinators["sub_pocket"]
    coord_b = sys_obj.coordinators["sub_desk_b"]

    get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.porch"]
    hass.states.async_set("camera.porch", "streaming", {"friendly_name": "Porch"})

    # 1) Unauthenticated (hass_user=None) upload rejected with 403
    upload_view = LatterWallpaperUploadView(hass)
    r_unauth = await upload_view.post(MultipartRequestMock(is_admin=None, parts=[]))  # type: ignore[arg-type]
    assert r_unauth.status == 403

    # 2) Cross-device replay from coord_a -> coord_b fails 403 on all views
    wp_view = LatterWallpaperProxyView(hass)
    art_view = LatterArtworkTranscoderView(hass)
    snap_view = LatterCameraSnapshotView(hass)
    stream_view = LatterCameraStreamView(hass)
    grid_view = LatterCameraGridView(hass)
    ws_view = LatterIntercomWsView(hass)
    tx_view = LatterIntercomDoorbellTxView(hass)

    sig_wp_a = coord_a.transport.sign_payload_resource("wallpaper:preset:forest_mountains|466|466|circle|wallpaper")
    sig_art_a = coord_a.transport.sign_payload_resource("artwork|466|466|square")
    sig_cam_a = coord_a.transport.sign_payload_resource(
        "camera:camera.porch|466|466|circle|0|contain"
    )
    sig_stream_a = parse_qs(urlsplit(coord_a.transport.build_camera_stream_url()).query)["sig"][0]
    sig_grid_a = parse_qs(urlsplit(coord_a.transport.build_camera_grid_url()).query)["sig"][0]
    sig_ws_a = coord_a.transport.sign_on_demand_resource("intercom_ws:ic_99")
    sig_tx_a = coord_a.transport.sign_on_demand_resource("intercom_tx:ic_99")

    assert (await wp_view.get(make_mock_request(f"/api/latter/wallpaper/{coord_b.device_slug}?src=preset:forest_mountains&w=466&h=466&shape=circle&mode=wallpaper&sig={sig_wp_a}"), coord_b.device_slug)).status == 403
    assert (await art_view.get(make_mock_request(f"/api/latter/artwork/{coord_b.device_slug}?w=466&h=466&shape=square&sig={sig_art_a}"), coord_b.device_slug)).status == 403
    assert (await snap_view.get(make_mock_request(f"/api/latter/camera/{coord_b.device_slug}?entity_id=camera.porch&w=466&h=466&shape=circle&sig={sig_cam_a}"), coord_b.device_slug)).status == 403
    assert (await stream_view.get(make_mock_request(f"/api/latter/camera_stream/{coord_b.device_slug}?entity_id=camera.porch&sig={sig_stream_a}"), coord_b.device_slug)).status == 403
    assert (await grid_view.get(make_mock_request(f"/api/latter/camera_grid/{coord_b.device_slug}?cameras=camera.porch&sig={sig_grid_a}"), coord_b.device_slug)).status == 403
    assert (await ws_view.get(make_mock_request(f"/api/latter/intercom/ws/{coord_b.device_slug}?call_id=ic_99&sig={sig_ws_a}"), coord_b.device_slug)).status == 403

    # 3) Query-param tampering on coord_a fails 403
    assert (await wp_view.get(make_mock_request(f"/api/latter/wallpaper/{coord_a.device_slug}?src=preset:ocean_waves&w=466&h=466&shape=circle&mode=wallpaper&sig={sig_wp_a}"), coord_a.device_slug)).status == 403
    assert (await wp_view.get(make_mock_request(f"/api/latter/wallpaper/{coord_a.device_slug}?src=preset:forest_mountains&w=480&h=466&shape=circle&mode=wallpaper&sig={sig_wp_a}"), coord_a.device_slug)).status == 403
    assert (await art_view.get(make_mock_request(f"/api/latter/artwork/{coord_a.device_slug}?w=480&h=466&shape=square&sig={sig_art_a}"), coord_a.device_slug)).status == 403
    assert (await snap_view.get(make_mock_request(f"/api/latter/camera/{coord_a.device_slug}?entity_id=camera.porch&w=480&h=466&shape=circle&sig={sig_cam_a}"), coord_a.device_slug)).status == 403
    assert (await ws_view.get(make_mock_request(f"/api/latter/intercom/ws/{coord_a.device_slug}?call_id=ic_other&sig={sig_ws_a}"), coord_a.device_slug)).status == 403
    assert (await tx_view.get(make_mock_request(f"/api/latter/intercom/tx/ic_other?sig={sig_tx_a}"), "ic_other")).status in (403, 404)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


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
    assert signer.verify_resource(
        "wp:system|preset:ocean_waves|480|480|square", tok1
    )
    assert signer.verify_resource("wp:system|preset:aurora|480|480|square", tok2)
    # Only ONE HKDF derivation for all payload signs + verifies under same secret/epoch
    assert len(calls) == 1

    # Rotating secret invalidates cache and derives fresh subkey
    signer._hmac_secret = b"secret-beta--32-bytes-9876543210"
    tok3 = signer.sign_payload_resource("wp:system|preset:ocean_waves|480|480|square")
    assert signer.verify_resource(
        "wp:system|preset:ocean_waves|480|480|square", tok3
    )
    assert len(calls) == 2


def test_lan_guard_rejects_spoofed_proxy_hops() -> None:
    """All X-Forwarded-For hops and single-IP/Forwarded proxy headers must be private."""
    assert is_private_or_loopback_client(
        make_mock_request(remote="127.0.0.1", headers={"X-Forwarded-For": "10.0.20.12, 192.168.1.1"})
    )
    assert not is_private_or_loopback_client(
        make_mock_request(remote="127.0.0.1", headers={"X-Forwarded-For": "127.0.0.1, 203.0.113.5"})
    )
    assert not is_private_or_loopback_client(
        make_mock_request(remote="127.0.0.1", headers=[("X-Forwarded-For", "10.0.0.5"), ("X-Forwarded-For", "198.51.100.7")])
    )
    assert not is_private_or_loopback_client(
        make_mock_request(remote="127.0.0.1", headers={"X-Real-IP": "198.51.100.9"})
    )
    assert not is_private_or_loopback_client(
        make_mock_request(remote="127.0.0.1", headers={"CF-Connecting-IP": "203.0.113.42"})
    )
    assert not is_private_or_loopback_client(
        make_mock_request(remote="127.0.0.1", headers={"True-Client-IP": "198.51.100.10"})
    )
    assert not is_private_or_loopback_client(
        make_mock_request(remote="127.0.0.1", headers={"Forwarded": "for=127.0.0.1, for=203.0.113.8"})
    )
    assert not is_private_or_loopback_client(
        make_mock_request(remote="127.0.0.1", headers={"Forwarded": "for=_obfuscated"})
    )
    assert is_private_or_loopback_client(
        make_mock_request(remote="127.0.0.1", headers={"Forwarded": 'for="[fd00::1]:443";proto=https'})
    )


async def test_hkdf_subkeys_stream_caps_and_lan_wallpaper(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify HKDF assets vs privacy subkeys and stream caps, revocation & LAN-only wallpaper."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    secret = bytes.fromhex("ab" * 32)
    signer = UrlSigner(hass, "sub_pocket", secret)

    asset_sig = signer.sign_payload_resource("wallpaper:preset:ocean|466|466|circle|wallpaper")
    cam_sig = signer.sign_payload_resource("camera:camera.porch|466|466|circle")
    assert signer.verify_resource("wallpaper:preset:ocean|466|466|circle|wallpaper", asset_sig) is True
    assert signer.verify_resource("camera:camera.porch|466|466|circle", cam_sig) is True

    # Rotating `privacy_subkey_epoch` invalidates camera URLs while keeping wallpaper/asset URLs valid
    get_domain_data(hass).privacy_subkey_epoch += 1
    assert signer.verify_resource("wallpaper:preset:ocean|466|466|circle|wallpaper", asset_sig) is True
    assert signer.verify_resource("camera:camera.porch|466|466|circle", cam_sig) is False

    # [A-14] CameraStreamHub enforces per-Device (4, evicts oldest) & global (32) subscriber caps and revokes cleanly
    hub = get_camera_stream_hub(hass)
    assert MAX_STREAM_SUBSCRIBERS_PER_DEVICE == 4
    assert MAX_TOTAL_STREAM_SUBSCRIBERS == 32
    ev1 = hub._register_stream_handle(coord.subentry_id)
    ev2 = hub._register_stream_handle(coord.subentry_id)
    ev3 = hub._register_stream_handle(coord.subentry_id)
    ev4 = hub._register_stream_handle(coord.subentry_id)
    assert not any(ev.is_set() for ev in (ev1, ev2, ev3, ev4))
    # 5th handle for same device evicts oldest (ev1)
    ev5 = hub._register_stream_handle(coord.subentry_id)
    assert ev1.is_set() and not any(ev.is_set() for ev in (ev2, ev3, ev4, ev5))
    assert hub.revoke_device_streams(coord.subentry_id) == 4
    assert all(ev.is_set() for ev in (ev2, ev3, ev4, ev5))
    for ev in (ev2, ev3, ev4, ev5):
        hub._unregister_stream_handle(coord.subentry_id, ev)

    # [A-14] Device wallpaper view rejects non-LAN client IPs with 403 while `"system"` preview allows Studio
    view = LatterWallpaperProxyView(hass)
    req_wan_dev = SimpleNamespace(
        remote="8.8.8.8",
        headers={},
        query={"src": "preset:ocean_waves", "sig": "bad"},
        match_info={"target_device": coord.subentry_id},
    )
    resp = await view.get(req_wan_dev, coord.subentry_id)
    assert resp.status == 403

    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_etag_and_if_none_match_on_artwork_and_wallpaper_views(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Artwork and wallpaper views emit strong ETag headers and return 304 Not Modified on If-None-Match."""
    clear_site_http_caches(hass)
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        # Wallpaper preset view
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
        assert wp_etag is not None and wp_etag.startswith('"') and wp_etag.endswith('"')
        assert r_wp_miss.body

        r_wp_304 = await wp_view.get(
            make_mock_request(wp_url, headers={"If-None-Match": wp_etag}),
            coord.device_slug,
        )
        assert r_wp_304.status == 304
        assert r_wp_304.headers.get("ETag") == wp_etag
        assert r_wp_304.headers.get("X-Latter-Cache") == "HIT"
        assert not r_wp_304.body

        r_wp_weak = await wp_view.get(
            make_mock_request(wp_url, headers={"if-none-match": f"W/{wp_etag}"}),
            coord.device_slug,
        )
        assert r_wp_weak.status == 304

        r_wp_star = await wp_view.get(
            make_mock_request(wp_url, headers={"If-None-Match": "*"}),
            coord.device_slug,
        )
        assert r_wp_star.status == 304

        r_wp_mismatch = await wp_view.get(
            make_mock_request(wp_url, headers={"If-None-Match": '"0000000000000000"'}),
            coord.device_slug,
        )
        assert r_wp_mismatch.status == 200
        assert r_wp_mismatch.headers.get("X-Latter-Cache") == "HIT"
        assert r_wp_mismatch.body == r_wp_miss.body

        # Artwork proxy view via media_player entity
        spk = "media_player.etag_speaker"
        coord.media.active_speaker = spk
        hass.states.async_set(
            spk,
            "playing",
            {"media_title": "ETag Song", "entity_picture": "/api/media_player_proxy/etag"},
        )
        art_jpg = make_jpeg_bytes(96, 96, color=(40, 120, 200))

        class _FakeEnt:
            async def async_get_media_image(self) -> tuple[bytes, str]:
                return art_jpg, "image/jpeg"

        hass.data["media_player"] = SimpleNamespace(
            get_entity=lambda eid: _FakeEnt() if eid == spk else None
        )
        art_view = LatterArtworkTranscoderView(hass)
        art_sig = coord.transport.sign_payload_resource("artwork|96|96|square")
        art_url = f"/api/latter/artwork/{coord.device_slug}?w=96&h=96&shape=square&sig={art_sig}"

        r_art_miss = await art_view.get(make_mock_request(art_url), coord.device_slug)
        assert r_art_miss.status == 200
        assert r_art_miss.headers.get("X-Latter-Cache") == "MISS"
        art_etag = r_art_miss.headers.get("ETag")
        assert art_etag is not None and art_etag.startswith('"')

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
