"""Doorbell two-way audio bridge: hardened FFmpeg downlink (RX) + go2rtc / media_player uplink (TX)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable, Mapping
import contextlib
import logging
import time
from typing import Any, Final
from urllib.parse import quote
from weakref import WeakKeyDictionary

import aiohttp
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..cameras.capabilities import resolve_doorbell_targets
from ..cameras.transcode import (
    FFMPEG_PROTOCOL_WHITELIST,
    async_resolve_ffmpeg_binary,
    async_terminate_ffmpeg_process,
    is_allowed_stream_url,
)
from ..const import normalize_noise_reduction
from ..doorbell import (
    DoorSpeakerVolumeLease as DoorSpeakerVolumeLease,
    get_door_speaker_volume_lease,
)
from ..media_cache import MediaBudgetManager
from .session import (
    INTERCOM_FRAME_MS,
    INTERCOM_FRAME_PCM_BYTES,
    INTERCOM_SAMPLE_RATE,
    INTERCOM_SILENCE_PCM,
    INTERCOM_TX_QUEUE_MAX,
    normalize_pcm16_frame,
    queue_put_drop_oldest,
)

_LOGGER = logging.getLogger(__name__)

_AUDIO_SEM_ACQUIRE_TIMEOUT_S: Final[float] = 0.5
_FFMPEG_READ_TIMEOUT_S: Final[float] = 15.0
_FFMPEG_TERM_TIMEOUT_S: Final[float] = 2.0
_FFMPEG_STDERR_TAIL_BYTES: Final[int] = 512
_GO2RTC_TIMEOUT_S: Final[float] = 4.0
_GO2RTC_STREAM_PREFIX: Final[str] = "latter_ic_"
_TX_KEEPALIVE_INTERVAL_S: Final[float] = INTERCOM_FRAME_MS / 1000.0

_GO2RTC_UNIX_SESSIONS: WeakKeyDictionary[
    HomeAssistant, tuple[str, aiohttp.ClientSession]
] = WeakKeyDictionary()
_GO2RTC_STARTUP_SWEPT: WeakKeyDictionary[HomeAssistant, bool] = WeakKeyDictionary()


def build_noise_reduction_filter(level: str) -> str:
    """Build the FFmpeg audio filter chain for a doorbell downlink stream."""
    norm = normalize_noise_reduction(level)
    if norm == "off":
        return "highpass=f=60,alimiter=limit=0.95"
    if norm == "light":
        return (
            "highpass=f=100,lowpass=f=4000,"
            "afftdn=nf=-20,"
            "acompressor=threshold=-18dB:ratio=2.5:attack=5:release=90,"
            "alimiter=limit=0.91"
        )
    return (
        "highpass=f=120,lowpass=f=3600,"
        "afftdn=nf=-26,"
        "equalizer=f=1800:t=q:w=1.2:g=3,"
        "acompressor=threshold=-20dB:ratio=3.2:attack=4:release=75:makeup=2,"
        "alimiter=limit=0.89"
    )


def build_doorbell_rx_ffmpeg_cmd(
    ffmpeg_bin: str,
    clean_stream_url: str,
    nr_level: str,
    *,
    max_duration_s: int = 300,
) -> list[str]:
    """Build hardened FFmpeg args outputting raw 16 kHz mono signed 16-bit LE PCM to stdout."""
    filtergraph = build_noise_reduction_filter(nr_level)
    cmd = [
        ffmpeg_bin,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-protocol_whitelist",
        FFMPEG_PROTOCOL_WHITELIST,
    ]
    if clean_stream_url.lower().startswith(("rtsp://", "rtsps://")):
        cmd.extend(["-rtsp_transport", "tcp", "-timeout", "5000000"])
    else:
        cmd.extend(["-rw_timeout", "5000000"])
    cmd.extend(
        [
            "-fflags",
            "+nobuffer",
            "-flags",
            "low_delay",
            "-analyzeduration",
            "250000",
            "-probesize",
            "200000",
            "-i",
            clean_stream_url,
            "-t",
            str(max(30, int(max_duration_s))),
            "-vn",
            "-sn",
            "-dn",
            "-af",
            filtergraph,
            "-ar",
            str(INTERCOM_SAMPLE_RATE),
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            "-flush_packets",
            "1",
            "-f",
            "s16le",
            "pipe:1",
        ]
    )
    return cmd


def _detect_go2rtc_base_url(hass: HomeAssistant) -> tuple[str, str | None]:
    """Return `(base_url, unix_socket_path)` for Home Assistant's active go2rtc server if loaded."""
    data = getattr(hass, "data", None)
    if not isinstance(data, dict):
        return ("", None)
    cfg = data.get("go2rtc")
    if cfg is None:
        return ("", None)
    raw_url = str(getattr(cfg, "url", "") or "").strip()
    if not raw_url:
        return ("", None)
    if raw_url.startswith("http+unix://"):
        sock_path = raw_url[len("http+unix://") :].replace("%2F", "/")
        return ("http://localhost", sock_path)
    return (raw_url.rstrip("/"), None)


def _camera_supports_native_two_way(hass: HomeAssistant, camera_entity: str) -> bool:
    """Return True when the camera entity or its integration reports native 2-way audio backchannel."""
    state = hass.states.get(camera_entity)
    if state is not None:
        attrs: Mapping[str, Any] = state.attributes or {}
        if attrs.get("two_way_audio") is True:
            return True
    ent_reg = er.async_get(hass)
    ent = ent_reg.async_get(camera_entity)
    if ent is not None:
        platform = str(ent.platform or "").lower()
        if platform in ("reolink", "onvif", "generic", "rtsp", "amcrest", "dahua", "hikvision", "tapo"):
            go2rtc_url, _sock = _detect_go2rtc_base_url(hass)
            if go2rtc_url:
                return True
    return False


def _get_or_create_go2rtc_unix_session(
    hass: HomeAssistant, sock_path: str
) -> aiohttp.ClientSession:
    """Return a shared Unix-socket `aiohttp.ClientSession` for `sock_path` on `hass`."""
    cached = _GO2RTC_UNIX_SESSIONS.get(hass)
    if cached is not None:
        cached_path, sess = cached
        if cached_path == sock_path and not sess.closed:
            return sess
    connector = aiohttp.UnixConnector(path=sock_path)
    timeout = aiohttp.ClientTimeout(total=_GO2RTC_TIMEOUT_S)
    sess = aiohttp.ClientSession(connector=connector, timeout=timeout)
    _GO2RTC_UNIX_SESSIONS[hass] = (sock_path, sess)
    return sess


async def async_close_go2rtc_sessions(hass: HomeAssistant) -> None:
    """Close any cached go2rtc Unix-socket `aiohttp.ClientSession` on integration unload."""
    _GO2RTC_STARTUP_SWEPT.pop(hass, None)
    cached = _GO2RTC_UNIX_SESSIONS.pop(hass, None)
    if cached is not None and not cached[1].closed:
        with contextlib.suppress(Exception):
            await cached[1].close()


async def _async_go2rtc_json_get(
    hass: HomeAssistant, path_and_query: str
) -> Any | None:
    base_url, sock_path = _detect_go2rtc_base_url(hass)
    if not base_url:
        return None
    url = f"{base_url}{path_and_query}"
    try:
        session = (
            _get_or_create_go2rtc_unix_session(hass, sock_path)
            if sock_path
            else async_get_clientsession(hass)
        )
        async with asyncio.timeout(_GO2RTC_TIMEOUT_S), session.get(url) as resp:
            if 200 <= resp.status < 300:
                return await resp.json(content_type=None)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("go2rtc GET %s failed: %s", path_and_query, err)
    return None


async def _async_go2rtc_request(
    hass: HomeAssistant,
    method: str,
    path_and_query: str,
) -> bool:
    """Execute a bounded local API call against Home Assistant's go2rtc instance."""
    base_url, sock_path = _detect_go2rtc_base_url(hass)
    if not base_url:
        return False
    url = f"{base_url}{path_and_query}"
    try:
        session = (
            _get_or_create_go2rtc_unix_session(hass, sock_path)
            if sock_path
            else async_get_clientsession(hass)
        )
        async with asyncio.timeout(_GO2RTC_TIMEOUT_S), session.request(
            method, url
        ) as resp:
            return 200 <= resp.status < 300
    except Exception as err:  # noqa: BLE001
        safe_path = path_and_query.split("?", 1)[0]
        _LOGGER.debug("go2rtc %s %s failed: %s", method, safe_path, err)
        return False


async def async_sweep_orphaned_go2rtc_streams(
    hass: HomeAssistant,
    active_stream_names: set[str] | None = None,
    *,
    once: bool = True,
) -> int:
    """Remove stale `latter_ic_*` streams left in go2rtc from prior crashed sessions."""
    if once and _GO2RTC_STARTUP_SWEPT.get(hass):
        return 0
    base_url, _sock = _detect_go2rtc_base_url(hass)
    if not base_url:
        return 0
    _GO2RTC_STARTUP_SWEPT[hass] = True
    payload = await _async_go2rtc_json_get(hass, "/api/streams")
    if not isinstance(payload, Mapping):
        return 0
    keep = active_stream_names or set()
    removed = 0
    for raw_name in list(payload.keys()):
        name = str(raw_name or "").strip()
        if (
            name.startswith(_GO2RTC_STREAM_PREFIX)
            and name not in keep
            and await _async_go2rtc_request(
                hass, "DELETE", f"/api/streams?src={quote(name, safe='')}"
            )
        ):
            removed += 1
    return removed


async def _async_drain_stderr_tail(
    stderr: asyncio.StreamReader, max_bytes: int = _FFMPEG_STDERR_TAIL_BYTES
) -> str:
    """Drain FFmpeg `stderr` without blocking pipes, returning the final `max_bytes` UTF-8 text."""
    tail = bytearray()
    with contextlib.suppress(Exception):
        while chunk := await stderr.read(256):
            tail.extend(chunk)
            if len(tail) > max_bytes:
                del tail[: len(tail) - max_bytes]
    return tail.decode("utf-8", errors="replace").strip()


class DoorbellBridge:
    """Bridges live 16 kHz mono PCM16 between `CallHub` and a Home Assistant camera/doorbell."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        call_id: str,
        camera_entity: str,
        noise_reduction: str,
        two_way: bool,
        tx_stream_url: str,
        media_budget: MediaBudgetManager,
        volume_overrides: dict[str, str] | None = None,
        talking: bool = True,
        on_downlink_pcm: Callable[[bytes], None],
        on_closed: Callable[[], None] | None = None,
    ) -> None:
        """Initialize the doorbell audio bridge."""
        self._hass = hass
        self.call_id = call_id
        self.camera_entity = camera_entity
        self.noise_reduction = normalize_noise_reduction(noise_reduction)
        self.two_way = two_way
        self._tx_stream_url = tx_stream_url
        self._media_budget = media_budget
        self._volume_overrides = volume_overrides or {}
        self._on_downlink_pcm = on_downlink_pcm
        self._on_closed = on_closed

        self.tx_queue: asyncio.Queue[bytes] = asyncio.Queue(
            maxsize=INTERCOM_TX_QUEUE_MAX
        )
        self._stop_event = asyncio.Event()
        self._talk_wake = asyncio.Event()
        self._talking: bool = bool(talking)
        if self._talking:
            self._talk_wake.set()
        self._rx_proc: asyncio.subprocess.Process | None = None
        self._rx_task: asyncio.Task[None] | None = None
        self._budget_held: bool = False
        self._uplink_mode: str = "none"
        self._door_speaker: str = ""
        self._door_speaker_lease_id: str = ""
        self._go2rtc_stream_name: str = ""
        self._tx_consumer_gen: int = 0
        self._start_failure_reason: str = ""
        self._closed: bool = False

    @property
    def uplink_mode(self) -> str:
        """Return active uplink bridge mode (`go2rtc`, `media_player`, or `none`)."""
        return self._uplink_mode

    @property
    def start_failure_reason(self) -> str:
        """Return the failure reason if `async_start()` returned False."""
        return self._start_failure_reason

    def set_talking(self, talking: bool) -> None:
        """Update active speech/PTT gate so idle half-duplex `ptt` sessions do not stream silence."""
        self._talking = bool(talking)
        if self._talking:
            self._talk_wake.set()
        elif self.tx_queue.empty():
            self._talk_wake.clear()

    def push_uplink_pcm(self, pcm: bytes) -> None:
        """Enqueue a 16 kHz mono PCM16 uplink frame from the calling Latter Device."""
        if not self.two_way or self._closed or not pcm:
            return
        queue_put_drop_oldest(self.tx_queue, pcm)
        self._talk_wake.set()

    async def iter_tx_pcm(self) -> AsyncIterator[bytes]:
        """Yield 20 ms 16 kHz PCM16 frames, pausing TX output when `ptt` is idle and queue is empty."""
        self._tx_consumer_gen += 1
        my_gen = self._tx_consumer_gen
        next_tick = time.monotonic()
        while not self._stop_event.is_set() and self._tx_consumer_gen == my_gen:
            if not self._talking and self.tx_queue.empty():
                self._talk_wake.clear()
                if not self.tx_queue.empty() or self._talking:
                    self._talk_wake.set()
                else:
                    try:
                        await self._talk_wake.wait()
                    except asyncio.CancelledError:
                        break
                    next_tick = time.monotonic()
                    continue
            next_tick += _TX_KEEPALIVE_INTERVAL_S
            wait_s = max(0.002, next_tick - time.monotonic())
            try:
                chunk = await asyncio.wait_for(self.tx_queue.get(), timeout=wait_s)
                yield normalize_pcm16_frame(chunk)
            except TimeoutError:
                if self._talking:
                    yield INTERCOM_SILENCE_PCM
            except asyncio.CancelledError:
                break
            now = time.monotonic()
            if now - next_tick > 0.2:
                next_tick = now

    async def async_start(self) -> bool:
        """Start doorbell downlink FFmpeg ingest and (when `two_way`) live uplink talkback."""
        acquired = await self._media_budget.async_acquire(
            "audio", timeout_s=_AUDIO_SEM_ACQUIRE_TIMEOUT_S
        )
        if not acquired:
            self._start_failure_reason = "audio_budget_full"
            return False
        self._budget_held = True
        try:
            stream_url = await self._async_get_camera_stream_url()
            ffmpeg_bin = await async_resolve_ffmpeg_binary(self._hass)
            if stream_url and is_allowed_stream_url(stream_url) and ffmpeg_bin:
                cmd = build_doorbell_rx_ffmpeg_cmd(
                    ffmpeg_bin, stream_url.strip(), self.noise_reduction
                )
                self._rx_task = self._hass.async_create_background_task(
                    self._async_rx_loop(cmd),
                    f"latter_intercom_rx_{self.call_id}",
                )

            if self.two_way and self._tx_stream_url:
                await self.async_enable_uplink(stream_url)

            if self._rx_task is None and self._uplink_mode == "none":
                self._start_failure_reason = "no_audio_path"
                await self.async_stop()
                return False
            self._start_failure_reason = ""
            return True
        except BaseException:
            await self.async_stop()
            raise

    async def async_enable_uplink(self, stream_url: str | None = None) -> str:
        """Upgrade a listen-only bridge to live two-way talkback if not already active."""
        self.two_way = True
        if self._uplink_mode != "none" or not self._tx_stream_url:
            return self._uplink_mode

        target_info = resolve_doorbell_targets(
            self._hass, self.camera_entity, self._volume_overrides
        )
        door_spk = str(target_info.get("door_speaker") or "").strip()

        # Strategy 1: Native go2rtc RTSP/ONVIF backchannel when camera has no dedicated HA speaker
        # or explicitly declares native two_way_audio with an RTSP stream source.
        eff_stream_url = (
            stream_url
            if stream_url is not None
            else await self._async_get_camera_stream_url()
        )
        if (
            not door_spk
            and eff_stream_url
            and is_allowed_stream_url(eff_stream_url)
            and _camera_supports_native_two_way(self._hass, self.camera_entity)
            and await self._async_start_go2rtc_backchannel(eff_stream_url)
        ):
            self._uplink_mode = "go2rtc"
            return self._uplink_mode

        # Strategy 2: Doorbell media_player live audio stream (UniFi Protect TalkbackStream, etc.)
        if door_spk and await self._async_start_media_player_talkback(door_spk):
            self._uplink_mode = "media_player"
            return self._uplink_mode

        # Fallback: try go2rtc backchannel if RTSP stream is available and go2rtc is running
        if (
            eff_stream_url
            and is_allowed_stream_url(eff_stream_url)
            and await self._async_start_go2rtc_backchannel(eff_stream_url)
        ):
            self._uplink_mode = "go2rtc"
            return self._uplink_mode

        return self._uplink_mode

    async def _async_get_camera_stream_url(self) -> str | None:
        try:
            from homeassistant.components import camera as ha_camera

            return await ha_camera.async_get_stream_source(
                self._hass, self.camera_entity
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug(
                "camera.async_get_stream_source(%s) failed: %s",
                self.camera_entity,
                err,
            )
            return None

    async def _async_start_go2rtc_backchannel(self, rtsp_url: str) -> bool:
        """Register a temporary go2rtc stream and push live audio from our signed TX WAV endpoint."""
        base_url, _sock = _detect_go2rtc_base_url(self._hass)
        if not base_url:
            return False
        stream_name = f"{_GO2RTC_STREAM_PREFIX}{self.call_id}"
        self._go2rtc_stream_name = stream_name
        reg_ok = await _async_go2rtc_request(
            self._hass,
            "PUT",
            f"/api/streams?name={quote(stream_name, safe='')}&src={quote(rtsp_url, safe='')}",
        )
        if not reg_ok:
            self._go2rtc_stream_name = ""
            return False
        if self._closed:
            await _async_go2rtc_request(
                self._hass,
                "DELETE",
                f"/api/streams?src={quote(stream_name, safe='')}",
            )
            self._go2rtc_stream_name = ""
            return False
        tx_src = f"ffmpeg:{self._tx_stream_url}#audio=opus#audio=pcma#audio=pcmu#audio=aac"
        push_ok = await _async_go2rtc_request(
            self._hass,
            "POST",
            f"/api/streams?dst={quote(stream_name, safe='')}&src={quote(tx_src, safe='')}",
        )
        if not push_ok or self._closed:
            await _async_go2rtc_request(
                self._hass,
                "DELETE",
                f"/api/streams?src={quote(stream_name, safe='')}",
            )
            self._go2rtc_stream_name = ""
            return False
        return True

    async def _async_start_media_player_talkback(self, door_spk: str) -> bool:
        """Acquire refcounted door-speaker volume boost lease and point it at our streaming WAV TX view."""
        self._door_speaker = door_spk
        lease_mgr = get_door_speaker_volume_lease(self._hass)
        lease_id, _orig_vol = await lease_mgr.async_acquire(door_spk)
        self._door_speaker_lease_id = lease_id
        try:
            await self._hass.services.async_call(
                "media_player",
                "play_media",
                {
                    ATTR_ENTITY_ID: door_spk,
                    "media_content_id": self._tx_stream_url,
                    "media_content_type": "music",
                },
                blocking=False,
            )
            return True
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug(
                "Doorbell media_player.play_media(%s) failed: %s", door_spk, err
            )
            await self._async_restore_door_speaker()
            return False

    async def _async_restore_door_speaker(self) -> None:
        spk = self._door_speaker
        lease_id = self._door_speaker_lease_id
        self._door_speaker = ""
        self._door_speaker_lease_id = ""
        if not spk:
            return
        await get_door_speaker_volume_lease(self._hass).async_release(
            spk, lease_id or None, stop_media=True
        )

    async def _async_rx_loop(self, cmd: list[str]) -> None:
        proc: asyncio.subprocess.Process | None = None
        stderr_task: asyncio.Task[str] | None = None
        buf = bytearray()
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            self._rx_proc = proc
            stderr_stream = getattr(proc, "stderr", None)
            if stderr_stream is not None:
                stderr_task = asyncio.create_task(
                    _async_drain_stderr_tail(stderr_stream)
                )
            if proc.stdout is None:
                return
            while not self._stop_event.is_set():
                async with asyncio.timeout(_FFMPEG_READ_TIMEOUT_S):
                    chunk = await proc.stdout.read(INTERCOM_FRAME_PCM_BYTES * 2)
                if not chunk:
                    break
                buf.extend(chunk)
                while len(buf) >= INTERCOM_FRAME_PCM_BYTES:
                    frame = bytes(buf[:INTERCOM_FRAME_PCM_BYTES])
                    del buf[:INTERCOM_FRAME_PCM_BYTES]
                    self._on_downlink_pcm(frame)
        except (asyncio.CancelledError, TimeoutError):
            pass
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug(
                "Doorbell RX stream ended for %s: %s", self.camera_entity, err
            )
        finally:
            self._rx_proc = None
            if proc is not None:
                await async_terminate_ffmpeg_process(proc, _FFMPEG_TERM_TIMEOUT_S)
            stderr_tail = ""
            if stderr_task is not None:
                if not stderr_task.done():
                    with contextlib.suppress(TimeoutError, asyncio.CancelledError, Exception):
                        stderr_tail = await asyncio.wait_for(stderr_task, timeout=0.2)
                elif not stderr_task.cancelled() and stderr_task.exception() is None:
                    stderr_tail = stderr_task.result()
                if not stderr_task.done():
                    stderr_task.cancel()
            if (
                proc is not None
                and proc.returncode not in (None, 0)
                and not self._stop_event.is_set()
                and stderr_tail
            ):
                _LOGGER.debug(
                    "Doorbell RX FFmpeg exited (%s) for %s: %s",
                    proc.returncode,
                    self.camera_entity,
                    stderr_tail,
                )
            if not self._closed and self._on_closed is not None:
                self._on_closed()

    async def async_stop(self) -> None:
        """Stop FFmpeg downlink, tear down go2rtc / door speaker uplink, and release budget."""
        if self._closed:
            return
        self._closed = True
        self._stop_event.set()
        self._talk_wake.set()

        rx_task = self._rx_task
        self._rx_task = None
        if rx_task is not None and not rx_task.done():
            rx_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await rx_task

        rx_proc = self._rx_proc
        self._rx_proc = None
        if rx_proc is not None:
            await async_terminate_ffmpeg_process(rx_proc, _FFMPEG_TERM_TIMEOUT_S)

        if self._go2rtc_stream_name:
            name = self._go2rtc_stream_name
            self._go2rtc_stream_name = ""
            await _async_go2rtc_request(
                self._hass,
                "DELETE",
                f"/api/streams?src={quote(name, safe='')}",
            )

        if self._door_speaker:
            await self._async_restore_door_speaker()

        self._uplink_mode = "none"
        if self._budget_held:
            self._budget_held = False
            self._media_budget.release("audio")
