"""Tests for camera capabilities, doorbell ring/speaker orchestration, and Two-Way Intercom CallHub/WS/TX."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import io
import json
from pathlib import Path
import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

from homeassistant.components import camera as ha_camera, ffmpeg as ha_ffmpeg
from homeassistant.components.climate import ClimateEntityFeature
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.const import (
    EVENT_HOMEASSISTANT_STOP,
    STATE_IDLE,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import Event, HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from PIL import Image
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.latter import doorbell as doorbell_mod, remotes as remotes_mod
from custom_components.latter.areas.actions import async_execute_area_action
from custom_components.latter.backup import DEVICE_CONFIG_EXPORT_KEYS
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
from custom_components.latter.cameras.transcode import format_mjpeg_chunk
from custom_components.latter.const import (
    CONF_CAMERA_CAROUSEL_ENTITIES,
    CONF_CAMERA_ENTITIES,
    CONF_CAMERA_PINNED_ENTITY,
    CONF_CAMERA_VISIBLE_ENTITIES,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_SLUG,
    CONF_DO_NOT_DISTURB,
    CONF_ESPHOME_DEVICE_ID,
    DOMAIN,
    STUDIO_REV,
    SUBENTRY_DEVICE,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.diagnostics import async_get_config_entry_diagnostics
from custom_components.latter.doorbell import (
    _is_valid_ring_transition,
    async_schedule_door_speaker_restore,
    async_speak_to_doorbell_speaker,
    bind_coordinator_doorbell_listener,
    get_door_speaker_volume_lease,
    resolve_doorbell_ring_entities,
    resolve_doorbell_targets,
)
from custom_components.latter.groups.device_groups import (
    GROUP_INTERFACE_NON_PREF_KEYS,
    default_group_baseline_config,
    resolve_behavior_key_value,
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
from custom_components.latter.intercom.call_hub import (
    MAX_CALL_DURATION_S,
    MAX_CONCURRENT_CALLS,
    RING_TIMEOUT_S,
    CallHub,
    _coord_area_info,
    async_shutdown_call_hubs,
)
from custom_components.latter.intercom.doorbell_bridge import (
    _camera_supports_native_two_way,
    _detect_go2rtc_base_url,
    build_doorbell_rx_ffmpeg_cmd,
    build_noise_reduction_filter,
)
from custom_components.latter.intercom.session import (
    INTERCOM_FLAG_AEC_ON,
    INTERCOM_FLAG_TALKING,
    INTERCOM_FRAME_PCM_BYTES,
    INTERCOM_FRAME_TOTAL_BYTES,
    INTERCOM_SILENCE_PCM,
    CallParticipant,
    CallSession,
    build_streaming_wav_header,
    pack_audio_frame,
    queue_put_drop_oldest,
    unpack_audio_frame,
)
from custom_components.latter.protocol_specs import NAVIGATE_ROUTES
from custom_components.latter.services.rpc_dispatcher import async_dispatch_bound_rpc
from custom_components.latter.services.rpc_slots import (
    async_execute_calendar_create_event,
    async_execute_intercom_broadcast,
)
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.domains.devices import _cmd_save_device_config
from custom_components.latter.studio.domains.system import (
    _cmd_save_system_config,
    build_studio_state_payload,
)
from custom_components.latter.studio.settings_cleaners import SettingsScopeError
from custom_components.latter.wallpapers.models import MAX_LIBRARY_PHOTOS
from tests.helpers import (
    ensure_area,
    get_service_calls,
    install_camera_mocks,
    make_jpeg_bytes,
    make_subentry,
    mock_service,
    register_device,
    register_entity,
)
from tests.helpers.http_and_media import (
    CapturingStreamResponse,
    FakeFfmpegSubproc,
    StubIntercomWs,
    extract_url_sig,
    idle_doorbell_rx_loop,
    make_baseline_420_jpeg,
    make_mock_request,
    mint_camera_preview_url,
    no_mjpeg_stream,
)


def _seed_camera_device(
    hass: Any,
    *,
    entry_id: str,
    domain: str = "unifiprotect",
    dev_slug: str,
    name: str,
    camera_entity: str,
    speaker_entity: str | None = None,
    ring_entities: tuple[str, ...] = (),
    area_id: str | None = None,
    cam_state: str = "streaming",
    cam_attrs: dict[str, Any] | None = None,
) -> Any:
    """Register a camera device along with optional sibling speaker and ring entities."""
    dev = register_device(
        hass,
        config_entry_id=entry_id,
        entry_domain=domain,
        identifiers={(domain, dev_slug)},
        name=name,
        area_id=area_id,
    )
    register_entity(
        hass,
        camera_entity,
        platform=domain,
        device_id=dev.id,
        config_entry_id=entry_id,
    )
    if speaker_entity:
        register_entity(
            hass,
            speaker_entity,
            platform=domain,
            device_id=dev.id,
            config_entry_id=entry_id,
        )
    for ring_ent in ring_entities:
        register_entity(
            hass,
            ring_ent,
            platform=domain,
            device_id=dev.id,
            config_entry_id=entry_id,
        )
    hass.states.async_set(
        camera_entity,
        cam_state,
        cam_attrs if cam_attrs is not None else {"friendly_name": name, "supported_features": 2},
    )
    return dev


def _add_intercom_device_subentry(
    hass: Any,
    entry: Any,
    make_esphome_device: Any,
    *,
    sub_id: str,
    slug: str,
    mac: str,
    title: str,
    stationary: int = 1,
) -> None:
    """Create an ESPHome device and attach it as a `SUBENTRY_DEVICE` on `entry`."""
    dev, norm_mac = make_esphome_device(hass, slug=slug, mac=mac, name=title, stationary=stationary)
    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            subentry_id=sub_id,
            subentry_type=SUBENTRY_DEVICE,
            title=title,
            unique_id=norm_mac,
            data={
                CONF_ESPHOME_DEVICE_ID: dev.id,
                "mac": norm_mac,
                CONF_DEVICE_SLUG: slug,
            },
        ),
    )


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
        {"entity_id": entity_id, "old_state": old_state, "new_state": new_state},
    )


# ---------------------------------------------------------------------------
# Camera capabilities, Studio video caps, pinned cameras, and doorbell flows
# ---------------------------------------------------------------------------


async def test_resolve_camera_capabilities_and_singleton_lifecycle(
    hass: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`resolve_camera_capabilities` computes accurate bitmask + Studio metadata, and singleton shuts down cleanly."""
    _seed_camera_device(
        hass,
        entry_id="unifi_entry",
        dev_slug="doorbell_1",
        name="Front Doorbell",
        camera_entity="camera.front_door",
        speaker_entity="media_player.front_door_speaker",
        area_id="entryway",
        cam_attrs={"friendly_name": "Front Door", "supported_features": 2},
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
    install_camera_mocks(monkeypatch, streams={"camera.front_door": "rtsp://10.0.0.5/door"})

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
    assert not any(caps_regular[k] for k in ("show_listen", "show_talk", "show_reply"))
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
    assert caps_custom["caps"] == (CAMERA_CAP_HAS_AUDIO | CAMERA_CAP_SHOW_REPLY | CAMERA_CAP_SHOW_UNLOCK)

    for eid, expected_kind in (
        ("camera.mjpeg_cam", "mjpeg"),
        ("camera.snap_cam", "snapshot"),
    ):
        resolved = resolve_camera_capabilities(hass, eid)
        assert resolved["stream_kind"] == expected_kind
        assert resolved["caps"] == 0

    hub = get_camera_stream_hub(hass)
    assert hub is get_camera_stream_hub(hass)
    await async_shutdown_camera_stream_hub(hass)
    assert get_camera_stream_hub(hass) is not hub
    await async_shutdown_camera_stream_hub(hass)


async def test_stage2_manifest_video_caps_studio_and_http_streaming(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End-to-end Stage 2 test: P4 video manifest, Studio payload/commands, cameras_catalog, and HTTP stream/grid."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        assert coord.supports_hw_jpeg is False
        assert coord.video_max_fps == 5
        assert coord.video_grid_fps == 2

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
        assert coord.cfg.visible_camera_entities == [
            "camera.front_door",
            "camera.backyard",
        ]
        assert coord.cfg.carousel_camera_entities == ["camera.front_door"]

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

        payload = build_studio_state_payload(hass, coord, include_catalog=True)
        assert payload["capabilities"]["hw_jpeg"] is True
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

        coord.intercom.async_dispatch_notification(
            title="Doorbell Ringing",
            message="Visitor at Front Door",
            priority="critical",
            duration=20,
            chime=True,
            camera_entity="camera.front_door",
        )
        assert coord.intercom.alert_camera_entity == "camera.front_door"
        coord.domain_cache.invalidate("cameras_catalog", "intercom_call")

        _cam_st, cam_attrs = coord.domain_cache.get_cameras_catalog_payload()
        cam_d = json.loads(cam_attrs["frames"][0])["d"]
        assert "/api/latter/camera_stream/" in cam_d["camera_stream_url"]
        assert {"id": "camera.front_door", "n": "Front Door", "a": "", "c": 8} in cam_d["cameras_summary"]
        assert {"id": "camera.backyard", "n": "Backyard", "a": "", "c": 0} in cam_d["cameras_summary"]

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
        coord.domain_cache.invalidate("cameras_catalog")
        cam_d2 = json.loads(coord.domain_cache.get_cameras_catalog_payload()[1]["frames"][0])["d"]
        assert {
            "id": "camera.front_door",
            "n": "Porch",
            "a": "",
            "c": 57,
            "u": "lock.front_door",
        } in cam_d2["cameras_summary"]

        # Stream 1 chunk from LatterCameraStreamView & LatterCameraGridView via CapturingStreamResponse
        async def _one_chunk_single(*_a: Any, **_kw: Any) -> Any:
            yield format_mjpeg_chunk(make_baseline_420_jpeg(464, 256))

        async def _one_chunk_grid(*_a: Any, **_kw: Any) -> Any:
            yield format_mjpeg_chunk(make_baseline_420_jpeg(800, 480))

        hub = get_camera_stream_hub(hass)
        monkeypatch.setattr(hub, "async_iter_mjpeg_chunks", _one_chunk_single)
        monkeypatch.setattr(hub, "async_iter_grid_mjpeg_chunks", _one_chunk_grid)
        monkeypatch.setattr(http_mod.web, "StreamResponse", CapturingStreamResponse)

        stream_sig = extract_url_sig(cam_d["camera_stream_url"])
        s_resp = await LatterCameraStreamView(hass).get(
            make_mock_request(
                f"/api/latter/camera_stream/{coord.device_slug}?entity_id=camera.front_door&w=800&h=480&fps=15&fit=contain&sig={stream_sig}"
            ),
            coord.device_slug,
        )
        assert s_resp.status == 200
        assert b"--latterframe\r\n" in s_resp.body
        assert b"Content-Length: " in s_resp.body

        grid_sig = extract_url_sig(cam_d["camera_grid_url"])
        g_resp = await LatterCameraGridView(hass).get(
            make_mock_request(
                f"/api/latter/camera_grid/{coord.device_slug}?cameras=camera.front_door,camera.backyard&w=800&h=480&fps=8&sig={grid_sig}"
            ),
            coord.device_slug,
        )
        assert g_resp.status == 200
        assert b"--latterframe\r\n" in g_resp.body
        assert b"Content-Length: " in g_resp.body

        # Allowlist-signed camera_snapshot_url works for camera #2, blocks hidden camera (403), and active alert snapshot works
        snap_view = LatterCameraSnapshotView(hass)
        snap_qs = {k: v[0] for k, v in parse_qs(urlsplit(cam_attrs["camera_snapshot_url"]).query).items()}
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
        coord.domain_cache.invalidate("cameras_catalog")
        new_snap_qs = {
            k: v[0]
            for k, v in parse_qs(
                urlsplit(coord.domain_cache.get_cameras_catalog_payload()[1]["camera_snapshot_url"]).query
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

        coord.intercom.async_dispatch_notification(
            title="Doorbell Ringing",
            message="Visitor at Backyard",
            priority="critical",
            duration=20,
            chime=True,
            camera_entity="camera.backyard",
        )
        r_alert = await snap_view.get(make_mock_request(coord.intercom.alert_camera_url), coord.device_slug)
        assert r_alert.status == 200
        assert r_alert.body.startswith(b"\xff\xd8")

        assert {d["subentry_id"]: d for d in payload["system_devices"]}[coord.subentry_id]["hw_jpeg"] is True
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
        assert {d["subentry_id"]: d for d in s3_payload["system_devices"]}[coord.subentry_id][
            "hw_jpeg"
        ] is False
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
    assert "cameras:pinned" in NAVIGATE_ROUTES
    assert CONF_CAMERA_PINNED_ENTITY in GROUP_INTERFACE_NON_PREF_KEYS
    assert CONF_CAMERA_PINNED_ENTITY in DEVICE_CONFIG_EXPORT_KEYS
    assert default_group_baseline_config(include_interface=True)[CONF_CAMERA_PINNED_ENTITY] == ""
    assert (
        resolve_behavior_key_value({CONF_CAMERA_PINNED_ENTITY: "camera.nursery"}, CONF_CAMERA_PINNED_ENTITY)
        == "camera.nursery"
    )
    assert (
        resolve_behavior_key_value({CONF_CAMERA_PINNED_ENTITY: "light.bad"}, CONF_CAMERA_PINNED_ENTITY) == ""
    )

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        _seed_camera_device(
            hass,
            entry_id="cam_entry",
            dev_slug="front_db",
            name="Front Doorbell",
            camera_entity="camera.front_door",
            ring_entities=("binary_sensor.front_door_ring",),
            cam_attrs={"friendly_name": "Front Raw", "supported_features": 2},
        )
        _seed_camera_device(
            hass,
            entry_id="cam_entry",
            dev_slug="back_db",
            name="Back Doorbell",
            camera_entity="camera.back_door",
            ring_entities=("binary_sensor.back_door_ring",),
            cam_attrs={"friendly_name": "Back Raw", "supported_features": 2},
        )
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

        await _cmd_save_system_config(
            hass,
            None,
            {
                "config": {
                    CONF_CAMERA_ENTITIES: ["camera.front_door", "camera.back_door"],
                    "camera_configs": {"camera.front_door": {"label": "Front Porch"}},
                },
                "studio_rev": STUDIO_REV,
            },
            get_global_config(hass),
            {},
        )
        global_cfg = get_global_config(hass)

        for bad_val, err_cls in (
            ("light.kitchen", SettingsScopeError),
            ("camera.unknown", StudioCommandError),
        ):
            with pytest.raises(err_cls):
                await _cmd_save_device_config(
                    hass,
                    coord,
                    {
                        "config": {CONF_CAMERA_PINNED_ENTITY: bad_val},
                        "studio_rev": STUDIO_REV,
                    },
                    global_cfg,
                    {},
                )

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

        caps_pinned = resolve_camera_capabilities(
            hass, "camera.front_door", pinned_entity="camera.front_door"
        )
        assert caps_pinned["pinned"] is True
        assert (caps_pinned["caps"] & CAMERA_CAP_PINNED) == CAMERA_CAP_PINNED

        coord.domain_cache.invalidate("cameras_catalog")
        _, attrs = coord.domain_cache.get_cameras_catalog_payload()
        cam_rows = json.loads(attrs["frames"][0])["d"]["cameras_summary"]
        assert len(cam_rows) == 1
        assert cam_rows[0]["id"] == "camera.front_door"
        assert cam_rows[0]["n"] == "Front Porch"
        assert (int(cam_rows[0]["c"]) & CAMERA_CAP_PINNED) == CAMERA_CAP_PINNED

        bind_coordinator_doorbell_listener(coord)
        assert "binary_sensor.front_door_ring" in coord.intercom.doorbell_ring_map
        assert "binary_sensor.back_door_ring" not in coord.intercom.doorbell_ring_map

        prev_alert_id = coord.intercom.alert_id
        hass.states.async_set("binary_sensor.back_door_ring", "on")
        await hass.async_block_till_done()
        assert coord.intercom.alert_id == prev_alert_id

        hass.states.async_set("binary_sensor.front_door_ring", "on")
        await hass.async_block_till_done()
        assert coord.intercom.alert_id == prev_alert_id + 1
        assert coord.intercom.alert_message == "Visitor at Front Porch"
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_doorbell_listen_rollback_remotes_power_and_calendar_iso(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Doorbell rollback, Studio error propagation, remote power fallback, ISO calendar, and unload."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    call_hub = get_call_hub(hass)
    res_empty = await call_hub.async_start_doorbell_call(coord, listen_only=True)
    assert res_empty["status"] == "unavailable"
    assert call_hub.build_device_call_view(coord).state == "idle"

    with (
        patch.object(
            doorbell_mod,
            "async_announce_on_targets",
            AsyncMock(side_effect=HomeAssistantError("tts broken")),
        ),
        pytest.raises(HomeAssistantError),
    ):
        await doorbell_mod.async_speak_to_doorbell_speaker(hass, "media_player.door", "Hello", reraise=True)

    hass.states.async_set(
        "media_player.apple_tv",
        "idle",
        {"supported_features": int(MediaPlayerEntityFeature.PAUSE | MediaPlayerEntityFeature.PLAY)},
    )
    hass.states.async_set("remote.apple_tv", "on")
    assert (
        remotes_mod._select_power_toggle_target(hass, "media_player.apple_tv", "remote.apple_tv")
        == "remote.apple_tv"
    )

    climate_calls: list[str] = []
    mock_service(hass, "climate", "turn_off", lambda _c: climate_calls.append("turn_off"))
    hass.states.async_set(
        "climate.living",
        "heat",
        {
            "supported_features": int(ClimateEntityFeature.TURN_OFF),
            "hvac_modes": ["off", "heat"],
        },
    )
    await async_execute_area_action(hass, "climate.living", "toggle")
    await hass.async_block_till_done()
    assert climate_calls == ["turn_off"]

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
    assert seen_urls
    assert seen_urls[0].startswith(("http://", "https://"))
    assert seen_urls[0].endswith("/api/latter/sounds/chime.wav")

    assert MAX_LIBRARY_PHOTOS == 500
    assert await hass.config_entries.async_unload(entry.entry_id) is True
    assert hass.services.has_service(DOMAIN, "notify") is True
    assert Path(hass.config.path(".storage")).parent.exists()


async def test_cameras_stop_shutdown_doorbell_chime_and_auth(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover HA STOP shutdown, doorbell RPC/stateless reply/bedtime chime, LAN/auth checks, and F10 grid snapshot."""
    install_camera_mocks(
        monkeypatch,
        images={
            "camera.front_door": make_jpeg_bytes(320, 240),
            "camera.secret_cam": make_jpeg_bytes(320, 240),
        },
        streams={"camera.front_door": "rtsp://10.0.0.10/front"},
    )
    monkeypatch.setattr(ha_camera, "async_get_mjpeg_stream", no_mjpeg_stream)

    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        global_cfg = get_global_config(hass)
        global_cfg[CONF_CAMERA_ENTITIES] = ["camera.front_door"]
        hass.states.async_set("camera.front_door", "idle", {"friendly_name": "Front Door"})
        hass.states.async_set("camera.secret_cam", "idle", {"friendly_name": "Secret"})

        # Non-LAN remote rejected on LatterArtworkTranscoderView and device LatterCameraSnapshotView
        r_art_wan = await LatterArtworkTranscoderView(hass).get(
            make_mock_request(
                f"/api/latter/art/{coord.device_slug}?entity_id=media_player.x&sig=abc",
                remote="8.8.8.8",
            ),
            coord.device_slug,
        )
        assert r_art_wan.status == 403

        snap_view = LatterCameraSnapshotView(hass)
        front_snap_url = mint_camera_preview_url(
            coord,
            "camera.front_door",
            target_device=coord.device_slug,
            width=320,
            height=240,
            shape=coord.display_shape,
        )
        r_snap_wan = await snap_view.get(
            make_mock_request(front_snap_url, remote="8.8.8.8"),
            coord.device_slug,
        )
        assert r_snap_wan.status == 403

        # Device snapshot enforces _allowed_camera_entities_for_device (404 on valid single sig for unlisted camera,
        # 403 when forged/mismatched signature is supplied)
        secret_snap_url = mint_camera_preview_url(
            coord,
            "camera.secret_cam",
            target_device=coord.device_slug,
            width=320,
            height=240,
            shape=coord.display_shape,
        )
        r_snap_unlisted = await snap_view.get(
            make_mock_request(secret_snap_url, remote="127.0.0.1"),
            coord.device_slug,
        )
        assert r_snap_unlisted.status == 404

        r_snap_badsig = await snap_view.get(
            make_mock_request(
                mint_camera_preview_url(
                    coord,
                    "camera.secret_cam",
                    target_device=coord.device_slug,
                    width=320,
                    height=240,
                    shape=coord.display_shape,
                    sig_override="bad.sig",
                ),
                remote="127.0.0.1",
            ),
            coord.device_slug,
        )
        assert r_snap_badsig.status == 403

        # F10: LatterCameraGridView ?single_frame=1 returns a single image/jpeg baseline 2x2 frame
        grid_sig = extract_url_sig(coord.transport.build_camera_grid_url())
        r_grid_snap = await LatterCameraGridView(hass).get(
            make_mock_request(
                f"/api/latter/camera_grid/{coord.device_slug}?cameras=camera.front_door&w=480&h=288&single_frame=1&sig={grid_sig}"
            ),
            coord.device_slug,
        )
        assert r_grid_snap.status == 200
        assert r_grid_snap.content_type == "image/jpeg"
        with Image.open(io.BytesIO(r_grid_snap.body)) as grid_im:
            assert grid_im.size == (464, 288)
            assert grid_im.info.get("progressive", 0) == 0

        # CallHub doorbell lifecycle + RPC allowlist + stateless quick reply
        call_hub = get_call_hub(hass)
        with (
            patch(
                "custom_components.latter.intercom.doorbell_bridge.async_resolve_ffmpeg_binary",
                return_value="/usr/bin/ffmpeg",
            ),
            patch(
                "custom_components.latter.intercom.doorbell_bridge.DoorbellBridge._async_rx_loop",
                new=idle_doorbell_rx_loop,
            ),
        ):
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

            res_hangup = await async_dispatch_bound_rpc(hass, coord, "intercom_call", {"action": "hangup"})
            assert res_hangup["status"] == "ended"
            assert call_hub.build_device_call_view(coord).state == "idle"

        calls = get_service_calls(hass)
        calls.clear()
        hass.states.async_set("tts.piper", "idle")
        hass.states.async_set("media_player.front_door_speaker", "idle", {"volume_level": 0.1})
        prev_vol = await async_speak_to_doorbell_speaker(
            hass, "media_player.front_door_speaker", "Hello there", tts_lead_in=True
        )
        assert prev_vol == pytest.approx(0.1)
        assert call_hub.build_device_call_view(coord).state == "idle"
        assert any(c.domain == "media_player" and c.service == "volume_set" for c in calls)
        assert any(c.domain == "tts" and c.service == "speak" for c in calls)

        # Bedtime breakthrough chime_flag depends on do_not_disturb, not bedtime_active
        _seed_camera_device(
            hass,
            entry_id=entry.entry_id,
            domain="demo",
            dev_slug="side_db_w6",
            name="Side Doorbell",
            camera_entity="camera.side_door",
            ring_entities=("binary_sensor.side_door_doorbell",),
            cam_state="idle",
            cam_attrs={"friendly_name": "Side Door"},
        )
        global_cfg[CONF_CAMERA_ENTITIES] = ["camera.front_door", "camera.side_door"]
        hass.states.async_set("binary_sensor.side_door_doorbell", "off")
        coord.prefs.update_device_config(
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

        hub_instance = get_camera_stream_hub(hass)
        hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
        await hass.async_block_till_done()
        assert get_domain_data(hass).camera_hub is None
        assert hub_instance is not None
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_doorbell_targets_ring_discovery_and_transition_validation(
    hass: Any,
) -> None:
    """Cover target override resolution, ring `event` preference, and ring transition guards."""
    assert resolve_doorbell_targets(hass, None)["camera_entity"] == ""
    assert resolve_doorbell_targets(hass, "")["friendly_name"] == "Camera"

    porch_dev = _seed_camera_device(
        hass,
        entry_id="entry_porch",
        domain="generic_cam",
        dev_slug="porch_1",
        name="Porch Doorbell",
        camera_entity="camera.porch_cam",
        speaker_entity="media_player.porch_sibling_spk",
        ring_entities=(
            "event.porch_doorbell_ring",
            "binary_sensor.porch_doorbell_ring",
            "binary_sensor.porch_motion",
        ),
        area_id="entryway",
        cam_attrs={"friendly_name": "Porch Cam"},
    )
    register_entity(
        hass,
        "media_player.unifi_override_spk",
        platform="unifiprotect",
        config_entry_id="entry_unifi_override",
    )
    register_entity(
        hass,
        "event.porch_visitor_disabled",
        platform="generic_cam",
        device_id=porch_dev.id,
        config_entry_id="entry_porch",
        disabled_by=er.RegistryEntryDisabler.USER,
    )

    override_info = resolve_doorbell_targets(
        hass,
        "camera.porch_cam",
        volume_overrides={"camera.porch_cam": "  media_player.unifi_override_spk  "},
    )
    assert override_info["door_speaker"] == "media_player.unifi_override_spk"
    assert override_info["tts_lead_in"] is True
    assert override_info["area_id"] == "entryway"

    fallback_info = resolve_doorbell_targets(
        hass,
        "camera.porch_cam",
        volume_overrides={"camera.porch_cam": "number.not_a_speaker"},
    )
    assert fallback_info["door_speaker"] == "media_player.porch_sibling_spk"
    assert fallback_info["tts_lead_in"] is False

    _seed_camera_device(
        hass,
        entry_id="entry_gate",
        domain="generic_cam",
        dev_slug="gate_1",
        name="Gate Cam",
        camera_entity="camera.gate_cam",
        ring_entities=("binary_sensor.gate_visitor",),
    )

    assert resolve_doorbell_ring_entities(hass, []) == {}
    assert resolve_doorbell_ring_entities(
        hass,
        [
            "",
            "sensor.not_a_camera",
            "camera.unregistered_cam",
            "camera.porch_cam",
            "camera.gate_cam",
        ],
    ) == {
        "event.porch_doorbell_ring": "camera.porch_cam",
        "binary_sensor.gate_visitor": "camera.gate_cam",
    }

    now_utc = dt_util.utcnow()
    old_ts = (now_utc - timedelta(seconds=120)).isoformat()
    stale_ts = (now_utc - timedelta(seconds=60)).isoformat()
    fresh_ts = now_utc.isoformat()
    for ent_id, old_v, new_v, expected in (
        (None, "off", "on", None),
        ("binary_sensor.ring", None, "on", None),
        ("binary_sensor.ring", "off", None, None),
        ("binary_sensor.ring", STATE_UNAVAILABLE, "on", None),
        ("binary_sensor.ring", STATE_UNKNOWN, "on", None),
        ("binary_sensor.ring", "on", "off", None),
        ("binary_sensor.ring", "on", STATE_UNAVAILABLE, None),
        ("binary_sensor.ring", "on", "on", None),
        ("binary_sensor.ring", "idle", "ringing", None),
        ("binary_sensor.ring", "off", "on", "binary_sensor.ring"),
        ("event.ring", old_ts, "not-a-dt", None),
        ("event.ring", old_ts, stale_ts, None),
        ("event.ring", old_ts, fresh_ts, "event.ring"),
        ("event.ring", STATE_UNKNOWN, fresh_ts, "event.ring"),
        ("event.ring", None, fresh_ts, "event.ring"),
        ("event.ring", STATE_UNAVAILABLE, fresh_ts, "event.ring"),
        ("event.ring", STATE_UNAVAILABLE, stale_ts, None),
        ("event.ring", STATE_UNKNOWN, stale_ts, None),
        ("event.ring", fresh_ts, fresh_ts, None),
    ):
        assert _is_valid_ring_transition(_make_state_event(ent_id, old_v, new_v)) == expected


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

    tok_missing, orig_missing = await lease_mgr.async_acquire("media_player.missing_door")
    assert orig_missing is None
    await lease_mgr.async_release("media_player.missing_door", tok_missing)

    for raw_vol in (None, True, "bad_float", float("nan"), 0.50):
        attrs = {} if raw_vol is None else {"volume_level": raw_vol}
        hass.states.async_set("media_player.door_spk", "idle", attrs)
        tok, orig = await lease_mgr.async_acquire("media_player.door_spk")
        assert orig is None
        await lease_mgr.async_release("media_player.door_spk", tok)
    assert vol_calls == []

    hass.states.async_set("media_player.door_spk", "idle", {"volume_level": 0.10})
    tok1, orig1 = await lease_mgr.async_acquire("media_player.door_spk")
    assert orig1 == pytest.approx(0.10)
    assert vol_calls == [{"entity_id": "media_player.door_spk", "volume_level": 0.80}]
    await lease_mgr.async_release("media_player.door_spk", tok1)
    await hass.async_block_till_done()
    assert vol_calls[-1] == {
        "entity_id": "media_player.door_spk",
        "volume_level": pytest.approx(0.10),
    }

    def _fail_vol(_call: Any) -> None:
        raise HomeAssistantError("Door speaker offline")

    mock_service(hass, "media_player", "volume_set", _fail_vol)
    tok_err, orig_err = await lease_mgr.async_acquire("media_player.door_spk")
    assert orig_err is None
    await lease_mgr.async_release("media_player.door_spk", tok_err)


async def test_doorbell_intercom_talk_reply_restore_and_task_fallbacks(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cover CallHub doorbell camera index/listen/upgrade and quick-reply volume boost/restore."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        call_hub = get_call_hub(hass)
        _seed_camera_device(
            hass,
            entry_id="entry_unifi_db",
            dev_slug="front_db",
            name="Front Doorbell",
            camera_entity="camera.front_door",
            speaker_entity="media_player.front_door_spk",
            area_id="entryway",
            cam_attrs={"friendly_name": "Front Door"},
        )
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = [
            "camera.front_door",
            "camera.side_gate",
        ]
        hass.states.async_set("camera.side_gate", "idle", {"friendly_name": "Side Gate"})
        hass.states.async_set(
            "media_player.front_door_spk",
            "idle",
            {"friendly_name": "Front Door Speaker", "volume_level": 0.12},
        )
        hass.states.async_set("tts.piper", "unknown", {})

        with pytest.raises(ServiceValidationError) as exc_cam:
            await call_hub.async_start_doorbell_call(
                coord, camera_entity="camera.hidden_cam", listen_only=True
            )
        assert exc_cam.value.translation_domain == DOMAIN
        assert exc_cam.value.translation_key == "not_supported"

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
                new=idle_doorbell_rx_loop,
            ),
        ):
            info_idx = await call_hub.async_start_doorbell_call(
                coord, camera_index=1, listen_only=True, noise_reduction="strong"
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

        vol_calls: list[dict[str, Any]] = []
        tts_calls: list[dict[str, Any]] = []
        mock_service(
            hass,
            "media_player",
            "volume_set",
            lambda call: vol_calls.append(dict(call.data)),
        )
        mock_service(hass, "tts", "speak", lambda call: tts_calls.append(dict(call.data)))

        async def _fast_wait(_h: Any, _spk: str, _max_s: float) -> None:
            return None

        with monkeypatch.context() as mp:
            mp.setattr(doorbell_mod, "_async_wait_door_speaker_done", _fast_wait)
            prev_vol = await async_speak_to_doorbell_speaker(
                hass, "media_player.front_door_spk", "Coming now", tts_lead_in=True
            )
            assert prev_vol == pytest.approx(0.12)
            assert vol_calls == [{"entity_id": "media_player.front_door_spk", "volume_level": 0.80}]
            assert tts_calls[0]["message"] == "... Coming now"
            async_schedule_door_speaker_restore(
                hass, coord, "media_player.front_door_spk", "Coming now", prev_vol
            )
            await hass.async_block_till_done()
            assert {
                "entity_id": "media_player.front_door_spk",
                "volume_level": 0.12,
            } in vol_calls
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_doorbell_ring_listener_ble_tag_cooldown_invalid_and_push_error(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Cover BLE tag early return, invalid transitions, cooldown suppression, cleared map, and push errors."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_ble_tag=True)
    try:
        tag_coord = sys_obj.coordinators["sub_tag"]
        bind_coordinator_doorbell_listener(tag_coord)
        assert tag_coord.intercom.doorbell_ring_map == {}

        _seed_camera_device(
            hass,
            entry_id="entry_ring_porch",
            dev_slug="ring_porch",
            name="Porch Doorbell",
            camera_entity="camera.porch_door",
            ring_entities=("event.porch_door_ring",),
            cam_attrs={"friendly_name": "Porch"},
        )
        _seed_camera_device(
            hass,
            entry_id="entry_ring_side",
            domain="generic_cam",
            dev_slug="ring_side",
            name="Side Doorbell",
            camera_entity="camera.side_door",
            ring_entities=("binary_sensor.side_door_ring",),
            cam_attrs={"friendly_name": "Side Door"},
        )
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = [
            "camera.porch_door",
            "camera.side_door",
        ]
        hass.states.async_set("event.porch_door_ring", STATE_UNKNOWN)
        hass.states.async_set("binary_sensor.side_door_ring", "off")

        bind_coordinator_doorbell_listener(coord)
        assert coord.intercom.doorbell_ring_map == {
            "event.porch_door_ring": "camera.porch_door",
            "binary_sensor.side_door_ring": "camera.side_door",
        }

        hass.states.async_set(
            "event.porch_door_ring",
            (dt_util.utcnow() - timedelta(minutes=5)).isoformat(),
        )
        await hass.async_block_till_done()
        assert coord.intercom.alert_id == 0

        hass.states.async_set("event.porch_door_ring", STATE_UNKNOWN)
        await hass.async_block_till_done()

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

        hass.states.async_set("event.porch_door_ring", dt_util.utcnow().isoformat())
        await hass.async_block_till_done()
        if coord._background_tasks:
            await asyncio.gather(*list(coord._background_tasks), return_exceptions=True)

        assert coord.intercom.alert_id == 1
        assert coord.intercom.alert_camera_entity == "camera.porch_door"
        assert len(notify_attempts) == 1
        assert notify_attempts[0]["priority"] == "critical"

        hass.states.async_set(
            "event.porch_door_ring",
            (dt_util.utcnow() + timedelta(milliseconds=50)).isoformat(),
        )
        await hass.async_block_till_done()
        assert coord.intercom.alert_id == 1

        get_global_config(hass)[CONF_CAMERA_ENTITIES] = []
        coord.intercom.set_doorbell_ring_map({})
        hass.states.async_set("binary_sensor.side_door_ring", "on")
        await hass.async_block_till_done()
        assert coord.intercom.alert_id == 1
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


# ---------------------------------------------------------------------------
# Two-Way Intercom CallHub, DoorbellBridge, WebSocket & WAV TX wire tests
# ---------------------------------------------------------------------------


def test_intercom_session_wire_codec_and_wav_header() -> None:
    """Verify binary PCM16 wire framing, drop-oldest queue, and streaming WAV header."""
    pcm = bytes(range(256)) * 2 + bytes(range(128))
    assert len(pcm) == INTERCOM_FRAME_PCM_BYTES
    pkt = pack_audio_frame(
        pcm,
        seq=42,
        ts_ms=123456,
        flags=INTERCOM_FLAG_TALKING | INTERCOM_FLAG_AEC_ON,
    )
    assert len(pkt) == INTERCOM_FRAME_TOTAL_BYTES
    assert unpack_audio_frame(pkt) == (
        INTERCOM_FLAG_TALKING | INTERCOM_FLAG_AEC_ON,
        42,
        123456,
        pcm,
    )
    for invalid_pkt in (b"\x00" * 16, pkt[:4], pkt[:-1]):
        assert unpack_audio_frame(invalid_pkt) is None

    wav = build_streaming_wav_header()
    assert len(wav) == 44
    assert wav[:4] == b"RIFF"
    assert wav[8:12] == b"WAVE"
    assert wav[36:40] == b"data"

    q: asyncio.Queue[bytes] = asyncio.Queue(maxsize=2)
    for item in (b"a", b"b", b"c"):
        queue_put_drop_oldest(q, item)
    assert q.get_nowait() == b"b"
    assert q.get_nowait() == b"c"


def test_intercom_uplink_validation_and_default_area(
    hass: HomeAssistant,
) -> None:
    """Device-to-Device uplink validates header/TALKING/PTT; _coord_area_info reads default area."""
    pcm = b"\x01\x00" * (INTERCOM_FRAME_PCM_BYTES // 2)
    hub = CallHub(hass)
    part_a = CallParticipant(
        subentry_id="sub_a",
        device_slug="desk_a",
        device_name="Desk A",
        duplex="ptt",
        muted=False,
        talking=False,
        connected=True,
    )
    part_b = CallParticipant(
        subentry_id="sub_b",
        device_slug="desk_b",
        device_name="Desk B",
        duplex="full",
        muted=False,
        talking=True,
        connected=True,
    )
    hub._sessions["c_test1"] = CallSession(
        call_id="c_test1",
        kind="device",
        state="active",
        caller_subentry_id="sub_a",
        target_id="desk_b",
        target_name="Desk B",
        participants={"sub_a": part_a, "sub_b": part_b},
    )

    valid_talking = pack_audio_frame(pcm, seq=1, ts_ms=20, flags=INTERCOM_FLAG_TALKING)
    valid_silent = pack_audio_frame(pcm, seq=2, ts_ms=40, flags=0)

    hub.route_uplink_frame("c_test1", "sub_a", valid_talking)
    assert part_b.rx_queue.empty()

    part_a.talking = True
    hub.route_uplink_frame("c_test1", "sub_a", b"not-a-valid-latter-frame")
    hub.route_uplink_frame("c_test1", "sub_a", valid_silent)
    assert part_b.rx_queue.empty()

    hub.route_uplink_frame("c_test1", "sub_a", valid_talking)
    assert part_b.rx_queue.qsize() == 1

    area = ar.async_get(hass).async_create("Studio")
    coord = SimpleNamespace(
        presence=SimpleNamespace(active_area_id="", configured_default_area=area.id),
        get_opt=lambda k, d="": area.id if k == CONF_DEFAULT_AREA else d,
    )
    assert _coord_area_info(hass, coord) == (area.id, "Studio")


async def test_call_hub_device_area_hunt_group_and_watchdogs(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
) -> None:
    """Verify Device<->Device calls, Area hunt-group first-answer-wins, DND/offline guards, and watchdogs."""
    ensure_area(hass, "Kitchen", area_id="kitchen")
    ensure_area(hass, "Office", area_id="office")

    entry, _sys_obj_init, _coord_init = await setup_latter_hub(hass)
    for sub_id, slug, mac, title, stationary in (
        ("sub_desk", "kitchen_desk", "aa:bb:cc:dd:ee:11", "Kitchen Desk", 1),
        ("sub_remote", "office_remote", "aa:bb:cc:dd:ee:12", "Office Remote", 0),
        ("sub_wrist", "office_wrist", "aa:bb:cc:dd:ee:13", "Office Wrist", 0),
    ):
        _add_intercom_device_subentry(
            hass,
            entry,
            make_esphome_device,
            sub_id=sub_id,
            slug=slug,
            mac=mac,
            title=title,
            stationary=stationary,
        )
    await hass.async_block_till_done()
    sys_obj = entry.runtime_data
    hub = get_call_hub(hass)
    pocket = sys_obj.coordinators["sub_pocket"]
    desk = sys_obj.coordinators["sub_desk"]
    remote = sys_obj.coordinators["sub_remote"]
    wrist = sys_obj.coordinators["sub_wrist"]

    try:
        for c_obj, area_id, w, h, aec in (
            (pocket, "kitchen", 466, 466, 0),
            (desk, "kitchen", 720, 720, 1),
            (remote, "office", 320, 480, 1),
            (wrist, "office", 410, 502, 0),
        ):
            c_obj.presence.active_area_id = area_id
            c_obj.runtime.hello_manifest = {
                "v": 1,
                "proto_rev": 2,
                "w": w,
                "h": h,
                "audio": {"aec": aec},
            }

        peer_ids = {(p["id"], p["k"], p["s"]) for p in hub.build_peers_list(pocket)}
        assert {
            ("kitchen_desk", "d", "r"),
            ("office_remote", "d", "r"),
            ("office", "a", "r"),
        } <= peer_ids

        # 1) DND and offline rejection
        hass.config_entries.async_update_subentry(
            entry,
            entry.subentries["sub_desk"],
            data={**entry.subentries["sub_desk"].data, CONF_DO_NOT_DISTURB: True},
        )
        await hass.async_block_till_done()
        res_dnd = await hub.async_start_device_call(pocket, "kitchen_desk")
        assert res_dnd["status"] == "unavailable"
        assert res_dnd["reason"] == "dnd"

        hass.config_entries.async_update_subentry(
            entry,
            entry.subentries["sub_desk"],
            data={**entry.subentries["sub_desk"].data, CONF_DO_NOT_DISTURB: False},
        )
        await hass.async_block_till_done()
        desk.transport.entered_hibernate = True
        res_off = await hub.async_start_device_call(pocket, "kitchen_desk")
        assert res_off["status"] == "unavailable"
        assert res_off["reason"] == "offline"
        desk.transport.entered_hibernate = False

        # 2) Device <-> Device call: S3 Pocket (PTT) calls P4 Desk (Full-Duplex AEC)
        res_call = await hub.async_start_device_call(pocket, "kitchen_desk", aec_available=False)
        assert res_call["status"] == "ringing"
        cid = str(res_call["call_id"])
        assert hub.build_device_call_view(pocket).state == "ringing_out"
        assert hub.build_device_call_view(desk).state == "ringing_in"
        assert hub.build_device_call_view(pocket).duplex == "ptt"
        assert hub.build_device_call_view(desk).duplex == "full"
        assert hub.build_device_call_view(pocket).ws_url == ""

        assert (await hub.async_start_device_call(remote, "kitchen_desk"))["status"] == "busy"

        res_ans = await hub.async_answer_call(desk, cid, aec_available=True)
        assert res_ans["status"] == "active"
        v_p = hub.build_device_call_view(pocket)
        v_d = hub.build_device_call_view(desk)
        assert v_p.state == "active"
        assert "/api/latter/intercom/ws/pocket" in v_p.ws_url
        assert v_d.state == "active"
        assert "/api/latter/intercom/ws/kitchen_desk" in v_d.ws_url

        diag = await async_get_config_entry_diagnostics(hass, entry)
        assert "sig=" not in json.dumps(diag)
        assert any(c["call_id"] == cid for c in diag.get("active_calls", ()))

        # Mute & PTT controls + wall-clock advance keep signed ws_url byte-identical
        orig_time = time.time
        try:
            time.time = lambda: orig_time() + 25.0  # type: ignore[assignment]
            await hub.async_set_mute(desk, cid, muted=True)
            v_d_muted = hub.build_device_call_view(desk)
            assert v_d_muted.muted is True
            assert v_d_muted.ws_url == v_d.ws_url
            await hub.async_set_ptt(pocket, cid, talking=True)
            v_p_ptt = hub.build_device_call_view(pocket)
            assert v_p_ptt.talking is True
            assert v_p_ptt.ws_url == v_p.ws_url
        finally:
            time.time = orig_time

        await hub.async_hangup_call(pocket, cid)
        assert hub.build_device_call_view(pocket).state == "idle"
        assert hub.build_device_call_view(desk).state == "idle"

        # 3) Area hunt-group call: Pocket calls "office" (rings remote + wrist)
        res_area = await hub.async_start_area_call(pocket, "office", aec_available=False)
        assert res_area["status"] == "ringing"
        assert res_area["ringing_count"] == 2
        area_cid = str(res_area["call_id"])
        assert hub.build_device_call_view(remote).state == "ringing_in"
        assert hub.build_device_call_view(wrist).state == "ringing_in"

        await hub.async_answer_call(remote, area_cid, aec_available=True)
        assert hub.build_device_call_view(remote).state == "active"
        assert hub.build_device_call_view(pocket).state == "active"
        assert hub.build_device_call_view(wrist).state == "idle"

        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=MAX_CALL_DURATION_S + 2))
        await hass.async_block_till_done()
        assert hub.build_device_call_view(pocket).state == "idle"
        assert hub.build_device_call_view(remote).state == "idle"

        # 4) Area call decline: first decline keeps ringing; second decline ends call
        area_cid2 = str((await hub.async_start_area_call(pocket, "office"))["call_id"])
        await hub.async_decline_call(wrist, area_cid2)
        assert hub.build_device_call_view(wrist).state == "idle"
        assert hub.build_device_call_view(remote).state == "ringing_in"
        await hub.async_decline_call(remote, area_cid2)
        assert hub.build_device_call_view(pocket).state == "idle"

        # 5) Ring timeout watchdog + disconnect cleanup
        assert (await hub.async_start_device_call(pocket, "kitchen_desk"))["status"] == "ringing"
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=RING_TIMEOUT_S + 2))
        await hass.async_block_till_done()
        assert hub.build_device_call_view(pocket).state == "idle"

        assert (await hub.async_start_device_call(pocket, "kitchen_desk"))["status"] == "ringing"
        await hub.async_handle_device_disconnect(pocket.subentry_id)
        assert hub.build_device_call_view(desk).state == "idle"
    finally:
        await async_shutdown_call_hubs(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_intercom_real_ws_relay_and_doorbell_tx_wav_wire(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    aiohttp_client: Any,
    socket_enabled: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Exercise real aiohttp WebSocket binary PCM16 relay and live Doorbell TX streaming WAV."""
    _ = socket_enabled
    assert await async_setup_component(hass, "http", {}) is True

    entry, _sys_obj_init, _coord_init = await setup_latter_hub(hass)
    _add_intercom_device_subentry(
        hass,
        entry,
        make_esphome_device,
        sub_id="sub_desk_ws",
        slug="desk_ws",
        mac="aa:bb:cc:dd:ee:22",
        title="Desk WS",
    )
    await hass.async_block_till_done()
    sys_obj = entry.runtime_data
    hub = get_call_hub(hass)
    pocket = sys_obj.coordinators["sub_pocket"]
    desk = sys_obj.coordinators["sub_desk_ws"]

    try:
        client = await aiohttp_client(hass.http.app)

        res = await hub.async_start_device_call(desk, pocket.device_slug, aec_available=True)
        cid = str(res["call_id"])
        await hub.async_answer_call(pocket, cid, aec_available=True)

        v_d = hub.build_device_call_view(desk)
        v_p = hub.build_device_call_view(pocket)
        ws_path_d = f"{urlsplit(v_d.ws_url).path}?{urlsplit(v_d.ws_url).query}"
        ws_path_p = f"{urlsplit(v_p.ws_url).path}?{urlsplit(v_p.ws_url).query}"

        for bad_url, expected_status in (
            (f"/api/latter/intercom/ws/unknown_dev?call_id={cid}&sig=bad", 404),
            (f"/api/latter/intercom/ws/{desk.device_slug}?call_id={cid}&sig=bad", 403),
            ("/api/latter/intercom/tx/no_such_call?sig=bad", 403),
        ):
            async with client.get(bad_url) as resp:
                assert resp.status == expected_status

        pcm_a = b"\x11\x22" * 320
        frame_a = pack_audio_frame(pcm_a, seq=7, ts_ms=100, flags=INTERCOM_FLAG_TALKING)

        async with (
            client.ws_connect(ws_path_d) as ws_d,
            client.ws_connect(ws_path_p) as ws_p,
        ):
            await ws_d.send_bytes(frame_a)
            msg = await asyncio.wait_for(ws_p.receive(), timeout=2.0)
            assert msg.data == frame_a

            await hub.async_set_mute(desk, cid, muted=True)
            await ws_d.send_bytes(frame_a)
            await asyncio.sleep(0.05)
            await hub.async_set_mute(desk, cid, muted=False)

        await hub.async_hangup_call(desk, cid)

        # DoorbellBridge RX FFmpeg + media_player TX streaming WAV over real HTTP
        _seed_camera_device(
            hass,
            entry_id="entry_db_wire",
            dev_slug="db_wire",
            name="Porch Doorbell",
            camera_entity="camera.porch_wire",
            speaker_entity="media_player.porch_wire_spk",
            cam_attrs={"friendly_name": "Porch"},
        )
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.porch_wire"]
        hass.states.async_set("media_player.porch_wire_spk", "idle", {"volume_level": 0.15})

        play_calls: list[dict[str, Any]] = []
        vol_calls: list[dict[str, Any]] = []
        mock_service(
            hass,
            "media_player",
            "play_media",
            lambda c: play_calls.append(dict(c.data)),
        )
        mock_service(hass, "media_player", "media_stop", lambda _c: None)
        mock_service(hass, "media_player", "volume_set", lambda c: vol_calls.append(dict(c.data)))

        async def _fake_stream_url(_h: Any, _eid: str) -> str:
            return "rtsp://10.0.0.10/porch"

        fake_proc = FakeFfmpegSubproc([b"\x33\x44" * 320], stall_after=True)

        async def _spawn_rx(*_cmd: str, **_kw: Any) -> FakeFfmpegSubproc:
            return fake_proc

        with monkeypatch.context() as mp:
            mp.setattr(ha_camera, "async_get_stream_source", _fake_stream_url)
            mp.setattr(
                ha_ffmpeg,
                "get_ffmpeg_manager",
                lambda _h: SimpleNamespace(binary="/usr/bin/ffmpeg"),
            )
            mp.setattr(asyncio, "create_subprocess_exec", _spawn_rx)

            res_db = await hub.async_start_doorbell_call(
                desk,
                camera_entity="camera.porch_wire",
                listen_only=False,
                noise_reduction="strong",
                aec_available=True,
            )
            assert res_db["status"] == "active"
            db_cid = str(res_db["call_id"])
            assert len(play_calls) == 1
            tx_url = str(play_calls[0]["media_content_id"])
            assert f"/api/latter/intercom/tx/{db_cid}" in tx_url
            assert {
                "entity_id": "media_player.porch_wire_spk",
                "volume_level": 0.80,
            } in vol_calls

            async with client.get(f"/api/latter/intercom/tx/{db_cid}?sig=tampered") as r_bad:
                assert r_bad.status == 403

            tx_path = f"{urlsplit(tx_url).path}?{urlsplit(tx_url).query}"
            bridge = hub.get_doorbell_bridge(db_cid)
            assert bridge is not None
            bridge.push_uplink_pcm(pcm_a)
            async with client.get(tx_path) as r_tx:
                assert r_tx.status == 200
                assert r_tx.content_type == "audio/wav"
                hdr = await r_tx.content.readexactly(44)
                assert hdr[:4] == b"RIFF"
                assert hdr[8:12] == b"WAVE"
                assert await r_tx.content.readexactly(INTERCOM_FRAME_PCM_BYTES) == pcm_a

            await hub.async_hangup_call(desk, db_cid)
            assert fake_proc.terminated is True
            assert {
                "entity_id": "media_player.porch_wire_spk",
                "volume_level": 0.15,
            } in vol_calls

        hass.data["go2rtc"] = SimpleNamespace(url="http+unix://%2Frun%2Fgo2rtc.sock")
        assert _detect_go2rtc_base_url(hass) == ("http://localhost", "/run/go2rtc.sock")
        hass.states.async_set("camera.reolink_door", "streaming", {"two_way_audio": True})
        assert _camera_supports_native_two_way(hass, "camera.reolink_door") is True

        cmd_rtsp = build_doorbell_rx_ffmpeg_cmd("/usr/bin/ffmpeg", "rtsp://10.0.0.5/cam", "strong")
        assert "-rtsp_transport" in cmd_rtsp
        assert "s16le" in cmd_rtsp
        cmd_http = build_doorbell_rx_ffmpeg_cmd("/usr/bin/ffmpeg", "http://10.0.0.5/cam", "off")
        assert "-rw_timeout" in cmd_http
        assert "afftdn" not in build_noise_reduction_filter("off")
        assert MAX_CONCURRENT_CALLS == 4
        assert len(INTERCOM_SILENCE_PCM) == INTERCOM_FRAME_PCM_BYTES
    finally:
        await async_shutdown_call_hubs(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_intercom_audit_regressions(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify battery-off incoming call push (C5), rejected RPC idle reset (H8), WS reconnect/grace (H6/M7), and bridge rollback (C1/H7)."""
    entry, _sys_obj_init, _coord_init = await setup_latter_hub(hass)
    _add_intercom_device_subentry(
        hass,
        entry,
        make_esphome_device,
        sub_id="sub_desk_reg",
        slug="desk_reg",
        mac="aa:bb:cc:dd:ee:33",
        title="Desk Reg",
    )
    await hass.async_block_till_done()
    sys_obj = entry.runtime_data
    hub = get_call_hub(hass)
    pocket = sys_obj.coordinators["sub_pocket"]
    desk = sys_obj.coordinators["sub_desk_reg"]

    try:
        # 1) H8: Rejected call_device RPC forces intercom_call rev bump & immediate idle re-push
        pocket.transport.last_pushed_proto["intercom_call"] = "stale_idle"
        rev_before = pocket.transport.packer._domain_revs["intercom_call"]
        res_bad = await hub.async_handle_rpc(
            pocket, {"action": "call_device", "target_id": "nonexistent_slug"}
        )
        await hass.async_block_till_done()
        assert res_bad["status"] == "unavailable"
        assert pocket.transport.last_pushed_proto.get("intercom_call") != "stale_idle"
        assert pocket.transport.packer._domain_revs["intercom_call"] > rev_before

        # 2) C5: Incoming call still pushes intercom_call during battery display-off deferral
        pushed_domains: list[str] = []
        mock_service(
            hass,
            "esphome",
            f"{pocket.device_slug}_latter_push_v1",
            lambda call: pushed_domains.append(str(call.data.get("domain") or "")),
        )
        pocket.runtime.hello_manifest = {
            "v": 1,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
            "w": 466,
            "h": 466,
            "battery": 1,
        }
        pocket.prefs.display_power_state = 2
        assert pocket.prefs.is_battery_display_off_deferral_active() is True
        res_ring = await hub.async_start_device_call(desk, pocket.device_slug)
        assert res_ring["status"] == "ringing"
        cid = str(res_ring["call_id"])
        pushed_domains.clear()
        pocket.transport.last_pushed_proto.pop("intercom_call", None)
        await pocket.transport.async_push_dirty_proto_domains()
        assert "intercom_call" in pushed_domains
        assert "weather_forecast" not in pushed_domains

        # 3) H6 & M7: attach_ws reconnect closes prior WS, swaps rx_queue, and cancels grace timer
        await hub.async_answer_call(pocket, cid)
        ws1 = StubIntercomWs()
        ws2 = StubIntercomWs()
        p1 = hub.attach_ws(cid, pocket.subentry_id, ws1)
        assert p1 is not None
        q1 = p1.rx_queue

        p2 = hub.attach_ws(cid, pocket.subentry_id, ws2)
        assert p2 is not None
        assert p2.rx_queue is not q1
        await hass.async_block_till_done()
        assert ws1.closed is True

        hub.detach_ws(cid, pocket.subentry_id, ws2)
        sess = hub.get_session(cid)
        assert sess is not None
        assert pocket.subentry_id in sess.ws_grace_unsubs
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=5))
        await hass.async_block_till_done()
        assert hub.get_session(cid) is None
        assert hub.build_device_call_view(pocket).state == "idle"

        # 4) C1 / H7: Doorbell bridge start failure rolls back session & releases media budget
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.dead_cam"]
        hass.states.async_set("camera.dead_cam", "idle", {"friendly_name": "Dead Cam"})

        async def _no_stream(_h: Any, _eid: str) -> None:
            return None

        with monkeypatch.context() as mp:
            mp.setattr(ha_camera, "async_get_stream_source", _no_stream)
            res_fail = await hub.async_start_doorbell_call(
                desk, camera_entity="camera.dead_cam", listen_only=True
            )
            assert res_fail["status"] == "unavailable"
            assert res_fail["reason"] == "no_audio_path"
            assert not hub.has_active_call(desk.subentry_id)
            assert hub.active_call_summaries() == []
    finally:
        await async_shutdown_call_hubs(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True
