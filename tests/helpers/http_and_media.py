"""Shared HTTP, Multipart, FFmpeg subprocess, Baseline JPEG, and Music Assistant test helpers."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable, Mapping
import io
from types import SimpleNamespace
from typing import Any
from urllib.parse import parse_qs, quote, urlsplit

from aiohttp import MultipartReader
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_PLAYING
from homeassistant.helpers import device_registry as dr
from multidict import CIMultiDict
from PIL import Image

from custom_components.latter.cameras.transcode import (
    compute_grid_cell_size,
    inspect_jpeg_header,
)
from tests.helpers.ble_and_ws import make_jpeg_bytes
from tests.helpers.ha_setup import add_mock_entry, register_device, register_entity


def make_mock_request(
    url: str = "/",
    *,
    remote: str | None = "127.0.0.1",
    headers: Any = None,
) -> Any:
    """Construct a lightweight `aiohttp.web.Request` stub from `url`, `remote`, and `headers`."""
    parsed = urlsplit(url)
    query = {k: v[0] for k, v in parse_qs(parsed.query, keep_blank_values=True).items()}
    return SimpleNamespace(
        query=query,
        headers=CIMultiDict(headers or ()),
        remote=remote,
    )


def make_baseline_420_jpeg(
    width: int,
    height: int,
    color: tuple[int, int, int] = (36, 92, 148),
) -> bytes:
    """Build a valid Baseline 4:2:0 JPEG via Pillow with SOF0 stub fallback."""
    real_raw = make_jpeg_bytes(width, height, color)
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


def make_png_bytes(
    width: int,
    height: int,
    *,
    mode: str = "RGBA",
    color: tuple[int, ...] = (20, 180, 220, 128),
) -> bytes:
    """Create an in-memory PNG image byte buffer via Pillow."""
    buf = io.BytesIO()
    Image.new(mode, (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


def jpeg_dimensions(raw: bytes) -> tuple[int, int]:
    """Return `(width, height)` of a JPEG byte buffer via header inspection or Pillow fallback."""
    _is_b420, w, h = inspect_jpeg_header(raw)
    if w > 0 and h > 0:
        return w, h
    with Image.open(io.BytesIO(raw)) as im:
        return im.size


class MultipartPartMock:
    """In-memory `aiohttp.BodyPartReader` double supporting chunked reads, oversize streams, and release tracking."""

    def __init__(
        self,
        name: str,
        *,
        text_val: str = "",
        file_bytes: bytes | None = None,
        filename: str = "photo.jpg",
        oversize_chunks: int = 0,
    ) -> None:
        self.name = name
        self._text_val = text_val
        self._file_bytes = file_bytes
        self.filename = filename
        self._offset = 0
        self._oversize_chunks = oversize_chunks
        self.released = False

    async def text(self) -> str:
        return self._text_val

    async def read_chunk(self, size: int = 65536) -> bytes:
        if self._oversize_chunks > 0:
            self._oversize_chunks -= 1
            return b"\xff" * size
        buf = self._file_bytes if self._file_bytes is not None else self._text_val.encode("utf-8")
        if self._offset >= len(buf):
            return b""
        chunk = buf[self._offset : self._offset + size]
        self._offset += size
        return chunk

    async def release(self) -> None:
        self.released = True


class NestedMultipartMock(MultipartReader):
    """Lightweight `MultipartReader` subclass for exercising nested-part rejection branches."""

    def __init__(self) -> None:
        self.released = False

    async def release(self) -> None:
        self.released = True


class MultipartReaderMock:
    """Sequential `MultipartReader` double yielding `MultipartPartMock` items."""

    def __init__(self, parts: list[Any]) -> None:
        self._parts = list(parts)

    async def next(self) -> Any:
        return self._parts.pop(0) if self._parts else None


class MultipartRequestMock:
    """Admin/non-admin `aiohttp.web.Request` double for `LatterWallpaperUploadView` tests."""

    def __init__(
        self,
        parts: list[Any] | None = None,
        *,
        query: dict[str, str] | None = None,
        is_admin: bool | None = True,
        content_length: int | None = None,
    ) -> None:
        self._user = SimpleNamespace(is_admin=is_admin) if is_admin is not None else None
        self._parts = parts
        self.query = query or {}
        self.content_length = content_length

    def get(self, key: str, default: Any = None) -> Any:
        if key == "hass_user":
            return self._user
        return default

    async def multipart(self) -> MultipartReaderMock:
        if self._parts is None:
            raise ValueError("Not multipart")
        return MultipartReaderMock(self._parts)


class FakeFfmpegStdout:
    """Async byte stream feeding chunks on demand like an FFmpeg stdout pipe."""

    def __init__(
        self,
        chunks: list[bytes],
        *,
        stall_after: bool = False,
        stall_event: asyncio.Event | None = None,
        read_gate: asyncio.Event | None = None,
        on_read: Callable[[], None] | None = None,
    ) -> None:
        self._chunks = list(chunks)
        self._stall_after = stall_after
        self._stall_event = stall_event
        self._read_gate = read_gate
        self._on_read = on_read
        self._closed = False
        self._gate = asyncio.Event()

    def close(self) -> None:
        self._closed = True
        if self._read_gate is not None:
            self._read_gate.set()
        self._gate.set()

    async def read(self, _n: int = 32768) -> bytes:
        if self._on_read is not None:
            self._on_read()
        if self._read_gate is not None and not self._closed:
            await self._read_gate.wait()
            if self._closed:
                return b""
        if self._chunks:
            if self._stall_after:
                await asyncio.sleep(0.001)
            return self._chunks.pop(0)
        if self._stall_event is not None and not self._closed:
            await self._stall_event.wait()
        elif self._stall_after and not self._closed:
            await self._gate.wait()
        return b""


class FakeFfmpegSubproc:
    """Minimal `asyncio.subprocess.Process` double recording terminate/kill lifecycle calls."""

    def __init__(
        self,
        chunks: list[bytes] | None = None,
        *,
        has_stdout: bool = True,
        stall_after: bool = False,
        returncode: int | None = None,
        hang_terminate: bool = False,
        raise_lookup: bool = False,
        raise_kill_lookup: bool = False,
        stall_event: asyncio.Event | None = None,
        read_gate: asyncio.Event | None = None,
        on_read: Callable[[], None] | None = None,
        wait_delay_s: float = 0.0,
        on_wait_done: asyncio.Event | None = None,
        cancel_first_wait: bool = False,
    ) -> None:
        self.stdout: FakeFfmpegStdout | None = (
            FakeFfmpegStdout(
                chunks or [],
                stall_after=stall_after,
                stall_event=stall_event,
                read_gate=read_gate,
                on_read=on_read,
            )
            if has_stdout
            else None
        )
        self.returncode = returncode
        self.terminated = False
        self.killed = False
        self.wait_calls = 0
        self._hang_terminate = hang_terminate
        self._raise_lookup = raise_lookup
        self._raise_kill_lookup = raise_kill_lookup
        self._wait_delay_s = wait_delay_s
        self._on_wait_done = on_wait_done
        self._cancel_first_wait = cancel_first_wait
        self._wait_gate = asyncio.Event()

    def terminate(self) -> None:
        if self._raise_lookup:
            raise ProcessLookupError("process already exited")
        self.terminated = True
        if self.stdout is not None:
            self.stdout.close()
        if not self._hang_terminate and self._wait_delay_s <= 0.0 and not self._cancel_first_wait:
            self.returncode = 0
            self._wait_gate.set()

    def kill(self) -> None:
        self.killed = True
        self.terminated = True
        if self._raise_kill_lookup:
            raise ProcessLookupError("process already exited")
        self.returncode = -9
        if self.stdout is not None:
            self.stdout.close()
        self._wait_gate.set()

    async def wait(self) -> int:
        self.wait_calls += 1
        if self._cancel_first_wait and self.wait_calls == 1:
            raise asyncio.CancelledError
        if self._wait_delay_s > 0.0 and self.returncode is None:
            try:
                await asyncio.sleep(self._wait_delay_s)
            finally:
                if self.returncode is None:
                    self.returncode = 0
                if self._on_wait_done is not None:
                    self._on_wait_done.set()
            return self.returncode
        if self.returncode is not None:
            return self.returncode
        if self._hang_terminate:
            await self._wait_gate.wait()
            return self.returncode if self.returncode is not None else 0
        self.returncode = 0
        return 0


class MockHttpStreamContent:
    """Async chunked `aiohttp.ClientResponse.content` double."""

    def __init__(
        self,
        payload: bytes = b"",
        *,
        chunks: list[bytes] | None = None,
    ) -> None:
        self._payload = payload
        self._chunks = list(chunks) if chunks is not None else None

    async def iter_chunked(self, size: int = 65536) -> AsyncIterator[bytes]:
        if self._chunks is not None:
            for chunk in self._chunks:
                yield chunk
            return
        for idx in range(0, len(self._payload), size):
            yield self._payload[idx : idx + size]


class MockHttpResponse:
    """Async context-manager `aiohttp.ClientResponse` double supporting `read`, `json`, and `content.iter_chunked`."""

    def __init__(
        self,
        *,
        status: int = 200,
        body: bytes = b"",
        chunks: list[bytes] | None = None,
        json_data: Any = None,
        content_length: int | None = None,
    ) -> None:
        self.status = status
        self._body = b"".join(chunks) if (chunks is not None and not body) else body
        self._json_data = json_data
        self.content_length = content_length
        self.content = MockHttpStreamContent(self._body, chunks=chunks)

    async def __aenter__(self) -> MockHttpResponse:
        return self

    async def __aexit__(self, *_exc: Any) -> None:
        return None

    async def read(self) -> bytes:
        return self._body

    async def json(self) -> Any:
        return self._json_data


class CapturingStreamResponse:
    """In-memory `aiohttp.web.StreamResponse` double capturing streamed MJPEG/WAV chunks."""

    def __init__(self, *, status: int = 200, headers: dict[str, str] | None = None) -> None:
        self.status = status
        self.headers = dict(headers or {})
        self._chunks: list[bytes] = []

    @property
    def body(self) -> bytes:
        return b"".join(self._chunks)

    async def prepare(self, _request: Any) -> CapturingStreamResponse:
        return self

    async def write(self, data: bytes) -> None:
        self._chunks.append(bytes(data))

    async def write_eof(self) -> None:
        return None


class StubIntercomWs:
    """Minimal WebSocket double for `CallHub.attach_ws` / `detach_ws` lifecycle tests."""

    def __init__(self) -> None:
        self.closed = False
        self.sent_bytes: list[bytes] = []

    async def send_bytes(self, payload: bytes) -> None:
        self.sent_bytes.append(bytes(payload))

    async def close(self) -> None:
        self.closed = True


async def no_mjpeg_stream(*_args: Any, **_kwargs: Any) -> None:
    """Stub `camera.async_get_mjpeg_stream` returning `None` to exercise snapshot fallback."""
    return None


async def idle_doorbell_rx_loop(bridge: Any, _cmd: Any) -> None:
    """Park `DoorbellBridge._async_rx_loop` until `_stop_event` fires."""
    await bridge._stop_event.wait()


def measure_grid_tile_bbox(grid_jpeg: bytes, out_w: int, out_h: int, quad_idx: int) -> tuple[int, int] | None:
    """Return `(tile_w, tile_h)` of a bright green `(20, 240, 20)` tile inside quadrant `quad_idx`, or `None`."""
    cell_w, cell_h = compute_grid_cell_size(out_w, out_h)
    margin_x = max(0, (out_w - (cell_w * 2 + 2)) // 2)
    margin_y = max(0, (out_h - (cell_h * 2 + 2)) // 2)
    qx = margin_x + (quad_idx % 2) * (cell_w + 2)
    qy = margin_y + (quad_idx // 2) * (cell_h + 2)
    with Image.open(io.BytesIO(grid_jpeg)) as im:
        crop = im.convert("RGB").crop((qx, qy, qx + cell_w, qy + cell_h))
        r_ch, g_ch, _b_ch = crop.split()
        mask = Image.eval(
            Image.composite(
                g_ch,
                Image.new("L", crop.size, 0),
                r_ch.point(lambda p: 255 if p < 100 else 0),
            ),
            lambda p: 255 if p > 150 else 0,
        )
        bbox = mask.getbbox()
    if bbox is None:
        return None
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def extract_url_sig(url: str) -> str:
    """Extract the `sig` query parameter from a signed Latter HTTP URL."""
    return parse_qs(urlsplit(url).query)["sig"][0]


def mint_camera_preview_url(
    signer_or_owner: Any,
    entity_id: str,
    *,
    target_device: str = "system",
    width: int | None = None,
    height: int | None = None,
    shape: str | None = None,
    rot: int = 0,
    fit: str = "contain",
    query_width: int | None = None,
    query_height: int | None = None,
    query_rot: int | None = None,
    query_fit: str | None = None,
    sig_override: str | None = None,
) -> str:
    """Mint a signed `/api/latter/camera/<target_device>` snapshot/preview URL for tests."""
    is_sys = target_device == "system"
    w = (320 if is_sys else 466) if width is None else width
    h = (180 if is_sys else 466) if height is None else height
    shp = ("square" if is_sys else "circle") if shape is None else shape
    signer = getattr(
        signer_or_owner,
        "url_signer",
        getattr(signer_or_owner, "transport", signer_or_owner),
    )
    sig = (
        sig_override
        if sig_override is not None
        else signer.sign_payload_resource(f"camera:{entity_id}|{w}|{h}|{shp}|{rot}|{fit}")
    )
    params: list[str] = [f"entity_id={quote(entity_id, safe='._-')}"]
    qw = query_width if query_width is not None else (None if is_sys and width is None else w)
    qh = query_height if query_height is not None else (None if is_sys and height is None else h)
    if qw is not None:
        params.append(f"w={qw}")
    if qh is not None:
        params.append(f"h={qh}")
    if not is_sys or shape is not None:
        params.append(f"shape={shp}")
    qr = query_rot if query_rot is not None else (rot if rot else None)
    qf = query_fit if query_fit is not None else (fit if fit != "contain" else None)
    if qr is not None:
        params.append(f"rot={qr}")
    if qf is not None:
        params.append(f"fit={qf}")
    params.append(f"sig={sig}")
    return f"/api/latter/camera/{target_device}?{'&'.join(params)}"


def seed_music_assistant(
    hass: Any,
    *,
    local_speaker: str = "media_player.pocket_assistant_music",
    ma_entity: str = "media_player.ma_pocket",
    queue_id: str = "ma_queue_pocket",
    mac: str = "aa:bb:cc:dd:ee:01",
    with_runtime_mass: bool = True,
    queue_items: list[dict[str, Any]] | None = None,
    supported_features: int = (1 | 2 | 4 | 8 | 16 | 32 | 1024 | 16384 | 32768 | 262144 | 524288),
) -> tuple[Any, SimpleNamespace | None]:
    """Register a loaded Music Assistant config entry, linked entity, and optional `mass` runtime client."""
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="entry_ma_test",
        data={},
    )
    if hasattr(ma_entry, "mock_state"):
        ma_entry.mock_state(hass, ConfigEntryState.LOADED)

    mass_client: SimpleNamespace | None = None
    if with_runtime_mass:
        q_list = list(queue_items or [])
        play_index_calls: list[tuple[str, str]] = []
        move_item_calls: list[tuple[str, str, int]] = []
        delete_item_calls: list[tuple[str, Any]] = []
        fav_set_calls: list[tuple[Any, bool | None]] = []

        async def _play_index(qid: str, index_or_id: str) -> None:
            play_index_calls.append((qid, index_or_id))

        async def _move_item(qid: str, queue_item_id: str, pos_shift: int = 1) -> None:
            move_item_calls.append((qid, queue_item_id, pos_shift))

        async def _delete_item(qid: str, item_id_or_index: Any) -> None:
            delete_item_calls.append((qid, item_id_or_index))

        async def _set_item_favorite(item: Any, favorite: bool | None) -> None:
            fav_set_calls.append((item, favorite))

        async def _get_item_by_uri(uri: str) -> dict[str, Any]:
            return {
                "uri": uri,
                "item_id": "843",
                "media_type": "track",
                "favorite": False,
                "name": "Would?",
            }

        queue_state_obj = SimpleNamespace(
            queue_id=queue_id,
            items=len(q_list),
            current_index=1,
            shuffle_enabled=False,
            repeat_mode=SimpleNamespace(value="off"),
            current_item=(q_list[1] if len(q_list) > 1 else (q_list[0] if q_list else None)),
        )
        player_queues = SimpleNamespace(
            play_index=_play_index,
            move_item=_move_item,
            delete_item=_delete_item,
            get=lambda qid: queue_state_obj if qid == queue_id else None,
            play_index_calls=play_index_calls,
            move_item_calls=move_item_calls,
            delete_item_calls=delete_item_calls,
            queue_state_obj=queue_state_obj,
        )
        music_ctrl = SimpleNamespace(
            set_item_favorite=_set_item_favorite,
            get_item_by_uri=_get_item_by_uri,
            fav_set_calls=fav_set_calls,
        )
        mass_client = SimpleNamespace(
            player_queues=player_queues,
            music=music_ctrl,
            players=SimpleNamespace(get=lambda _uid: None),
        )
        ma_entry.runtime_data = SimpleNamespace(mass=mass_client)

    ma_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        entry_domain="music_assistant",
        connections={(dr.CONNECTION_NETWORK_MAC, mac)},
        identifiers={("music_assistant", queue_id)},
        name="Pocket Assistant MA",
        manufacturer="Latter",
    )
    register_entity(
        hass,
        ma_entity,
        platform="music_assistant",
        device_id=ma_dev.id,
        config_entry=ma_entry,
        unique_id=queue_id,
        original_name="Pocket Assistant MA",
    )
    hass.states.async_set(
        ma_entity,
        STATE_PLAYING,
        {
            "friendly_name": "Pocket Assistant MA",
            "mass_player_type": "player",
            "active_queue": queue_id,
            "media_title": "Would?",
            "media_artist": "Alice In Chains",
            "media_album_name": "Dirt",
            "media_content_id": "library://track/843",
            "media_content_type": "music",
            "media_duration": 208,
            "media_position": 42,
            "volume_level": 0.65,
            "is_volume_muted": False,
            "shuffle": False,
            "repeat": "off",
            "supported_features": supported_features,
        },
    )
    _ = local_speaker
    return ma_entry, mass_client


def seed_ma_player(
    hass: Any,
    *,
    entry_id: str = "entry_ma_cov",
    ma_entity: str = "media_player.ma_pocket",
    queue_id: str = "ma_queue_pocket",
    mac: str = "aa:bb:cc:dd:ee:01",
    device_name: str | None = None,
    runtime_data: Any = None,
    mass_client: Any = None,
    state: str = STATE_PLAYING,
    with_track_metadata: bool = True,
    extra_attrs: dict[str, Any] | None = None,
) -> Any:
    """Register a loaded Music Assistant entry, MAC-matched Device, entity, and live state."""
    ma_entry = hass.config_entries.async_get_entry(entry_id)
    if ma_entry is None:
        ma_entry = add_mock_entry(
            hass,
            domain="music_assistant",
            title="Music Assistant",
            entry_id=entry_id,
            data={},
        )
        if hasattr(ma_entry, "mock_state"):
            ma_entry.mock_state(hass, ConfigEntryState.LOADED)
    if runtime_data is not None:
        ma_entry.runtime_data = runtime_data
    elif mass_client is not None:
        ma_entry.runtime_data = SimpleNamespace(mass=mass_client)

    eff_name = device_name or f"MA {queue_id}"
    ma_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        entry_domain="music_assistant",
        connections={(dr.CONNECTION_NETWORK_MAC, mac)},
        identifiers={("music_assistant", queue_id)},
        name=eff_name,
        manufacturer="Latter",
    )
    register_entity(
        hass,
        ma_entity,
        platform="music_assistant",
        device_id=ma_dev.id,
        config_entry=ma_entry,
        unique_id=queue_id,
        original_name=eff_name,
    )
    attrs: dict[str, Any] = {
        "friendly_name": eff_name,
        "mass_player_type": "player",
        "active_queue": queue_id,
    }
    if with_track_metadata:
        attrs.update(
            {
                "media_title": "Would?",
                "media_artist": "Alice In Chains",
                "media_album_name": "Dirt",
                "media_content_id": "library://track/843",
                "media_content_type": "music",
                "supported_features": (1 | 2 | 4 | 8 | 16 | 32 | 1024 | 16384 | 262144 | 524288),
            }
        )
    if extra_attrs is not None:
        attrs.update(extra_attrs)
    hass.states.async_set(ma_entity, state, attrs)
    return ma_entry


def seed_esphome_speaker(
    hass: Any,
    *,
    entity_id: str = "media_player.desk_speaker_music",
    mac: str = "aa:bb:cc:dd:ee:11",
    slug: str = "desk_speaker",
    device_name: str = "Desk Speaker",
    state: str = "idle",
    extra_attrs: Mapping[str, Any] | None = None,
) -> Any:
    """Register a bound ESPHome device and `media_player` entity."""
    entry_id = f"esp_entry_{slug}"
    esp_entry = hass.config_entries.async_get_entry(entry_id)
    if esp_entry is None:
        esp_entry = add_mock_entry(
            hass,
            domain="esphome",
            title=device_name,
            entry_id=entry_id,
            data={"device_name": slug},
            version=1,
        )
    esp_dev = register_device(
        hass,
        config_entry_id=esp_entry.entry_id,
        entry_domain="esphome",
        connections={(dr.CONNECTION_NETWORK_MAC, mac)},
        identifiers={("esphome", mac)},
        name=device_name,
        manufacturer="Latter",
    )
    register_entity(
        hass,
        entity_id,
        platform="esphome",
        device_id=esp_dev.id,
        config_entry=esp_entry,
        unique_id=f"{slug}_music_uid",
        original_name="Music",
    )
    hass.states.async_set(
        entity_id,
        state,
        {
            "friendly_name": f"{device_name} Music",
            "volume_level": 0.5,
            **(dict(extra_attrs) if extra_attrs else {}),
        },
    )
    return esp_entry


def make_ma_library_handler(
    routes: Mapping[tuple[str, str], list[dict[str, Any]]] | Callable[[Any], list[dict[str, Any]]],
    *,
    favorites: Mapping[str, list[dict[str, Any]]] | None = None,
    calls_out: list[dict[str, Any]] | None = None,
) -> Callable[[Any], dict[str, Any]]:
    """Build a declarative `music_assistant.get_library` service handler."""

    def _handler(call: Any) -> dict[str, Any]:
        if calls_out is not None:
            calls_out.append(dict(call.data))
        if callable(routes):
            return {"items": list(routes(call))}
        mtype = str(call.data.get("media_type") or "")
        if call.data.get("favorite") is True and favorites is not None:
            return {"items": list(favorites.get(mtype, []))}
        search = str(call.data.get("search") or "").strip().lower()
        items = routes.get((mtype, search))
        if items is None:
            items = routes.get((mtype, "*"), [])
        return {"items": list(items)}

    return _handler


def make_ma_track_getter(
    *,
    name: str = "Track",
    metadata: Mapping[str, Any] | None = None,
    calls_out: list[tuple[str, str]] | None = None,
) -> Callable[[str, str], Any]:
    """Build an async `mass.music.get_track(item_id, provider_instance)` double."""

    async def _get_track(item_id: str, provider_instance: str) -> dict[str, Any]:
        if calls_out is not None:
            calls_out.append((item_id, provider_instance))
        return {
            "item_id": item_id,
            "provider": provider_instance,
            "uri": f"{provider_instance}://track/{item_id}",
            "name": name,
            "media_type": "track",
            "metadata": dict(metadata or {}),
        }

    return _get_track


__all__ = [
    "CapturingStreamResponse",
    "FakeFfmpegStdout",
    "FakeFfmpegSubproc",
    "MockHttpResponse",
    "MockHttpStreamContent",
    "MultipartPartMock",
    "MultipartReaderMock",
    "MultipartRequestMock",
    "NestedMultipartMock",
    "StubIntercomWs",
    "extract_url_sig",
    "idle_doorbell_rx_loop",
    "jpeg_dimensions",
    "make_baseline_420_jpeg",
    "make_ma_library_handler",
    "make_ma_track_getter",
    "make_mock_request",
    "make_png_bytes",
    "measure_grid_tile_bbox",
    "mint_camera_preview_url",
    "no_mjpeg_stream",
    "seed_esphome_speaker",
    "seed_ma_player",
    "seed_music_assistant",
]
