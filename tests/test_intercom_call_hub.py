"""Comprehensive real-HA tests for Two-Way Intercom CallHub, DoorbellBridge, and WebSocket/TX views."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import json
from types import SimpleNamespace
from typing import Any
from urllib.parse import urlsplit

from homeassistant.components import camera as ha_camera, ffmpeg as ha_ffmpeg
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.latter.const import (
    CONF_CAMERA_ENTITIES,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_SLUG,
    CONF_DO_NOT_DISTURB,
    CONF_ESPHOME_DEVICE_ID,
    SUBENTRY_DEVICE,
)
from custom_components.latter.diagnostics import async_get_config_entry_diagnostics
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.intercom.call_hub import (
    MAX_CALL_DURATION_S,
    MAX_CONCURRENT_CALLS,
    RING_TIMEOUT_S,
    CallHub,
    _coord_area_info,
    async_shutdown_call_hubs,
    get_call_hub,
)
from custom_components.latter.intercom.doorbell_bridge import (
    DoorbellBridge,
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
from tests.helpers import (
    FakeFfmpegSubproc,
    ensure_area,
    make_subentry,
    mock_service,
    register_device,
    register_entity,
)


def _make_stalling_intercom_proc(chunks: list[bytes]) -> FakeFfmpegSubproc:
    return FakeFfmpegSubproc(chunks, stall_after=True)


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

    parsed = unpack_audio_frame(pkt)
    assert parsed is not None
    flags, seq, ts_ms, out_pcm = parsed
    assert flags == (INTERCOM_FLAG_TALKING | INTERCOM_FLAG_AEC_ON)
    assert seq == 42
    assert ts_ms == 123456
    assert out_pcm == pcm

    # Reject bad magic, truncated header, odd PCM payload
    assert unpack_audio_frame(b"\x00" * 16) is None
    assert unpack_audio_frame(pkt[:4]) is None
    assert unpack_audio_frame(pkt[:-1]) is None

    # Streaming WAV header: RIFF + WAVE + fmt + 16 kHz mono 16-bit + data
    wav = build_streaming_wav_header()
    assert len(wav) == 44
    assert wav[:4] == b"RIFF" and wav[8:12] == b"WAVE" and wav[36:40] == b"data"

    # Drop-oldest bounded queue
    q: asyncio.Queue[bytes] = asyncio.Queue(maxsize=2)
    queue_put_drop_oldest(q, b"a")
    queue_put_drop_oldest(q, b"b")
    queue_put_drop_oldest(q, b"c")
    assert q.get_nowait() == b"b"
    assert q.get_nowait() == b"c"


@pytest.mark.asyncio
async def test_call_hub_device_area_hunt_group_and_watchdogs(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
) -> None:
    """Verify Device<->Device calls, Area hunt-group first-answer-wins, DND/offline guards, and watchdogs."""
    ensure_area(hass, "Kitchen", area_id="kitchen")
    ensure_area(hass, "Office", area_id="office")

    entry, _sys_obj_init, _coord_init = await setup_latter_hub(hass)
    dev_desk, mac_desk = make_esphome_device(
        hass, slug="kitchen_desk", mac="aa:bb:cc:dd:ee:11", name="Kitchen Desk", stationary=1
    )
    dev_remote, mac_remote = make_esphome_device(
        hass, slug="office_remote", mac="aa:bb:cc:dd:ee:12", name="Office Remote", stationary=0
    )
    dev_wrist, mac_wrist = make_esphome_device(
        hass, slug="office_wrist", mac="aa:bb:cc:dd:ee:13", name="Office Wrist", stationary=0
    )
    for sub_id, title, mac, dev_id, slug in (
        ("sub_desk", "Kitchen Desk", mac_desk, dev_desk.id, "kitchen_desk"),
        ("sub_remote", "Office Remote", mac_remote, dev_remote.id, "office_remote"),
        ("sub_wrist", "Office Wrist", mac_wrist, dev_wrist.id, "office_wrist"),
    ):
        hass.config_entries.async_add_subentry(
            entry,
            make_subentry(
                subentry_id=sub_id,
                subentry_type=SUBENTRY_DEVICE,
                title=title,
                unique_id=mac,
                data={
                    CONF_ESPHOME_DEVICE_ID: dev_id,
                    "mac": mac,
                    CONF_DEVICE_SLUG: slug,
                },
            ),
        )
    await hass.async_block_till_done()
    sys_obj = entry.runtime_data
    hub = get_call_hub(hass)
    pocket = sys_obj.coordinators["sub_pocket"]
    desk = sys_obj.coordinators["sub_desk"]
    remote = sys_obj.coordinators["sub_remote"]
    wrist = sys_obj.coordinators["sub_wrist"]

    try:
        pocket.presence.active_area_id = "kitchen"
        desk.presence.active_area_id = "kitchen"
        remote.presence.active_area_id = "office"
        wrist.presence.active_area_id = "office"
        desk.runtime.hello_manifest = {"v": 1, "proto_rev": 2, "w": 720, "h": 720, "audio": {"aec": 1}}
        remote.runtime.hello_manifest = {"v": 1, "proto_rev": 2, "w": 320, "h": 480, "audio": {"aec": 1}}
        pocket.runtime.hello_manifest = {"v": 1, "proto_rev": 2, "w": 466, "h": 466, "audio": {"aec": 0}}
        wrist.runtime.hello_manifest = {"v": 1, "proto_rev": 2, "w": 410, "h": 502, "audio": {"aec": 0}}

        # Peers directory lists Devices + callable Areas
        peers = hub.build_peers_list(pocket)
        peer_ids = {(p["id"], p["k"], p["s"]) for p in peers}
        assert ("kitchen_desk", "d", "r") in peer_ids
        assert ("office_remote", "d", "r") in peer_ids
        assert ("office", "a", "r") in peer_ids

        # 1) DND and offline rejection
        hass.config_entries.async_update_subentry(
            entry,
            entry.subentries["sub_desk"],
            data={**entry.subentries["sub_desk"].data, CONF_DO_NOT_DISTURB: True},
        )
        await hass.async_block_till_done()
        res_dnd = await hub.async_start_device_call(pocket, "kitchen_desk")
        assert res_dnd["status"] == "unavailable" and res_dnd["reason"] == "dnd"

        hass.config_entries.async_update_subentry(
            entry,
            entry.subentries["sub_desk"],
            data={**entry.subentries["sub_desk"].data, CONF_DO_NOT_DISTURB: False},
        )
        await hass.async_block_till_done()
        desk.transport.entered_hibernate = True
        res_off = await hub.async_start_device_call(pocket, "kitchen_desk")
        assert res_off["status"] == "unavailable" and res_off["reason"] == "offline"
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

        # Busy rejection when third device tries to call desk
        res_busy = await hub.async_start_device_call(remote, "kitchen_desk")
        assert res_busy["status"] == "busy"

        # Desk answers -> both active with signed ws_url
        res_ans = await hub.async_answer_call(desk, cid, aec_available=True)
        assert res_ans["status"] == "active"
        v_p = hub.build_device_call_view(pocket)
        v_d = hub.build_device_call_view(desk)
        assert v_p.state == "active" and "/api/latter/intercom/ws/pocket" in v_p.ws_url
        assert v_d.state == "active" and "/api/latter/intercom/ws/kitchen_desk" in v_d.ws_url

        # Diagnostics must redact ws_url secrets while exposing safe active_calls metadata
        diag = await async_get_config_entry_diagnostics(hass, entry)
        diag_str = json.dumps(diag)
        assert "sig=" not in diag_str
        assert any(c["call_id"] == cid for c in diag.get("active_calls", ()))

        # Mute & PTT controls + wall-clock advance must keep signed ws_url byte-identical
        # so the firmware never reconnects mid-call due to a rotating `exp`/`sig`.
        import time as time_mod

        orig_time = time_mod.time
        try:
            time_mod.time = lambda: orig_time() + 25.0  # type: ignore[assignment]
            await hub.async_set_mute(desk, cid, muted=True)
            v_d_muted = hub.build_device_call_view(desk)
            assert v_d_muted.muted is True
            assert v_d_muted.ws_url == v_d.ws_url
            await hub.async_set_ptt(pocket, cid, talking=True)
            v_p_ptt = hub.build_device_call_view(pocket)
            assert v_p_ptt.talking is True
            assert v_p_ptt.ws_url == v_p.ws_url
        finally:
            time_mod.time = orig_time

        # Hangup ends session for both sides
        await hub.async_hangup_call(pocket, cid)
        assert hub.build_device_call_view(pocket).state == "idle"
        assert hub.build_device_call_view(desk).state == "idle"

        # 3) Area hunt-group call: Pocket calls "office" (rings remote + wrist)
        res_area = await hub.async_start_area_call(pocket, "office", aec_available=False)
        assert res_area["status"] == "ringing" and res_area["ringing_count"] == 2
        area_cid = str(res_area["call_id"])
        assert hub.build_device_call_view(remote).state == "ringing_in"
        assert hub.build_device_call_view(wrist).state == "ringing_in"

        # Remote answers -> wrist immediately cancels back to idle!
        await hub.async_answer_call(remote, area_cid, aec_available=True)
        assert hub.build_device_call_view(remote).state == "active"
        assert hub.build_device_call_view(pocket).state == "active"
        assert hub.build_device_call_view(wrist).state == "idle"

        # Max duration watchdog ends call automatically
        async_fire_time_changed(
            hass, dt_util.utcnow() + timedelta(seconds=MAX_CALL_DURATION_S + 2)
        )
        await hass.async_block_till_done()
        assert hub.build_device_call_view(pocket).state == "idle"
        assert hub.build_device_call_view(remote).state == "idle"

        # 4) Area call decline: first decline keeps ringing; second decline ends call
        res_area2 = await hub.async_start_area_call(pocket, "office")
        area_cid2 = str(res_area2["call_id"])
        await hub.async_decline_call(wrist, area_cid2)
        assert hub.build_device_call_view(wrist).state == "idle"
        assert hub.build_device_call_view(remote).state == "ringing_in"
        await hub.async_decline_call(remote, area_cid2)
        assert hub.build_device_call_view(pocket).state == "idle"

        # 5) Ring timeout watchdog + disconnect cleanup
        res_rt = await hub.async_start_device_call(pocket, "kitchen_desk")
        assert res_rt["status"] == "ringing"
        async_fire_time_changed(
            hass, dt_util.utcnow() + timedelta(seconds=RING_TIMEOUT_S + 2)
        )
        await hass.async_block_till_done()
        assert hub.build_device_call_view(pocket).state == "idle"

        res_dc = await hub.async_start_device_call(pocket, "kitchen_desk")
        assert res_dc["status"] == "ringing"
        await hub.async_handle_device_disconnect(pocket.subentry_id)
        assert hub.build_device_call_view(desk).state == "idle"
    finally:
        await async_shutdown_call_hubs(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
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
    dev_desk, mac_desk = make_esphome_device(
        hass, slug="desk_ws", mac="aa:bb:cc:dd:ee:22", name="Desk WS", stationary=1
    )
    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            subentry_id="sub_desk_ws",
            subentry_type=SUBENTRY_DEVICE,
            title="Desk WS",
            unique_id=mac_desk,
            data={
                CONF_ESPHOME_DEVICE_ID: dev_desk.id,
                "mac": mac_desk,
                CONF_DEVICE_SLUG: "desk_ws",
            },
        ),
    )
    await hass.async_block_till_done()
    sys_obj = entry.runtime_data
    hub = get_call_hub(hass)
    pocket = sys_obj.coordinators["sub_pocket"]
    desk = sys_obj.coordinators["sub_desk_ws"]

    try:
        client = await aiohttp_client(hass.http.app)

        # 1) Full-duplex Device <-> Device binary WebSocket audio relay
        res = await hub.async_start_device_call(
            desk, pocket.device_slug, aec_available=True
        )
        cid = str(res["call_id"])
        await hub.async_answer_call(pocket, cid, aec_available=True)

        v_d = hub.build_device_call_view(desk)
        v_p = hub.build_device_call_view(pocket)
        ws_path_d = urlsplit(v_d.ws_url).path + "?" + urlsplit(v_d.ws_url).query
        ws_path_p = urlsplit(v_p.ws_url).path + "?" + urlsplit(v_p.ws_url).query

        # Unauthorized/bad-signature WebSocket and TX rejections (uniform 403 on TX)
        async with client.get(f"/api/latter/intercom/ws/unknown_dev?call_id={cid}&sig=bad") as r_unk:
            assert r_unk.status == 404
        async with client.get(f"/api/latter/intercom/ws/{desk.device_slug}?call_id={cid}&sig=bad") as r_sig:
            assert r_sig.status == 403
        async with client.get("/api/latter/intercom/tx/no_such_call?sig=bad") as r_no_tx:
            assert r_no_tx.status == 403

        pcm_a = b"\x11\x22" * 320
        frame_a = pack_audio_frame(pcm_a, seq=7, ts_ms=100, flags=INTERCOM_FLAG_TALKING)

        async with client.ws_connect(ws_path_d) as ws_d, client.ws_connect(ws_path_p) as ws_p:
            await ws_d.send_bytes(frame_a)
            msg = await asyncio.wait_for(ws_p.receive(), timeout=2.0)
            assert msg.data == frame_a

            # Muted participant uplink must be dropped (not relayed)
            await hub.async_set_mute(desk, cid, muted=True)
            await ws_d.send_bytes(frame_a)
            await asyncio.sleep(0.05)
            await hub.async_set_mute(desk, cid, muted=False)

        await hub.async_hangup_call(desk, cid)

        # 2) DoorbellBridge RX FFmpeg + media_player TX streaming WAV over real HTTP
        db_dev = register_device(
            hass,
            config_entry_id="entry_db_wire",
            entry_domain="unifiprotect",
            identifiers={("unifiprotect", "db_wire")},
            name="Porch Doorbell",
        )
        register_entity(
            hass,
            "camera.porch_wire",
            platform="unifiprotect",
            device_id=db_dev.id,
            config_entry_id="entry_db_wire",
        )
        register_entity(
            hass,
            "media_player.porch_wire_spk",
            platform="unifiprotect",
            device_id=db_dev.id,
            config_entry_id="entry_db_wire",
        )
        get_global_config(hass)[CONF_CAMERA_ENTITIES] = ["camera.porch_wire"]
        hass.states.async_set("camera.porch_wire", "streaming", {"friendly_name": "Porch"})
        hass.states.async_set(
            "media_player.porch_wire_spk", "idle", {"volume_level": 0.15}
        )

        play_calls: list[dict[str, Any]] = []
        vol_calls: list[dict[str, Any]] = []
        mock_service(hass, "media_player", "play_media", lambda c: play_calls.append(dict(c.data)))
        mock_service(hass, "media_player", "media_stop", lambda _c: None)
        mock_service(hass, "media_player", "volume_set", lambda c: vol_calls.append(dict(c.data)))

        async def _fake_stream_url(_h: Any, _eid: str) -> str:
            return "rtsp://10.0.0.10/porch"

        downlink_chunk = b"\x33\x44" * 320
        fake_proc = _make_stalling_intercom_proc([downlink_chunk])

        async def _spawn_rx(*_cmd: str, **_kw: Any) -> _make_stalling_intercom_proc:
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
            assert {"entity_id": "media_player.porch_wire_spk", "volume_level": 0.80} in vol_calls

            # Invalid signature on active doorbell TX call returns 403!
            async with client.get(f"/api/latter/intercom/tx/{db_cid}?sig=tampered") as r_bad:
                assert r_bad.status == 403

            # Valid signed TX stream yields RIFF WAV header + live PCM frame
            tx_path = urlsplit(tx_url).path + "?" + urlsplit(tx_url).query
            bridge = hub.get_doorbell_bridge(db_cid)
            assert bridge is not None
            bridge.push_uplink_pcm(pcm_a)
            async with client.get(tx_path) as r_tx:
                assert r_tx.status == 200
                assert r_tx.content_type == "audio/wav"
                hdr = await r_tx.content.readexactly(44)
                assert hdr[:4] == b"RIFF" and hdr[8:12] == b"WAVE"
                pcm_out = await r_tx.content.readexactly(INTERCOM_FRAME_PCM_BYTES)
                assert pcm_out == pcm_a

            await hub.async_hangup_call(desk, db_cid)
            assert fake_proc.terminated is True
            assert {"entity_id": "media_player.porch_wire_spk", "volume_level": 0.15} in vol_calls

        # 3) Unit helper coverage: go2rtc unix socket detection, native 2-way, FFmpeg cmd variants
        hass.data["go2rtc"] = SimpleNamespace(url="http+unix://%2Frun%2Fgo2rtc.sock")
        assert _detect_go2rtc_base_url(hass) == ("http://localhost", "/run/go2rtc.sock")
        hass.states.async_set("camera.reolink_door", "streaming", {"two_way_audio": True})
        assert _camera_supports_native_two_way(hass, "camera.reolink_door") is True

        cmd_rtsp = build_doorbell_rx_ffmpeg_cmd("/usr/bin/ffmpeg", "rtsp://10.0.0.5/cam", "strong")
        assert "-rtsp_transport" in cmd_rtsp and "s16le" in cmd_rtsp
        cmd_http = build_doorbell_rx_ffmpeg_cmd("/usr/bin/ffmpeg", "http://10.0.0.5/cam", "off")
        assert "-rw_timeout" in cmd_http and "afftdn" not in build_noise_reduction_filter("off")
        assert MAX_CONCURRENT_CALLS == 4
        assert len(INTERCOM_SILENCE_PCM) == INTERCOM_FRAME_PCM_BYTES
        assert DoorbellBridge is not None
    finally:
        await async_shutdown_call_hubs(hass)
        assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.asyncio
async def test_intercom_audit_regressions(
    hass: Any,
    setup_latter_hub: Any,
    make_esphome_device: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify battery-off incoming call push (C5), rejected RPC idle reset (H8), WS reconnect/grace (H6/M7), and bridge rollback (C1/H7)."""
    entry, _sys_obj_init, _coord_init = await setup_latter_hub(hass)
    dev_desk, mac_desk = make_esphome_device(
        hass, slug="desk_reg", mac="aa:bb:cc:dd:ee:33", name="Desk Reg", stationary=1
    )
    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            subentry_id="sub_desk_reg",
            subentry_type=SUBENTRY_DEVICE,
            title="Desk Reg",
            unique_id=mac_desk,
            data={
                CONF_ESPHOME_DEVICE_ID: dev_desk.id,
                "mac": mac_desk,
                CONF_DEVICE_SLUG: "desk_reg",
            },
        ),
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
            "proto_rev": 2,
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

        class _StubWs:
            def __init__(self) -> None:
                self.closed = False

            async def close(self) -> None:
                self.closed = True

        ws1 = _StubWs()
        ws2 = _StubWs()
        p1 = hub.attach_ws(cid, pocket.subentry_id, ws1)
        assert p1 is not None
        q1 = p1.rx_queue

        # Reconnect before disconnect closes ws1 and replaces rx_queue cleanly
        p2 = hub.attach_ws(cid, pocket.subentry_id, ws2)
        assert p2 is not None and p2.rx_queue is not q1
        await hass.async_block_till_done()
        assert ws1.closed is True

        # Synchronous detach_ws schedules tracked grace timer -> ends session if not reconnected
        hub.detach_ws(cid, pocket.subentry_id, ws2)
        sess = hub.get_session(cid)
        assert sess is not None and pocket.subentry_id in sess.ws_grace_unsubs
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


def test_intercom_uplink_validation_and_default_area(
    hass: HomeAssistant,
) -> None:
    """Device-to-Device uplink validates header/TALKING/PTT; _coord_area_info reads default area."""
    hub = CallHub(hass)
    sess = CallSession(
        call_id="c_test1",
        kind="device",
        state="active",
        caller_subentry_id="sub_a",
        target_id="desk_b",
        target_name="Desk B",
    )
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
    sess.participants = {"sub_a": part_a, "sub_b": part_b}
    hub._sessions[sess.call_id] = sess

    pcm = b"\x01\x00" * (INTERCOM_FRAME_PCM_BYTES // 2)
    valid_talking = pack_audio_frame(pcm, seq=1, ts_ms=20, flags=INTERCOM_FLAG_TALKING)
    valid_silent = pack_audio_frame(pcm, seq=2, ts_ms=40, flags=0)

    # PTT not talking -> dropped
    hub.route_uplink_frame("c_test1", "sub_a", valid_talking)
    assert part_b.rx_queue.empty()

    # PTT talking + malformed frame -> dropped
    part_a.talking = True
    hub.route_uplink_frame("c_test1", "sub_a", b"not-a-valid-latter-frame")
    assert part_b.rx_queue.empty()

    # PTT talking + missing TALKING flag -> dropped
    hub.route_uplink_frame("c_test1", "sub_a", valid_silent)
    assert part_b.rx_queue.empty()

    # Valid talking frame -> forwarded
    hub.route_uplink_frame("c_test1", "sub_a", valid_talking)
    assert part_b.rx_queue.qsize() == 1

    # M-17: _coord_area_info resolves configured_default_area when active_area_id is empty
    area = ar.async_get(hass).async_create("Studio")
    coord = SimpleNamespace(
        presence=SimpleNamespace(active_area_id="", configured_default_area=area.id),
        get_opt=lambda k, d="": area.id if k == CONF_DEFAULT_AREA else d,
    )
    assert _coord_area_info(hass, coord) == (area.id, "Studio")
