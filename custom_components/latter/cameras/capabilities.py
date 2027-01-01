"""Synchronous Protocol v1 camera capability bitmask, label, and Studio metadata resolver."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Collection, Mapping
from typing import Any, Final
from weakref import WeakKeyDictionary

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from ..hub_registry import get_area_state_index, peek_domain_data, resolve_entity_display_name
from ..protocol_codec import CAMERA_NAME_MAX, clean_proto_text
from .transcode import (
    CAMERA_CAP_HAS_AUDIO as CAMERA_CAP_HAS_AUDIO,
    CAMERA_CAP_HAS_TALKBACK as CAMERA_CAP_HAS_TALKBACK,
    CAMERA_CAP_IN_CAROUSEL as CAMERA_CAP_IN_CAROUSEL,
    CAMERA_CAP_IS_DOORBELL as CAMERA_CAP_IS_DOORBELL,
    CAMERA_CAP_PINNED as CAMERA_CAP_PINNED,
    CAMERA_CAP_SHOW_REPLY as CAMERA_CAP_SHOW_REPLY,
    CAMERA_CAP_SHOW_UNLOCK as CAMERA_CAP_SHOW_UNLOCK,
)

# Matches `CameraEntityFeature.STREAM` (bit 1 = 2); avoids eager import of optional `camera`/`stream`.
_CAMERA_FEATURE_STREAM: Final[int] = 2
_MAX_LABEL_LEN: Final[int] = CAMERA_NAME_MAX
_MAX_CAPABILITY_CACHE_ENTRIES: Final[int] = 256
_AUDIO_TRUE_TOKENS: Final[frozenset[str]] = frozenset({"1", "true", "yes", "on"})

_CAPABILITY_CACHE: WeakKeyDictionary[
    HomeAssistant, OrderedDict[tuple[Any, ...], dict[str, Any]]
] = WeakKeyDictionary()


def clear_camera_capabilities_cache(hass: HomeAssistant | None = None) -> None:
    """Clear memoized `resolve_camera_capabilities` entries for `hass` (or all instances)."""
    if hass is None:
        _CAPABILITY_CACHE.clear()
        return
    cache = _CAPABILITY_CACHE.get(hass)
    if cache is not None:
        cache.clear()


def resolve_camera_label(
    hass: HomeAssistant,
    camera_entity_id: str,
    camera_configs: Mapping[str, Any] | None = None,
    *,
    max_bytes: int | None = None,
) -> str:
    """Resolve canonical camera display label (`camera_configs[ent].label` -> `resolve_entity_display_name`)."""
    cam_ent = str(camera_entity_id or "").strip()
    label = ""
    if cam_ent and isinstance(camera_configs, Mapping):
        cfg = camera_configs.get(cam_ent)
        if isinstance(cfg, str):
            label = cfg.strip()
        elif isinstance(cfg, Mapping):
            label = str(cfg.get("label") or "").strip()
    if not label:
        fallback = (
            cam_ent.split(".", 1)[-1].replace("_", " ").title()
            if cam_ent
            else "Camera"
        )
        cam_st = hass.states.get(cam_ent) if cam_ent else None
        label = (
            resolve_entity_display_name(hass, cam_ent, cam_st, fallback=fallback)
            if cam_ent
            else "Camera"
        )
    if max_bytes is not None:
        return clean_proto_text(label, max_bytes)
    return label


def resolve_doorbell_targets(
    hass: HomeAssistant,
    camera_entity_id: str | None,
    volume_overrides: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Resolve the door speaker `media_player` for a camera strictly by explicit override or exact `device_id`."""
    info: dict[str, Any] = {
        "camera_entity": "",
        "friendly_name": "Camera",
        "door_speaker": "",
        "platform": "",
        "tts_lead_in": False,
        "area_id": "",
    }
    if not camera_entity_id:
        return info

    cam_ent = camera_entity_id.strip()
    info["camera_entity"] = cam_ent
    cam_state = hass.states.get(cam_ent)
    if cam_state is not None:
        info["friendly_name"] = resolve_entity_display_name(hass, cam_ent, cam_state)

    if volume_overrides and cam_ent in volume_overrides:
        mapped_spk = str(volume_overrides[cam_ent]).strip()
        if mapped_spk.startswith("media_player."):
            info["door_speaker"] = mapped_spk

    ent_reg = er.async_get(hass)
    cam_entry = ent_reg.async_get(cam_ent)
    if cam_entry is not None:
        info["platform"] = str(cam_entry.platform or "")
        if cam_entry.device_id and not info["door_speaker"]:
            for sib in er.async_entries_for_device(ent_reg, cam_entry.device_id):
                if not sib.disabled_by and sib.domain == "media_player":
                    info["door_speaker"] = sib.entity_id
                    break

    spk_entry = (
        ent_reg.async_get(info["door_speaker"]) if info["door_speaker"] else None
    )
    info["tts_lead_in"] = info["platform"] == "unifiprotect" or bool(
        spk_entry is not None and spk_entry.platform == "unifiprotect"
    )
    info["area_id"] = (
        get_area_state_index(hass).resolve_entity_area_id(cam_ent) or ""
    )
    return info


def _resolve_platform_and_stream_kind(
    hass: HomeAssistant,
    cam_ent: str,
    target_platform: str,
    attrs: Mapping[str, Any],
    *,
    has_stream: bool,
) -> str:
    platform = target_platform.lower()
    if not platform and cam_ent:
        ent_entry = er.async_get(hass).async_get(cam_ent)
        if ent_entry is not None:
            platform = str(ent_entry.platform or "").lower()
    if has_stream:
        return "rtsp"
    if platform == "mjpeg" or bool(attrs.get("mjpeg_url")):
        return "mjpeg"
    return "snapshot"


def _resolve_camera_has_audio(
    attrs: Mapping[str, Any],
    stream_kind: str,
    *,
    is_doorbell: bool,
    has_talkback: bool,
    raw_listen: object,
) -> bool:
    raw_has_audio = attrs.get("has_audio")
    if raw_has_audio is None:
        raw_has_audio = attrs.get("audio")
    if isinstance(raw_has_audio, bool):
        return raw_has_audio
    if raw_has_audio is not None:
        return str(raw_has_audio).strip().lower() in _AUDIO_TRUE_TOKENS
    return bool(
        stream_kind == "rtsp"
        and (is_doorbell or has_talkback or raw_listen is True)
    )


def _compute_camera_caps_bitmask(
    *,
    show_listen: bool,
    show_talk: bool,
    is_doorbell: bool,
    in_carousel: bool,
    show_reply: bool,
    unlock_entity: str,
    is_pinned: bool = False,
) -> int:
    caps = 0
    if show_listen:
        caps |= CAMERA_CAP_HAS_AUDIO
    if show_talk:
        caps |= CAMERA_CAP_HAS_TALKBACK
    if is_doorbell:
        caps |= CAMERA_CAP_IS_DOORBELL
    if in_carousel:
        caps |= CAMERA_CAP_IN_CAROUSEL
    if show_reply:
        caps |= CAMERA_CAP_SHOW_REPLY
    if unlock_entity:
        caps |= CAMERA_CAP_SHOW_UNLOCK
    if is_pinned:
        caps |= CAMERA_CAP_PINNED
    return caps


def _capability_cache_key(
    hass: HomeAssistant,
    cam_ent: str,
    state: Any,
    *,
    is_doorbell: bool,
    in_carousel: bool,
    override_spk: str,
    cfg: Mapping[str, Any],
    is_pinned: bool,
) -> tuple[Any, ...] | None:
    domain_data = peek_domain_data(hass)
    idx = domain_data.area_state_index if domain_data is not None else None
    if idx is None or not idx.started:
        return None
    state_sig = (
        (
            state.state,
            getattr(state, "last_updated_timestamp", None),
            state.attributes.get("friendly_name"),
            state.attributes.get("supported_features"),
            state.attributes.get("two_way_audio"),
            state.attributes.get("has_audio"),
            state.attributes.get("audio"),
            state.attributes.get("mjpeg_url"),
        )
        if state is not None
        else None
    )
    spk_st = hass.states.get(override_spk) if override_spk else None
    cfg_sig = (
        str(cfg.get("label") or "").strip()[:_MAX_LABEL_LEN],
        cfg.get("show_listen"),
        cfg.get("show_talk"),
        cfg.get("show_reply"),
        str(cfg.get("unlock_entity") or "").strip(),
    )
    return (
        idx.registry_rev,
        cam_ent,
        state_sig,
        is_doorbell,
        in_carousel,
        override_spk,
        getattr(spk_st, "last_updated_timestamp", None) if spk_st is not None else None,
        cfg_sig,
        is_pinned,
    )


def resolve_camera_capabilities(
    hass: HomeAssistant,
    camera_entity_id: str,
    *,
    doorbell_ring_map: Mapping[str, str] | Collection[str] | None = None,
    carousel_entities: Collection[str] | None = None,
    volume_overrides: Mapping[str, str] | None = None,
    camera_config: Mapping[str, Any] | None = None,
    pinned_entity: str = "",
) -> dict[str, Any]:
    """Compute Protocol v1 camera `caps` bitmask and Studio capability metadata synchronously (memoized)."""
    cam_ent = (camera_entity_id or "").strip()
    state = hass.states.get(cam_ent) if cam_ent else None
    attrs: Mapping[str, Any] = state.attributes if state is not None else {}
    doorbell_cams = (
        set(doorbell_ring_map.values())
        if isinstance(doorbell_ring_map, Mapping)
        else (set(doorbell_ring_map) if doorbell_ring_map is not None else set())
    )
    is_doorbell = bool(cam_ent and cam_ent in doorbell_cams)
    carousel_set = {
        str(e).strip() for e in (carousel_entities or ()) if str(e).strip()
    }
    in_carousel = bool(cam_ent and cam_ent in carousel_set)
    is_pinned = bool(cam_ent and cam_ent == str(pinned_entity or "").strip())
    cfg = camera_config if isinstance(camera_config, Mapping) else {}
    override_spk = (
        str(volume_overrides.get(cam_ent) or "").strip()
        if cam_ent and isinstance(volume_overrides, Mapping)
        else ""
    )

    cache_key = _capability_cache_key(
        hass,
        cam_ent,
        state,
        is_doorbell=is_doorbell,
        in_carousel=in_carousel,
        override_spk=override_spk,
        cfg=cfg,
        is_pinned=is_pinned,
    )
    if cache_key is not None:
        bucket = _CAPABILITY_CACHE.get(hass)
        if bucket is not None and (cached := bucket.get(cache_key)) is not None:
            bucket.move_to_end(cache_key)
            return dict(cached)

    target_info = resolve_doorbell_targets(hass, cam_ent, volume_overrides)
    door_speaker = str(target_info.get("door_speaker") or "")
    area_id = str(
        target_info.get("area_id")
        or (
            get_area_state_index(hass).resolve_entity_area_id(cam_ent)
            if cam_ent
            else ""
        )
        or ""
    )
    friendly_name = resolve_camera_label(hass, cam_ent)

    try:
        supported_features = int(attrs.get("supported_features") or 0)
    except (TypeError, ValueError):
        supported_features = 0
    has_stream = bool(supported_features & _CAMERA_FEATURE_STREAM)
    has_native_two_way = attrs.get("two_way_audio") is True
    has_talkback = bool(door_speaker or has_native_two_way)

    stream_kind = _resolve_platform_and_stream_kind(
        hass,
        cam_ent,
        str(target_info.get("platform") or ""),
        attrs,
        has_stream=has_stream,
    )

    custom_label = str(cfg.get("label") or "").strip()[:_MAX_LABEL_LEN]
    display_name = custom_label or friendly_name

    raw_listen = cfg.get("show_listen")
    has_audio = _resolve_camera_has_audio(
        attrs,
        stream_kind,
        is_doorbell=is_doorbell,
        has_talkback=has_talkback,
        raw_listen=raw_listen,
    )
    show_listen = (
        raw_listen if isinstance(raw_listen, bool) else bool(is_doorbell and has_audio)
    )
    raw_talk = cfg.get("show_talk")
    show_talk = (
        raw_talk if isinstance(raw_talk, bool) else bool(is_doorbell and has_talkback)
    )
    raw_reply = cfg.get("show_reply")
    show_reply = (
        raw_reply if isinstance(raw_reply, bool) else bool(is_doorbell and has_talkback)
    )
    raw_unlock = str(cfg.get("unlock_entity") or "").strip()
    unlock_entity = raw_unlock if raw_unlock.startswith(("lock.", "cover.")) else ""

    caps = _compute_camera_caps_bitmask(
        show_listen=show_listen,
        show_talk=show_talk,
        is_doorbell=is_doorbell,
        in_carousel=in_carousel,
        show_reply=show_reply,
        unlock_entity=unlock_entity,
        is_pinned=is_pinned,
    )
    result = {
        "entity_id": cam_ent,
        "name": display_name,
        "friendly_name": friendly_name,
        "label": custom_label,
        "area_id": area_id,
        "caps": caps,
        "has_audio": has_audio,
        "has_talkback": has_talkback,
        "show_listen": show_listen,
        "show_talk": show_talk,
        "show_reply": show_reply,
        "unlock_entity": unlock_entity,
        "is_doorbell": is_doorbell,
        "in_carousel": in_carousel,
        "pinned": is_pinned,
        "stream_kind": stream_kind,
        "door_speaker": door_speaker,
    }
    if cache_key is not None:
        bucket = _CAPABILITY_CACHE.get(hass)
        if bucket is None:
            bucket = OrderedDict()
            _CAPABILITY_CACHE[hass] = bucket
        bucket[cache_key] = result
        bucket.move_to_end(cache_key)
        while len(bucket) > _MAX_CAPABILITY_CACHE_ENTRIES:
            bucket.popitem(last=False)
    return dict(result)
