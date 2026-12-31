"""Unified TV/AV Remote slot discovery, `remote_config` Protocol v1 builder, and command maps."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import math
import shlex
import time
from typing import TYPE_CHECKING, Any, Final

from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .hub_registry import get_area_state_index, resolve_entity_display_name
from .media.volume_control import (
    VOLUME_MUTE_FLAG,
    VOLUME_SET_FLAG,
    VOLUME_STEP_FLAG,
    async_execute_volume_action,
    quantize_volume_pct,
    read_volume_from_target,
    resolve_volume_half_step_cap,
)
from .protocol_codec import (
    REMOTE_LABEL_MAX,
    REMOTE_MAX_RECORDS,
    format_proto_volume_field,
    ha_value,
    remote_meta_records,
    remote_slot_states_bits,
)
from .protocol_specs import PROTOCOL_LIMITS

if TYPE_CHECKING:
    from .coordinator import LatterCoordinator

CANONICAL_NAV_INTENT: Final[dict[str, str]] = {
    "up": "up", "dpad_up": "up", "cursor_up": "up",
    "down": "down", "dpad_down": "down", "cursor_down": "down",
    "left": "left", "dpad_left": "left", "cursor_left": "left",
    "right": "right", "dpad_right": "right", "cursor_right": "right",
    "select": "select", "enter": "select", "ok": "select", "dpad_center": "select", "key_enter": "select",
    "back": "back", "return": "back", "key_return": "back",
    "home": "home", "top_menu": "home", "key_home": "home",
    "menu": "menu",
    "info": "info",
    "option": "option",
    "exit": "exit",
    "play": "play",
    "pause": "pause",
    "play_pause": "play_pause", "media_play_pause": "play_pause",
}

ANDROIDTV_COMMAND_MAP: Final[dict[str, str]] = {
    "up": "DPAD_UP",
    "down": "DPAD_DOWN",
    "left": "DPAD_LEFT",
    "right": "DPAD_RIGHT",
    "select": "DPAD_CENTER",
    "back": "BACK",
    "home": "HOME",
    "menu": "MENU",
    "info": "INFO",
    "play": "MEDIA_PLAY",
    "pause": "MEDIA_PAUSE",
    "play_pause": "MEDIA_PLAY_PAUSE",
}

BRAVIA_COMMAND_MAP: Final[dict[str, str]] = {
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
    "select": "Confirm",
    "back": "Return",
    "home": "Home",
    "menu": "Options",
    "info": "Display",
    "option": "Options",
    "exit": "Exit",
    "play": "Play",
    "pause": "Pause",
    "play_pause": "Play",
}

APPLETV_COMMAND_MAP: Final[dict[str, str]] = {
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "select": "select",
    "back": "menu",
    "home": "home",
    "menu": "top_menu",
    "play": "play",
    "pause": "pause",
    "play_pause": "play_pause",
}

ROKU_COMMAND_MAP: Final[dict[str, str]] = {
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "select": "select",
    "back": "back",
    "home": "home",
    "menu": "info",
    "info": "info",
    "play": "play",
    "pause": "pause",
    "play_pause": "play",
}

SAMSUNGTV_COMMAND_MAP: Final[dict[str, str]] = {
    "up": "KEY_UP",
    "down": "KEY_DOWN",
    "left": "KEY_LEFT",
    "right": "KEY_RIGHT",
    "select": "KEY_ENTER",
    "back": "KEY_RETURN",
    "home": "KEY_HOME",
    "menu": "KEY_MENU",
    "info": "KEY_INFO",
    "exit": "KEY_EXIT",
    "play": "KEY_PLAY",
    "pause": "KEY_PAUSE",
    "play_pause": "KEY_PLAYPAUSE",
}

KODI_COMMAND_MAP: Final[dict[str, str]] = {
    "up": "Input.Up",
    "down": "Input.Down",
    "left": "Input.Left",
    "right": "Input.Right",
    "select": "Input.Select",
    "back": "Input.Back",
    "home": "Input.Home",
    "menu": "Input.ContextMenu",
    "info": "Input.Info",
}

STANDARD_REMOTE_COMMAND_MAP: Final[dict[str, str]] = {
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "select": "select",
    "back": "back",
    "home": "home",
    "menu": "menu",
    "info": "info",
    "play": "play",
    "pause": "pause",
    "play_pause": "play_pause",
}

DENONAVR_COMMAND_MAP: Final[dict[str, str]] = {
    "up": "/goform/formiPhoneAppDirect.xml?MNCUP",
    "down": "/goform/formiPhoneAppDirect.xml?MNCDN",
    "left": "/goform/formiPhoneAppDirect.xml?MNCLT",
    "right": "/goform/formiPhoneAppDirect.xml?MNCRT",
    "select": "/goform/formiPhoneAppDirect.xml?MNENT",
    "back": "/goform/formiPhoneAppDirect.xml?MNRTN",
    "home": "/goform/formiPhoneAppDirect.xml?MNMEN%20ON",
    "menu": "/goform/formiPhoneAppDirect.xml?MNOPT",
    "info": "/goform/formiPhoneAppDirect.xml?MNINF",
    "option": "/goform/formiPhoneAppDirect.xml?MNOPT",
}

WEBOSTV_BUTTON_MAP: Final[dict[str, str]] = {
    "up": "UP",
    "down": "DOWN",
    "left": "LEFT",
    "right": "RIGHT",
    "select": "ENTER",
    "back": "BACK",
    "home": "HOME",
    "menu": "MENU",
    "info": "INFO",
    "exit": "EXIT",
    "play": "PLAY",
    "pause": "PAUSE",
    "play_pause": "PLAY",
}

ADB_KEYCODE_MAP: Final[dict[str, int]] = {
    "up": 19,
    "down": 20,
    "left": 21,
    "right": 22,
    "select": 23,
    "back": 4,
    "home": 3,
    "menu": 82,
    "info": 165,
    "play": 126,
    "pause": 127,
    "play_pause": 85,
}

REM_VOL_SET: Final[int] = 1
REM_VOL_STEP: Final[int] = 2
REM_VOL_MUTE: Final[int] = 4
REM_VOL_HAS_LEVEL: Final[int] = 8
REM_VOL_HALF_STEP: Final[int] = 16
REM_CAP_TEXT_INPUT: Final[int] = 1

DEFAULT_ANDROIDTV_HOLD_SECS: Final = 0.6
MIN_APPLETV_HOLD_SECS: Final = 1.0
_MAX_SLOTS: Final = REMOTE_MAX_RECORDS
_REMOTE_LABEL_MAX: Final = REMOTE_LABEL_MAX
_MAX_REMOTE_TEXT_LEN: Final = PROTOCOL_LIMITS["remote_text_max_bytes"]
_PAYLOAD_CACHE_TTL_S: Final = 15.0
_MP_PLAY_PAUSE_MASK: Final = 1 | 16384
_MP_POWER_MASK: Final = 128 | 256
_UNAVAILABLE_STATES: Final[tuple[str, str]] = (STATE_UNAVAILABLE, STATE_UNKNOWN)


@dataclass(frozen=True, slots=True)
class _PlatformSpec:
    nav_map: Mapping[str, str]
    vol_map: Mapping[str, str]
    default_hold_secs: float = DEFAULT_ANDROIDTV_HOLD_SECS
    long_press_cmds: Mapping[str, tuple[str, float]] = field(default_factory=dict)
    upper_unknown: bool = False
    transport: str = "remote"
    adb_fallback: bool = False
    text_transport: str = ""


_DEFAULT_REMOTE_SPEC: Final[_PlatformSpec] = _PlatformSpec(
    nav_map=STANDARD_REMOTE_COMMAND_MAP,
    vol_map={
        "volume_up": "volume_up",
        "volume_down": "volume_down",
        "volume_mute": "volume_mute",
    },
)

_ANDROIDTV_VOL_MAP: Final[dict[str, str]] = {
    "volume_up": "VOLUME_UP",
    "volume_down": "VOLUME_DOWN",
    "volume_mute": "MUTE",
}

_PLATFORM_SPECS: Final[dict[str, _PlatformSpec]] = {
    "androidtv_remote": _PlatformSpec(
        nav_map=ANDROIDTV_COMMAND_MAP,
        vol_map={
            "volume_up": "VOLUME_UP",
            "volume_down": "VOLUME_DOWN",
            "volume_mute": "VOLUME_MUTE",
        },
        upper_unknown=True,
        text_transport="androidtv_remote",
    ),
    "androidtv": _PlatformSpec(
        nav_map=ANDROIDTV_COMMAND_MAP,
        vol_map=_ANDROIDTV_VOL_MAP,
        upper_unknown=True,
        adb_fallback=True,
        text_transport="adb",
    ),
    "firetv": _PlatformSpec(
        nav_map=ANDROIDTV_COMMAND_MAP,
        vol_map=_ANDROIDTV_VOL_MAP,
        upper_unknown=True,
        adb_fallback=True,
        text_transport="adb",
    ),
    "braviatv": _PlatformSpec(
        nav_map=BRAVIA_COMMAND_MAP,
        vol_map={
            "volume_up": "VolumeUp",
            "volume_down": "VolumeDown",
            "volume_mute": "Mute",
        },
    ),
    "apple_tv": _PlatformSpec(
        nav_map=APPLETV_COMMAND_MAP,
        vol_map={"volume_up": "volume_up", "volume_down": "volume_down"},
        long_press_cmds={"home": ("home_hold", MIN_APPLETV_HOLD_SECS)},
        text_transport="apple_tv",
    ),
    "webostv": _PlatformSpec(
        nav_map=WEBOSTV_BUTTON_MAP,
        vol_map={
            "volume_up": "VOLUMEUP",
            "volume_down": "VOLUMEDOWN",
            "volume_mute": "MUTE",
        },
        upper_unknown=True,
        transport="webostv",
        text_transport="webostv",
    ),
    "denonavr": _PlatformSpec(
        nav_map=DENONAVR_COMMAND_MAP,
        vol_map={},
        transport="denonavr",
    ),
    "roku": _PlatformSpec(
        nav_map=ROKU_COMMAND_MAP,
        vol_map={
            "volume_up": "volume_up",
            "volume_down": "volume_down",
            "volume_mute": "volume_mute",
        },
        text_transport="roku",
    ),
    "samsungtv": _PlatformSpec(
        nav_map=SAMSUNGTV_COMMAND_MAP,
        vol_map={
            "volume_up": "KEY_VOLUP",
            "volume_down": "KEY_VOLDOWN",
            "volume_mute": "KEY_MUTE",
        },
    ),
    "kodi": _PlatformSpec(
        nav_map=KODI_COMMAND_MAP,
        vol_map={},
        transport="kodi",
        text_transport="kodi",
    ),
}


def resolve_remote_slot_pair(hass: HomeAssistant, configured_entity_id: str | None) -> dict[str, str]:
    """Given a `remote.*` or `media_player.*` entity, auto-resolve its sibling on the same HA device."""
    empty = {
        "name": "Unassigned",
        "remote_entity": "",
        "media_player_entity": "",
        "area_id": "",
        "state": "off",
        "platform": "",
    }
    if not configured_entity_id:
        return empty

    ent_id = configured_entity_id.strip()
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    entry = ent_reg.async_get(ent_id)
    state_obj = hass.states.get(ent_id)
    if state_obj is None and entry is None:
        return empty

    ent_domain = state_obj.domain if state_obj else ent_id.split(".", 1)[0]
    remote_ent = ent_id if ent_domain == "remote" else ""
    mp_ent = ent_id if ent_domain == "media_player" else ""
    platform = str(entry.platform or "") if entry else ""

    if entry and entry.device_id:
        for sib in sorted(
            er.async_entries_for_device(ent_reg, entry.device_id),
            key=lambda s: s.entity_id,
        ):
            if sib.disabled_by:
                continue
            if sib.domain == "remote" and not remote_ent:
                remote_ent = sib.entity_id
                platform = platform or str(sib.platform or "")
            elif sib.domain == "media_player" and not mp_ent:
                mp_ent = sib.entity_id
                platform = platform or str(sib.platform or "")

    primary_state = hass.states.get(mp_ent) or state_obj
    dev_name = ""
    if entry and entry.device_id and (dev := dev_reg.async_get(entry.device_id)) is not None:
        dev_name = str(dev.name_by_user or dev.name or "")
    primary_name = (
        resolve_entity_display_name(hass, mp_ent, primary_state, fallback="")
        if primary_state is not None and mp_ent
        else ""
    )
    friendly = primary_name or resolve_entity_display_name(
        hass, ent_id, state_obj, entry, fallback=dev_name or ent_id
    )
    area_id = get_area_state_index(hass).resolve_entity_area_id(ent_id) or ""
    return {
        "name": friendly[:_REMOTE_LABEL_MAX],
        "remote_entity": remote_ent or mp_ent,
        "media_player_entity": mp_ent or remote_ent,
        "area_id": area_id,
        "state": ha_value(primary_state.state) if primary_state else "",
        "platform": platform,
    }


def resolve_effective_remote_entities(
    hass: HomeAssistant,
    *,
    all_inventory: list[str],
    groups: list[dict[str, Any]],
    mode: str,
    cur_area: str,
) -> list[str]:
    """Resolve the ordered list of remote entities for a device (Static Group vs Active Area vs All)."""
    if mode.startswith("group:"):
        gid = mode.split(":", 1)[1].strip()
        matched_grp = next((g for g in groups if g["id"] == gid), None)
        return list(matched_grp.get("remotes") or [])[:_MAX_SLOTS] if matched_grp is not None else []

    if mode == "all":
        return all_inventory[:_MAX_SLOTS]

    if cur_area:
        area_group_remotes: list[str] = []
        for grp in groups:
            if grp.get("area_id") == cur_area:
                for rem_id in grp.get("remotes") or []:
                    if rem_id not in area_group_remotes:
                        area_group_remotes.append(rem_id)
        if area_group_remotes:
            return area_group_remotes[:_MAX_SLOTS]
        if groups:
            return []
        resolved_all = [resolve_remote_slot_pair(hass, eid) for eid in all_inventory]
        if any(bool(r.get("area_id")) for r in resolved_all):
            return [
                eid
                for eid, r in zip(all_inventory, resolved_all, strict=False)
                if r.get("area_id") == cur_area
            ][:_MAX_SLOTS]

    return all_inventory[:_MAX_SLOTS] if not groups else []


def _parse_supported_features(st: Any) -> int | None:
    raw_sf = st.attributes.get("supported_features") if st is not None else None
    if raw_sf is None or isinstance(raw_sf, bool):
        return None
    try:
        return int(raw_sf)
    except (TypeError, ValueError):
        return None


def _parse_mp_volume_caps(st: Any) -> int:
    sf = _parse_supported_features(st)
    if sf is None:
        return REM_VOL_SET | REM_VOL_STEP | REM_VOL_MUTE
    return (
        (REM_VOL_SET if (sf & VOLUME_SET_FLAG) else 0)
        | (REM_VOL_STEP if (sf & VOLUME_STEP_FLAG) else 0)
        | (REM_VOL_MUTE if (sf & VOLUME_MUTE_FLAG) else 0)
    )


def _is_valid_number_volume_target(hass: HomeAssistant, target: str) -> bool:
    st = hass.states.get(target)
    if st is None or st.state in _UNAVAILABLE_STATES:
        return False
    try:
        cur = float(st.state)
        lo = float(st.attributes.get("min", 0.0))
        hi = float(st.attributes.get("max", 100.0))
    except (TypeError, ValueError):
        return False
    return math.isfinite(cur) and math.isfinite(lo) and math.isfinite(hi) and hi > lo


def _can_dispatch_volume_target(hass: HomeAssistant, target: str) -> bool:
    if not target:
        return False
    if target.startswith(("number.", "input_number.")):
        return _is_valid_number_volume_target(hass, target)
    if target.startswith("media_player."):
        st = hass.states.get(target)
        return st is not None and st.state not in _UNAVAILABLE_STATES
    return False


def _resolve_slot_platform(hass: HomeAssistant, slot_info: Mapping[str, str]) -> str:
    platform = str(slot_info.get("platform") or "").lower()
    if platform:
        return platform
    ent_reg = er.async_get(hass)
    for cand_ent in (slot_info.get("remote_entity", ""), slot_info.get("media_player_entity", "")):
        if cand_ent and (reg_entry := ent_reg.async_get(cand_ent)) and reg_entry.platform:
            return str(reg_entry.platform).lower()
    return ""


def _resolve_slot_volume_target(coord: Any, slot_info: Mapping[str, str]) -> tuple[str, str]:
    remote_ent = str(slot_info.get("remote_entity") or "")
    mp_ent = str(slot_info.get("media_player_entity") or "")
    prefs = getattr(coord, "prefs", coord)
    vol_overrides = getattr(prefs, "volume_overrides", None) or {}
    vol_override = str(vol_overrides.get(mp_ent) or vol_overrides.get(remote_ent) or "").strip()
    eff_vol_target = vol_override or (mp_ent if mp_ent.startswith("media_player.") else "")
    return eff_vol_target, vol_override


def _resolve_remote_volume_override_name(hass: HomeAssistant, entity_id: str) -> str:
    friendly = resolve_entity_display_name(
        hass,
        entity_id,
        fallback=entity_id.split(".", 1)[-1].replace("_", " ").title(),
    )
    return friendly[:_REMOTE_LABEL_MAX]


def _remote_fallback_caps(hass: HomeAssistant, slot_info: Mapping[str, str]) -> int:
    platform = _resolve_slot_platform(hass, slot_info)
    spec = _PLATFORM_SPECS.get(platform, _DEFAULT_REMOTE_SPEC)
    has_step = "volume_up" in spec.vol_map or "volume_down" in spec.vol_map
    has_mute = "volume_mute" in spec.vol_map
    return (REM_VOL_STEP if has_step else 0) | (REM_VOL_MUTE if has_mute else 0)


def _resolve_active_remote_volume_telemetry(
    hass: HomeAssistant, coord: Any, slot_info: Mapping[str, str]
) -> tuple[str, int | float | None, bool, int]:
    eff_vol_target, vol_override = _resolve_slot_volume_target(coord, slot_info)
    vol_target_name = (
        _resolve_remote_volume_override_name(hass, vol_override)
        if vol_override
        else str(slot_info.get("name") or "")[:_REMOTE_LABEL_MAX]
    )
    remote_ent = str(slot_info.get("remote_entity") or "")

    if eff_vol_target.startswith(("number.", "input_number.")):
        if not _is_valid_number_volume_target(hass, eff_vol_target):
            return vol_target_name, None, False, 0
        vol = read_volume_from_target(hass, eff_vol_target, {})
        half_step = resolve_volume_half_step_cap(hass, eff_vol_target, vol)
        vol_pct = quantize_volume_pct(vol, half_step=half_step)
        vol_caps = (
            REM_VOL_SET
            | REM_VOL_STEP
            | (REM_VOL_HAS_LEVEL if vol_pct is not None else 0)
            | (REM_VOL_HALF_STEP if half_step else 0)
        )
        return vol_target_name, vol_pct, False, vol_caps

    if eff_vol_target.startswith("media_player."):
        st = hass.states.get(eff_vol_target)
        if st is not None and st.state not in _UNAVAILABLE_STATES:
            mp_caps = _parse_mp_volume_caps(st)
            if mp_caps != 0:
                vol = read_volume_from_target(hass, eff_vol_target, {})
                half_step = resolve_volume_half_step_cap(hass, eff_vol_target, vol)
                vol_pct = quantize_volume_pct(vol, half_step=half_step)
                vol_muted = bool(st.attributes.get("is_volume_muted", False))
                fallback_caps = (
                    _remote_fallback_caps(hass, slot_info)
                    if not vol_override and remote_ent.startswith("remote.")
                    else 0
                )
                vol_caps = (
                    mp_caps
                    | fallback_caps
                    | (REM_VOL_HAS_LEVEL if vol_pct is not None else 0)
                    | (REM_VOL_HALF_STEP if half_step else 0)
                )
                return vol_target_name, vol_pct, vol_muted, vol_caps
        if vol_override or not remote_ent.startswith("remote."):
            return vol_target_name, None, False, 0

    if not vol_override and remote_ent.startswith("remote."):
        return vol_target_name, None, False, _remote_fallback_caps(hass, slot_info)
    return vol_target_name, None, False, 0


_MP_TEXT_SERVICES: Final[dict[str, tuple[str, str]]] = {
    "adb": ("androidtv", "adb_command"),
    "webostv": ("webostv", "command"),
    "kodi": ("kodi", "call_method"),
}


def _resolve_apple_tv_config_entry_id(hass: HomeAssistant, slot_info: Mapping[str, str]) -> str:
    ent_reg = er.async_get(hass)
    for cand_ent in (slot_info.get("remote_entity", ""), slot_info.get("media_player_entity", "")):
        if cand_ent and (reg_entry := ent_reg.async_get(cand_ent)) and reg_entry.config_entry_id:
            return str(reg_entry.config_entry_id)
    return ""


def _resolve_active_remote_caps(hass: HomeAssistant, slot_info: Mapping[str, str]) -> int:
    platform = _resolve_slot_platform(hass, slot_info)
    transport = _PLATFORM_SPECS.get(platform, _DEFAULT_REMOTE_SPEC).text_transport
    if not transport:
        return 0
    remote_ent = str(slot_info.get("remote_entity") or "")
    mp_ent = str(slot_info.get("media_player_entity") or "")
    if transport in ("androidtv_remote", "roku"):
        return REM_CAP_TEXT_INPUT if remote_ent.startswith("remote.") else 0
    if transport == "apple_tv":
        ok = hass.services.has_service("apple_tv", "set_keyboard_text") and bool(
            _resolve_apple_tv_config_entry_id(hass, slot_info)
        )
        return REM_CAP_TEXT_INPUT if ok else 0
    mp_svc = _MP_TEXT_SERVICES.get(transport)
    if mp_svc is None or not mp_ent.startswith("media_player."):
        return 0
    return REM_CAP_TEXT_INPUT if hass.services.has_service(mp_svc[0], mp_svc[1]) else 0


def _sanitize_remote_text(raw_text: str | None) -> str:
    if not raw_text:
        return ""
    chars: list[str] = []
    for ch in str(raw_text):
        code = ord(ch)
        if ch in "\r\n\t":
            chars.append(" ")
        elif code >= 32 and code != 127:
            chars.append(ch)
    cleaned = " ".join("".join(chars).split())
    cleaned = cleaned.rstrip(".,!? \t").strip()
    encoded = cleaned.encode("utf-8")
    if len(encoded) > _MAX_REMOTE_TEXT_LEN:
        cleaned = encoded[:_MAX_REMOTE_TEXT_LEN].decode("utf-8", errors="ignore").rstrip()
    return cleaned


def build_remote_catalog_payload(
    coordinator: Any,
) -> tuple[str | None, dict[str, Any]]:
    """Compute chunked metadata catalog for Protocol v1 `remote_catalog`."""
    now_m = time.monotonic()
    cached = coordinator.domain_cache.get_payload("remote_catalog")
    if cached is not None and (now_m - cached[0]) < _PAYLOAD_CACHE_TTL_S:
        cached_res: tuple[str | None, dict[str, Any]] = cached[1]
        return cached_res
    slots = coordinator.media.get_remote_slots()
    slot_rows: list[dict[str, Any]] = []
    for idx, slot in enumerate(slots, start=1):
        ent = (
            slot["remote_entity"]
            if slot["remote_entity"].startswith("remote.")
            else slot["media_player_entity"]
        )
        if ent.startswith(("remote.", "media_player.")):
            slot_rows.append(
                {
                    "index": idx,
                    "label": slot["name"],
                    "entity_id": ent,
                    "area_id": slot["area_id"],
                }
            )
    populated_count = len(slot_rows)
    slots_meta = remote_meta_records(slot_rows) if populated_count else []
    cat_rev, cat_frames = coordinator.transport.pack_remote_catalog_frames(
        slots_meta
    )
    state_str = (slot_rows[0]["label"] or None) if populated_count else None
    attrs: dict[str, Any] = {
        "configured_count": populated_count,
        "slots_meta": slots_meta,
        "slot_rows": slot_rows,
        "rev": cat_rev,
        "frames": cat_frames,
    }
    res = (state_str, attrs)
    coordinator.domain_cache.set_payload(
        "remote_catalog", (time.monotonic(), res), rev=cat_rev
    )
    return res


def build_remote_live_payload(
    coordinator: Any,
) -> tuple[str | None, dict[str, Any]]:
    """Compute live remote slot power states and volume telemetry for Protocol v1 `remote_live`."""
    now_m = time.monotonic()
    cached = coordinator.domain_cache.get_payload("remote_live")
    if cached is not None and (now_m - cached[0]) < _PAYLOAD_CACHE_TTL_S:
        cached_res: tuple[str | None, dict[str, Any]] = cached[1]
        return cached_res

    _, cat_attrs = coordinator.domain_cache.get_remote_catalog_payload()
    cat_rev = int(cat_attrs.get("rev") or 0)
    slots = coordinator.media.get_remote_slots()
    slot_rows: list[dict[str, Any]] = []
    for slot in slots:
        ent = (
            slot["remote_entity"]
            if slot["remote_entity"].startswith("remote.")
            else slot["media_player_entity"]
        )
        if ent.startswith(("remote.", "media_player.")):
            slot_rows.append({"entity_id": ent, "state": ha_value(slot["state"])})
    populated_count = len(slot_rows)
    clamped_active = max(
        1, min(max(1, len(slots)), coordinator.media.active_remote_slot)
    )
    active_slot = clamped_active if populated_count else None
    slot_states = remote_slot_states_bits(slot_rows) if populated_count else ""
    state_str = (slots[clamped_active - 1]["name"] or None) if populated_count else None
    hass = getattr(coordinator, "hass", None)
    if populated_count and hass is not None:
        active_info = slots[clamped_active - 1]
        vol_target_name, vol_pct, vol_muted, vol_caps = _resolve_active_remote_volume_telemetry(
            hass, coordinator, active_info
        )
        remote_caps = _resolve_active_remote_caps(hass, active_info)
    else:
        vol_target_name, vol_pct, vol_muted, vol_caps, remote_caps = "", None, False, 0, 0
    session_active = bool(coordinator.media.remote_session_active)
    wire_vol_pct = format_proto_volume_field(
        vol_pct, half_step=bool(vol_caps & REM_VOL_HALF_STEP)
    )
    rem_rev, rem_payload = coordinator.transport.pack_domain_payload(
        "remote_live",
        cat_rev,
        active_slot,
        populated_count,
        slot_states,
        vol_target_name,
        wire_vol_pct,
        vol_muted,
        vol_caps,
        remote_caps,
        session_active,
    )
    attrs: dict[str, Any] = {
        "catalog_rev": cat_rev,
        "active_slot": active_slot,
        "configured_count": populated_count,
        "slot_states": slot_states,
        "vol_target_name": vol_target_name,
        "vol_pct": vol_pct,
        "vol_muted": vol_muted,
        "vol_caps": vol_caps,
        "remote_caps": remote_caps,
        "session_active": session_active,
        "rev": rem_rev,
        "payload": rem_payload,
    }
    res = (state_str, attrs)
    coordinator.domain_cache.set_payload(
        "remote_live", (time.monotonic(), res), rev=rem_rev
    )
    return res


async def _async_dispatch_media_or_volume_cmd(
    hass: HomeAssistant,
    coord: LatterCoordinator,
    slot_info: dict[str, str],
    effective_media_cmd: str,
    *,
    spec: _PlatformSpec,
    volume_level: float | None = None,
) -> bool:
    remote_ent = slot_info["remote_entity"]
    mp_ent = slot_info["media_player_entity"]
    if effective_media_cmd == "media_play_pause":
        if mp_ent and mp_ent.startswith("media_player."):
            mp_sf = _parse_supported_features(hass.states.get(mp_ent))
            if mp_sf is None or mp_sf == 0 or bool(mp_sf & _MP_PLAY_PAUSE_MASK):
                await hass.services.async_call(
                    "media_player", "media_play_pause", {ATTR_ENTITY_ID: mp_ent}, blocking=False
                )
                return True
        if remote_ent and remote_ent.startswith("remote."):
            rem_cmd = spec.nav_map.get("play_pause", "play_pause")
            await hass.services.async_call(
                "remote", "send_command", {ATTR_ENTITY_ID: remote_ent, "command": rem_cmd}, blocking=False
            )
            return True
        return False

    eff_vol_target, vol_override = _resolve_slot_volume_target(coord, slot_info)
    if effective_media_cmd == "volume_set":
        if (
            volume_level is None
            or isinstance(volume_level, bool)
            or not isinstance(volume_level, (int, float))
            or not math.isfinite(volume_level)
            or volume_level < 0.0
        ):
            return False
        if not _can_dispatch_volume_target(hass, eff_vol_target):
            return False
        return await async_execute_volume_action(
            hass,
            eff_vol_target,
            "volume_set",
            volume_pct=min(100.0, float(volume_level)),
            serialize=True,
        )

    if _can_dispatch_volume_target(
        hass, eff_vol_target
    ) and await async_execute_volume_action(
        hass, eff_vol_target, effective_media_cmd, serialize=True
    ):
        return True

    if (
        not vol_override
        and remote_ent
        and remote_ent.startswith("remote.")
        and (vol_cmd := spec.vol_map.get(effective_media_cmd))
    ):
        await hass.services.async_call(
            "remote",
            "send_command",
            {ATTR_ENTITY_ID: remote_ent, "command": vol_cmd},
            blocking=False,
        )
        return True
    return False


async def _async_dispatch_platform_nav_cmd(
    hass: HomeAssistant,
    *,
    raw_cmd: str,
    cmd_low: str,
    intent: str | None,
    remote_ent: str,
    mp_ent: str,
    spec: _PlatformSpec,
    is_long_press: bool,
    parsed_hold: float,
) -> None:
    key = intent or cmd_low
    if spec.transport == "denonavr" and mp_ent and hass.services.has_service("denonavr", "get_command"):
        denon_path = spec.nav_map.get(key) or (raw_cmd if raw_cmd.startswith("/goform/") else "")
        if denon_path:
            await hass.services.async_call(
                "denonavr", "get_command", {ATTR_ENTITY_ID: mp_ent, "command": denon_path}, blocking=False
            )
            return

    if spec.transport == "webostv" and mp_ent and hass.services.has_service("webostv", "button"):
        webos_btn = spec.nav_map.get(key, raw_cmd.upper())
        await hass.services.async_call(
            "webostv", "button", {ATTR_ENTITY_ID: mp_ent, "button": webos_btn}, blocking=False
        )
        return

    if spec.transport == "kodi" and mp_ent and hass.services.has_service("kodi", "call_method"):
        kodi_method = spec.nav_map.get(key) or (raw_cmd if "." in raw_cmd else "")
        if kodi_method:
            await hass.services.async_call(
                "kodi", "call_method", {ATTR_ENTITY_ID: mp_ent, "method": kodi_method}, blocking=False
            )
            return

    if remote_ent and remote_ent.startswith("remote."):
        long_spec = spec.long_press_cmds.get(key) if is_long_press else None
        if long_spec is not None:
            out_cmd, min_hold = long_spec
            hold_val = max(min_hold, parsed_hold) if parsed_hold > 0.0 else min_hold
        else:
            out_cmd = spec.nav_map.get(key) or (raw_cmd.upper() if spec.upper_unknown else raw_cmd)
            hold_val = parsed_hold if parsed_hold > 0.0 else spec.default_hold_secs
        svc_data: dict[str, Any] = {ATTR_ENTITY_ID: remote_ent, "command": out_cmd}
        if is_long_press:
            svc_data["hold_secs"] = hold_val
        await hass.services.async_call("remote", "send_command", svc_data, blocking=False)
        return

    if (
        spec.adb_fallback
        and mp_ent
        and hass.services.has_service("androidtv", "adb_command")
        and (keycode := ADB_KEYCODE_MAP.get(key)) is not None
    ):
        adb_cmd = f"input keyevent --longpress {keycode}" if is_long_press else f"input keyevent {keycode}"
        await hass.services.async_call(
            "androidtv",
            "adb_command",
            {ATTR_ENTITY_ID: mp_ent, "command": adb_cmd},
            blocking=False,
        )


def _build_remote_text_call(
    hass: HomeAssistant,
    slot_info: Mapping[str, str],
    transport: str,
    clean: str,
) -> tuple[str, str, dict[str, Any]] | None:
    remote_ent = str(slot_info.get("remote_entity") or "")
    mp_ent = str(slot_info.get("media_player_entity") or "")
    if transport in ("androidtv_remote", "roku"):
        if not remote_ent.startswith("remote."):
            return None
        prefix = "text:" if transport == "androidtv_remote" else "Lit_"
        return ("remote", "send_command", {ATTR_ENTITY_ID: remote_ent, "command": f"{prefix}{clean}"})
    if transport == "apple_tv":
        if not hass.services.has_service("apple_tv", "set_keyboard_text"):
            return None
        cfg_id = _resolve_apple_tv_config_entry_id(hass, slot_info)
        return (
            ("apple_tv", "set_keyboard_text", {"config_entry_id": cfg_id, "text": clean})
            if cfg_id
            else None
        )
    mp_svc = _MP_TEXT_SERVICES.get(transport)
    if mp_svc is None or not mp_ent.startswith("media_player.") or not hass.services.has_service(*mp_svc):
        return None
    if transport == "adb":
        escaped = shlex.quote(clean.replace(" ", "%s"))
        return (mp_svc[0], mp_svc[1], {ATTR_ENTITY_ID: mp_ent, "command": f"input text {escaped}"})
    if transport == "webostv":
        return (
            mp_svc[0],
            mp_svc[1],
            {
                ATTR_ENTITY_ID: mp_ent,
                "command": "com.webos.service.ime/insertText",
                "payload": {"text": clean, "replace": False},
            },
        )
    return (
        mp_svc[0],
        mp_svc[1],
        {ATTR_ENTITY_ID: mp_ent, "method": "Input.SendText", "text": clean, "done": False},
    )


async def _async_dispatch_remote_text(
    hass: HomeAssistant,
    *,
    slot_info: Mapping[str, str],
    spec: _PlatformSpec,
    text: str | None,
) -> bool:
    clean = _sanitize_remote_text(text)
    if not clean or not spec.text_transport:
        return False
    svc_call = _build_remote_text_call(hass, slot_info, spec.text_transport, clean)
    if svc_call is None:
        return False
    domain, service, payload = svc_call
    await hass.services.async_call(domain, service, payload, blocking=False)
    return True


def _select_power_toggle_target(
    hass: HomeAssistant, mp_ent: str, remote_ent: str
) -> str:
    if mp_ent:
        mp_st = hass.states.get(mp_ent)
        if mp_st is not None and "supported_features" in mp_st.attributes:
            raw_sf = mp_st.attributes.get("supported_features")
            if raw_sf is not None and not isinstance(raw_sf, bool):
                try:
                    if (int(raw_sf) & _MP_POWER_MASK) == 0 and remote_ent:
                        return remote_ent
                except (TypeError, ValueError):
                    pass
        return mp_ent
    return remote_ent


async def async_execute_remote_action(
    hass: HomeAssistant,
    coord: LatterCoordinator,
    *,
    slot: int | None = None,
    action: str = "",
    command: str | None = None,
    hold_secs: float | None = None,
    volume_level: float | None = None,
    text: str | None = None,
) -> None:
    """Execute a unified TV/AV remote slot switch, power, volume, text, navigation, or long-press command."""
    slots = coord.media.get_remote_slots()
    if not slots:
        return
    slot_num = max(
        1, min(len(slots), int(slot or coord.media.active_remote_slot or 1))
    )
    if slot_num != coord.media.active_remote_slot:
        coord.media.active_remote_slot = slot_num
        coord.invalidate_domains("remote_live", persist=True)

    norm_action = str(action or "").strip().lower()
    if norm_action in ("select_slot", ""):
        return

    raw_cmd = str(command or ("" if norm_action == "long_press" else norm_action)).strip()
    cmd_low = raw_cmd.lower()
    slot_info = slots[slot_num - 1]
    remote_ent = slot_info["remote_entity"]
    mp_ent = slot_info["media_player_entity"]

    if norm_action == "toggle" or cmd_low in ("toggle", "power"):
        if target := _select_power_toggle_target(hass, mp_ent, remote_ent):
            await hass.services.async_call(
                target.split(".")[0], "toggle", {ATTR_ENTITY_ID: target}, blocking=False
            )
        return

    platform = _resolve_slot_platform(hass, slot_info)
    spec = _PLATFORM_SPECS.get(platform, _DEFAULT_REMOTE_SPEC)
    if norm_action == "send_text":
        await _async_dispatch_remote_text(
            hass,
            slot_info=slot_info,
            spec=spec,
            text=text,
        )
        return
    effective_media_cmd = cmd_low if norm_action == "command" else norm_action
    if effective_media_cmd in (
        "volume_set",
        "volume_up",
        "volume_down",
        "volume_mute",
        "media_play_pause",
    ):
        await _async_dispatch_media_or_volume_cmd(
            hass,
            coord,
            slot_info,
            effective_media_cmd,
            spec=spec,
            volume_level=volume_level,
        )
        return

    if not raw_cmd:
        return
    parsed_hold = float(hold_secs) if hold_secs is not None else 0.0
    await _async_dispatch_platform_nav_cmd(
        hass,
        raw_cmd=raw_cmd,
        cmd_low=cmd_low,
        intent=CANONICAL_NAV_INTENT.get(cmd_low),
        remote_ent=remote_ent,
        mp_ent=mp_ent,
        spec=spec,
        is_long_press=norm_action == "long_press" or parsed_hold > 0.0,
        parsed_hold=parsed_hold,
    )
