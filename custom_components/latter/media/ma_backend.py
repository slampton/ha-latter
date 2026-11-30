"""Native-first Music Assistant backend adapter (`MaBackendAdapter`).

Isolates all interactions with Home Assistant's `music_assistant` integration —
preferring public HA services and entities (`music_assistant.*`, `button.*`,
`media_player.*`) first and confining private `entry.runtime_data.mass` access
strictly to genuine upstream gaps with graceful degradation.

Architectural tier: Domain leaf inside `media/` (never imports sibling `media/*`
or orchestration modules).
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
import inspect
import logging
from typing import Any, Final

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

_LOGGER = logging.getLogger(__name__)
_LIBRARY_URI_PREFIX_LEN: Final = len("library://")
_FAVORITE_BUTTON_TRANSLATION_KEYS: Final[frozenset[str]] = frozenset(
    {"favorite_now_playing"}
)
_RECENTLY_PLAYED_FALLBACK_TYPES: Final[tuple[tuple[str, int], ...]] = (
    ("album", 12),
    ("playlist", 8),
    ("podcast", 6),
    ("track", 14),
)
_KNOWN_MEDIA_TYPES: Final[frozenset[str]] = frozenset(
    {"track", "album", "artist", "playlist", "radio", "podcast", "podcast_episode", "audiobook"}
)


@dataclass(slots=True, frozen=True)
class MaLiveQueueState:
    """Snapshot of live Music Assistant queue state read synchronously."""

    shuffle: bool | None = None
    repeat: str | None = None
    favorite: bool | None = None
    item_count: int | None = None
    current_uri: str = ""
    is_dynamic: bool = False
    audio_format: str = ""


@dataclass(slots=True, frozen=True)
class MaQueuePage:
    """Paginated slice of a Music Assistant player queue."""

    items: list[dict[str, Any]]
    total_items: int
    current_index: int | None = None
    current_item_id: str = ""
    source: str = "empty"


def attr_or_key(obj: Any, key: str) -> Any:
    """Read an attribute or mapping key safely without raising."""
    if obj is None:
        return None
    return obj.get(key) if isinstance(obj, Mapping) else getattr(obj, key, None)


_ITEM_DICT_ATTRS: Final[tuple[str, ...]] = (
    "name",
    "title",
    "uri",
    "item_id",
    "provider",
    "provider_instance",
    "provider_domain",
    "provider_mappings",
    "stream_details",
    "streamdetails",
    "audio_format",
    "content_type",
    "sample_rate",
    "bit_depth",
    "bit_rate",
    "available",
    "priority",
    "media_type",
    "media_content_id",
    "media_content_type",
    "media_title",
    "media_artist",
    "media_album_name",
    "year",
    "position",
    "duration",
    "favorite",
    "track_number",
    "disc_number",
    "artists",
    "artist_str",
    "album",
    "metadata",
    "lrc_lyrics",
    "lyrics",
    "description",
    "queue_item_id",
    "media_item",
    "children",
)


def extract_item_dict(obj: Any) -> dict[str, Any]:
    """Normalize a Music Assistant dict, dataclass, or model object to a plain dict."""
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj
    if isinstance(obj, Mapping):
        return dict(obj)
    as_dict = getattr(obj, "as_dict", None)
    if callable(as_dict):
        try:
            dumped = as_dict()
            if isinstance(dumped, dict):
                return dumped
        except (AttributeError, TypeError, ValueError, RuntimeError):
            pass
    to_dict = getattr(obj, "to_dict", None)
    if callable(to_dict):
        try:
            dumped = to_dict()
            if isinstance(dumped, dict):
                return dumped
        except (AttributeError, TypeError, ValueError, RuntimeError):
            pass
    if hasattr(obj, "__dict__"):
        out: dict[str, Any] = {}
        for k, v in vars(obj).items():
            out[k] = v.value if hasattr(v, "value") else v
        if out:
            return out
    result: dict[str, Any] = {}
    for attr in _ITEM_DICT_ATTRS:
        if hasattr(obj, attr):
            val = getattr(obj, attr)
            result[attr] = val.value if hasattr(val, "value") else val
    return result


def parse_media_uri_type(uri: str | None) -> str:
    """Extract the Music Assistant media type token from a URI (`provider://type/id`)."""
    raw = str(uri or "").strip()
    if "://" not in raw:
        return ""
    rest = raw.split("://", 1)[1]
    tok = rest.split("/", 1)[0].strip().lower()
    return tok if tok in _KNOWN_MEDIA_TYPES else ""


def normalize_repeat_mode(val: Any) -> str | None:
    """Normalize HA / Music Assistant repeat values to `'off' | 'all' | 'one'`."""
    if val is None:
        return None
    if hasattr(val, "value"):
        val = val.value
    if isinstance(val, bool):
        return "all" if val else "off"
    raw = str(val).strip().lower()
    if raw in ("one", "repeat_one", "single", "repeatmode.one", "2"):
        return "one"
    if raw in ("all", "repeat_all", "repeatmode.all", "1"):
        return "all"
    if raw in ("off", "none", "false", "repeatmode.off", "0"):
        return "off"
    return None


def _parse_positive_int(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        parsed = int(float(val))
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def format_ma_audio_format(fmt_obj: Any) -> str:
    """Format a Music Assistant `AudioFormat` object or dict as a concise UI readout."""
    if fmt_obj is None:
        return ""
    fmt = extract_item_dict(fmt_obj)
    raw_codec = getattr(fmt.get("content_type"), "value", fmt.get("content_type"))
    codec = str(raw_codec or "").strip().upper()
    if not codec or codec in ("UNKNOWN", "?"):
        codec = ""
    sample_rate = _parse_positive_int(fmt.get("sample_rate"))
    bit_depth = _parse_positive_int(fmt.get("bit_depth"))
    bit_rate = _parse_positive_int(fmt.get("bit_rate"))

    parts: list[str] = []
    if codec:
        parts.append(codec)
    if sample_rate is not None:
        khz = sample_rate / 1000.0
        khz_str = f"{int(khz)}" if khz.is_integer() else f"{khz:.1f}"
        parts.append(f"{khz_str} kHz")
    if bit_depth is not None and bit_depth >= 8:
        parts.append(f"{bit_depth}-bit")
    elif bit_rate is not None:
        kbps = bit_rate // 1000 if bit_rate > 10_000 else bit_rate
        if kbps > 0:
            parts.append(f"{kbps} kbps")
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    head = f"{parts[0]} {parts[1]}" if codec else parts[0]
    tail = parts[2:] if codec else parts[1:]
    return " · ".join([head, *tail]) if tail else head


def get_ma_mass_client(hass: HomeAssistant) -> Any | None:
    """Resolve the active Music Assistant runtime client (`ma_entry.runtime_data.mass`), or None."""
    for entry in sorted(
        hass.config_entries.async_entries("music_assistant"),
        key=lambda e: 0 if e.state is ConfigEntryState.LOADED else 1,
    ):
        if (runtime_data := getattr(entry, "runtime_data", None)) is None:
            continue
        if (mass := getattr(runtime_data, "mass", None)) is not None:
            return mass
        if hasattr(runtime_data, "player_queues") or hasattr(runtime_data, "music"):
            return runtime_data
    return None


def lookup_mass_player(hass: HomeAssistant, player_id: str) -> Any | None:
    """Look up a Music Assistant player model by `player_id` safely, or None."""
    if not player_id:
        return None
    mass = get_ma_mass_client(hass)
    players = getattr(mass, "players", None) if mass is not None else None
    if players is None:
        return None
    if hasattr(players, "get"):
        try:
            if (found := players.get(player_id)) is not None:
                return found
        except (AttributeError, KeyError, TypeError, ValueError, RuntimeError) as err:
            _LOGGER.debug("mass.players.get(%s) skipped: %s", player_id, err)
    if isinstance(players, Iterable) and not isinstance(players, (str, bytes, Mapping)):
        for item in players:
            if str(attr_or_key(item, "player_id") or "").strip() == player_id:
                return item
    return None


def resolve_ma_queue_id_sync(
    hass: HomeAssistant, ma_target: str, mass: Any | None = None
) -> str:
    """Synchronously resolve the Music Assistant `queue_id` for a `media_player` entity."""
    if not ma_target:
        return ""
    if (st := hass.states.get(ma_target)) is not None and (
        active_q := str(st.attributes.get("active_queue") or "").strip()
    ):
        return active_q
    ent_entry = er.async_get(hass).async_get(ma_target)
    uid = str(ent_entry.unique_id or "").strip() if ent_entry is not None else ""
    eff_mass = mass if mass is not None else get_ma_mass_client(hass)
    if uid and (players := getattr(eff_mass, "players", None)) is not None and hasattr(players, "get"):
        try:
            p_obj = players.get(uid)
            act_src = str(
                getattr(p_obj, "active_source", None)
                or getattr(p_obj, "active_group", None)
                or ""
            ).strip()
            pqs = getattr(eff_mass, "player_queues", None)
            if act_src and pqs is not None and hasattr(pqs, "get") and pqs.get(act_src) is not None:
                return act_src
        except (AttributeError, KeyError, TypeError, ValueError, RuntimeError) as err:
            _LOGGER.debug("resolve_ma_queue_id_sync(%s) skipped: %s", ma_target, err)
    return uid


def _extract_queue_item_meta(cur_item: Any) -> tuple[bool | None, str, str]:
    if cur_item is None:
        return None, "", ""
    cur_d = extract_item_dict(cur_item)
    m_item = extract_item_dict(cur_d.get("media_item") or {})
    raw_fav = m_item.get("favorite")
    if raw_fav is None:
        raw_fav = cur_d.get("favorite")
    fav = bool(raw_fav) if raw_fav is not None else None
    cur_uri = str(
        m_item.get("uri") or cur_d.get("uri") or cur_d.get("media_content_id") or ""
    ).strip()
    stream_d = extract_item_dict(cur_d.get("streamdetails") or {})
    audio_fmt = format_ma_audio_format(stream_d.get("audio_format"))
    return fav, cur_uri, audio_fmt


def read_live_ma_queue_state_sync(
    hass: HomeAssistant, ma_target: str | None
) -> MaLiveQueueState:
    """Read live shuffle, repeat, favorite, count, URI, dynamic flag, and audio format."""
    if not ma_target:
        return MaLiveQueueState()
    mass = get_ma_mass_client(hass)
    pqs = getattr(mass, "player_queues", None)
    if pqs is None or not (hasattr(pqs, "get") or isinstance(pqs, dict)):
        return MaLiveQueueState()
    queue_id = resolve_ma_queue_id_sync(hass, ma_target, mass) or ma_target
    try:
        q_obj = pqs.get(queue_id)
    except (AttributeError, KeyError, TypeError, ValueError, RuntimeError):
        return MaLiveQueueState()
    if q_obj is None:
        return MaLiveQueueState()

    q_dict = extract_item_dict(q_obj) if isinstance(q_obj, dict) else None
    raw_shuf = q_dict.get("shuffle_enabled") if q_dict is not None else getattr(q_obj, "shuffle_enabled", None)
    shuf = bool(raw_shuf) if raw_shuf is not None else None
    raw_rep = q_dict.get("repeat_mode") if q_dict is not None else getattr(q_obj, "repeat_mode", None)
    rep = normalize_repeat_mode(raw_rep)

    raw_items = q_dict.get("items") if q_dict is not None else getattr(q_obj, "items", None)
    q_cnt: int | None = None
    if isinstance(raw_items, int) and not isinstance(raw_items, bool):
        q_cnt = max(0, raw_items)
    elif isinstance(raw_items, list):
        q_cnt = len(raw_items)

    cur_item = q_dict.get("current_item") if q_dict is not None else getattr(q_obj, "current_item", None)
    fav, cur_uri, audio_fmt = _extract_queue_item_meta(cur_item)
    raw_dyn = q_dict.get("is_dynamic") if q_dict is not None else getattr(q_obj, "is_dynamic", None)
    return MaLiveQueueState(
        shuffle=shuf,
        repeat=rep,
        favorite=fav,
        item_count=q_cnt,
        current_uri=cur_uri,
        is_dynamic=bool(raw_dyn) if raw_dyn is not None else False,
        audio_format=audio_fmt,
    )


def find_ma_favorite_button_entity(
    hass: HomeAssistant, ma_target: str | None
) -> str | None:
    """Find the native MA `Favorite current song` button entity for `ma_target`, if live."""
    if not ma_target:
        return None
    ent_reg = er.async_get(hass)
    target_entry = ent_reg.async_get(ma_target)
    if target_entry is None or not target_entry.device_id:
        return None
    for entry in er.async_entries_for_device(ent_reg, target_entry.device_id):
        if (
            entry.domain == "button"
            and entry.platform == "music_assistant"
            and not entry.disabled_by
            and entry.translation_key in _FAVORITE_BUTTON_TRANSLATION_KEYS
        ):
            st = hass.states.get(entry.entity_id)
            if st is None or st.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                return str(entry.entity_id)
    return None


async def _async_apply_mass_favorite(
    music_ctrl: Any, item_uri: str, *, target_fav: bool
) -> bool:
    if music_ctrl is None or not item_uri:
        return False
    try:
        if target_fav and hasattr(music_ctrl, "add_item_to_favorites"):
            await music_ctrl.add_item_to_favorites(item_uri)
            return True
        if not target_fav and hasattr(music_ctrl, "remove_item_from_favorites"):
            rem_fn = music_ctrl.remove_item_from_favorites
            mtype = parse_media_uri_type(item_uri) or "track"
            item_id: str | int = ""
            if item_uri.startswith("library://") and "/" in item_uri[_LIBRARY_URI_PREFIX_LEN:]:
                item_id = item_uri.rsplit("/", 1)[-1]
            elif hasattr(music_ctrl, "get_item_by_uri"):
                item_d = extract_item_dict(await music_ctrl.get_item_by_uri(item_uri))
                if item_d.get("item_id") is not None:
                    item_id = item_d["item_id"]
                if item_d.get("media_type"):
                    mtype = str(item_d["media_type"])
            if not item_id and "://" in item_uri:
                item_id = item_uri.rsplit("/", 1)[-1]
            pos_params = [
                p
                for p in inspect.signature(rem_fn).parameters.values()
                if p.kind
                in (
                    inspect.Parameter.POSITIONAL_ONLY,
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                )
            ]
            if len(pos_params) == 1:
                await rem_fn(item_uri)
            else:
                await rem_fn(mtype, item_id or item_uri)
            return True
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("mass.music favorite toggle for '%s' failed: %s", item_uri, err)
    return False


async def async_set_favorite(
    hass: HomeAssistant,
    ma_target: str | None,
    item_uri: str,
    *,
    target_fav: bool,
    is_current_track: bool,
) -> bool:
    """Set favorite state: native MA Favorite button for adding current song, `mass.music` fallback."""
    if (
        target_fav
        and is_current_track
        and hass.services.has_service("button", "press")
        and (fav_btn := find_ma_favorite_button_entity(hass, ma_target)) is not None
    ):
        try:
            await hass.services.async_call(
                "button",
                "press",
                {ATTR_ENTITY_ID: fav_btn},
                blocking=True,
            )
            return True
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Native favorite button.press(%s) failed: %s", fav_btn, err)

    mass = get_ma_mass_client(hass)
    return await _async_apply_mass_favorite(
        getattr(mass, "music", None), item_uri, target_fav=target_fav
    )


_QUEUE_PAGE_LIMIT: Final[int] = 100
_QUEUE_MAX_SCAN: Final[int] = 500


async def _async_fetch_native_get_queue_dict(
    hass: HomeAssistant, ma_target: str
) -> dict[str, Any]:
    if not ma_target or not hass.services.has_service("music_assistant", "get_queue"):
        return {}
    try:
        resp = await hass.services.async_call(
            "music_assistant",
            "get_queue",
            {ATTR_ENTITY_ID: ma_target},
            blocking=True,
            return_response=True,
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("music_assistant.get_queue(%s) failed: %s", ma_target, err)
        return {}
    return _extract_queue_response_body(resp, ma_target)


async def _async_resolve_queue_next_shift(
    pqs: Any, queue_id: str, q_data: dict[str, Any], clean_qid: str
) -> int:
    cur_raw = q_data.get("current_item")
    cur_qid = (
        str(extract_item_dict(cur_raw).get("queue_item_id") or "").strip()
        if cur_raw is not None
        else ""
    )
    items_list: list[dict[str, Any]] = []
    fetch_fn = getattr(pqs, "fetch_player_queue_items", None) or getattr(pqs, "items", None)
    if callable(fetch_fn):
        for page_offset in range(0, _QUEUE_MAX_SCAN, _QUEUE_PAGE_LIMIT):
            fetched = await fetch_fn(queue_id, limit=_QUEUE_PAGE_LIMIT, offset=page_offset)
            if not (isinstance(fetched, Sequence) and not isinstance(fetched, (str, bytes))):
                break
            batch = [extract_item_dict(x) for x in fetched]
            items_list.extend(batch)
            found_target = any(
                str(it.get("queue_item_id") or "").strip() == clean_qid for it in items_list
            )
            found_cur = (
                not cur_qid
                or isinstance(q_data.get("current_index"), int)
                or any(str(it.get("queue_item_id") or "").strip() == cur_qid for it in items_list)
            )
            if (found_target and found_cur) or len(batch) < _QUEUE_PAGE_LIMIT:
                break
    if not items_list:
        for list_key in ("queue_items", "items"):
            if isinstance(cand_l := q_data.get(list_key), list):
                items_list = [extract_item_dict(x) for x in cand_l]
                break
    item_index = next(
        (idx for idx, it in enumerate(items_list) if str(it.get("queue_item_id") or "").strip() == clean_qid),
        -1,
    )
    if item_index < 0:
        return 0

    current_index: int | None = None
    raw_cur_idx = q_data.get("current_index")
    if isinstance(raw_cur_idx, int) and not isinstance(raw_cur_idx, bool):
        current_index = raw_cur_idx
    elif hasattr(pqs, "get") and (q_obj := pqs.get(queue_id)) is not None:
        cand_idx = getattr(q_obj, "current_index", None)
        if isinstance(cand_idx, int) and not isinstance(cand_idx, bool):
            current_index = cand_idx
    if current_index is None:
        current_index = next(
            (idx for idx, it in enumerate(items_list) if cur_qid and str(it.get("queue_item_id") or "").strip() == cur_qid),
            0,
        )
    return (current_index - item_index) if item_index < current_index else ((current_index + 1) - item_index)


async def async_queue_mutate(
    hass: HomeAssistant,
    ma_target: str | None,
    action: str,
    queue_item_id: str,
    *,
    pos_shift: int | str | None = None,
) -> bool:
    """Execute a Music Assistant queue mutation (`queue_play`, `queue_move`, `queue_delete`)."""
    clean_qid = str(queue_item_id or "").strip()
    if not ma_target or not clean_qid:
        return False
    q_data = await _async_fetch_native_get_queue_dict(hass, ma_target)
    mass = get_ma_mass_client(hass)
    pqs = getattr(mass, "player_queues", None) if mass is not None else None
    queue_id = str(q_data.get("queue_id") or "").strip() or resolve_ma_queue_id_sync(hass, ma_target, mass) or ma_target
    if pqs is None or not queue_id:
        return False
    try:
        if action in ("queue_play", "play_index") and hasattr(pqs, "play_index"):
            await pqs.play_index(queue_id, clean_qid)
            return True
        if action in ("queue_delete", "delete_item") and hasattr(pqs, "delete_item"):
            await pqs.delete_item(queue_id, item_id_or_index=clean_qid)
            return True
        if action in ("queue_move", "move_item") and hasattr(pqs, "move_item") and pos_shift is not None:
            raw_shift_str = str(pos_shift).strip().lower()
            if raw_shift_str == "next":
                shift_int = await _async_resolve_queue_next_shift(pqs, queue_id, q_data, clean_qid)
            else:
                try:
                    shift_int = int(raw_shift_str)
                except ValueError:
                    shift_int = 0
            if shift_int != 0:
                await pqs.move_item(queue_id, clean_qid, pos_shift=shift_int)
                return True
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("MA queue %s(%s) failed: %s", action, clean_qid, err)
    return False


def _ha_get_queue_supports_pagination(hass: HomeAssistant) -> bool:
    """Detect whether HA's native `music_assistant.get_queue` accepts `limit`/`offset` (HA 2026.12+)."""
    svc_map = getattr(hass.services, "async_services_for_domain", None)
    if not callable(svc_map):
        return False
    try:
        ma_svcs = svc_map("music_assistant")
    except Exception:  # noqa: BLE001
        return False
    svc_obj = ma_svcs.get("get_queue") if isinstance(ma_svcs, Mapping) else None
    schema = getattr(svc_obj, "schema", None)
    schema_dict = getattr(schema, "schema", None)
    if not isinstance(schema_dict, Mapping):
        return False
    keys = {str(getattr(k, "schema", k)) for k in schema_dict}
    return "limit" in keys and "offset" in keys


def _extract_queue_response_body(resp: Any, ma_target: str) -> dict[str, Any]:
    if not isinstance(resp, dict):
        return {}
    if ma_target in resp and isinstance(resp[ma_target], dict):
        return dict(resp[ma_target])
    if len(resp) == 1:
        only_val = next(iter(resp.values()))
        if isinstance(only_val, dict):
            return dict(only_val)
    return resp


def _fallback_queue_items_from_dict(q_data: dict[str, Any]) -> list[dict[str, Any]]:
    for list_key in ("queue_items", "items"):
        cand_list = q_data.get(list_key)
        if isinstance(cand_list, list) and cand_list:
            return [extract_item_dict(x) for x in cand_list]
    out: list[dict[str, Any]] = []
    if (cur_raw := q_data.get("current_item")) is not None and (cur_d := extract_item_dict(cur_raw)):
        out.append(cur_d)
    if (
        (nxt_raw := q_data.get("next_item")) is not None
        and (nxt_d := extract_item_dict(nxt_raw))
        and (not out or not nxt_d.get("queue_item_id") or nxt_d.get("queue_item_id") != out[0].get("queue_item_id"))
    ):
        out.append(nxt_d)
    return out


async def _async_get_queue_page_native_ha(
    hass: HomeAssistant, ma_target: str, *, limit: int, offset: int
) -> MaQueuePage | None:
    try:
        resp = await hass.services.async_call(
            "music_assistant",
            "get_queue",
            {ATTR_ENTITY_ID: ma_target, "limit": limit, "offset": offset},
            blocking=True,
            return_response=True,
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Native get_queue(limit/offset) failed for %s: %s", ma_target, err)
        return None
    body = _extract_queue_response_body(resp, ma_target)
    raw_items = body.get("items")
    if not isinstance(raw_items, list):
        return None
    items = [extract_item_dict(it) for it in raw_items]
    total = _parse_positive_int(body.get("total_items")) or (offset + len(items))
    cur_idx = body.get("current_index")
    cur_item = extract_item_dict(body.get("current_item") or {})
    return MaQueuePage(
        items=items,
        total_items=total,
        current_index=int(cur_idx) if isinstance(cur_idx, int) and not isinstance(cur_idx, bool) else None,
        current_item_id=str(cur_item.get("queue_item_id") or "").strip(),
        source="ha_service",
    )


def _merge_mass_queue_header(
    pqs: Any,
    queue_id: str,
    cur_item_id: str,
    total_count: int | None,
    cur_idx: int | None,
) -> tuple[str, int | None, int | None]:
    if pqs is None or not (hasattr(pqs, "get") or isinstance(pqs, dict)):
        return cur_item_id, total_count, cur_idx
    try:
        q_obj = pqs.get(queue_id)
    except (AttributeError, KeyError, TypeError, ValueError, RuntimeError) as err:
        _LOGGER.debug("Reading MA queue header for %s skipped: %s", queue_id, err)
        return cur_item_id, total_count, cur_idx
    if q_obj is None:
        return cur_item_id, total_count, cur_idx
    if not cur_item_id and (cur_obj := getattr(q_obj, "current_item", None)) is not None:
        cur_item_id = str(extract_item_dict(cur_obj).get("queue_item_id") or "").strip()
    if total_count is None and isinstance(q_cnt := getattr(q_obj, "items", None), int) and not isinstance(q_cnt, bool):
        total_count = max(0, q_cnt)
    if cur_idx is None and isinstance(q_ci := getattr(q_obj, "current_index", None), int) and not isinstance(q_ci, bool):
        cur_idx = q_ci
    return cur_item_id, total_count, cur_idx


async def async_get_queue_items_page(
    hass: HomeAssistant,
    ma_target: str,
    *,
    limit: int,
    offset: int,
) -> MaQueuePage:
    """Fetch a paginated slice of MA queue items: native HA service first, `mass` gap-fill second."""
    if not ma_target:
        return MaQueuePage(items=[], total_items=0)

    if (
        hass.services.has_service("music_assistant", "get_queue")
        and _ha_get_queue_supports_pagination(hass)
        and (
            native_page := await _async_get_queue_page_native_ha(
                hass, ma_target, limit=limit, offset=offset
            )
        )
        is not None
    ):
        return native_page

    q_data = await _async_fetch_native_get_queue_dict(hass, ma_target)
    mass = get_ma_mass_client(hass)
    queue_id = str(q_data.get("queue_id") or "").strip() or resolve_ma_queue_id_sync(hass, ma_target, mass) or ma_target
    cur_item_id = (
        str(extract_item_dict(q_data.get("current_item") or {}).get("queue_item_id") or "").strip()
        if q_data.get("current_item") is not None
        else ""
    )
    raw_total = q_data.get("items")
    total_count: int | None = (
        max(0, int(raw_total))
        if isinstance(raw_total, int) and not isinstance(raw_total, bool)
        else None
    )
    cur_idx: int | None = (
        int(q_data["current_index"])
        if isinstance(q_data.get("current_index"), int) and not isinstance(q_data.get("current_index"), bool)
        else None
    )

    pqs = getattr(mass, "player_queues", None) if mass is not None else None
    cur_item_id, total_count, cur_idx = _merge_mass_queue_header(
        pqs, queue_id, cur_item_id, total_count, cur_idx
    )

    fetch_fn = (
        getattr(pqs, "fetch_player_queue_items", None)
        or getattr(pqs, "items", None)
        if pqs is not None
        else None
    )
    if callable(fetch_fn) and queue_id:
        try:
            raw_slice = await fetch_fn(queue_id, limit=limit, offset=offset)
            if isinstance(raw_slice, Sequence) and not isinstance(raw_slice, (str, bytes)):
                items = [extract_item_dict(it) for it in raw_slice]
                return MaQueuePage(
                    items=items,
                    total_items=total_count if total_count is not None else (offset + len(items)),
                    current_index=cur_idx,
                    current_item_id=cur_item_id,
                    source="mass_client",
                )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("mass.player_queues items(%s) failed: %s", queue_id, err)

    if q_data:
        fallback_items = _fallback_queue_items_from_dict(q_data)
        return MaQueuePage(
            items=fallback_items if offset == 0 else [],
            total_items=total_count if total_count is not None else len(fallback_items),
            current_index=cur_idx,
            current_item_id=cur_item_id,
            source="ha_service",
        )

    return MaQueuePage(items=[], total_items=0)


def read_current_queue_media_item_sync(
    hass: HomeAssistant, ma_target: str | None
) -> dict[str, Any] | None:
    """Read the in-memory `current_item.media_item` dict for `ma_target`, or None."""
    if not ma_target:
        return None
    mass = get_ma_mass_client(hass)
    pqs = getattr(mass, "player_queues", None) if mass is not None else None
    if pqs is None or not (hasattr(pqs, "get") or isinstance(pqs, dict)):
        return None
    qid = resolve_ma_queue_id_sync(hass, ma_target, mass) or ma_target
    try:
        q_obj = pqs.get(qid)
        cur_obj = getattr(q_obj, "current_item", None) if q_obj is not None else None
        m_obj = getattr(cur_obj, "media_item", None) if cur_obj is not None else None
        if m_obj is not None:
            return extract_item_dict(m_obj)
    except (AttributeError, KeyError, TypeError, ValueError, RuntimeError) as err:
        _LOGGER.debug("Reading in-memory queue media_item for %s skipped: %s", qid, err)
    return None


async def async_hydrate_item_by_uri(
    hass: HomeAssistant, uri: str
) -> dict[str, Any] | None:
    """Hydrate full Music Assistant metadata (lyrics, bio, year) by URI via `mass.music`."""
    if not uri or "://" not in uri:
        return None
    mass = get_ma_mass_client(hass)
    if mass is None:
        return None
    get_by_uri = getattr(getattr(mass, "music", None), "get_item_by_uri", None)
    send_cmd = getattr(mass, "send_command", None)
    try:
        if callable(get_by_uri):
            raw = await get_by_uri(uri)
        elif callable(send_cmd):
            raw = await send_cmd("music/item_by_uri", uri=uri)
        else:
            return None
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("MA item hydration failed for %s: %s", uri, err)
        return None
    item_d = extract_item_dict(raw)
    return item_d or None


async def async_fetch_provider_track(
    hass: HomeAssistant, provider_instance: str, item_id: str
) -> dict[str, Any] | None:
    """Fetch a track dict directly from its backing MA provider (`mass.music.get_track`)."""
    if not provider_instance or not item_id:
        return None
    mass = get_ma_mass_client(hass)
    if mass is None:
        return None
    get_track = getattr(getattr(mass, "music", None), "get_track", None)
    send_cmd = getattr(mass, "send_command", None)
    try:
        if callable(get_track):
            raw = await get_track(item_id, provider_instance)
        elif callable(send_cmd):
            raw = await send_cmd(
                "music/tracks/get",
                item_id=item_id,
                provider_instance_id_or_domain=provider_instance,
            )
        else:
            return None
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("MA provider track fetch failed (%s/%s): %s", provider_instance, item_id, err)
        return None
    item_d = extract_item_dict(raw)
    return item_d or None


async def async_get_track_lyrics_raw(
    hass: HomeAssistant, track_item: dict[str, Any]
) -> Any:
    """Invoke MA's local `metadata/get_track_lyrics` controller safely."""
    mass = get_ma_mass_client(hass)
    if mass is None or not track_item:
        return None
    get_lyr = getattr(getattr(mass, "metadata", None), "get_track_lyrics", None)
    if callable(get_lyr):
        try:
            return await get_lyr(track_item)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("mass.metadata.get_track_lyrics skipped: %s", err)
    send_cmd = getattr(mass, "send_command", None)
    if callable(send_cmd):
        try:
            return await send_cmd("metadata/get_track_lyrics", track=track_item)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("mass.send_command('metadata/get_track_lyrics') skipped: %s", err)
    return None


async def async_get_library_items_rich(
    hass: HomeAssistant,
    config_entry_id: str | None,
    media_type: str,
    search: str,
    limit: int,
) -> list[dict[str, Any]]:
    """Fetch library items retaining metadata/year via `mass.music` with native `get_library` fallback."""
    mass = get_ma_mass_client(hass)
    music = getattr(mass, "music", None) if mass is not None else None
    method_name = {
        "track": "get_library_tracks",
        "artist": "get_library_artists",
        "album": "get_library_albums",
    }.get(media_type, "")
    if method_name and callable(fn := getattr(music, method_name, None)):
        try:
            res = await fn(search=search, limit=limit)
            if isinstance(res, Sequence) and not isinstance(res, (str, bytes)) and res:
                return [extract_item_dict(x) for x in res]
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("mass.music.%s(%r) failed: %s", method_name, search, err)
    if not config_entry_id:
        return []
    return await async_call_ma_get_library(
        hass, config_entry_id, media_type, search=search, limit=limit
    )


async def async_call_ma_get_library(
    hass: HomeAssistant,
    config_entry_id: str,
    media_type: str,
    *,
    favorite: bool | None = None,
    search: str | None = None,
    limit: int = 100,
    order_by: str | None = None,
) -> list[dict[str, Any]]:
    """Call native Home Assistant `music_assistant.get_library` safely."""
    if not config_entry_id or not hass.services.has_service("music_assistant", "get_library"):
        return []
    payload: dict[str, Any] = {
        "config_entry_id": config_entry_id,
        "media_type": media_type,
        "limit": limit,
    }
    if favorite is not None:
        payload["favorite"] = favorite
    if search:
        payload["search"] = search
    if order_by:
        payload["order_by"] = order_by
    try:
        resp = await hass.services.async_call(
            "music_assistant",
            "get_library",
            payload,
            blocking=True,
            return_response=True,
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("music_assistant.get_library(%s) failed: %s", media_type, err)
        return []
    if not isinstance(resp, dict):
        return []
    raw_items = resp.get("items")
    return [extract_item_dict(item) for item in raw_items] if isinstance(raw_items, list) else []


def _normalize_recent_item(raw: Any, fallback_type: str = "") -> dict[str, Any] | None:
    item = extract_item_dict(raw)
    uri = str(item.get("uri") or item.get("media_content_id") or "").strip()
    name = str(item.get("name") or item.get("title") or "").strip()
    if not uri or not name:
        return None
    raw_mtype = getattr(item.get("media_type"), "value", item.get("media_type"))
    mtype = str(raw_mtype or parse_media_uri_type(uri) or fallback_type or "track").strip().lower()
    return {"name": name, "id": uri, "type": mtype, "active": False}


async def _async_query_mass_recently_played(mass: Any, limit: int) -> list[dict[str, Any]]:
    if mass is None:
        return []
    music_ctrl = getattr(mass, "music", None)
    recent_fn = getattr(music_ctrl, "recently_played", None) if music_ctrl is not None else None
    raw_items: Any = None
    try:
        if callable(recent_fn):
            raw_items = await recent_fn(limit=limit)
        elif callable(send_cmd := getattr(mass, "send_command", None)):
            raw_items = await send_cmd("music/recently_played_items", limit=limit)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("MA recently_played_items failed, falling back to get_library: %s", err)
        return []
    if not isinstance(raw_items, list):
        return []
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in raw_items:
        norm = _normalize_recent_item(entry)
        if norm is not None and norm["id"] not in seen:
            seen.add(norm["id"])
            out.append(norm)
    return out


async def async_get_recently_played_items(
    hass: HomeAssistant,
    config_entry_id: str,
    *,
    limit: int = 40,
) -> list[dict[str, Any]]:
    """Return Recently Played items: cross-type MA playlog first, native `get_library` fallback."""
    mass_items = await _async_query_mass_recently_played(get_ma_mass_client(hass), limit)
    if mass_items:
        return mass_items

    batches = await asyncio.gather(
        *(
            async_call_ma_get_library(
                hass,
                config_entry_id,
                mtype,
                limit=per_limit,
                order_by="last_played_desc",
            )
            for mtype, per_limit in _RECENTLY_PLAYED_FALLBACK_TYPES
        )
    )
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for (mtype, _per_limit), raw_items in zip(_RECENTLY_PLAYED_FALLBACK_TYPES, batches, strict=True):
        for entry in raw_items:
            norm = _normalize_recent_item(entry, fallback_type=mtype)
            if norm is not None and norm["id"] not in seen:
                seen.add(norm["id"])
                out.append(norm)
    return out[:limit]
