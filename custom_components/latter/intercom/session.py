"""Two-way intercom and doorbell audio session models and wire-frame helpers (pure stdlib)."""

from __future__ import annotations

import array
import asyncio
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
import struct
import sys
from typing import Any, Final, Literal

CallState = Literal["idle", "ringing_in", "ringing_out", "active"]
CallKind = Literal["", "device", "area", "doorbell"]
DuplexMode = Literal["", "full", "ptt", "listen"]

# Binary WebSocket audio frame layout (matches include/hal_intercom_audio.h 1:1):
#   [0] magic ('L' = 0x4C)
#   [1] version + flags: upper nibble = 0x1 (ver 1), lower nibble = flags
#       bit 0 (0x01): talking (active speech/PTT TX)
#       bit 1 (0x02): muted
#       bit 2 (0x04): on-device AEC active
#   [2..3] uint16 LE sequence counter
#   [4..7] uint32 LE timestamp_ms
#   [8..647] 320 x int16 LE mono PCM @ 16000 Hz (20 ms = 640 bytes)
INTERCOM_AUDIO_MAGIC: Final[int] = 0x4C
INTERCOM_AUDIO_VERSION: Final[int] = 1
INTERCOM_FLAG_TALKING: Final[int] = 0x01
INTERCOM_FLAG_MUTED: Final[int] = 0x02
INTERCOM_FLAG_AEC_ON: Final[int] = 0x04

INTERCOM_SAMPLE_RATE: Final[int] = 16000
INTERCOM_CHANNELS: Final[int] = 1
INTERCOM_SAMPLE_WIDTH: Final[int] = 2
INTERCOM_FRAME_MS: Final[int] = 20
INTERCOM_FRAME_SAMPLES: Final[int] = (INTERCOM_SAMPLE_RATE * INTERCOM_FRAME_MS) // 1000
INTERCOM_FRAME_PCM_BYTES: Final[int] = (
    INTERCOM_FRAME_SAMPLES * INTERCOM_CHANNELS * INTERCOM_SAMPLE_WIDTH
)
INTERCOM_FRAME_HEADER_BYTES: Final[int] = 8
INTERCOM_FRAME_TOTAL_BYTES: Final[int] = (
    INTERCOM_FRAME_HEADER_BYTES + INTERCOM_FRAME_PCM_BYTES
)
INTERCOM_SILENCE_PCM: Final[bytes] = b"\x00" * INTERCOM_FRAME_PCM_BYTES

_HEADER_STRUCT: Final = struct.Struct("<BBHI")
_STREAMING_WAV_UNKNOWN_SIZE: Final[int] = 0xFFFFFFFF

INTERCOM_RX_QUEUE_MAX: Final[int] = 6
INTERCOM_TX_QUEUE_MAX: Final[int] = 8
INTERCOM_MIX_JITTER_MAX_FRAMES: Final[int] = 4


def pack_audio_frame(
    pcm: bytes,
    *,
    seq: int = 0,
    ts_ms: int = 0,
    flags: int = INTERCOM_FLAG_TALKING,
) -> bytes:
    """Pack a 16 kHz mono PCM16 payload into an 8-byte-header binary WebSocket frame."""
    ver_flags = ((INTERCOM_AUDIO_VERSION & 0x0F) << 4) | (flags & 0x0F)
    hdr = _HEADER_STRUCT.pack(
        INTERCOM_AUDIO_MAGIC,
        ver_flags,
        seq & 0xFFFF,
        ts_ms & 0xFFFFFFFF,
    )
    return hdr + pcm


def unpack_audio_frame(frame: bytes) -> tuple[int, int, int, bytes] | None:
    """Unpack a binary WebSocket audio frame into `(flags, seq, ts_ms, pcm)`, or `None` if invalid."""
    if len(frame) < INTERCOM_FRAME_HEADER_BYTES:
        return None
    magic, ver_flags, seq, ts_ms = _HEADER_STRUCT.unpack_from(frame, 0)
    if magic != INTERCOM_AUDIO_MAGIC:
        return None
    if ((ver_flags >> 4) & 0x0F) != INTERCOM_AUDIO_VERSION:
        return None
    pcm = frame[INTERCOM_FRAME_HEADER_BYTES:]
    if not pcm or (len(pcm) % INTERCOM_SAMPLE_WIDTH) != 0:
        return None
    return (ver_flags & 0x0F, seq, ts_ms, pcm)


def build_streaming_wav_header(
    sample_rate: int = INTERCOM_SAMPLE_RATE,
    channels: int = INTERCOM_CHANNELS,
    sample_width: int = INTERCOM_SAMPLE_WIDTH,
) -> bytes:
    """Build a 44-byte unbounded streaming RIFF/WAVE PCM header (`0xFFFFFFFF` chunk lengths)."""
    byte_rate = sample_rate * channels * sample_width
    block_align = channels * sample_width
    bits_per_sample = sample_width * 8
    return struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        _STREAMING_WAV_UNKNOWN_SIZE,
        b"WAVE",
        b"fmt ",
        16,
        1,  # PCM
        channels,
        sample_rate,
        byte_rate,
        block_align,
        bits_per_sample,
        b"data",
        _STREAMING_WAV_UNKNOWN_SIZE,
    )


def normalize_pcm16_frame(pcm: bytes) -> bytes:
    """Normalize `pcm` to exact `INTERCOM_FRAME_PCM_BYTES` (640 B = 20 ms @ 16 kHz mono int16)."""
    if len(pcm) == INTERCOM_FRAME_PCM_BYTES:
        return pcm
    if len(pcm) > INTERCOM_FRAME_PCM_BYTES:
        return pcm[:INTERCOM_FRAME_PCM_BYTES]
    return pcm + (b"\x00" * (INTERCOM_FRAME_PCM_BYTES - len(pcm)))


def sum_pcm16_frames(frames: Sequence[bytes]) -> bytes:
    """Saturating `int16` LE sum across `frames` (`array('h')`) for `N > 2` multi-party intercom mixing."""
    if not frames:
        return INTERCOM_SILENCE_PCM
    if len(frames) == 1:
        return normalize_pcm16_frame(frames[0])
    decoded: list[array.array[int]] = []
    for raw in frames:
        arr = array.array("h")
        arr.frombytes(normalize_pcm16_frame(raw))
        if sys.byteorder != "little":
            arr.byteswap()
        decoded.append(arr)
    acc = [0] * INTERCOM_FRAME_SAMPLES
    for arr in decoded:
        for idx, sample in enumerate(arr):
            acc[idx] += sample
    out = array.array(
        "h",
        (-32768 if val < -32768 else (32767 if val > 32767 else val) for val in acc),
    )
    if sys.byteorder != "little":
        out.byteswap()
    return out.tobytes()


def queue_put_drop_oldest(queue: asyncio.Queue[bytes], item: bytes) -> None:
    """Enqueue `item`, dropping the oldest frame when full so live audio latency never accumulates."""
    while queue.full():
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            break
    try:
        queue.put_nowait(item)
    except asyncio.QueueFull:
        pass


@dataclass(slots=True)
class CallParticipant:
    """One Latter Device participating in an active or ringing intercom call."""

    subentry_id: str
    device_slug: str
    device_name: str
    area_id: str = ""
    area_name: str = ""
    role: Literal["caller", "callee"] = "caller"
    duplex: DuplexMode = "ptt"
    muted: bool = False
    talking: bool = False
    aec_available: bool = False
    ws_url: str = ""
    ws: Any = None
    rx_queue: asyncio.Queue[bytes] = field(
        default_factory=lambda: asyncio.Queue(maxsize=INTERCOM_RX_QUEUE_MAX)
    )
    connected: bool = False


@dataclass(slots=True)
class CallSession:
    """Mutable state for a single intercom or doorbell audio call session."""

    call_id: str
    kind: CallKind
    state: CallState
    caller_subentry_id: str
    target_id: str
    target_name: str
    target_area: str = ""
    camera_entity: str = ""
    noise_reduction: str = "strong"
    created_at_mono: float = 0.0
    started_at_epoch: int = 0
    participants: dict[str, CallParticipant] = field(default_factory=dict)
    ringing_subentries: set[str] = field(default_factory=set)
    ring_timer_unsub: Callable[[], None] | None = None
    max_duration_unsub: Callable[[], None] | None = None
    ws_grace_unsubs: dict[str, Callable[[], None]] = field(default_factory=dict)
    doorbell_bridge: Any = None
    tx_seq: int = 0
    mix_buffers: dict[str, deque[bytes]] = field(default_factory=dict)
    mixer_task: asyncio.Task[None] | None = None

    def cancel_ws_grace(self, subentry_id: str) -> None:
        """Cancel a pending WS-disconnect grace timer for `subentry_id`."""
        unsub = self.ws_grace_unsubs.pop(subentry_id, None)
        if unsub is not None:
            unsub()

    def cancel_timers(self) -> None:
        """Cancel any active ring, max-duration, multi-party mixer, or WS-disconnect grace watchdogs."""
        if self.ring_timer_unsub is not None:
            self.ring_timer_unsub()
            self.ring_timer_unsub = None
        if self.max_duration_unsub is not None:
            self.max_duration_unsub()
            self.max_duration_unsub = None
        if self.mixer_task is not None and not self.mixer_task.done():
            self.mixer_task.cancel()
        self.mixer_task = None
        self.mix_buffers.clear()
        for unsub in self.ws_grace_unsubs.values():
            unsub()
        self.ws_grace_unsubs.clear()


@dataclass(frozen=True, slots=True)
class DeviceCallView:
    """Immutable per-Device projection serialized into the Protocol v1 `intercom_call` domain."""

    call_id: str = ""
    state: CallState = "idle"
    kind: CallKind = ""
    peer_id: str = ""
    peer_name: str = ""
    peer_area: str = ""
    camera_entity: str = ""
    duplex: DuplexMode = ""
    muted: bool = False
    talking: bool = False
    ws_url: str = ""
    started_at: int = 0

    def as_domain_tuple(self) -> tuple[Any, ...]:
        """Return fields in exact Protocol v1 `intercom_call` domain order."""
        return (
            self.call_id,
            self.state,
            self.kind,
            self.peer_id,
            self.peer_name,
            self.peer_area,
            self.camera_entity,
            self.duplex,
            1 if self.muted else 0,
            1 if self.talking else 0,
            self.ws_url,
            int(self.started_at),
        )


IDLE_CALL_VIEW: Final = DeviceCallView()
