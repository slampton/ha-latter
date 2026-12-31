"""Local-only HMAC-signed full-duplex WebSocket and live doorbell TX HTTP views."""

from __future__ import annotations

import asyncio
import contextlib
from http import HTTPStatus
import logging
import time
from typing import Final

from aiohttp import WSMsgType, web
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import HomeAssistantView

from ..const import (
    API_INTERCOM_DOORBELL_TX_PATH,
    API_INTERCOM_WS_PATH,
    normalize_device_slug,
)
from ..coordinator import resolve_coordinator
from ..intercom.call_hub import get_call_hub, peek_call_hub
from ..intercom.session import (
    INTERCOM_FRAME_TOTAL_BYTES,
    build_streaming_wav_header,
)
from ..site_runtime import iter_site_runtimes
from .proxy_views import is_private_or_loopback_client

_LOGGER = logging.getLogger(__name__)

_WS_MAX_MSG_SIZE: Final[int] = 4096
_WS_HEARTBEAT_S: Final[float] = 15.0
_WS_SEND_TIMEOUT_S: Final[float] = 5.0
_TX_WRITE_TIMEOUT_S: Final[float] = 5.0
_WS_UPLINK_MAX_FPS: Final[float] = 100.0
_WS_UPLINK_BURST_FRAMES: Final[float] = 120.0


async def _async_ws_sender_loop(
    ws: web.WebSocketResponse, rx_queue: asyncio.Queue[bytes]
) -> None:
    """Drain queued binary audio frames and send them over `ws`."""
    try:
        while not ws.closed:
            frame = await rx_queue.get()
            if ws.closed:
                break
            async with asyncio.timeout(_WS_SEND_TIMEOUT_S):
                await ws.send_bytes(frame)
    except asyncio.CancelledError:
        raise
    except Exception:  # noqa: BLE001
        with contextlib.suppress(Exception):
            await ws.close()


class LatterIntercomWsView(HomeAssistantView):
    """Full-duplex binary PCM16 WebSocket endpoint for Latter intercom and doorbell calls."""

    requires_auth = False
    url = API_INTERCOM_WS_PATH
    name = "api:latter:intercom_ws"

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the full-duplex intercom WebSocket view."""
        self.hass = hass

    async def get(
        self, request: web.Request, target_device: str
    ) -> web.StreamResponse:
        """Authenticate LAN client + HKDF privacy signature and run full-duplex PCM16 relay."""
        if not is_private_or_loopback_client(request):
            return web.Response(status=HTTPStatus.FORBIDDEN, text="Local LAN only")

        slug = normalize_device_slug(target_device)
        coord = resolve_coordinator(self.hass, slug)
        if coord is None:
            return web.Response(status=HTTPStatus.NOT_FOUND, text="Unknown device")

        call_id = str(request.query.get("call_id") or "").strip()
        sig = request.query.get("sig")
        if not call_id or not coord.transport.verify_resource(
            f"intercom_ws:{call_id}", sig
        ):
            return web.Response(
                status=HTTPStatus.FORBIDDEN, text="Invalid signature"
            )

        hub = get_call_hub(self.hass, coord.site_id)
        if hub.validate_ws_participant(call_id, coord.subentry_id) is None:
            return web.Response(
                status=HTTPStatus.NOT_FOUND, text="Call not active"
            )

        ws = web.WebSocketResponse(
            heartbeat=_WS_HEARTBEAT_S,
            max_msg_size=_WS_MAX_MSG_SIZE,
            autoping=True,
        )
        await ws.prepare(request)

        part = hub.attach_ws(call_id, coord.subentry_id, ws)
        if part is None:
            await ws.close()
            return ws

        sender_task = asyncio.create_task(
            _async_ws_sender_loop(ws, part.rx_queue),
            name=f"latter_ic_ws_tx_{slug}",
        )
        tokens = _WS_UPLINK_BURST_FRAMES
        last_refill = time.monotonic()
        try:
            async for msg in ws:
                if msg.type == WSMsgType.BINARY:
                    now = time.monotonic()
                    elapsed = max(0.0, now - last_refill)
                    last_refill = now
                    tokens = min(
                        _WS_UPLINK_BURST_FRAMES,
                        tokens + elapsed * _WS_UPLINK_MAX_FPS,
                    )
                    if tokens < 1.0:
                        continue
                    tokens -= 1.0
                    data = msg.data
                    if isinstance(data, (bytes, bytearray)) and len(data) <= INTERCOM_FRAME_TOTAL_BYTES * 2:
                        hub.route_uplink_frame(
                            call_id, coord.subentry_id, bytes(data)
                        )
                elif msg.type in (WSMsgType.ERROR, WSMsgType.CLOSE):
                    break
        except (asyncio.CancelledError, ConnectionResetError, TimeoutError):
            pass
        finally:
            sender_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await sender_task
            hub.detach_ws(call_id, coord.subentry_id, ws)
        return ws


class LatterIntercomDoorbellTxView(HomeAssistantView):
    """Streaming 16 kHz mono WAV uplink endpoint consumed by UniFi Protect / go2rtc / media_player."""

    requires_auth = False
    url = API_INTERCOM_DOORBELL_TX_PATH
    name = "api:latter:intercom_doorbell_tx"

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the doorbell live audio TX HTTP view."""
        self.hass = hass

    async def get(self, request: web.Request, call_id: str) -> web.StreamResponse:
        """Stream live 16 kHz mono PCM16 WAV from `CallHub` into a doorbell talkback consumer."""
        if not is_private_or_loopback_client(request):
            return web.Response(status=HTTPStatus.FORBIDDEN, text="Local LAN only")

        clean_call_id = str(call_id or "").strip()
        sig = request.query.get("sig")
        if not clean_call_id or not sig:
            return web.Response(
                status=HTTPStatus.FORBIDDEN, text="Missing signature"
            )

        # Locate the active doorbell bridge across Site CallHubs and verify caller's HMAC signature
        bridge = None
        caller_coord = None
        for site in iter_site_runtimes(self.hass):
            hub = peek_call_hub(self.hass, site.site_id)
            if hub is None:
                continue
            sess = hub.get_session(clean_call_id)
            if sess is not None and sess.kind == "doorbell":
                cand_bridge = hub.get_doorbell_bridge(clean_call_id)
                if cand_bridge is not None:
                    bridge = cand_bridge
                    caller_part = sess.participants.get(sess.caller_subentry_id)
                    if caller_part is not None:
                        caller_coord = resolve_coordinator(
                            self.hass, caller_part.device_slug
                        )
                    break

        if (
            bridge is None
            or caller_coord is None
            or not caller_coord.transport.verify_resource(
                f"intercom_tx:{clean_call_id}", sig
            )
        ):
            return web.Response(
                status=HTTPStatus.FORBIDDEN, text="Invalid signature"
            )

        resp = web.StreamResponse(
            status=HTTPStatus.OK,
            headers={
                "Content-Type": "audio/wav",
                "Cache-Control": "no-store, no-cache, must-revalidate",
            },
        )
        await resp.prepare(request)
        try:
            async with asyncio.timeout(_TX_WRITE_TIMEOUT_S):
                await resp.write(build_streaming_wav_header())
            async for pcm_chunk in bridge.iter_tx_pcm():
                async with asyncio.timeout(_TX_WRITE_TIMEOUT_S):
                    await resp.write(pcm_chunk)
        except (asyncio.CancelledError, ConnectionResetError, TimeoutError):
            pass
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug(
                "Doorbell TX stream closed for %s: %s", clean_call_id, err
            )
        return resp
