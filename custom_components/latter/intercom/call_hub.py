"""Site-scoped `CallHub` managing Device-to-Device, Area hunt-group, and Doorbell two-way calls."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Iterable
import contextlib
import logging
import secrets
import time
from typing import Any, Final

from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.event import async_call_later

from ..cameras.capabilities import resolve_camera_label, resolve_doorbell_targets
from ..const import (
    CONF_DEFAULT_AREA,
    DEFAULT_SITE_ID,
    DOMAIN,
    DOORBELL_NOISE_REDUCTION_LEVELS,
    EVENT_LATTER,
    normalize_noise_reduction,
)
from ..doorbell import (
    async_schedule_door_speaker_restore,
    async_speak_to_doorbell_speaker,
)
from ..hub_registry import iter_coordinators
from ..protocol_codec import (
    clean_proto_text,
    encode_proto_json,
    record_proto_truncation,
)
from ..protocol_specs import PROTOCOL_LIMITS, PROTOCOL_V1_DATA, STUDIO_LIMITS
from ..site_runtime import get_site_runtime, iter_site_runtimes, peek_site_runtime
from .doorbell_bridge import (
    DoorbellBridge,
    async_close_go2rtc_sessions,
    async_sweep_orphaned_go2rtc_streams,
)
from .session import (
    IDLE_CALL_VIEW,
    INTERCOM_FLAG_TALKING,
    INTERCOM_FRAME_MS,
    INTERCOM_MIX_JITTER_MAX_FRAMES,
    INTERCOM_RX_QUEUE_MAX,
    CallParticipant,
    CallSession,
    DeviceCallView,
    DuplexMode,
    normalize_pcm16_frame,
    pack_audio_frame,
    queue_put_drop_oldest,
    sum_pcm16_frames,
    unpack_audio_frame,
)

_LOGGER = logging.getLogger(__name__)

MAX_CONCURRENT_CALLS: Final[int] = int(STUDIO_LIMITS["intercom_calls_max"])
RING_TIMEOUT_S: Final[float] = float(STUDIO_LIMITS["intercom_ring_timeout_s"])
MAX_CALL_DURATION_S: Final[float] = float(STUDIO_LIMITS["intercom_max_duration_s"])
INTERCOM_PEERS_MAX: Final[int] = int(PROTOCOL_LIMITS["intercom_peers_max"])
INTERCOM_PEER_NAME_MAX: Final[int] = int(PROTOCOL_LIMITS["intercom_peer_name_max_bytes"])
_INTERCOM_PEERS_MAX_BODY_BYTES: Final[int] = max(
    512,
    int(PROTOCOL_V1_DATA["domains"]["intercom_peers"]["max_payload_bytes"]) - 96,
)
_WS_DISCONNECT_GRACE_S: Final[float] = 2.0
_MIXER_TICK_S: Final[float] = INTERCOM_FRAME_MS / 1000.0
_MIXER_IDLE_TICKS: Final[int] = 5
_AREA_RESTRICTED_ROLES: Final[frozenset[str]] = frozenset(
    {"guest", "kiosk_area_only"}
)


def _coord_is_dnd_or_bedtime(coord: Any) -> bool:
    """Return True when `coord` currently suppresses incoming calls (DND or Bedtime)."""
    prefs = getattr(coord, "prefs", None)
    if prefs is not None:
        if bool(getattr(prefs, "do_not_disturb", False)):
            return True
        if bool(getattr(prefs, "bedtime_active", False)):
            return True
    data = coord.live_subentry_data() if hasattr(coord, "live_subentry_data") else {}
    return bool(data.get("do_not_disturb")) or bool(data.get("bedtime_active"))


def _coord_is_online(coord: Any) -> bool:
    """Return True when `coord`'s ESPHome transport is online and not hibernating."""
    transport = getattr(coord, "transport", None)
    fn = getattr(transport, "is_device_online", None) or getattr(
        coord, "is_device_online", None
    )
    if callable(fn):
        return bool(fn())
    return True


def _coord_has_aec(coord: Any, explicit_aec: bool | None = None) -> bool:
    """Determine whether `coord` supports full-duplex on-device AEC."""
    if explicit_aec is not None:
        return bool(explicit_aec)
    manifest = getattr(coord, "hardware_manifest", None)
    if isinstance(manifest, dict):
        audio = manifest.get("audio")
        if isinstance(audio, dict) and "aec" in audio:
            return bool(audio.get("aec"))
    return False


def _coord_area_info(hass: HomeAssistant, coord: Any) -> tuple[str, str]:
    """Return `(area_id, area_name)` for `coord`."""
    pres = getattr(coord, "presence", None)
    area_id = str(getattr(pres, "active_area_id", "") or "").strip()
    if not area_id:
        area_id = str(getattr(pres, "configured_default_area", "") or "").strip()
    if not area_id and hasattr(coord, "get_opt"):
        area_id = str(coord.get_opt(CONF_DEFAULT_AREA, "") or "").strip()
    if not area_id:
        return ("", "")
    entry = ar.async_get(hass).async_get_area(area_id)
    return (area_id, str(entry.name) if entry is not None else area_id)


def _select_doorbell_camera(
    coord: Any, camera_entity: str | None, camera_index: int | None
) -> str:
    """Resolve and validate the target camera entity against `coord`'s visible camera allow-list."""
    ic = coord.intercom
    cams = list(coord.cfg.visible_camera_entities or ())
    explicit_cam = (camera_entity or "").strip()
    if explicit_cam and explicit_cam not in set(cams):
        raise ServiceValidationError(
            f"Camera '{explicit_cam}' is not configured as visible on {coord.device_title}.",
            translation_domain=DOMAIN,
            translation_key="not_supported",
        )
    if camera_index is not None and cams and not isinstance(camera_index, bool):
        try:
            idx = max(0, min(len(cams) - 1, int(camera_index)))
            ic.active_carousel_camera = cams[idx]
        except (TypeError, ValueError):
            pass

    cam_set = set(cams)
    active_cam = (
        ic.active_carousel_camera if ic.active_carousel_camera in cam_set else ""
    )
    default_cam = (
        coord.cfg.camera_entity if coord.cfg.camera_entity in cam_set else ""
    )
    cam_ent = explicit_cam or active_cam or default_cam or (cams[0] if cams else "")
    if cam_ent:
        ic.active_carousel_camera = cam_ent
    return cam_ent


def _caller_allowed_area_ids(hass: HomeAssistant, coord: Any) -> set[str] | None:
    """Return permitted `area_id` set when `coord`'s role restricts cross-Area intercom, else `None`."""
    explicit = getattr(coord, "intercom_allowed_areas", None)
    if isinstance(explicit, (set, frozenset, list, tuple)):
        return {str(a).strip() for a in explicit if str(a).strip()}
    role = str(getattr(coord, "assigned_role", "") or "").strip().lower()
    if not role and hasattr(coord, "live_subentry_data"):
        data = coord.live_subentry_data()
        if isinstance(data, dict):
            role = str(data.get("assigned_role") or "").strip().lower()
    if role in _AREA_RESTRICTED_ROLES:
        own_area_id, _own_name = _coord_area_info(hass, coord)
        return {own_area_id} if own_area_id else set()
    return None


def _pop_multiparty_mix_batch(sess: CallSession) -> dict[str, bytes]:
    """Pop at most one 20 ms PCM16 frame per non-empty sender jitter deque, pruning drained entries."""
    batch: dict[str, bytes] = {}
    empty_senders: list[str] = []
    for src_sid, sender_q in sess.mix_buffers.items():
        if sender_q:
            batch[src_sid] = sender_q.popleft()
        if not sender_q:
            empty_senders.append(src_sid)
    for src_sid in empty_senders:
        sess.mix_buffers.pop(src_sid, None)
    return batch


class CallHub:
    """Site-scoped coordinator for live Device-to-Device, Area, and Doorbell audio calls."""

    def __init__(
        self,
        hass: HomeAssistant,
        *,
        site_id: str = DEFAULT_SITE_ID,
    ) -> None:
        """Initialize the Site `CallHub`."""
        self._hass = hass
        self.site_id = site_id
        self._lock = asyncio.Lock()
        self._sessions: dict[str, CallSession] = {}
        self._device_call: dict[str, str] = {}

    def _site_display_coordinators(self) -> list[Any]:
        return [
            c
            for c in iter_coordinators(self._hass)
            if not getattr(c, "is_ble_tag", False)
            and getattr(c, "site_id", DEFAULT_SITE_ID) == self.site_id
        ]

    def _coord_by_slug(self, slug: str) -> Any | None:
        norm = str(slug or "").strip().lower()
        for c in self._site_display_coordinators():
            if str(c.device_slug).lower() == norm:
                return c
        return None

    def _invalidate_devices_call(
        self, subentry_ids: Iterable[str], *, immediate: bool = True
    ) -> None:
        targets = set(subentry_ids)
        for c in self._site_display_coordinators():
            if c.subentry_id in targets:
                c.domain_cache.invalidate("intercom_call", immediate=immediate)

    def invalidate_site_peers(self) -> None:
        """Invalidate `intercom_peers` on all Site display coordinators."""
        for c in self._site_display_coordinators():
            c.domain_cache.invalidate("intercom_peers")

    def _force_push_device_call_idle(self, coord: Any) -> None:
        """Force an immediate `intercom_call` push to clear optimistic firmware state."""
        transport = getattr(coord, "transport", None)
        if transport is not None:
            packer = getattr(transport, "packer", None)
            if packer is not None:
                packer.bump_domain_rev("intercom_call")
            last_pushed = getattr(transport, "last_pushed_proto", None)
            if isinstance(last_pushed, dict):
                last_pushed.pop("intercom_call", None)
        coord.domain_cache.invalidate("intercom_call", immediate=True)

    def _new_call_id(self) -> str:
        return f"c_{secrets.token_hex(6)}"

    def _make_participant(
        self,
        coord: Any,
        *,
        role: str,
        duplex: DuplexMode,
        aec_available: bool,
    ) -> CallParticipant:
        area_id, area_name = _coord_area_info(self._hass, coord)
        return CallParticipant(
            subentry_id=coord.subentry_id,
            device_slug=str(coord.device_slug),
            device_name=clean_proto_text(coord.device_title, INTERCOM_PEER_NAME_MAX),
            area_id=area_id,
            area_name=clean_proto_text(area_name, INTERCOM_PEER_NAME_MAX),
            role="caller" if role == "caller" else "callee",
            duplex=duplex,
            muted=False,
            talking=(duplex == "full"),
            aec_available=aec_available,
        )

    def has_active_call(self, subentry_id: str) -> bool:
        """Return True when `subentry_id` is currently ringing or active in any call."""
        return subentry_id in self._device_call

    def get_session(self, call_id: str) -> CallSession | None:
        """Return the `CallSession` for `call_id`, or `None`."""
        return self._sessions.get(call_id)

    def active_call_summaries(self) -> list[dict[str, Any]]:
        """Return lightweight read-only summaries of active/ringing calls for Studio & Diagnostics."""
        return [
            {
                "call_id": sess.call_id,
                "kind": sess.kind,
                "state": sess.state,
                "target_id": sess.target_id,
                "target_name": sess.target_name,
                "camera_entity": sess.camera_entity,
                "started_at": sess.started_at_epoch,
                "participants": [
                    {
                        "device_slug": p.device_slug,
                        "device_name": p.device_name,
                        "role": p.role,
                        "duplex": p.duplex,
                        "muted": p.muted,
                        "talking": p.talking,
                        "connected": p.connected,
                    }
                    for p in sess.participants.values()
                ],
            }
            for sess in self._sessions.values()
        ]

    def build_device_call_view(self, coord: Any) -> DeviceCallView:
        """Compute the Protocol v1 `intercom_call` view for `coord`."""
        call_id = self._device_call.get(coord.subentry_id)
        if not call_id:
            return IDLE_CALL_VIEW
        sess = self._sessions.get(call_id)
        if sess is None:
            return IDLE_CALL_VIEW
        part = sess.participants.get(coord.subentry_id)
        if part is None:
            return IDLE_CALL_VIEW

        if sess.kind == "doorbell":
            peer_id = sess.camera_entity
            peer_name = sess.target_name
            peer_area = sess.target_area
            dev_state = sess.state
        elif sess.state == "active" and len(sess.participants) > 2:
            others = [
                p for sid, p in sess.participants.items() if sid != coord.subentry_id
            ]
            lead = others[0]
            peer_id = sess.target_id or lead.device_slug
            peer_name = clean_proto_text(
                f"{lead.device_name} +{len(others) - 1}",
                INTERCOM_PEER_NAME_MAX,
            )
            peer_area = sess.target_area or lead.area_name
            dev_state = "active"
        elif part.role == "caller":
            peer = next(
                (p for sid, p in sess.participants.items() if sid != coord.subentry_id),
                None,
            )
            peer_id = peer.device_slug if (sess.state == "active" and peer) else sess.target_id
            peer_name = (
                peer.device_name if (sess.state == "active" and peer) else sess.target_name
            )
            peer_area = peer.area_name if (sess.state == "active" and peer) else sess.target_area
            dev_state = "active" if sess.state == "active" else "ringing_out"
        else:
            caller = sess.participants.get(sess.caller_subentry_id)
            peer_id = caller.device_slug if caller else ""
            peer_name = caller.device_name if caller else "Intercom"
            peer_area = caller.area_name if caller else ""
            dev_state = "active" if sess.state == "active" else "ringing_in"

        if dev_state == "active":
            # Cache the signed WS URL per participant for the call's lifetime
            # (MAX_CALL_DURATION_S = 300 s < ON_DEMAND_TTL_SECONDS = 600 s) so
            # mute/PTT/domain rebuilds never rotate `exp`/`sig` and tear down
            # the live audio socket mid-sentence.
            if not part.ws_url:
                part.ws_url = coord.transport.build_intercom_ws_url(sess.call_id)
            ws_url = part.ws_url
        else:
            ws_url = ""
        return DeviceCallView(
            call_id=sess.call_id,
            state=dev_state,
            kind=sess.kind,
            peer_id=peer_id,
            peer_name=peer_name,
            peer_area=peer_area,
            camera_entity=sess.camera_entity,
            duplex=part.duplex,
            muted=part.muted,
            talking=part.talking,
            ws_url=ws_url,
            started_at=sess.started_at_epoch if dev_state == "active" else 0,
        )

    def build_peers_list(self, coord: Any) -> list[dict[str, str]]:
        """Build the callable Latter Devices + Areas list (`[{id, n, a, k, s}]`) for `coord`."""
        device_peers: list[dict[str, str]] = []
        area_counts: dict[str, tuple[str, int, int]] = {}
        allowed_areas = _caller_allowed_area_ids(self._hass, coord)

        for other in self._site_display_coordinators():
            if other.subentry_id == coord.subentry_id:
                continue
            area_id, area_name = _coord_area_info(self._hass, other)
            if allowed_areas is not None and area_id not in allowed_areas:
                continue
            online = _coord_is_online(other)
            busy = other.subentry_id in self._device_call
            dnd = _coord_is_dnd_or_bedtime(other)
            if not online:
                status = "o"
            elif busy:
                status = "b"
            elif dnd:
                status = "d"
            else:
                status = "r"

            if area_id:
                prev_name, prev_total, prev_ready = area_counts.get(
                    area_id, (area_name or area_id, 0, 0)
                )
                area_counts[area_id] = (
                    prev_name,
                    prev_total + 1,
                    prev_ready + (1 if status == "r" else 0),
                )

            device_peers.append(
                {
                    "id": str(other.device_slug),
                    "n": clean_proto_text(other.device_title, INTERCOM_PEER_NAME_MAX),
                    "a": clean_proto_text(area_name, INTERCOM_PEER_NAME_MAX),
                    "k": "d",
                    "s": status,
                }
            )

        area_peers: list[dict[str, str]] = [
            {
                "id": area_id,
                "n": clean_proto_text(area_name, INTERCOM_PEER_NAME_MAX),
                "a": f"{total_cnt}",
                "k": "a",
                "s": "r" if ready_cnt > 0 else "d",
            }
            for area_id, (area_name, total_cnt, ready_cnt) in sorted(
                area_counts.items(), key=lambda kv: kv[1][0].lower()
            )
        ]

        # Partition INTERCOM_PEERS_MAX so callable Areas are never starved by Device-first truncation.
        total_candidates = len(device_peers) + len(area_peers)
        dropped = 0
        if total_candidates > INTERCOM_PEERS_MAX:
            reserved_areas = min(len(area_peers), INTERCOM_PEERS_MAX // 2)
            kept_devices = min(
                len(device_peers), INTERCOM_PEERS_MAX - reserved_areas
            )
            kept_areas = min(
                len(area_peers), INTERCOM_PEERS_MAX - kept_devices
            )
            status_rank = {"r": 0, "b": 1, "d": 2, "o": 3}
            device_peers = sorted(
                device_peers,
                key=lambda item: (status_rank.get(item["s"], 4), item["n"].lower()),
            )[:kept_devices]
            area_peers = area_peers[:kept_areas]
            dropped += total_candidates - (len(device_peers) + len(area_peers))

        peers = device_peers + area_peers
        while (
            peers
            and len(encode_proto_json({"peers": peers}).encode("utf-8"))
            > _INTERCOM_PEERS_MAX_BODY_BYTES
        ):
            if len(device_peers) > len(area_peers) and device_peers:
                device_peers.pop()
            elif area_peers:
                area_peers.pop()
            else:
                device_peers.pop()
            peers = device_peers + area_peers
            dropped += 1
        if dropped > 0:
            record_proto_truncation("intercom_peers.peers", dropped)
        return peers

    def _schedule_ring_timeout(self, sess: CallSession) -> None:
        @callback
        def _on_ring_timeout(_now: Any) -> None:
            self._hass.async_create_background_task(
                self._async_end_session(sess.call_id, reason="ring_timeout"),
                f"latter_intercom_ring_timeout_{sess.call_id}",
            )

        sess.ring_timer_unsub = async_call_later(
            self._hass, RING_TIMEOUT_S, _on_ring_timeout
        )

    def _schedule_max_duration(self, sess: CallSession) -> None:
        if sess.ring_timer_unsub is not None:
            sess.ring_timer_unsub()
            sess.ring_timer_unsub = None

        @callback
        def _on_max_duration(_now: Any) -> None:
            self._hass.async_create_background_task(
                self._async_end_session(sess.call_id, reason="max_duration"),
                f"latter_intercom_max_dur_{sess.call_id}",
            )

        sess.max_duration_unsub = async_call_later(
            self._hass, MAX_CALL_DURATION_S, _on_max_duration
        )

    async def async_handle_rpc(
        self, coord: Any, data: dict[str, object]
    ) -> dict[str, object]:
        """Dispatch a bound `intercom_call` RPC action from `coord`."""
        action = str(data.get("action") or "").strip().lower()
        call_id = str(data.get("call_id") or "").strip()
        target_id = str(data.get("target_id") or "").strip()
        cam_ent = str(data.get("camera_entity") or "").strip() or None
        raw_idx = data.get("camera_index")
        cam_idx: int | None = None
        if raw_idx is not None and str(raw_idx).strip() != "":
            try:
                cam_idx = int(str(raw_idx))
            except ValueError:
                cam_idx = None
        message = str(data.get("message") or "").strip()
        nr_level = str(data.get("noise_reduction") or "").strip().lower() or None
        raw_aec = data.get("aec_available")
        aec_opt: bool | None = (
            None
            if raw_aec is None or str(raw_aec).strip() == ""
            else str(raw_aec).strip().lower() in ("1", "true", "yes", "on")
        )

        if action == "call_device":
            res = await self.async_start_device_call(
                coord, target_id, aec_available=aec_opt
            )
            if (
                res.get("status") not in ("ringing", "active")
                and coord.subentry_id not in self._device_call
            ):
                self._force_push_device_call_idle(coord)
            return res
        if action == "call_area":
            res = await self.async_start_area_call(
                coord, target_id, aec_available=aec_opt
            )
            if (
                res.get("status") not in ("ringing", "active")
                and coord.subentry_id not in self._device_call
            ):
                self._force_push_device_call_idle(coord)
            return res
        if action in ("call_doorbell", "listen_doorbell"):
            res = await self.async_start_doorbell_call(
                coord,
                camera_entity=cam_ent,
                camera_index=cam_idx,
                listen_only=(action == "listen_doorbell"),
                noise_reduction=nr_level,
                aec_available=aec_opt,
            )
            if (
                res.get("status") not in ("ringing", "active")
                and coord.subentry_id not in self._device_call
            ):
                self._force_push_device_call_idle(coord)
            return res
        if action == "answer":
            return await self.async_answer_call(
                coord, call_id, aec_available=aec_opt
            )
        if action == "decline":
            return await self.async_decline_call(coord, call_id)
        if action == "hangup":
            return await self.async_hangup_call(coord, call_id)
        if action in ("mute", "unmute"):
            return await self.async_set_mute(
                coord, call_id, muted=(action == "mute")
            )
        if action in ("ptt_start", "ptt_stop"):
            return await self.async_set_ptt(
                coord, call_id, talking=(action == "ptt_start")
            )
        if action == "quick_reply":
            return await self.async_quick_reply(
                coord,
                camera_entity=cam_ent,
                camera_index=cam_idx,
                message=message,
            )
        raise ServiceValidationError(
            f"Unsupported intercom_call action '{action}'.",
            translation_domain=DOMAIN,
            translation_key="not_supported",
        )

    async def async_start_device_call(
        self,
        caller_coord: Any,
        target_slug: str,
        *,
        aec_available: bool | None = None,
    ) -> dict[str, object]:
        """Ring a specific Latter Device for a two-way intercom call."""
        target = self._coord_by_slug(target_slug)
        if target is None or target.subentry_id == caller_coord.subentry_id:
            return {"status": "unavailable", "reason": "target_not_found"}
        allowed_areas = _caller_allowed_area_ids(self._hass, caller_coord)
        if (
            allowed_areas is not None
            and _coord_area_info(self._hass, target)[0] not in allowed_areas
        ):
            return {"status": "forbidden", "reason": "role_restricted"}
        if not _coord_is_online(target):
            return {"status": "unavailable", "reason": "offline"}
        if _coord_is_dnd_or_bedtime(target):
            return {"status": "unavailable", "reason": "dnd"}

        async with self._lock:
            if (
                caller_coord.subentry_id in self._device_call
                or target.subentry_id in self._device_call
            ):
                return {"status": "busy", "reason": "busy"}
            if len(self._sessions) >= MAX_CONCURRENT_CALLS:
                return {"status": "busy", "reason": "call_limit"}

            caller_aec = _coord_has_aec(caller_coord, aec_available)
            callee_aec = _coord_has_aec(target)
            call_id = self._new_call_id()
            _tid, t_area = _coord_area_info(self._hass, target)
            sess = CallSession(
                call_id=call_id,
                kind="device",
                state="ringing_out",
                caller_subentry_id=caller_coord.subentry_id,
                target_id=str(target.device_slug),
                target_name=clean_proto_text(
                    target.device_title, INTERCOM_PEER_NAME_MAX
                ),
                target_area=clean_proto_text(t_area, INTERCOM_PEER_NAME_MAX),
                created_at_mono=time.monotonic(),
            )
            sess.participants[caller_coord.subentry_id] = self._make_participant(
                caller_coord,
                role="caller",
                duplex="full" if caller_aec else "ptt",
                aec_available=caller_aec,
            )
            sess.participants[target.subentry_id] = self._make_participant(
                target,
                role="callee",
                duplex="full" if callee_aec else "ptt",
                aec_available=callee_aec,
            )
            sess.ringing_subentries.add(target.subentry_id)
            self._sessions[call_id] = sess
            self._device_call[caller_coord.subentry_id] = call_id
            self._device_call[target.subentry_id] = call_id
            self._schedule_ring_timeout(sess)

        self._invalidate_devices_call(
            (caller_coord.subentry_id, target.subentry_id)
        )
        self.invalidate_site_peers()
        return {"status": "ringing", "call_id": call_id, "target": target.device_slug}

    async def async_start_area_call(
        self,
        caller_coord: Any,
        area_id: str,
        *,
        aec_available: bool | None = None,
    ) -> dict[str, object]:
        """Ring all online, available Latter Devices in `area_id` (first to answer connects)."""
        clean_area = str(area_id or "").strip()
        if not clean_area:
            return {"status": "unavailable", "reason": "area_not_found"}
        allowed_areas = _caller_allowed_area_ids(self._hass, caller_coord)
        if allowed_areas is not None and clean_area not in allowed_areas:
            return {"status": "forbidden", "reason": "role_restricted"}

        candidates = [
            c
            for c in self._site_display_coordinators()
            if c.subentry_id != caller_coord.subentry_id
            and _coord_area_info(self._hass, c)[0] == clean_area
            and _coord_is_online(c)
            and not _coord_is_dnd_or_bedtime(c)
        ]
        if not candidates:
            return {"status": "unavailable", "reason": "no_available_devices"}

        area_entry = ar.async_get(self._hass).async_get_area(clean_area)
        area_name = str(area_entry.name) if area_entry is not None else clean_area

        async with self._lock:
            if caller_coord.subentry_id in self._device_call:
                return {"status": "busy", "reason": "busy"}
            if len(self._sessions) >= MAX_CONCURRENT_CALLS:
                return {"status": "busy", "reason": "call_limit"}
            ringers = [
                c for c in candidates if c.subentry_id not in self._device_call
            ]
            if not ringers:
                return {"status": "busy", "reason": "busy"}

            caller_aec = _coord_has_aec(caller_coord, aec_available)
            call_id = self._new_call_id()
            sess = CallSession(
                call_id=call_id,
                kind="area",
                state="ringing_out",
                caller_subentry_id=caller_coord.subentry_id,
                target_id=clean_area,
                target_name=clean_proto_text(area_name, INTERCOM_PEER_NAME_MAX),
                created_at_mono=time.monotonic(),
            )
            sess.participants[caller_coord.subentry_id] = self._make_participant(
                caller_coord,
                role="caller",
                duplex="full" if caller_aec else "ptt",
                aec_available=caller_aec,
            )
            self._device_call[caller_coord.subentry_id] = call_id
            notify_ids = [caller_coord.subentry_id]
            for ringer in ringers:
                r_aec = _coord_has_aec(ringer)
                sess.participants[ringer.subentry_id] = self._make_participant(
                    ringer,
                    role="callee",
                    duplex="full" if r_aec else "ptt",
                    aec_available=r_aec,
                )
                sess.ringing_subentries.add(ringer.subentry_id)
                self._device_call[ringer.subentry_id] = call_id
                notify_ids.append(ringer.subentry_id)

            self._sessions[call_id] = sess
            self._schedule_ring_timeout(sess)

        self._invalidate_devices_call(notify_ids)
        self.invalidate_site_peers()
        return {
            "status": "ringing",
            "call_id": call_id,
            "target": clean_area,
            "ringing_count": len(ringers),
        }

    async def async_start_doorbell_call(
        self,
        caller_coord: Any,
        *,
        camera_entity: str | None = None,
        camera_index: int | None = None,
        listen_only: bool = False,
        noise_reduction: str | None = None,
        aec_available: bool | None = None,
    ) -> dict[str, object]:
        """Start or upgrade a live doorbell listen/two-way audio session."""
        if (
            noise_reduction
            and noise_reduction in DOORBELL_NOISE_REDUCTION_LEVELS
        ):
            caller_coord.intercom.doorbell_noise_reduction = noise_reduction
        nr_norm = normalize_noise_reduction(
            caller_coord.intercom.doorbell_noise_reduction
        )
        cam_ent = _select_doorbell_camera(caller_coord, camera_entity, camera_index)
        if not cam_ent:
            return {"status": "unavailable", "reason": "no_camera"}

        caller_aec = _coord_has_aec(caller_coord, aec_available)
        desired_duplex: DuplexMode = (
            "listen" if listen_only else ("full" if caller_aec else "ptt")
        )

        # Fast-path upgrade/downgrade if caller is already on the same doorbell call
        upgrade_bridge: DoorbellBridge | None = None
        upgrade_call_id = ""
        async with self._lock:
            existing_id = self._device_call.get(caller_coord.subentry_id)
            if existing_id:
                existing = self._sessions.get(existing_id)
                if (
                    existing is not None
                    and existing.kind == "doorbell"
                    and existing.camera_entity == cam_ent
                ):
                    part = existing.participants.get(caller_coord.subentry_id)
                    if part is not None:
                        part.duplex = desired_duplex
                        part.aec_available = caller_aec
                        part.muted = False
                        part.talking = desired_duplex == "full"
                    if isinstance(existing.doorbell_bridge, DoorbellBridge):
                        existing.doorbell_bridge.set_talking(
                            desired_duplex == "full"
                        )
                        if not listen_only:
                            upgrade_bridge = existing.doorbell_bridge
                    upgrade_call_id = existing.call_id

        if upgrade_call_id:
            if upgrade_bridge is not None:
                await upgrade_bridge.async_enable_uplink()
            self._invalidate_devices_call((caller_coord.subentry_id,))
            return {
                "status": "active",
                "call_id": upgrade_call_id,
                "camera_entity": cam_ent,
                "duplex": desired_duplex,
            }

        # End any other call on this device before starting a doorbell session
        if caller_coord.subentry_id in self._device_call:
            await self.async_hangup_call(caller_coord)

        # Sweep any orphaned go2rtc temp streams once per HA session before creating a new bridge
        active_go2rtc = {
            f"latter_ic_{cid}"
            for cid, s in self._sessions.items()
            if s.kind == "doorbell"
        }
        await async_sweep_orphaned_go2rtc_streams(self._hass, active_go2rtc)

        async with self._lock:
            if caller_coord.subentry_id in self._device_call:
                return {"status": "busy", "reason": "busy"}
            if len(self._sessions) >= MAX_CONCURRENT_CALLS:
                return {"status": "busy", "reason": "call_limit"}

            call_id = self._new_call_id()
            cam_label = resolve_camera_label(
                self._hass,
                cam_ent,
                caller_coord.cfg.camera_configs,
                max_bytes=INTERCOM_PEER_NAME_MAX,
            )
            tx_url = caller_coord.transport.build_intercom_doorbell_tx_url(call_id)
            sess = CallSession(
                call_id=call_id,
                kind="doorbell",
                state="active",
                caller_subentry_id=caller_coord.subentry_id,
                target_id=cam_ent,
                target_name=cam_label,
                camera_entity=cam_ent,
                noise_reduction=nr_norm,
                created_at_mono=time.monotonic(),
                started_at_epoch=int(time.time()),
            )
            sess.participants[caller_coord.subentry_id] = self._make_participant(
                caller_coord,
                role="caller",
                duplex=desired_duplex,
                aec_available=caller_aec,
            )

            def _on_downlink_pcm(pcm: bytes) -> None:
                self._push_doorbell_downlink(call_id, pcm)

            def _on_bridge_closed() -> None:
                self._hass.async_create_background_task(
                    self._async_end_session(call_id, reason="doorbell_ended"),
                    f"latter_intercom_db_end_{call_id}",
                )

            site = get_site_runtime(self._hass, self.site_id)
            bridge = DoorbellBridge(
                self._hass,
                call_id=call_id,
                camera_entity=cam_ent,
                noise_reduction=nr_norm,
                two_way=not listen_only,
                tx_stream_url=tx_url,
                media_budget=site.media_budget,
                volume_overrides=dict(caller_coord.cfg.volume_overrides or {}),
                talking=(desired_duplex == "full"),
                on_downlink_pcm=_on_downlink_pcm,
                on_closed=_on_bridge_closed,
            )
            # Register session + bridge BEFORE bridge.async_start() so immediate
            # go2rtc / media_player fetches to /api/latter/intercom/tx/{call_id} succeed.
            sess.doorbell_bridge = bridge
            self._sessions[call_id] = sess
            self._device_call[caller_coord.subentry_id] = call_id
            self._schedule_max_duration(sess)

        try:
            started = await bridge.async_start()
        except BaseException:
            await self._async_end_session(call_id, reason="start_error")
            raise
        if not started:
            reason = bridge.start_failure_reason or "audio_budget_full"
            await self._async_end_session(call_id, reason=reason)
            return {
                "status": "busy" if reason == "audio_budget_full" else "unavailable",
                "reason": reason,
            }

        self._invalidate_devices_call((caller_coord.subentry_id,))
        self.invalidate_site_peers()
        return {
            "status": "active",
            "call_id": call_id,
            "camera_entity": cam_ent,
            "duplex": desired_duplex,
            "uplink_mode": bridge.uplink_mode,
        }

    async def async_answer_call(
        self,
        callee_coord: Any,
        call_id: str,
        *,
        aec_available: bool | None = None,
    ) -> dict[str, object]:
        """Answer an incoming call; cancels any sibling ringers in an Area hunt group."""
        notify_ids: list[str] = []
        async with self._lock:
            eff_id = call_id or self._device_call.get(callee_coord.subentry_id, "")
            sess = self._sessions.get(eff_id)
            if sess is None or callee_coord.subentry_id not in sess.ringing_subentries:
                return {"status": "not_found"}

            callee_aec = _coord_has_aec(callee_coord, aec_available)
            callee_part = sess.participants[callee_coord.subentry_id]
            callee_part.aec_available = callee_aec
            callee_part.duplex = "full" if callee_aec else "ptt"
            callee_part.muted = False
            callee_part.talking = callee_part.duplex == "full"

            # Release all sibling hunt-group ringers
            siblings = [
                sid
                for sid in sess.ringing_subentries
                if sid != callee_coord.subentry_id
            ]
            for sid in siblings:
                sess.participants.pop(sid, None)
                if self._device_call.get(sid) == eff_id:
                    self._device_call.pop(sid, None)
                notify_ids.append(sid)

            sess.ringing_subentries.clear()
            sess.state = "active"
            sess.started_at_epoch = int(time.time())
            self._schedule_max_duration(sess)
            notify_ids.extend(sess.participants.keys())

        self._invalidate_devices_call(notify_ids)
        self.invalidate_site_peers()
        self._hass.bus.async_fire(
            EVENT_LATTER,
            {
                "type": "intercom_call_active",
                "call_id": eff_id,
                "device_slug": callee_coord.device_slug,
            },
        )
        return {"status": "active", "call_id": eff_id}

    async def async_decline_call(
        self, callee_coord: Any, call_id: str
    ) -> dict[str, object]:
        """Decline an incoming call (ends the call if no other ringers remain)."""
        end_call_id = ""
        async with self._lock:
            eff_id = call_id or self._device_call.get(callee_coord.subentry_id, "")
            sess = self._sessions.get(eff_id)
            if sess is None or callee_coord.subentry_id not in sess.ringing_subentries:
                return {"status": "idle"}

            sess.ringing_subentries.discard(callee_coord.subentry_id)
            sess.participants.pop(callee_coord.subentry_id, None)
            if self._device_call.get(callee_coord.subentry_id) == eff_id:
                self._device_call.pop(callee_coord.subentry_id, None)
            if not sess.ringing_subentries:
                end_call_id = eff_id

        self._invalidate_devices_call((callee_coord.subentry_id,))
        if end_call_id:
            await self._async_end_session(end_call_id, reason="declined")
        else:
            self.invalidate_site_peers()
        return {"status": "declined", "call_id": eff_id}

    async def async_hangup_call(
        self, coord: Any, call_id: str = ""
    ) -> dict[str, object]:
        """End any active or ringing call involving `coord`."""
        eff_id = call_id or self._device_call.get(coord.subentry_id, "")
        if not eff_id:
            return {"status": "idle"}
        sess = self._sessions.get(eff_id)
        if sess is None or coord.subentry_id not in sess.participants:
            return {"status": "idle"}
        await self._async_end_session(eff_id, reason="hangup")
        return {"status": "ended", "call_id": eff_id}

    async def async_set_mute(
        self, coord: Any, call_id: str, *, muted: bool
    ) -> dict[str, object]:
        """Mute or unmute `coord`'s microphone on its active call."""
        async with self._lock:
            eff_id = call_id or self._device_call.get(coord.subentry_id, "")
            sess = self._sessions.get(eff_id)
            if sess is None:
                return {"status": "idle"}
            part = sess.participants.get(coord.subentry_id)
            if part is None:
                return {"status": "idle"}
            part.muted = bool(muted)
            if part.muted:
                part.talking = False
            elif part.duplex == "full":
                part.talking = True
            if isinstance(sess.doorbell_bridge, DoorbellBridge):
                sess.doorbell_bridge.set_talking(part.talking)
        self._invalidate_devices_call((coord.subentry_id,))
        return {"status": "ok", "call_id": eff_id, "muted": bool(muted)}

    async def async_set_ptt(
        self, coord: Any, call_id: str, *, talking: bool
    ) -> dict[str, object]:
        """Toggle Push-to-Talk / Tap-to-Talk transmit state on non-AEC devices."""
        async with self._lock:
            eff_id = call_id or self._device_call.get(coord.subentry_id, "")
            sess = self._sessions.get(eff_id)
            if sess is None:
                return {"status": "idle"}
            part = sess.participants.get(coord.subentry_id)
            if part is None or part.duplex == "listen":
                return {"status": "idle"}
            part.talking = bool(talking) and not part.muted
            if isinstance(sess.doorbell_bridge, DoorbellBridge):
                sess.doorbell_bridge.set_talking(part.talking)
        self._invalidate_devices_call((coord.subentry_id,))
        return {"status": "ok", "call_id": eff_id, "talking": part.talking}

    async def async_quick_reply(
        self,
        coord: Any,
        *,
        camera_entity: str | None = None,
        camera_index: int | None = None,
        message: str = "",
    ) -> dict[str, object]:
        """Play a 1-tap canned TTS quick reply phrase on the doorbell's door speaker."""
        cam_ent = _select_doorbell_camera(coord, camera_entity, camera_index)
        target_info = resolve_doorbell_targets(
            self._hass, cam_ent, coord.cfg.volume_overrides
        )
        door_spk = str(target_info.get("door_speaker") or "").strip()
        if not door_spk:
            return {"status": "unavailable", "reason": "no_door_speaker", **target_info}
        prev_vol = await async_speak_to_doorbell_speaker(
            self._hass,
            door_spk,
            message,
            tts_lead_in=bool(target_info.get("tts_lead_in")),
        )
        async_schedule_door_speaker_restore(
            self._hass, coord, door_spk, message, prev_vol
        )
        return {"status": "ok", **target_info}

    async def _async_end_session(self, call_id: str, *, reason: str) -> None:
        ws_to_close: list[Any] = []
        notify_ids: list[str] = []
        bridge: DoorbellBridge | None = None

        async with self._lock:
            sess = self._sessions.pop(call_id, None)
            if sess is None:
                return
            sess.cancel_timers()
            if isinstance(sess.doorbell_bridge, DoorbellBridge):
                bridge = sess.doorbell_bridge
                sess.doorbell_bridge = None
            for sid, part in sess.participants.items():
                if self._device_call.get(sid) == call_id:
                    self._device_call.pop(sid, None)
                if part.ws is not None:
                    ws_to_close.append(part.ws)
                    part.ws = None
                notify_ids.append(sid)
            sess.participants.clear()
            sess.ringing_subentries.clear()

        if bridge is not None:
            await bridge.async_stop()
        for ws in ws_to_close:
            with contextlib.suppress(Exception):
                await ws.close()
        if notify_ids:
            self._invalidate_devices_call(notify_ids)
        self.invalidate_site_peers()
        _LOGGER.debug("Intercom call %s ended (%s)", call_id, reason)

    async def async_handle_device_disconnect(self, subentry_id: str) -> None:
        """Cleanly terminate or remove `subentry_id` from any call when a Device disconnects."""
        end_call_id = ""
        pruned_ringer = False
        async with self._lock:
            call_id = self._device_call.get(subentry_id)
            if not call_id:
                return
            sess = self._sessions.get(call_id)
            if sess is None:
                self._device_call.pop(subentry_id, None)
                return
            if (
                subentry_id in sess.ringing_subentries
                and len(sess.ringing_subentries) > 1
            ):
                sess.ringing_subentries.discard(subentry_id)
                sess.participants.pop(subentry_id, None)
                if self._device_call.get(subentry_id) == call_id:
                    self._device_call.pop(subentry_id, None)
                pruned_ringer = True
            else:
                end_call_id = call_id
        if pruned_ringer:
            self.invalidate_site_peers()
            return
        if end_call_id:
            await self._async_end_session(end_call_id, reason="device_disconnect")

    def validate_ws_participant(
        self, call_id: str, subentry_id: str
    ) -> CallParticipant | None:
        """Return the active `CallParticipant` if `subentry_id` is authorized on `call_id`."""
        sess = self._sessions.get(call_id)
        if sess is None or sess.state != "active":
            return None
        return sess.participants.get(subentry_id)

    def attach_ws(
        self, call_id: str, subentry_id: str, ws: Any
    ) -> CallParticipant | None:
        """Bind a live WebSocket response to `subentry_id` on `call_id`."""
        sess = self._sessions.get(call_id)
        if sess is None or sess.state != "active":
            return None
        part = sess.participants.get(subentry_id)
        if part is None:
            return None
        sess.cancel_ws_grace(subentry_id)
        prev_ws = part.ws
        if prev_ws is not None and prev_ws is not ws:
            self._hass.async_create_background_task(
                self._async_close_ws_quietly(prev_ws),
                f"latter_ic_ws_replace_{call_id}",
            )
            part.rx_queue = asyncio.Queue(maxsize=INTERCOM_RX_QUEUE_MAX)
        part.ws = ws
        part.connected = True
        return part

    async def _async_close_ws_quietly(self, ws: Any) -> None:
        with contextlib.suppress(Exception):
            await ws.close()

    @callback
    def detach_ws(self, call_id: str, subentry_id: str, ws: Any) -> None:
        """Detach a closed WebSocket and arm a tracked grace timer to end abandoned calls."""
        sess = self._sessions.get(call_id)
        if sess is None:
            return
        part = sess.participants.get(subentry_id)
        if part is None or part.ws is not ws:
            return
        part.ws = None
        part.connected = False
        sess.cancel_ws_grace(subentry_id)

        @callback
        def _on_ws_grace_expired(_now: Any) -> None:
            sess.ws_grace_unsubs.pop(subentry_id, None)
            cur = self._sessions.get(call_id)
            if cur is None:
                return
            cur_part = cur.participants.get(subentry_id)
            if cur_part is not None and not cur_part.connected:
                self._hass.async_create_background_task(
                    self._async_end_session(call_id, reason="ws_closed"),
                    f"latter_ic_ws_grace_{call_id}",
                )

        sess.ws_grace_unsubs[subentry_id] = async_call_later(
            self._hass, _WS_DISCONNECT_GRACE_S, _on_ws_grace_expired
        )

    @callback
    def route_uplink_frame(
        self, call_id: str, sender_subentry_id: str, frame: bytes
    ) -> None:
        """Validate and forward a binary PCM16 WebSocket frame from `sender_subentry_id`."""
        sess = self._sessions.get(call_id)
        if sess is None or sess.state != "active":
            return
        sender = sess.participants.get(sender_subentry_id)
        if sender is None or sender.duplex == "listen" or sender.muted:
            return
        if sender.duplex == "ptt" and not sender.talking:
            return

        unpacked = unpack_audio_frame(frame)
        if unpacked is None:
            return
        flags, _seq, _ts, pcm = unpacked
        if not (flags & INTERCOM_FLAG_TALKING):
            return

        if sess.kind == "doorbell":
            bridge = sess.doorbell_bridge
            if isinstance(bridge, DoorbellBridge):
                bridge.push_uplink_pcm(pcm)
            return

        # 2-party call: O(1) validated raw-bytes forward with zero Python DSP!
        if len(sess.participants) <= 2:
            for sid, peer in sess.participants.items():
                if sid != sender_subentry_id and peer.connected:
                    queue_put_drop_oldest(peer.rx_queue, frame)
            return

        # Multi-party call (`N > 2`): 4-frame (80 ms) per-sender jitter deque + 20 ms PCM summer!
        sender_q = sess.mix_buffers.get(sender_subentry_id)
        if sender_q is None:
            sender_q = deque(maxlen=INTERCOM_MIX_JITTER_MAX_FRAMES)
            sess.mix_buffers[sender_subentry_id] = sender_q
        sender_q.append(normalize_pcm16_frame(pcm))
        if sess.mixer_task is None or sess.mixer_task.done():
            sess.mixer_task = self._hass.async_create_background_task(
                self._async_run_multiparty_mixer(call_id),
                f"latter_ic_mixer_{call_id}",
            )

    async def _async_run_multiparty_mixer(self, call_id: str) -> None:
        """Pace and sum active multi-party (`N > 2`) 20 ms PCM16 frames without overflowing `rx_queue`."""
        idle_ticks = 0
        next_tick = time.monotonic()
        try:
            while True:
                next_tick += _MIXER_TICK_S
                sleep_s = next_tick - time.monotonic()
                if sleep_s > 0.001:
                    await asyncio.sleep(sleep_s)
                else:
                    next_tick = time.monotonic()
                sess = self._sessions.get(call_id)
                if sess is None or sess.state != "active" or len(sess.participants) <= 2:
                    return
                batch = _pop_multiparty_mix_batch(sess)
                if not batch:
                    idle_ticks += 1
                    if idle_ticks >= _MIXER_IDLE_TICKS:
                        return
                    continue
                idle_ticks = 0
                sess.tx_seq = (sess.tx_seq + 1) & 0xFFFF
                ts_ms = (
                    int((time.monotonic() - sess.created_at_mono) * 1000.0)
                    & 0xFFFFFFFF
                )
                for sid, peer in sess.participants.items():
                    if not peer.connected:
                        continue
                    peer_sources = [
                        pcm_b for src_sid, pcm_b in batch.items() if src_sid != sid
                    ]
                    if not peer_sources:
                        continue
                    mixed_pcm = sum_pcm16_frames(peer_sources)
                    mixed_frame = pack_audio_frame(
                        mixed_pcm,
                        seq=sess.tx_seq,
                        ts_ms=ts_ms,
                        flags=INTERCOM_FLAG_TALKING,
                    )
                    queue_put_drop_oldest(peer.rx_queue, mixed_frame)
        except asyncio.CancelledError:
            return

    @callback
    def _push_doorbell_downlink(self, call_id: str, pcm: bytes) -> None:
        sess = self._sessions.get(call_id)
        if sess is None or sess.state != "active":
            return
        sess.tx_seq = (sess.tx_seq + 1) & 0xFFFF
        ts_ms = int((time.monotonic() - sess.created_at_mono) * 1000.0) & 0xFFFFFFFF
        frame = pack_audio_frame(
            pcm, seq=sess.tx_seq, ts_ms=ts_ms, flags=INTERCOM_FLAG_TALKING
        )
        for part in sess.participants.values():
            if part.connected:
                queue_put_drop_oldest(part.rx_queue, frame)

    def get_doorbell_bridge(self, call_id: str) -> DoorbellBridge | None:
        """Return the live `DoorbellBridge` for `call_id` (used by `LatterIntercomDoorbellTxView`)."""
        sess = self._sessions.get(call_id)
        if sess is None or not isinstance(sess.doorbell_bridge, DoorbellBridge):
            return None
        return sess.doorbell_bridge

    async def async_revoke_doorbell_calls_for_cameras(
        self,
        removed_cameras: Iterable[str],
        *,
        subentry_id: str | None = None,
    ) -> int:
        """End only active doorbell calls targeting `removed_cameras`, preserving Device/Area calls."""
        removed = {str(c or "").strip() for c in removed_cameras if str(c or "").strip()}
        if not removed:
            return 0
        to_end: list[str] = []
        for cid, sess in list(self._sessions.items()):
            if sess.kind != "doorbell" or sess.camera_entity not in removed:
                continue
            if subentry_id is not None and subentry_id not in sess.participants:
                continue
            to_end.append(cid)
        for cid in to_end:
            await self._async_end_session(cid, reason="camera_revoked")
        return len(to_end)

    async def async_shutdown(self) -> None:
        """Terminate all active and ringing calls cleanly on unload or HA stop."""
        call_ids = list(self._sessions.keys())
        for cid in call_ids:
            await self._async_end_session(cid, reason="shutdown")


def get_call_hub(
    hass: HomeAssistant, site_id: str = DEFAULT_SITE_ID
) -> CallHub:
    """Return (or lazily create) the Site-scoped `CallHub` on `SiteRuntime`."""
    site = get_site_runtime(hass, site_id)
    hub = site.call_hub
    if not isinstance(hub, CallHub):
        hub = CallHub(hass, site_id=site.site_id)
        site.call_hub = hub
    return hub


def peek_call_hub(
    hass: HomeAssistant, site_id: str = DEFAULT_SITE_ID
) -> CallHub | None:
    """Return the initialized `CallHub` for `site_id`, or `None`."""
    site = peek_site_runtime(hass, site_id)
    if site is None:
        return None
    hub = site.call_hub
    return hub if isinstance(hub, CallHub) else None


async def async_shutdown_call_hubs(hass: HomeAssistant | None = None) -> None:
    """Shut down every Site `CallHub` and cached go2rtc Unix sessions on integration unload."""
    if hass is None:
        return
    for site in iter_site_runtimes(hass):
        hub = site.call_hub
        site.call_hub = None
        if isinstance(hub, CallHub):
            await hub.async_shutdown()
    await async_close_go2rtc_sessions(hass)
