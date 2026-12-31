"""Half-step volume capability resolution, quantization, target reading, and serialized volume dispatch."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import contextlib
import logging
import math
from typing import Any, Final

from homeassistant.components.media_player.const import (
    DATA_COMPONENT as MEDIA_PLAYER_DATA_COMPONENT,
)
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State

from ..hub_registry import peek_domain_data
from ..protocol_codec import parse_float, parse_opt_float
from ..protocol_specs import STUDIO_LIMITS

_LOGGER = logging.getLogger(__name__)

VOLUME_SET_FLAG: Final[int] = 4
VOLUME_MUTE_FLAG: Final[int] = 8
VOLUME_STEP_FLAG: Final[int] = 1024

_DEFAULT_NUMBER_MIDPOINT: Final[float] = 50.0
_DEFAULT_NUMBER_MAX: Final[float] = 100.0
_DEFAULT_STEP_FRACTION: Final[float] = 0.05
_MAX_HALF_STEP_ENTITIES: Final[int] = int(
    STUDIO_LIMITS["half_step_volume_entities_max"]
)
_MAX_QUEUED_VOLUME_CALLS: Final[int] = 8
_VOLUME_SERIAL_TIMEOUT_S: Final[float] = 2.0
_HALF_STEP_TOLERANCE: Final[float] = 0.15


def is_half_step_volume_value(volume: float | None) -> bool:
    """Return True when a normalized `0.0..1.0` volume sits on a `.5%` (`0.005`) half-step."""
    if volume is None or not math.isfinite(volume) or volume < 0.0 or volume > 1.0:
        return False
    scaled = volume * 200.0
    nearest = math.floor(scaled + 0.5)
    return (nearest & 1) == 1 and abs(scaled - nearest) < _HALF_STEP_TOLERANCE


def _is_half_step_increment_pct(step_pct: float | None) -> bool:
    """Return True when a percentage increment has a `.5` fractional part (e.g. `0.5%`)."""
    if step_pct is None or not math.isfinite(step_pct) or step_pct <= 0.0:
        return False
    scaled = step_pct * 2.0
    nearest = math.floor(scaled + 0.5)
    return (nearest & 1) == 1 and abs(scaled - nearest) < _HALF_STEP_TOLERANCE


def _entity_component_volume_step(hass: HomeAssistant, vol_target: str) -> float | None:
    """Read `MediaPlayerEntity.volume_step` if exposed by HA's entity component."""
    comp = hass.data.get(MEDIA_PLAYER_DATA_COMPONENT)
    get_entity = getattr(comp, "get_entity", None)
    if not callable(get_entity):
        return None
    entity_obj = get_entity(vol_target)
    raw_step = getattr(entity_obj, "volume_step", None) if entity_obj is not None else None
    step_val = parse_opt_float(raw_step)
    if step_val is None or step_val <= 0.0 or step_val >= 1.0:
        return None
    return step_val


def resolve_volume_half_step_cap(
    hass: HomeAssistant,
    vol_target: str,
    volume: float | None = None,
) -> bool:
    """Return True when `vol_target` exposes half-step (`0.5%` / `0.005`) volume capability."""
    if not vol_target:
        return False
    vol_state = hass.states.get(vol_target)
    if vol_state is not None and vol_state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        if vol_state.domain in ("number", "input_number"):
            min_v = parse_float(vol_state.attributes.get("min"), 0.0)
            max_v = parse_float(vol_state.attributes.get("max"), _DEFAULT_NUMBER_MAX)
            step = parse_opt_float(vol_state.attributes.get("step"))
            if (
                step is not None
                and max_v > min_v
                and _is_half_step_increment_pct((step * 100.0) / (max_v - min_v))
            ):
                return True
        elif vol_state.domain == "media_player":
            ent_step = _entity_component_volume_step(hass, vol_target)
            if ent_step is not None and _is_half_step_increment_pct(ent_step * 100.0):
                return True

    obs_vol = volume
    if (
        obs_vol is None
        and vol_state is not None
        and vol_state.domain == "media_player"
        and vol_state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
    ):
        obs_vol = parse_opt_float(vol_state.attributes.get("volume_level"))

    domain_data = peek_domain_data(hass)
    if is_half_step_volume_value(obs_vol):
        if (
            domain_data is not None
            and vol_target not in domain_data.half_step_volume_entities
            and len(domain_data.half_step_volume_entities) < _MAX_HALF_STEP_ENTITIES
        ):
            domain_data.half_step_volume_entities.add(vol_target)
        return True
    return bool(
        domain_data is not None and vol_target in domain_data.half_step_volume_entities
    )


def quantize_volume_pct(
    volume: float | None, *, half_step: bool = False
) -> int | float | None:
    """Quantize a normalized `0.0..1.0` volume to `0..100` integer or `.0`/`.5` half-step."""
    if volume is None or not math.isfinite(volume):
        return None
    clamped = max(0.0, min(1.0, volume))
    if half_step:
        half_units = max(0, min(200, math.floor(clamped * 200.0 + 0.5)))
        return half_units * 0.5
    return max(0, min(100, math.floor(clamped * 100.0 + 0.5)))


def read_volume_from_target(
    hass: HomeAssistant, vol_target: str, fallback_attrs: Mapping[str, Any]
) -> float | None:
    """Read normalized `0.0..1.0` volume from `media_player`, `number`, or `input_number`, or `None`."""
    vol_state = hass.states.get(vol_target)
    if vol_state is not None and vol_state.state not in (
        STATE_UNAVAILABLE,
        STATE_UNKNOWN,
    ):
        if vol_state.domain in ("number", "input_number"):
            val = parse_opt_float(vol_state.state)
            min_v = parse_float(vol_state.attributes.get("min"), 0.0)
            max_v = parse_float(vol_state.attributes.get("max"), _DEFAULT_NUMBER_MAX)
            if val is not None and max_v > min_v:
                return max(0.0, min(1.0, (val - min_v) / (max_v - min_v)))
        else:
            parsed_lvl = parse_opt_float(vol_state.attributes.get("volume_level"))
            if parsed_lvl is not None:
                return max(0.0, min(1.0, parsed_lvl))

    fb_lvl = parse_opt_float(fallback_attrs.get("volume_level"))
    if fb_lvl is not None:
        return max(0.0, min(1.0, fb_lvl))
    return None


def resolve_canonical_volume(
    volume_level: float | None, volume_pct: float | int | None
) -> float | None:
    """Resolve explicit `volume_pct` (`0..100`) or canonical `volume_level` (`0.0..1.0`) without discontinuity."""
    if volume_pct is not None:
        pct = parse_opt_float(volume_pct)
        if pct is None:
            return None
        return max(0.0, min(1.0, pct / 100.0))
    if volume_level is not None:
        lvl = parse_opt_float(volume_level)
        if lvl is None:
            return None
        return max(0.0, min(1.0, lvl))
    return None


def _normalize_volume_action_token(action: str) -> str:
    norm_action = action.strip().lower()
    if norm_action == "volume_up":
        return "up"
    if norm_action == "volume_down":
        return "down"
    if norm_action == "volume_mute":
        return "mute"
    return norm_action


async def _async_dispatch_volume_service(
    hass: HomeAssistant,
    vol_target: str,
    domain: str,
    service: str,
    svc_data: dict[str, Any],
    *,
    blocking: bool = False,
    serialize: bool = False,
) -> None:
    if not serialize:
        await hass.services.async_call(domain, service, svc_data, blocking=blocking)
        return
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        await hass.services.async_call(domain, service, svc_data, blocking=True)
        return
    queued = domain_data.volume_target_queued.get(vol_target, 0)
    if queued >= _MAX_QUEUED_VOLUME_CALLS:
        _LOGGER.debug("Dropping excess queued volume call for '%s'", vol_target)
        return
    lock = domain_data.volume_target_locks.get(vol_target)
    if lock is None:
        if len(domain_data.volume_target_locks) >= _MAX_HALF_STEP_ENTITIES:
            for stale_target in [
                tgt
                for tgt, tgt_lock in domain_data.volume_target_locks.items()
                if not tgt_lock.locked() and domain_data.volume_target_queued.get(tgt, 0) <= 0
            ]:
                domain_data.volume_target_locks.pop(stale_target, None)
                domain_data.volume_target_queued.pop(stale_target, None)
        lock = asyncio.Lock()
        domain_data.volume_target_locks[vol_target] = lock
    domain_data.volume_target_queued[vol_target] = queued + 1
    try:
        async with lock:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(
                    hass.services.async_call(domain, service, svc_data, blocking=True),
                    timeout=_VOLUME_SERIAL_TIMEOUT_S,
                )
    finally:
        rem = domain_data.volume_target_queued.get(vol_target, 1) - 1
        if rem > 0:
            domain_data.volume_target_queued[vol_target] = rem
        else:
            domain_data.volume_target_queued.pop(vol_target, None)
            if not lock.locked():
                domain_data.volume_target_locks.pop(vol_target, None)


async def _async_execute_number_volume(
    hass: HomeAssistant,
    vol_target: str,
    state_obj: State | None,
    norm_action: str,
    resolved_lvl: float | None,
    *,
    blocking: bool = False,
    serialize: bool = False,
) -> bool:
    target_domain = state_obj.domain if state_obj else vol_target.split(".", 1)[0]
    cur_val = (
        parse_float(state_obj.state, _DEFAULT_NUMBER_MIDPOINT)
        if (state_obj and state_obj.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN))
        else _DEFAULT_NUMBER_MIDPOINT
    )
    min_v = parse_float(state_obj.attributes.get("min"), 0.0) if state_obj else 0.0
    max_v = (
        parse_float(state_obj.attributes.get("max"), _DEFAULT_NUMBER_MAX)
        if state_obj
        else _DEFAULT_NUMBER_MAX
    )
    native_step = (
        parse_opt_float(state_obj.attributes.get("step")) if state_obj else None
    )
    step = (
        native_step
        if (native_step is not None and native_step > 0)
        else max(1.0, (max_v - min_v) * _DEFAULT_STEP_FRACTION)
    )

    if norm_action == "up":
        new_val = min(max_v, cur_val + step)
    elif norm_action == "down":
        new_val = max(min_v, cur_val - step)
    elif resolved_lvl is not None:
        new_val = min_v + resolved_lvl * (max_v - min_v)
    else:
        return False

    clamped_val = max(min_v, min(max_v, new_val))

    await _async_dispatch_volume_service(
        hass,
        vol_target,
        target_domain,
        "set_value",
        {ATTR_ENTITY_ID: vol_target, "value": round(clamped_val, 4)},
        blocking=blocking,
        serialize=serialize,
    )
    return True


def _parse_volume_feature_flags(state_obj: State | None) -> tuple[bool, bool, bool]:
    raw_sf = state_obj.attributes.get("supported_features") if state_obj else None
    sf: int | None = None
    if raw_sf is not None and not isinstance(raw_sf, bool):
        try:
            sf = int(raw_sf)
        except (ValueError, TypeError):
            sf = None
    if sf is None:
        return True, True, True
    return (
        (sf & VOLUME_SET_FLAG) != 0,
        (sf & VOLUME_MUTE_FLAG) != 0,
        (sf & VOLUME_STEP_FLAG) != 0,
    )


async def _async_execute_media_player_volume(
    hass: HomeAssistant,
    vol_target: str,
    state_obj: State | None,
    norm_action: str,
    resolved_lvl: float | None,
    *,
    blocking: bool = False,
    serialize: bool = False,
) -> bool:
    can_set, can_mute, can_step = _parse_volume_feature_flags(state_obj)
    cur_lvl = (
        parse_opt_float(state_obj.attributes.get("volume_level"))
        if state_obj is not None
        else None
    )
    svc_name = ""
    svc_data: dict[str, Any] = {ATTR_ENTITY_ID: vol_target}
    if norm_action in ("up", "down"):
        if can_step:
            svc_name = "volume_up" if norm_action == "up" else "volume_down"
        elif can_set and cur_lvl is not None:
            step_delta = (
                _DEFAULT_STEP_FRACTION
                if norm_action == "up"
                else -_DEFAULT_STEP_FRACTION
            )
            target_lvl = (
                resolved_lvl
                if resolved_lvl is not None
                else max(0.0, min(1.0, cur_lvl + step_delta))
            )
            svc_name = "volume_set"
            svc_data["volume_level"] = round(target_lvl, 3)
    elif norm_action == "mute":
        if can_mute:
            is_muted = bool(state_obj.attributes.get("is_volume_muted", False)) if state_obj else False
            svc_name = "volume_mute"
            svc_data["is_volume_muted"] = not is_muted
    elif resolved_lvl is not None and can_set:
        svc_name = "volume_set"
        svc_data["volume_level"] = round(resolved_lvl, 3)

    if not svc_name:
        return False
    await _async_dispatch_volume_service(
        hass,
        vol_target,
        "media_player",
        svc_name,
        svc_data,
        blocking=blocking,
        serialize=serialize,
    )
    return True


async def async_execute_volume_action(
    hass: HomeAssistant,
    vol_target: str,
    action: str,
    volume_level: float | None = None,
    *,
    volume_pct: float | int | None = None,
    blocking: bool = False,
    serialize: bool = False,
) -> bool:
    """Execute a volume action (`'set'`, `'up'`, `'down'`, `'mute'`) on `media_player`, `number`, or `input_number`."""
    if not vol_target:
        return False
    state_obj = hass.states.get(vol_target)
    target_domain = state_obj.domain if state_obj else vol_target.split(".", 1)[0]
    norm_action = _normalize_volume_action_token(action)
    resolved_lvl = resolve_canonical_volume(volume_level, volume_pct)

    if target_domain in ("number", "input_number"):
        return await _async_execute_number_volume(
            hass,
            vol_target,
            state_obj,
            norm_action,
            resolved_lvl,
            blocking=blocking,
            serialize=serialize,
        )
    if target_domain == "media_player":
        return await _async_execute_media_player_volume(
            hass,
            vol_target,
            state_obj,
            norm_action,
            resolved_lvl,
            blocking=blocking,
            serialize=serialize,
        )
    return False
