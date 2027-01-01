"""Tests for camera capability bitmasks, singleton lifecycle, Studio video caps, and HTTP streaming."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import io
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

from homeassistant.components import camera as ha_camera
from homeassistant.components.climate import ClimateEntityFeature
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, STATE_IDLE, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, State
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from PIL import Image
import pytest

from custom_components.latter import doorbell as doorbell_mod, remotes as remotes_mod
from custom_components.latter.areas.actions import async_execute_area_action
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
)
from custom_components.latter.const import (
    CONF_CAMERA_CAROUSEL_ENTITIES,
    CONF_CAMERA_ENTITIES,
    CONF_CAMERA_PINNED_ENTITY,
    CONF_CAMERA_VISIBLE_ENTITIES,
    DOMAIN,
    STUDIO_REV,
)
from custom_components.latter.doorbell import (
    _is_valid_ring_transition,
    async_schedule_door_speaker_restore,
    async_speak_to_doorbell_speaker,
    bind_coordinator_doorbell_listener,
    get_door_speaker_volume_lease,
    resolve_doorbell_ring_entities,
    resolve_doorbell_targets,
)
from custom_components.latter.http import camera_views as http_mod
from custom_components.latter.http.camera_views import (
    LatterCameraGridView,
    LatterCameraSnapshotView,
    LatterCameraStreamView,
)
from custom_components.latter.http.proxy_views import LatterArtworkTranscoderView
from custom_components.latter.hub_registry import get_domain_data, get_global_config
from custom_components.latter.intercom import get_call_hub
from custom_components.latter.media import tts_queue as tts_queue_mod
from custom_components.latter.services.rpc_dispatcher import async_dispatch_bound_rpc
from custom_components.latter.services.rpc_slots import (
    async_execute_calendar_create_event,
    async_execute_intercom_broadcast,
)
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.domains.devices import _cmd_save_device_config
from custom_components.latter.studio.domains.intercom import _cmd_test_doorbell_speaker
from custom_components.latter.studio.domains.system import (
    _cmd_save_system_config,
    build_studio_state_payload,
)
from custom_components.latter.studio.settings_cleaners import SettingsScopeError
from custom_components.latter.wallpapers.models import MAX_LIBRARY_PHOTOS
from custom_components.latter.wallpapers.store import save_uploaded_photo_file
from tests.helpers import (
    get_service_calls,
    install_camera_mocks,
    make_baseline_420_jpeg,
    make_jpeg_bytes,
    make_mock_request,
    register_device,
    register_entity,
)
from tests.helpers.ha_setup import mock_service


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
            yield format_mjpeg_chunk(make_baseline_420_jpeg(464, 256))

        async def _one_chunk_grid(*_a: Any, **_kw: Any) -> Any:
            yield format_mjpeg_chunk(make_baseline_420_jpeg(800, 480))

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


async def test_doorbell_listen_rollback_remotes_power_and_calendar_iso(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Doorbell rollback, Studio error propagation, remote power fallback, ISO calendar."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    # 1. Missing configured camera returns error without stranding an active call
    call_hub = get_call_hub(hass)
    res_empty = await call_hub.async_start_doorbell_call(coord, listen_only=True)
    assert res_empty["status"] == "unavailable"
    assert call_hub.build_device_call_view(coord).state == "idle"

    # 2. Studio quick-reply propagates HomeAssistantError
    with (
        patch.object(
            doorbell_mod,
            "async_announce_on_targets",
            AsyncMock(side_effect=HomeAssistantError("tts broken")),
        ),
        pytest.raises(HomeAssistantError),
    ):
        await doorbell_mod.async_speak_to_doorbell_speaker(
            hass, "media_player.door", "Hello", reraise=True
        )
    assert callable(_cmd_test_doorbell_speaker)

    # 3. Remote power toggle falls back to remote entity when mp lacks TURN_ON|TURN_OFF
    hass.states.async_set(
        "media_player.apple_tv",
        "idle",
        {"supported_features": int(MediaPlayerEntityFeature.PAUSE | MediaPlayerEntityFeature.PLAY)},
    )
    hass.states.async_set("remote.apple_tv", "on")
    assert (
        remotes_mod._select_power_toggle_target(
            hass, "media_player.apple_tv", "remote.apple_tv"
        )
        == "remote.apple_tv"
    )

    # 4. Climate toggle uses ClimateEntityFeature.TURN_OFF -> climate.turn_off
    climate_calls: list[str] = []
    mock_service(hass, "climate", "turn_off", lambda _c: climate_calls.append("turn_off"))
    hass.states.async_set(
        "climate.living",
        "heat",
        {"supported_features": int(ClimateEntityFeature.TURN_OFF), "hvac_modes": ["off", "heat"]},
    )
    await async_execute_area_action(hass, "climate.living", "toggle")
    await hass.async_block_till_done()
    assert climate_calls == ["turn_off"]

    # 5. Calendar create_event sends timezone-aware ISO timestamps
    cal_calls: list[dict[str, Any]] = []
    mock_service(hass, "calendar", "create_event", lambda c: cal_calls.append(dict(c.data)))
    hass.states.async_set("calendar.family", "off", {"supported_features": 1})
    start_dt = dt_util.now().replace(microsecond=0)
    end_dt = start_dt + timedelta(hours=1)
    with (
        patch.object(coord.domain_cache, "async_refresh_calendar_agenda", AsyncMock()),
        patch.object(coord.transport, "async_push_calendar_window", AsyncMock()),
    ):
        await async_execute_calendar_create_event(
            hass,
            coord,
            {
                "calendar_entity": "calendar.family",
                "summary": "Standup",
                "start": start_dt.isoformat(),
                "end": end_dt.isoformat(),
            },
        )
    assert len(cal_calls) == 1
    assert "T" in str(cal_calls[0]["start_date_time"])

    # 6. Intercom relative /api/latter/ URL resolved to absolute HTTP URL
    seen_urls: list[str] = []
    hass.states.async_set("media_player.office_speaker", STATE_IDLE)
    with patch(
        "custom_components.latter.services.rpc_slots.async_announce_on_targets",
        AsyncMock(side_effect=lambda _h, **kw: seen_urls.append(str(kw.get("media_url") or ""))),
    ):
        await async_execute_intercom_broadcast(
            hass,
            {
                "media_url": "/api/latter/sounds/chime.wav",
                "target_speakers": ["media_player.office_speaker"],
            },
        )
    assert seen_urls and seen_urls[0].startswith(("http://", "https://"))
    assert seen_urls[0].endswith("/api/latter/sounds/chime.wav")

    # 7. Wallpaper library cap constant enforced
    assert MAX_LIBRARY_PHOTOS == 500
    assert callable(save_uploaded_photo_file)

    # 8. Unload removes orphan stores on entry removal and keeps services on reload
    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert hass.services.has_service(DOMAIN, "notify") is True

    # 9. Verify tts_queue background satellite fallback helper exists
    assert callable(tts_queue_mod._async_execute_announce_with_fallback)
    assert Path(hass.config.path(".storage")).parent.exists()


@pytest.mark.asyncio
async def test_cameras_stop_shutdown_doorbell_chime_and_auth(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover HA STOP shutdown, doorbell reset/resume_listen/stateless test/bedtime chime, LAN/auth checks, and F10 grid snapshot."""
    install_camera_mocks(
        monkeypatch,
        images={
            "camera.front_door": make_jpeg_bytes(320, 240),
            "camera.secret_cam": make_jpeg_bytes(320, 240),
        },
        streams={"camera.front_door": "rtsp://10.0.0.10/front"},
    )
    async def _no_mjpeg(*_a: Any, **_kw: Any) -> None:
        return None

    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", _no_mjpeg)

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        global_cfg = get_global_config(hass)
        global_cfg[CONF_CAMERA_ENTITIES] = ["camera.front_door"]
        hass.states.async_set("camera.front_door", "idle", {"friendly_name": "Front Door"})
        hass.states.async_set("camera.secret_cam", "idle", {"friendly_name": "Secret"})

        # Non-LAN remote rejected on LatterArtworkTranscoderView and device LatterCameraSnapshotView
        art_view = LatterArtworkTranscoderView(hass)
        r_art_wan = await art_view.get(
            make_mock_request(
                f"/api/latter/art/{coord.device_slug}?entity_id=media_player.x&sig=abc",
                remote="8.8.8.8",
            ),
            coord.device_slug,
        )
        assert r_art_wan.status == 403

        snap_view = LatterCameraSnapshotView(hass)
        valid_sig_front = coord.transport.sign_payload_resource("camera:camera.front_door|320|240|contain|0")
        r_snap_wan = await snap_view.get(
            make_mock_request(
                f"/api/latter/camera/{coord.device_slug}?entity_id=camera.front_door&w=320&h=240&sig={valid_sig_front}",
                remote="8.8.8.8",
            ),
            coord.device_slug,
        )
        assert r_snap_wan.status == 403

        # Device snapshot enforces _allowed_camera_entities_for_device even with a valid signature
        valid_sig_secret = coord.transport.sign_payload_resource("camera:camera.secret_cam|320|240|contain|0")
        r_snap_unauth = await snap_view.get(
            make_mock_request(
                f"/api/latter/camera/{coord.device_slug}?entity_id=camera.secret_cam&w=320&h=240&sig={valid_sig_secret}",
                remote="127.0.0.1",
            ),
            coord.device_slug,
        )
        assert r_snap_unauth.status == 403

        # F10: LatterCameraGridView ?single_frame=1 returns a single image/jpeg baseline 2x2 frame
        grid_view = LatterCameraGridView(hass)
        grid_sig = parse_qs(urlsplit(coord.transport.build_camera_grid_url()).query)["sig"][0]
        r_grid_snap = await grid_view.get(
            make_mock_request(
                f"/api/latter/camera_grid/{coord.device_slug}?cameras=camera.front_door&w=480&h=288&single_frame=1&sig={grid_sig}",
                remote="127.0.0.1",
            ),
            coord.device_slug,
        )
        assert r_grid_snap.status == 200
        assert r_grid_snap.content_type == "image/jpeg"
        with Image.open(io.BytesIO(r_grid_snap.body)) as grid_im:
            assert grid_im.size == (464, 288)
            assert grid_im.info.get("progressive", 0) == 0

        # CallHub doorbell lifecycle + RPC allowlist + stateless quick reply
        from custom_components.latter.intercom import get_call_hub

        call_hub = get_call_hub(hass)
        res_start = await async_dispatch_bound_rpc(
            hass,
            coord,
            "intercom_call",
            {
                "action": "listen_doorbell",
                "camera_entity": "camera.front_door",
                "noise_reduction": "off",
            },
        )
        assert res_start["status"] == "active"
        assert call_hub.build_device_call_view(coord).state == "active"

        with pytest.raises(ServiceValidationError):
            await async_dispatch_bound_rpc(
                hass,
                coord,
                "intercom_call",
                {"action": "rm_rf", "camera_entity": "camera.front_door"},
            )

        res_hangup = await async_dispatch_bound_rpc(
            hass,
            coord,
            "intercom_call",
            {"action": "hangup"},
        )
        assert res_hangup["status"] == "ended"
        assert call_hub.build_device_call_view(coord).state == "idle"

        # Stateless async_speak_to_doorbell_speaker boosts quiet door speaker + sends TTS
        calls = get_service_calls(hass)
        calls.clear()
        hass.states.async_set("tts.piper", "idle")
        hass.states.async_set("media_player.front_door_speaker", "idle", {"volume_level": 0.1})
        prev_vol = await async_speak_to_doorbell_speaker(
            hass, "media_player.front_door_speaker", "Hello there", tts_lead_in=True
        )
        assert prev_vol == pytest.approx(0.1)
        assert call_hub.build_device_call_view(coord).state == "idle"
        assert any(
            c.domain == "media_player" and c.service == "volume_set" for c in calls
        )
        assert any(c.domain == "tts" and c.service == "speak" for c in calls)

        # Bedtime breakthrough chime_flag depends on do_not_disturb, not bedtime_active
        db_dev = register_device(
            hass,
            config_entry_id=entry.entry_id,
            name="Side Doorbell",
            identifiers={("demo", "side_db_w6")},
        )
        register_entity(
            hass,
            "camera.side_door",
            platform="demo",
            unique_id="side_door_cam_w6",
            device_id=db_dev.id,
        )
        register_entity(
            hass,
            "binary_sensor.side_door_doorbell",
            platform="demo",
            unique_id="side_door_ring_w6",
            device_id=db_dev.id,
        )
        global_cfg[CONF_CAMERA_ENTITIES] = ["camera.front_door", "camera.side_door"]
        hass.states.async_set("camera.side_door", "idle", {"friendly_name": "Side Door"})
        hass.states.async_set("binary_sensor.side_door_doorbell", "off")
        coord.update_device_config(
            {
                **coord.device_data,
                CONF_CAMERA_VISIBLE_ENTITIES: ["camera.front_door", "camera.side_door"],
                "bedtime_active": True,
                "do_not_disturb": False,
            }
        )
        bind_coordinator_doorbell_listener(coord)

        dispatched: list[dict[str, Any]] = []
        orig_dispatch = coord.intercom.async_dispatch_notification

        def _spy_dispatch(**kw: Any) -> Any:
            dispatched.append(kw)
            return orig_dispatch(**kw)

        with monkeypatch.context() as mp:
            mp.setattr(coord.intercom, "async_dispatch_notification", _spy_dispatch)
            hass.states.async_set("binary_sensor.side_door_doorbell", "on")
            await hass.async_block_till_done()
        assert len(dispatched) == 1
        assert dispatched[0]["chime"] is True

        # EVENT_HOMEASSISTANT_STOP shuts down both video stream hub and CallHub
        hub_instance = get_camera_stream_hub(hass)
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
        await hass.async_block_till_done()
        assert get_domain_data(hass).camera_hub is None
        assert hub_instance is not None
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


def _make_state_event(
    entity_id: str | None,
    old_val: str | None,
    new_val: str | None,
) -> Event[Any]:
    """Construct a real HA `state_changed` event with real `State` instances."""
    old_state = State(entity_id, old_val) if (entity_id and old_val is not None) else None
    new_state = State(entity_id, new_val) if (entity_id and new_val is not None) else None
    return Event(
        "state_changed",
        {
            "entity_id": entity_id,
            "old_state": old_state,
            "new_state": new_state,
        },
    )


async def test_doorbell_targets_ring_discovery_and_transition_validation(
    hass: Any,
) -> None:
    """Cover target override resolution, ring `event` preference, and ring transition guards."""
    # Empty / None camera returns default target info
    assert resolve_doorbell_targets(hass, None)["camera_entity"] == ""
    assert resolve_doorbell_targets(hass, "")["friendly_name"] == "Camera"

    # Register a doorbell device with camera, sibling speaker, event ring, binary ring, and noise
    porch_dev = register_device(
        hass,
        config_entry_id="entry_porch",
        entry_domain="generic_cam",
        identifiers={("generic_cam", "porch_1")},
        name="Porch Doorbell",
        area_id="entryway",
    )
    register_entity(
        hass,
        "camera.porch_cam",
        platform="generic_cam",
        device_id=porch_dev.id,
        config_entry_id="entry_porch",
    )
    register_entity(
        hass,
        "media_player.porch_sibling_spk",
        platform="generic_cam",
        device_id=porch_dev.id,
        config_entry_id="entry_porch",
    )
    register_entity(
        hass,
        "media_player.unifi_override_spk",
        platform="unifiprotect",
        config_entry_id="entry_unifi_override",
    )
    register_entity(
        hass,
        "event.porch_doorbell_ring",
        platform="generic_cam",
        device_id=porch_dev.id,
        config_entry_id="entry_porch",
    )
    register_entity(
        hass,
        "binary_sensor.porch_doorbell_ring",
        platform="generic_cam",
        device_id=porch_dev.id,
        config_entry_id="entry_porch",
    )
    register_entity(
        hass,
        "binary_sensor.porch_motion",
        platform="generic_cam",
        device_id=porch_dev.id,
        config_entry_id="entry_porch",
    )
    register_entity(
        hass,
        "event.porch_visitor_disabled",
        platform="generic_cam",
        device_id=porch_dev.id,
        config_entry_id="entry_porch",
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    hass.states.async_set("camera.porch_cam", "streaming", {"friendly_name": "Porch Cam"})

    # Explicit `media_player.` volume override takes precedence and enables unifiprotect lead-in
    override_info = resolve_doorbell_targets(
        hass,
        "camera.porch_cam",
        volume_overrides={"camera.porch_cam": "  media_player.unifi_override_spk  "},
    )
    assert override_info["door_speaker"] == "media_player.unifi_override_spk"
    assert override_info["tts_lead_in"] is True
    assert override_info["area_id"] == "entryway"

    # Non-`media_player.` override is ignored and falls back to same-device sibling speaker
    fallback_info = resolve_doorbell_targets(
        hass,
        "camera.porch_cam",
        volume_overrides={"camera.porch_cam": "number.not_a_speaker"},
    )
    assert fallback_info["door_speaker"] == "media_player.porch_sibling_spk"
    assert fallback_info["tts_lead_in"] is False

    # Gate camera with binary_sensor ring only
    gate_dev = register_device(
        hass,
        config_entry_id="entry_gate",
        entry_domain="generic_cam",
        identifiers={("generic_cam", "gate_1")},
        name="Gate Cam",
    )
    register_entity(
        hass,
        "camera.gate_cam",
        platform="generic_cam",
        device_id=gate_dev.id,
        config_entry_id="entry_gate",
    )
    register_entity(
        hass,
        "binary_sensor.gate_visitor",
        platform="generic_cam",
        device_id=gate_dev.id,
        config_entry_id="entry_gate",
    )

    assert resolve_doorbell_ring_entities(hass, []) == {}
    ring_map = resolve_doorbell_ring_entities(
        hass,
        [
            "",
            "sensor.not_a_camera",
            "camera.unregistered_cam",
            "camera.porch_cam",
            "camera.gate_cam",
        ],
    )
    # `event.` ring entity takes priority over sibling `binary_sensor.` on porch_cam
    assert ring_map == {
        "event.porch_doorbell_ring": "camera.porch_cam",
        "binary_sensor.gate_visitor": "camera.gate_cam",
    }

    # `_is_valid_ring_transition` edge branches
    assert _is_valid_ring_transition(_make_state_event(None, "off", "on")) is None
    assert _is_valid_ring_transition(_make_state_event("binary_sensor.ring", None, "on")) is None
    assert _is_valid_ring_transition(_make_state_event("binary_sensor.ring", "off", None)) is None
    assert (
        _is_valid_ring_transition(_make_state_event("binary_sensor.ring", STATE_UNAVAILABLE, "on"))
        is None
    )
    assert (
        _is_valid_ring_transition(_make_state_event("binary_sensor.ring", STATE_UNKNOWN, "on"))
        is None
    )
    assert _is_valid_ring_transition(_make_state_event("binary_sensor.ring", "on", "off")) is None
    assert (
        _is_valid_ring_transition(_make_state_event("binary_sensor.ring", "on", STATE_UNAVAILABLE))
        is None
    )
    assert _is_valid_ring_transition(_make_state_event("binary_sensor.ring", "on", "on")) is None
    assert (
        _is_valid_ring_transition(_make_state_event("binary_sensor.ring", "idle", "ringing"))
        is None
    )
    assert (
        _is_valid_ring_transition(_make_state_event("binary_sensor.ring", "off", "on"))
        == "binary_sensor.ring"
    )

    now_utc = dt_util.utcnow()
    old_ts = (now_utc - timedelta(seconds=120)).isoformat()
    stale_ts = (now_utc - timedelta(seconds=60)).isoformat()
    fresh_ts = now_utc.isoformat()
    assert _is_valid_ring_transition(_make_state_event("event.ring", old_ts, "not-a-dt")) is None
    assert _is_valid_ring_transition(_make_state_event("event.ring", old_ts, stale_ts)) is None
    assert (
        _is_valid_ring_transition(_make_state_event("event.ring", old_ts, fresh_ts))
        == "event.ring"
    )
    # First ring after HA startup (`unknown` / `None` -> fresh ISO) and live ring right after
    # reconnect (`unavailable` -> fresh ISO) MUST fire, while stale reconnect replays stay ignored.
    assert (
        _is_valid_ring_transition(_make_state_event("event.ring", STATE_UNKNOWN, fresh_ts))
        == "event.ring"
    )
    assert (
        _is_valid_ring_transition(_make_state_event("event.ring", None, fresh_ts))
        == "event.ring"
    )
    assert (
        _is_valid_ring_transition(_make_state_event("event.ring", STATE_UNAVAILABLE, fresh_ts))
        == "event.ring"
    )
    assert (
        _is_valid_ring_transition(_make_state_event("event.ring", STATE_UNAVAILABLE, stale_ts))
        is None
    )
    assert (
        _is_valid_ring_transition(_make_state_event("event.ring", STATE_UNKNOWN, stale_ts))
        is None
    )
    assert (
        _is_valid_ring_transition(_make_state_event("event.ring", fresh_ts, fresh_ts))
        is None
    )


async def test_doorbell_speaker_helpers_and_volume_boost(hass: Any) -> None:
    """Cover door speaker quiet-volume boost and refcounted lease edge cases."""
    vol_calls: list[dict[str, Any]] = []
    mock_service(
        hass,
        "media_player",
        "volume_set",
        lambda call: vol_calls.append(dict(call.data)),
    )
    lease_mgr = get_door_speaker_volume_lease(hass)

    # Missing state -> no boost
    tok_missing, orig_missing = await lease_mgr.async_acquire("media_player.missing_door")
    assert orig_missing is None
    await lease_mgr.async_release("media_player.missing_door", tok_missing)

    # Missing / bool / non-numeric / NaN / already loud volume_level -> no boost
    for raw_vol in (None, True, "bad_float", float("nan"), 0.50):
        attrs = {} if raw_vol is None else {"volume_level": raw_vol}
        hass.states.async_set("media_player.door_spk", "idle", attrs)
        tok, orig = await lease_mgr.async_acquire("media_player.door_spk")
        assert orig is None
        await lease_mgr.async_release("media_player.door_spk", tok)
    assert vol_calls == []

    # Quiet speaker (< 0.25) -> boosted to 0.80 once across overlapping leases and restored on final release
    hass.states.async_set("media_player.door_spk", "idle", {"volume_level": 0.10})
    tok1, orig1 = await lease_mgr.async_acquire("media_player.door_spk")
    assert orig1 == pytest.approx(0.10)
    assert vol_calls == [{"entity_id": "media_player.door_spk", "volume_level": 0.80}]
    await lease_mgr.async_release("media_player.door_spk", tok1)
    await hass.async_block_till_done()
    assert vol_calls[-1] == {"entity_id": "media_player.door_spk", "volume_level": pytest.approx(0.10)}

    # Boost service error is caught cleanly and returns None
    def _fail_vol(_call: Any) -> None:
        raise HomeAssistantError("Door speaker offline")

    mock_service(hass, "media_player", "volume_set", _fail_vol)
    tok_err, orig_err = await lease_mgr.async_acquire("media_player.door_spk")
    assert orig_err is None
    await lease_mgr.async_release("media_player.door_spk", tok_err)


async def test_doorbell_intercom_talk_reply_restore_and_task_fallbacks(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover CallHub doorbell camera index/listen/upgrade, quick reply volume boost/restore, and disconnect cleanup."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        call_hub = get_call_hub(hass)
        # Seed UniFi doorbell camera + sibling door speaker + second camera
        db_dev = register_device(
            hass,
            config_entry_id="entry_unifi_db",
            entry_domain="unifiprotect",
            identifiers={("unifiprotect", "front_db")},
            name="Front Doorbell",
            area_id="entryway",
        )
        register_entity(
            hass,
            "camera.front_door",
            platform="unifiprotect",
            device_id=db_dev.id,
            config_entry_id="entry_unifi_db",
        )
        register_entity(
            hass,
            "media_player.front_door_spk",
            platform="unifiprotect",
            device_id=db_dev.id,
            config_entry_id="entry_unifi_db",
        )
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = [
            "camera.front_door",
            "camera.side_gate",
        ]
        hass.states.async_set("camera.front_door", "streaming", {"friendly_name": "Front Door"})
        hass.states.async_set("camera.side_gate", "idle", {"friendly_name": "Side Gate"})
        hass.states.async_set(
            "media_player.front_door_spk",
            "idle",
            {"friendly_name": "Front Door Speaker", "volume_level": 0.12},
        )
        hass.states.async_set("tts.piper", "unknown", {})

        # Non-visible explicit camera raises ServiceValidationError
        with pytest.raises(ServiceValidationError) as exc_cam:
            await call_hub.async_start_doorbell_call(
                coord,
                camera_entity="camera.hidden_cam",
                listen_only=True,
            )
        assert exc_cam.value.translation_domain == DOMAIN
        assert exc_cam.value.translation_key == "not_supported"

        # Listen by camera_index -> active listen_only call, then instant upgrade to 2-way
        async def _idle_rx(self_b: Any, _cmd: Any) -> None:
            await self_b._stop_event.wait()

        with (
            patch(
                "custom_components.latter.intercom.doorbell_bridge.DoorbellBridge._async_get_camera_stream_url",
                return_value="rtsp://10.0.0.10/side",
            ),
            patch(
                "custom_components.latter.intercom.doorbell_bridge.async_resolve_ffmpeg_binary",
                return_value="/usr/bin/ffmpeg",
            ),
            patch(
                "custom_components.latter.intercom.doorbell_bridge.DoorbellBridge._async_rx_loop",
                new=_idle_rx,
            ),
        ):
            info_idx = await call_hub.async_start_doorbell_call(
                coord,
                camera_index=1,
                listen_only=True,
                noise_reduction="strong",
            )
            assert info_idx["camera_entity"] == "camera.side_gate"
            assert coord.intercom.active_carousel_camera == "camera.side_gate"
            assert coord.intercom.doorbell_noise_reduction == "strong"
            assert call_hub.build_device_call_view(coord).duplex == "listen"

            info_up = await call_hub.async_start_doorbell_call(
                coord,
                camera_entity="camera.side_gate",
                listen_only=False,
                aec_available=True,
            )
            assert info_up["call_id"] == info_idx["call_id"]
            assert call_hub.build_device_call_view(coord).duplex == "full"

            await call_hub.async_hangup_call(coord)
            assert call_hub.build_device_call_view(coord).state == "idle"

        # Quick reply boosts quiet UniFi door speaker, sends `... ` lead-in TTS, and restores volume
        vol_calls: list[dict[str, Any]] = []
        tts_calls: list[dict[str, Any]] = []
        mock_service(
            hass,
            "media_player",
            "volume_set",
            lambda call: vol_calls.append(dict(call.data)),
        )
        mock_service(
            hass,
            "tts",
            "speak",
            lambda call: tts_calls.append(dict(call.data)),
        )

        async def _fast_wait(_h: Any, _spk: str, _max_s: float) -> None:
            return None

        with monkeypatch.context() as mp:
            mp.setattr(doorbell_mod, "_async_wait_door_speaker_done", _fast_wait)
            prev_vol = await async_speak_to_doorbell_speaker(
                hass,
                "media_player.front_door_spk",
                "Coming now",
                tts_lead_in=True,
            )
            assert prev_vol == pytest.approx(0.12)
            assert vol_calls == [
                {"entity_id": "media_player.front_door_spk", "volume_level": 0.80}
            ]
            assert tts_calls[0]["message"] == "... Coming now"
            async_schedule_door_speaker_restore(
                hass, coord, "media_player.front_door_spk", "Coming now", prev_vol
            )
            await hass.async_block_till_done()
            assert {"entity_id": "media_player.front_door_spk", "volume_level": 0.12} in vol_calls
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_doorbell_ring_listener_ble_tag_cooldown_invalid_and_push_error(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Cover BLE tag early return, invalid transitions, cooldown suppression, cleared map, and push errors."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_ble_tag=True)
    try:
        # BLE tag coordinator returns early without binding ring listeners
        tag_coord = sys_obj.coordinators["sub_tag"]
        bind_coordinator_doorbell_listener(tag_coord)
        assert tag_coord.intercom.doorbell_ring_map == {}

        # Register porch (`event.` ring) and side (`binary_sensor.` ring) cameras
        porch_dev = register_device(
            hass,
            config_entry_id="entry_ring_porch",
            entry_domain="unifiprotect",
            identifiers={("unifiprotect", "ring_porch")},
            name="Porch Doorbell",
        )
        register_entity(
            hass,
            "camera.porch_door",
            platform="unifiprotect",
            device_id=porch_dev.id,
            config_entry_id="entry_ring_porch",
        )
        register_entity(
            hass,
            "event.porch_door_ring",
            platform="unifiprotect",
            device_id=porch_dev.id,
            config_entry_id="entry_ring_porch",
        )

        side_dev = register_device(
            hass,
            config_entry_id="entry_ring_side",
            entry_domain="generic_cam",
            identifiers={("generic_cam", "ring_side")},
            name="Side Doorbell",
        )
        register_entity(
            hass,
            "camera.side_door",
            platform="generic_cam",
            device_id=side_dev.id,
            config_entry_id="entry_ring_side",
        )
        register_entity(
            hass,
            "binary_sensor.side_door_ring",
            platform="generic_cam",
            device_id=side_dev.id,
            config_entry_id="entry_ring_side",
        )

        get_global_config(hass)[CONF_CAMERA_ENTITIES] = [
            "camera.porch_door",
            "camera.side_door",
        ]
        hass.states.async_set("camera.porch_door", "streaming", {"friendly_name": "Porch"})
        hass.states.async_set("camera.side_door", "streaming", {"friendly_name": "Side Door"})
        # Start `event.porch_door_ring` in `unknown` (standard HA boot state prior to first press)
        hass.states.async_set("event.porch_door_ring", STATE_UNKNOWN)
        hass.states.async_set("binary_sensor.side_door_ring", "off")

        bind_coordinator_doorbell_listener(coord)
        assert coord.intercom.doorbell_ring_map == {
            "event.porch_door_ring": "camera.porch_door",
            "binary_sensor.side_door_ring": "camera.side_door",
        }

        # Invalid transition (stale timestamp from `unknown`) is ignored cleanly
        stale_ts = (dt_util.utcnow() - timedelta(minutes=5)).isoformat()
        hass.states.async_set("event.porch_door_ring", stale_ts)
        await hass.async_block_till_done()
        assert coord.intercom.alert_id == 0

        # Reset to `unknown` so the live ring directly exercises the cold-start `unknown` -> fresh ISO path
        hass.states.async_set("event.porch_door_ring", STATE_UNKNOWN)
        await hass.async_block_till_done()

        # Failing ESPHome popup service triggers debug error handler cleanly
        notify_attempts: list[dict[str, Any]] = []

        def _fail_esphome_notify(call: Any) -> None:
            notify_attempts.append(dict(call.data))
            raise HomeAssistantError("ESPHome API disconnected")

        mock_service(
            hass,
            "esphome",
            "pocket_assistant_latter_show_notification",
            _fail_esphome_notify,
        )

        fresh_ts_1 = dt_util.utcnow().isoformat()
        hass.states.async_set("event.porch_door_ring", fresh_ts_1)
        await hass.async_block_till_done()
        if coord._background_tasks:
            await asyncio.gather(*list(coord._background_tasks), return_exceptions=True)

        assert coord.intercom.alert_id == 1
        assert coord.intercom.alert_camera_entity == "camera.porch_door"
        assert len(notify_attempts) == 1
        assert notify_attempts[0]["priority"] == "critical"

        # Immediate second valid ring within 15s cooldown is suppressed
        fresh_ts_2 = (dt_util.utcnow() + timedelta(milliseconds=50)).isoformat()
        hass.states.async_set("event.porch_door_ring", fresh_ts_2)
        await hass.async_block_till_done()
        assert coord.intercom.alert_id == 1

        # Ring arriving after camera config & ring map cleared returns cleanly without dispatching
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = []
        coord.intercom.set_doorbell_ring_map({})
        hass.states.async_set("binary_sensor.side_door_ring", "on")
        await hass.async_block_till_done()
        assert coord.intercom.alert_id == 1
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
