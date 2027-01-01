"""Tests for camera capability bitmasks, singleton lifecycle, Studio video caps, and HTTP streaming."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from urllib.parse import parse_qs, urlsplit

from homeassistant.components import camera as ha_camera
import pytest

from custom_components.latter.cameras.capabilities import (
    CAMERA_CAP_HAS_AUDIO,
    CAMERA_CAP_HAS_TALKBACK,
    CAMERA_CAP_IN_CAROUSEL,
    CAMERA_CAP_IS_DOORBELL,
    CAMERA_CAP_PINNED,
    CAMERA_CAP_SHOW_REPLY,
    CAMERA_CAP_SHOW_UNLOCK,
    resolve_camera_capabilities,
)
from custom_components.latter.cameras.stream_hub import (
    async_shutdown_camera_stream_hub,
    get_camera_stream_hub,
)
from custom_components.latter.cameras.transcode import (
    format_mjpeg_chunk,
    inspect_jpeg_header,
)
from custom_components.latter.const import (
    CONF_CAMERA_CAROUSEL_ENTITIES,
    CONF_CAMERA_ENTITIES,
    CONF_CAMERA_PINNED_ENTITY,
    CONF_CAMERA_VISIBLE_ENTITIES,
    STUDIO_REV,
)
from custom_components.latter.http import camera_views as http_mod
from custom_components.latter.http.camera_views import (
    LatterCameraGridView,
    LatterCameraSnapshotView,
    LatterCameraStreamView,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.domains.devices import _cmd_save_device_config
from custom_components.latter.studio.domains.system import (
    _cmd_save_system_config,
    build_studio_state_payload,
)
from custom_components.latter.studio.settings_cleaners import SettingsScopeError
from tests.helpers import (
    install_camera_mocks,
    make_jpeg_bytes,
    register_device,
    register_entity,
)


def _make_baseline_420_jpeg(width: int, height: int) -> bytes:
    """Build a valid Baseline 4:2:0 JPEG via Pillow with SOF0 stub fallback."""
    real_raw = make_jpeg_bytes(width, height, (36, 92, 148))
    is_b420, rw, rh = inspect_jpeg_header(real_raw)
    if is_b420 and rw == width and rh == height:
        return real_raw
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
    return b"\xff\xd8" + sof0 + sos + b"\xff\xd9"


async def test_resolve_camera_capabilities_and_singleton_lifecycle(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`resolve_camera_capabilities` computes accurate bitmask + Studio metadata, and singleton shuts down cleanly."""
    doorbell_dev = register_device(
        hass,
        config_entry_id="unifi_entry",
        entry_domain="unifiprotect",
        identifiers={("unifiprotect", "doorbell_1")},
        name="Front Doorbell",
        manufacturer="Latter",
        area_id="entryway",
    )
    register_entity(
        hass,
        "camera.front_door",
        platform="unifiprotect",
        device_id=doorbell_dev.id,
        config_entry_id="unifi_entry",
    )
    register_entity(
        hass,
        "media_player.front_door_speaker",
        platform="unifiprotect",
        device_id=doorbell_dev.id,
        config_entry_id="unifi_entry",
    )
    hass.states.async_set(
        "camera.front_door",
        "streaming",
        {"friendly_name": "Front Door", "supported_features": 2},
    )
    hass.states.async_set(
        "camera.mjpeg_cam",
        "idle",
        {"friendly_name": "Garage MJPEG", "mjpeg_url": "http://10.0.0.2/mjpeg"},
    )
    hass.states.async_set(
        "camera.snap_cam",
        "idle",
        {"friendly_name": "Cloud Snap", "supported_features": 0},
    )
    install_camera_mocks(
        monkeypatch, streams={"camera.front_door": "rtsp://10.0.0.5/door"}
    )

    caps_doorbell = resolve_camera_capabilities(
        hass,
        "camera.front_door",
        doorbell_ring_map={"binary_sensor.front_door_ring": "camera.front_door"},
        carousel_entities=["camera.front_door"],
    )
    assert caps_doorbell["caps"] == (
        CAMERA_CAP_HAS_AUDIO
        | CAMERA_CAP_HAS_TALKBACK
        | CAMERA_CAP_IS_DOORBELL
        | CAMERA_CAP_IN_CAROUSEL
        | CAMERA_CAP_SHOW_REPLY
    )
    assert caps_doorbell["stream_kind"] == "rtsp"
    assert caps_doorbell["has_audio"] is True
    assert caps_doorbell["has_talkback"] is True
    assert caps_doorbell["show_listen"] is True
    assert caps_doorbell["show_talk"] is True
    assert caps_doorbell["show_reply"] is True
    assert caps_doorbell["unlock_entity"] == ""
    assert caps_doorbell["is_doorbell"] is True
    assert caps_doorbell["in_carousel"] is True
    assert caps_doorbell["door_speaker"] == "media_player.front_door_speaker"
    assert caps_doorbell["area_id"] == "entryway"

    # Non-doorbell RTSP camera defaults Listen/Talk/Reply/Unlock OFF even when hardware has audio/speaker
    caps_regular = resolve_camera_capabilities(hass, "camera.front_door")
    assert caps_regular["has_audio"] is True
    assert caps_regular["has_talkback"] is True
    assert caps_regular["show_listen"] is False
    assert caps_regular["show_talk"] is False
    assert caps_regular["show_reply"] is False
    assert caps_regular["unlock_entity"] == ""
    assert caps_regular["caps"] == 0

    # Explicit per-camera config overrides label, toggles, and explicit unlock_entity
    caps_custom = resolve_camera_capabilities(
        hass,
        "camera.front_door",
        camera_config={
            "label": "Driveway",
            "show_listen": True,
            "show_talk": False,
            "show_reply": True,
            "unlock_entity": "lock.front_door",
        },
    )
    assert caps_custom["name"] == "Driveway"
    assert caps_custom["label"] == "Driveway"
    assert caps_custom["unlock_entity"] == "lock.front_door"
    assert caps_custom["caps"] == (
        CAMERA_CAP_HAS_AUDIO | CAMERA_CAP_SHOW_REPLY | CAMERA_CAP_SHOW_UNLOCK
    )

    caps_mjpeg = resolve_camera_capabilities(hass, "camera.mjpeg_cam")
    assert caps_mjpeg["stream_kind"] == "mjpeg"
    assert caps_mjpeg["caps"] == 0

    caps_snap = resolve_camera_capabilities(hass, "camera.snap_cam")
    assert caps_snap["stream_kind"] == "snapshot"
    assert caps_snap["caps"] == 0

    hub = get_camera_stream_hub(hass)
    assert hub is get_camera_stream_hub(hass)
    await async_shutdown_camera_stream_hub(hass)
    assert get_camera_stream_hub(hass) is not hub
    await async_shutdown_camera_stream_hub(hass)


async def test_stage2_manifest_video_caps_studio_and_http_streaming(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End-to-end Stage 2 test: P4 video manifest, Studio payload/commands, area_context v1, and HTTP stream/grid."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        # S3 default manifest has hw_jpeg=False, 5/2 fps
        assert coord.supports_hw_jpeg is False
        assert coord.video_max_fps == 5
        assert coord.video_grid_fps == 2

        # P4 AC manifest unlocks hw_jpeg=True, 800x480, 15/8 fps
        coord.runtime.hello_manifest = {
            "v": 2,
            "contract": 1,
            "w": 800,
            "h": 480,
            "shape": "square",
            "display": 1,
            "battery": 0,
            "stationary": 1,
            "video": {
                "hw_jpeg": 1,
                "max_w": 800,
                "max_h": 480,
                "max_fps": 15,
                "grid_fps": 8,
            },
        }
        assert coord.supports_hw_jpeg is True
        assert coord.video_max_dims == (800, 480)
        assert coord.video_max_fps == 15
        assert coord.video_grid_fps == 8

        # Configure two System cameras
        global_cfg = get_global_config(hass)
        global_cfg[CONF_CAMERA_ENTITIES] = ["camera.front_door", "camera.backyard"]
        hass.states.async_set(
            "camera.front_door",
            "streaming",
            {"friendly_name": "Front Door", "supported_features": 2},
        )
        hass.states.async_set(
            "camera.backyard",
            "idle",
            {"friendly_name": "Backyard", "supported_features": 0},
        )
        install_camera_mocks(
            monkeypatch,
            images={
                "camera.front_door": make_jpeg_bytes(640, 360),
                "camera.backyard": make_jpeg_bytes(640, 480),
            },
        )
        monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", None, raising=False)

        # Save valid per-Device camera_visible_entities & camera_carousel_entities via Studio command
        await _cmd_save_device_config(
            hass,
            coord,
            {
                "config": {
                    CONF_CAMERA_VISIBLE_ENTITIES: [
                        "camera.front_door",
                        "camera.backyard",
                    ],
                    CONF_CAMERA_CAROUSEL_ENTITIES: ["camera.front_door"],
                    "camera_default_view": "single",
                    "camera_doorbell_popup": "live_video",
                },
                "studio_rev": STUDIO_REV,
            },
            global_cfg,
            {},
        )
        assert coord.prefs.visible_camera_entities == [
            "camera.front_door",
            "camera.backyard",
        ]
        assert coord.prefs.carousel_camera_entities == ["camera.front_door"]

        # Reject camera not in System shared entities
        with pytest.raises(StudioCommandError):
            await _cmd_save_device_config(
                hass,
                coord,
                {
                    "config": {CONF_CAMERA_VISIBLE_ENTITIES: ["camera.unknown_cam"]},
                    "studio_rev": STUDIO_REV,
                },
                global_cfg,
                {},
            )

        # Verify Studio payload capabilities, config, and enriched catalog.cameras
        payload = build_studio_state_payload(hass, coord, include_catalog=True)
        assert payload["capabilities"]["hw_jpeg"] is True
        assert coord.video_max_fps == 15
        assert coord.video_grid_fps == 8
        assert "video_max_fps" not in payload["capabilities"]
        assert "video_grid_fps" not in payload["capabilities"]
        assert payload["config"][CONF_CAMERA_VISIBLE_ENTITIES] == [
            "camera.front_door",
            "camera.backyard",
        ]
        assert payload["config"][CONF_CAMERA_CAROUSEL_ENTITIES] == ["camera.front_door"]
        cat_cams = {c["id"]: c for c in payload["catalog"]["cameras"]}
        assert cat_cams["camera.front_door"]["stream_kind"] == "rtsp"
        assert cat_cams["camera.front_door"]["has_audio"] is False
        assert cat_cams["camera.backyard"]["stream_kind"] == "snapshot"

        # Dispatch doorbell alert (delivered via latter_show_notification) and verify cameras_catalog[6..7]
        coord.intercom.async_dispatch_notification(
            title="Doorbell Ringing",
            message="Visitor at Front Door",
            priority="critical",
            duration=20,
            chime=True,
            camera_entity="camera.front_door",
        )
        assert coord.intercom.alert_camera_entity == "camera.front_door"
        coord.invalidate_domains("cameras_catalog", "intercom_call")

        _cam_st, cam_attrs = coord.domain_cache.get_cameras_catalog_payload()
        cam_d = json.loads(cam_attrs["frames"][0])["d"]
        # Non-doorbell cameras default Listen/Talk/Reply/Unlock OFF -> front_door has only in_carousel (8)
        assert "/api/latter/camera_stream/" in cam_d["camera_stream_url"]
        assert {"id": "camera.front_door", "n": "Front Door", "a": "", "c": 8} in cam_d["cameras_summary"]
        assert {"id": "camera.backyard", "n": "Backyard", "a": "", "c": 0} in cam_d["cameras_summary"]

        # Save per-camera label, action toggles, and explicit unlock_entity via System settings
        await _cmd_save_system_config(
            hass,
            None,
            {
                "config": {
                    "camera_configs": {
                        "camera.front_door": {
                            "label": "Porch",
                            "show_listen": True,
                            "show_talk": False,
                            "show_reply": True,
                            "unlock_entity": "lock.front_door",
                        }
                    }
                }
            },
            global_cfg,
            {},
        )
        coord.invalidate_domains("cameras_catalog")
        _st2, cam_attrs2 = coord.domain_cache.get_cameras_catalog_payload()
        cam_d2 = json.loads(cam_attrs2["frames"][0])["d"]
        # 1 (listen) | 8 (in_carousel) | 16 (reply) | 32 (unlock) = 57
        assert {
            "id": "camera.front_door",
            "n": "Porch",
            "a": "",
            "c": 57,
            "u": "lock.front_door",
        } in cam_d2["cameras_summary"]

        # Stream 1 chunk from LatterCameraStreamView & LatterCameraGridView
        stream_sig = parse_qs(urlsplit(cam_d["camera_stream_url"]).query)["sig"][0]

        async def _one_chunk_single(*_a: Any, **_kw: Any) -> Any:
            yield format_mjpeg_chunk(_make_baseline_420_jpeg(464, 256))

        async def _one_chunk_grid(*_a: Any, **_kw: Any) -> Any:
            yield format_mjpeg_chunk(_make_baseline_420_jpeg(800, 480))

        hub = get_camera_stream_hub(hass)
        monkeypatch.setattr(hub, "async_iter_mjpeg_chunks", _one_chunk_single)
        monkeypatch.setattr(hub, "async_iter_grid_mjpeg_chunks", _one_chunk_grid)

        class _CapturingStreamResponse:
            def __init__(
                self, *, status: int = 200, headers: dict[str, str] | None = None
            ) -> None:
                self.status = status
                self.headers = dict(headers or {})
                self._chunks: list[bytes] = []

            @property
            def body(self) -> bytes:
                return b"".join(self._chunks)

            async def prepare(self, _request: Any) -> _CapturingStreamResponse:
                return self

            async def write(self, data: bytes) -> None:
                self._chunks.append(bytes(data))

            async def write_eof(self) -> None:
                return None

        monkeypatch.setattr(http_mod.web, "StreamResponse", _CapturingStreamResponse)

        s_view = LatterCameraStreamView(hass)
        s_resp = await s_view.get(
            SimpleNamespace(
                query={
                    "entity_id": "camera.front_door",
                    "w": "800",
                    "h": "480",
                    "fps": "15",
                    "fit": "contain",
                    "sig": stream_sig,
                },
                headers={},
                remote="127.0.0.1",
            ),
            coord.device_slug,
        )
        assert s_resp.status == 200
        assert b"--latterframe\r\n" in s_resp.body
        assert b"Content-Length: " in s_resp.body

        g_view = LatterCameraGridView(hass)
        grid_sig = parse_qs(urlsplit(cam_d["camera_grid_url"]).query)["sig"][0]
        g_resp = await g_view.get(
            SimpleNamespace(
                query={
                    "cameras": "camera.front_door,camera.backyard",
                    "w": "800",
                    "h": "480",
                    "fps": "8",
                    "sig": grid_sig,
                },
                headers={},
                remote="127.0.0.1",
            ),
            coord.device_slug,
        )
        assert g_resp.status == 200
        assert b"--latterframe\r\n" in g_resp.body
        assert b"Content-Length: " in g_resp.body

        # Allowlist-signed camera_snapshot_url works for camera #2, blocks hidden camera (403), and single-entity alert snapshot still works
        snap_view = LatterCameraSnapshotView(hass)
        snap_base = cam_attrs["camera_snapshot_url"]
        snap_qs = {k: v[0] for k, v in parse_qs(urlsplit(snap_base).query).items()}
        r_cam2 = await snap_view.get(
            SimpleNamespace(
                query={**snap_qs, "entity_id": "camera.backyard"},
                headers={},
                remote="127.0.0.1",
            ),
            coord.device_slug,
        )
        assert r_cam2.status == 200
        assert r_cam2.body.startswith(b"\xff\xd8")

        # Hide camera.backyard from device's visible_camera_entities -> allowlist sig rejects camera.backyard with 403
        await _cmd_save_device_config(
            hass,
            coord,
            {
                "config": {CONF_CAMERA_VISIBLE_ENTITIES: ["camera.front_door"]},
                "studio_rev": STUDIO_REV,
            },
            global_cfg,
            {},
        )
        coord.invalidate_domains("cameras_catalog")
        new_snap_qs = {
            k: v[0]
            for k, v in parse_qs(
                urlsplit(
                    coord.domain_cache.get_cameras_catalog_payload()[1]["camera_snapshot_url"]
                ).query
            ).items()
        }
        r_hidden = await snap_view.get(
            SimpleNamespace(
                query={**new_snap_qs, "entity_id": "camera.backyard"},
                headers={},
                remote="127.0.0.1",
            ),
            coord.device_slug,
        )
        assert r_hidden.status == 403

        # Single-entity alert_camera_url for a System camera hidden from visible list still succeeds while active alert
        coord.intercom.async_dispatch_notification(
            title="Doorbell Ringing",
            message="Visitor at Backyard",
            priority="critical",
            duration=20,
            chime=True,
            camera_entity="camera.backyard",
        )
        alert_qs = {
            k: v[0] for k, v in parse_qs(urlsplit(coord.intercom.alert_camera_url).query).items()
        }
        r_alert = await snap_view.get(
            SimpleNamespace(query=alert_qs, headers={}, remote="127.0.0.1"),
            coord.device_slug,
        )
        assert r_alert.status == 200
        assert r_alert.body.startswith(b"\xff\xd8")

        # Verify system_devices includes hw_jpeg and S3 rejects Live Video doorbell popup
        sys_devs = {d["subentry_id"]: d for d in payload["system_devices"]}
        assert sys_devs[coord.subentry_id]["hw_jpeg"] is True

        coord.runtime.hello_manifest = {
            "v": 2,
            "contract": 1,
            "w": 466,
            "h": 466,
            "shape": "circle",
            "display": 1,
            "battery": 1,
            "stationary": 0,
            "video": {
                "hw_jpeg": 0,
                "max_w": 464,
                "max_h": 464,
                "max_fps": 5,
                "grid_fps": 2,
            },
        }
        s3_payload = build_studio_state_payload(hass, coord, include_catalog=False)
        assert s3_payload["config"]["camera_doorbell_popup"] == "snapshot"
        assert {d["subentry_id"]: d for d in s3_payload["system_devices"]}[
            coord.subentry_id
        ]["hw_jpeg"] is False
        with pytest.raises(SettingsScopeError):
            await _cmd_save_device_config(
                hass,
                coord,
                {
                    "config": {"camera_doorbell_popup": "live_video"},
                    "studio_rev": STUDIO_REV,
                },
                global_cfg,
                {},
            )
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_pinned_camera_config_group_backup_and_doorbell_scoping(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D-091: Pinned camera bit 0x40, validation, groups/backup, cameras:pinned route, and visible doorbell scoping."""
    from custom_components.latter.backup import DEVICE_CONFIG_EXPORT_KEYS
    from custom_components.latter.doorbell import bind_coordinator_doorbell_listener
    from custom_components.latter.groups.device_groups import (
        GROUP_INTERFACE_NON_PREF_KEYS,
        default_group_baseline_config,
        resolve_behavior_key_value,
    )
    from custom_components.latter.protocol_specs import NAVIGATE_ROUTES

    assert "cameras:pinned" in NAVIGATE_ROUTES
    assert CONF_CAMERA_PINNED_ENTITY in GROUP_INTERFACE_NON_PREF_KEYS
    assert CONF_CAMERA_PINNED_ENTITY in DEVICE_CONFIG_EXPORT_KEYS
    assert default_group_baseline_config(include_interface=True)[CONF_CAMERA_PINNED_ENTITY] == ""
    assert (
        resolve_behavior_key_value(
            {CONF_CAMERA_PINNED_ENTITY: "camera.nursery"}, CONF_CAMERA_PINNED_ENTITY
        )
        == "camera.nursery"
    )
    assert (
        resolve_behavior_key_value(
            {CONF_CAMERA_PINNED_ENTITY: "light.bad"}, CONF_CAMERA_PINNED_ENTITY
        )
        == ""
    )

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        front_dev = register_device(
            hass,
            config_entry_id="cam_entry",
            entry_domain="unifiprotect",
            identifiers={("unifiprotect", "front_db")},
            name="Front Doorbell",
        )
        back_dev = register_device(
            hass,
            config_entry_id="cam_entry",
            entry_domain="unifiprotect",
            identifiers={("unifiprotect", "back_db")},
            name="Back Doorbell",
        )
        register_entity(
            hass, "camera.front_door", platform="unifiprotect", device_id=front_dev.id, config_entry_id="cam_entry"
        )
        register_entity(
            hass, "binary_sensor.front_door_ring", platform="unifiprotect", device_id=front_dev.id, config_entry_id="cam_entry"
        )
        register_entity(
            hass, "camera.back_door", platform="unifiprotect", device_id=back_dev.id, config_entry_id="cam_entry"
        )
        register_entity(
            hass, "binary_sensor.back_door_ring", platform="unifiprotect", device_id=back_dev.id, config_entry_id="cam_entry"
        )
        hass.states.async_set("camera.front_door", "streaming", {"friendly_name": "Front Raw", "supported_features": 2})
        hass.states.async_set("camera.back_door", "streaming", {"friendly_name": "Back Raw", "supported_features": 2})
        hass.states.async_set("binary_sensor.front_door_ring", "off")
        hass.states.async_set("binary_sensor.back_door_ring", "off")
        install_camera_mocks(
            monkeypatch,
            images={
                "camera.front_door": make_jpeg_bytes(640, 360),
                "camera.back_door": make_jpeg_bytes(640, 360),
            },
            streams={
                "camera.front_door": "rtsp://10.0.0.1/front",
                "camera.back_door": "rtsp://10.0.0.2/back",
            },
        )

        # Save System cameras with custom label on front_door
        await _cmd_save_system_config(
            hass,
            None,
            {
                "config": {
                    CONF_CAMERA_ENTITIES: ["camera.front_door", "camera.back_door"],
                    "camera_configs": {
                        "camera.front_door": {"label": "Front Porch"},
                    },
                },
                "studio_rev": STUDIO_REV,
            },
            get_global_config(hass),
            {},
        )
        global_cfg = get_global_config(hass)

        # Reject non-camera entity in settings cleaner and unknown camera in device command validator
        with pytest.raises(SettingsScopeError):
            await _cmd_save_device_config(
                hass, coord, {"config": {CONF_CAMERA_PINNED_ENTITY: "light.kitchen"}, "studio_rev": STUDIO_REV}, global_cfg, {}
            )
        with pytest.raises(StudioCommandError):
            await _cmd_save_device_config(
                hass, coord, {"config": {CONF_CAMERA_PINNED_ENTITY: "camera.unknown"}, "studio_rev": STUDIO_REV}, global_cfg, {}
            )

        # Configure only front_door visible, pinned to front_door, default view Pinned
        await _cmd_save_device_config(
            hass,
            coord,
            {
                "config": {
                    CONF_CAMERA_VISIBLE_ENTITIES: ["camera.front_door"],
                    CONF_CAMERA_PINNED_ENTITY: "camera.front_door",
                    "camera_default_view": "pinned",
                },
                "studio_rev": STUDIO_REV,
            },
            global_cfg,
            {},
        )
        payload = build_studio_state_payload(hass, coord, include_catalog=False)
        assert payload["config"][CONF_CAMERA_PINNED_ENTITY] == "camera.front_door"
        assert payload["config"]["camera_default_view"] == "pinned"

        # Verify bit 0x40 (CAMERA_CAP_PINNED) is emitted in cameras_summary
        caps_pinned = resolve_camera_capabilities(
            hass, "camera.front_door", pinned_entity="camera.front_door"
        )
        assert caps_pinned["pinned"] is True
        assert (caps_pinned["caps"] & CAMERA_CAP_PINNED) == CAMERA_CAP_PINNED

        coord.invalidate_domains("cameras_catalog")
        _, attrs = coord.domain_cache.get_cameras_catalog_payload()
        cam_rows = json.loads(attrs["frames"][0])["d"]["cameras_summary"]
        assert len(cam_rows) == 1
        assert cam_rows[0]["id"] == "camera.front_door"
        assert cam_rows[0]["n"] == "Front Porch"
        assert (int(cam_rows[0]["c"]) & CAMERA_CAP_PINNED) == CAMERA_CAP_PINNED

        # Doorbell listener is scoped to visible_camera_entities only (back_door is hidden)
        bind_coordinator_doorbell_listener(coord)
        assert "binary_sensor.front_door_ring" in coord.intercom.doorbell_ring_map
        assert "binary_sensor.back_door_ring" not in coord.intercom.doorbell_ring_map

        # Ringing hidden back_door does NOT trigger notification
        prev_alert_id = coord.intercom.alert_id
        hass.states.async_set("binary_sensor.back_door_ring", "on")
        await hass.async_block_till_done()
        assert coord.intercom.alert_id == prev_alert_id

        # Ringing visible front_door uses custom camera label ("Visitor at Front Porch")
        hass.states.async_set("binary_sensor.front_door_ring", "on")
        await hass.async_block_till_done()
        assert coord.intercom.alert_id == prev_alert_id + 1
        assert coord.intercom.alert_message == "Visitor at Front Porch"
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
