"""Music Assistant & Home Assistant media browse engine."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping, Sequence
import logging
import re
import time
from typing import Any, Final

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr, entity_registry as er

from ..hub_registry import (
    get_area_state_index,
    get_domain_data,
    peek_domain_data,
    resolve_entity_display_name,
)
from ..protocol_codec import parse_opt_float, parse_round_int
from .linking import (
    resolve_local_ma_speaker_ids,
    resolve_ma_counterpart_entity,
)
from .lyrics import (
    browse_track_bio,
    clear_lyrics_cache,
    extract_artist_name,
    extract_item_dict,
    get_ma_config_entry_id,
    resolve_speaker_playing_metadata,
)
from .ma_backend import (
    async_call_ma_get_library as call_ma_get_library,
    async_get_queue_items_page,
    async_get_recently_played_items,
    is_ma_non_speaker_entity,
    parse_media_uri_type,
)

_LOGGER = logging.getLogger(__name__)

ARTIST_SEPARATOR: Final = " - "
NO_MA_PLAYER_TEXT: Final = "No Music Assistant player to browse with"
_MUSIC_SUFFIX_LEN: Final[int] = 6
_HA_FEATURE_GROUPING: Final[int] = 524288
_BROWSE_CACHE_TTL_S: Final[float] = 45.0
_BROWSE_CACHE_MAX_ENTRIES: Final[int] = 32
_CACHEABLE_BROWSE_MODES: Final[frozenset[str]] = frozenset(
    {
        "favorites",
        "playlist",
        "artist",
        "album",
        "radio",
        "podcast",
        "audiobook",
        "track",
        "artist_albums",
        "album_tracks",
        "current_album_tracks",
        "podcast_episodes",
    }
)

LIBRARY_MEDIA_TYPES: set[str] = {
    "playlist",
    "artist",
    "album",
    "radio",
    "podcast",
    "audiobook",
    "track",
}

_FAVORITE_MEDIA_TYPES: Final[tuple[str, ...]] = (
    "playlist",
    "artist",
    "album",
    "radio",
    "podcast",
    "audiobook",
    "track",
)


def invalidate_browse_cache(hass: HomeAssistant, mode: str | None = None) -> None:
    """Invalidate all or one mode from the bounded per-Hub TTL browse cache."""
    domain_data = peek_domain_data(hass)
    if domain_data is None:
        return
    if mode is None:
        domain_data.ma_browse_cache.clear()
        return
    mode_low = mode.strip().lower()
    for key in [k for k in domain_data.ma_browse_cache if k and k[0] == mode_low]:
        domain_data.ma_browse_cache.pop(key, None)


def clear_browse_cache(hass: HomeAssistant | None = None) -> None:
    """Clear the bounded LRU browse & lyrics caches on unload."""
    if hass is not None:
        clear_lyrics_cache(hass)
        invalidate_browse_cache(hass)


def choose_browse_entity(
    preferred: Iterable[str | None], ma_players: Iterable[str]
) -> str | None:
    """Return the Music Assistant player to browse the library with, or None if there is none."""
    available = sorted({p for p in ma_players if p})
    for ent in preferred:
        if ent and ent in available:
            return ent
    return available[0] if available else None


def browse_node_dict(node: Any) -> dict[str, Any] | None:
    """Return a `media_player.browse_media` result as a dict, or None."""
    if isinstance(node, Mapping):
        return dict(node)
    as_dict = getattr(node, "as_dict", None)
    if callable(as_dict):
        result = as_dict()
        return dict(result) if isinstance(result, Mapping) else None
    return None


def _child_uri(child: Mapping[str, Any]) -> str:
    return str(child.get("media_content_id") or child.get("uri") or "")


def _child_title(child: Mapping[str, Any]) -> str:
    return str(child.get("title") or child.get("name") or "").strip()


def strip_artist_prefix(title: str, artist: str) -> str:
    """Drop a leading `'<artist> - '` when it names the given artist."""
    prefix = f"{artist}{ARTIST_SEPARATOR}"
    if artist and title.lower().startswith(prefix.lower()) and len(title) > len(prefix):
        return title[len(prefix) :].strip()
    return title


def common_artist(titles: Sequence[str]) -> str:
    """Return the artist every `'<artist> - <title>'` shares, or `''`."""
    artists = {t.split(ARTIST_SEPARATOR, 1)[0] for t in titles if ARTIST_SEPARATOR in t}
    if len(artists) == 1 and all(ARTIST_SEPARATOR in t for t in titles):
        return artists.pop()
    return ""


def album_track_slots(
    children: Iterable[Mapping[str, Any]], current_title: str = ""
) -> list[dict[str, Any]]:
    """Browse slots for an album's tracks in Music Assistant's full order, numbered 1..N."""
    tracks = [c for c in children if _child_uri(c) and _child_title(c)]
    artist = common_artist([_child_title(c) for c in tracks])
    cur = current_title.strip().lower()
    slots: list[dict[str, Any]] = []
    for num, child in enumerate(tracks, start=1):
        title = strip_artist_prefix(_child_title(child), artist)
        slots.append(
            {
                "name": f"{num}. {title}",
                "id": _child_uri(child),
                "type": "track",
                "active": bool(cur) and cur in (title.lower(), _child_title(child).lower()),
            }
        )
    return slots


def artist_album_slots(
    children: Iterable[Mapping[str, Any]],
    artist: str,
    sort: str,
    year_order: Sequence[str] = (),
) -> list[dict[str, Any]]:
    """Browse slots for an artist's albums."""
    albums = [
        c
        for c in children
        if _child_uri(c)
        and _child_title(c)
        and (
            "album"
            in str(c.get("media_class") or c.get("media_content_type") or "").lower()
            or "://album/" in _child_uri(c)
        )
    ]
    rows = [(strip_artist_prefix(_child_title(c), artist), _child_uri(c)) for c in albums]
    if sort == "name":
        rows.sort(key=lambda r: r[0].lower())
    elif year_order:
        rank = {uri: i for i, uri in enumerate(year_order)}
        rows = sorted(rows, key=lambda r: rank.get(r[1], len(rank)))
    return [
        {"name": name, "id": uri, "type": "album", "active": False} for name, uri in rows
    ]


def text_slot(message: str) -> list[dict[str, Any]]:
    """One non-playable slot that tells the user why the list is empty."""
    return [{"name": message, "id": "", "type": "text", "active": False}]


def _ma_browse_entity(hass: HomeAssistant, preferred_speakers: list[str]) -> str | None:
    entry_id = get_ma_config_entry_id(hass)
    if not entry_id:
        return None
    ma_players = [
        ent.entity_id
        for ent in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
        if ent.domain == "media_player"
        and ent.disabled_by is None
        and not is_ma_non_speaker_entity(hass, ent)
        and (st := hass.states.get(ent.entity_id)) is not None
        and st.state not in ("unavailable", "unknown")
    ]
    preferred = [resolve_ma_counterpart_entity(hass, spk) for spk in preferred_speakers if spk]
    return choose_browse_entity(preferred, ma_players)


async def _browse_ma_node(
    hass: HomeAssistant,
    browse_entity: str,
    media_content_type: str,
    media_content_id: str,
) -> dict[str, Any] | None:
    try:
        resp = await hass.services.async_call(
            "media_player",
            "browse_media",
            {
                "entity_id": browse_entity,
                "media_content_type": media_content_type,
                "media_content_id": media_content_id,
            },
            blocking=True,
            return_response=True,
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug(
            "media_player.browse_media(%s, %s) on %s failed: %s",
            media_content_type,
            media_content_id,
            browse_entity,
            err,
        )
        return None
    node = browse_node_dict(resp.get(browse_entity)) if isinstance(resp, dict) else None
    if node is None:
        return None
    node["children"] = [extract_item_dict(c) for c in node.get("children") or []]
    return node


async def async_lookup_ma_track_uri(
    hass: HomeAssistant,
    title: str,
    artist: str = "",
    *,
    require_artist_match: bool = False,
) -> str:
    """Resolve a track URI from the Music Assistant library by exact case-insensitive title."""
    want_title = title.strip().lower()
    if not want_title:
        return ""
    entry_id = get_ma_config_entry_id(hass)
    if not entry_id:
        return ""
    items = await call_ma_get_library(
        hass, entry_id, "track", search=title.strip(), limit=25
    )
    want_artist = artist.strip().lower()
    fallback_uri = ""
    for item in items:
        cand_title = str(item.get("name") or item.get("title") or "").strip().lower()
        if cand_title != want_title:
            continue
        uri = str(item.get("uri") or item.get("media_content_id") or "").strip()
        if not uri:
            continue
        cand_artist = extract_artist_name(item).strip().lower()
        if want_artist and cand_artist == want_artist:
            return uri
        if not fallback_uri and not (require_artist_match and want_artist):
            fallback_uri = uri
    return fallback_uri


def _format_local_speaker_name(hass: HomeAssistant, state_obj: State) -> str:
    entry = er.async_get(hass).async_get(state_obj.entity_id)
    friendly = resolve_entity_display_name(hass, state_obj.entity_id, state_obj, entry)
    if entry and entry.device_id:
        dev = dr.async_get(hass).async_get(entry.device_id)
        if dev and (dev_name := str(dev.name_by_user or dev.name or "").strip()):
            return dev_name
    if friendly.lower().endswith(" music") and len(friendly) > _MUSIC_SUFFIX_LEN:
        return friendly[:-_MUSIC_SUFFIX_LEN].strip()
    return friendly


def _resolve_active_speaker_group_members(
    hass: HomeAssistant, active_speaker: str
) -> set[str]:
    """Return the set of MA/HA speaker entity IDs in the active group (empty if ungrouped)."""
    if not active_speaker:
        return set()
    active_ma = resolve_ma_counterpart_entity(hass, active_speaker)
    for cand in (active_ma, active_speaker):
        if not cand or (st := hass.states.get(cand)) is None:
            continue
        raw = st.attributes.get("group_members")
        if isinstance(raw, (list, tuple, set)):
            members = {str(x).strip() for x in raw if str(x or "").strip()}
            if len(members) > 1:
                return members
    return set()


def _speaker_volume_and_grouping(
    hass: HomeAssistant,
    state_obj: State,
    *,
    is_local: bool,
    local_ma: str | None,
) -> tuple[int, bool]:
    """Return `(volume_pct_or_neg1, supports_grouping)` for a speaker row."""
    ma_st = hass.states.get(local_ma) if (is_local and local_ma and local_ma != state_obj.entity_id) else None
    vol_val = parse_opt_float(state_obj.attributes.get("volume_level"))
    if vol_val is None and ma_st is not None:
        vol_val = parse_opt_float(ma_st.attributes.get("volume_level"))
    vol_pct = max(0, min(100, round(vol_val * 100.0))) if vol_val is not None else -1

    feats = parse_round_int(
        (ma_st.attributes.get("supported_features") if ma_st is not None else None)
        or state_obj.attributes.get("supported_features"),
        0,
    )
    can_group = bool(feats & _HA_FEATURE_GROUPING)
    return vol_pct, can_group


async def _browse_speakers(
    hass: HomeAssistant, active_speaker: str, last_speaker: str, local_speaker: str
) -> list[dict[str, Any]]:
    local_ma = resolve_ma_counterpart_entity(hass, local_speaker) if local_speaker else None
    local_ma_ids = resolve_local_ma_speaker_ids(hass, local_speaker) if local_speaker else set()
    local_ids = ({local_speaker} if local_speaker else set()) | local_ma_ids
    has_local_esphome = bool(
        local_speaker
        and (st_loc := hass.states.get(local_speaker)) is not None
        and st_loc.state not in ("unavailable", "unknown")
    )
    active_group = _resolve_active_speaker_group_members(hass, active_speaker)

    ent_reg = er.async_get(hass)
    ranked_rows: list[tuple[tuple[bool, bool, bool, str], dict[str, Any]]] = []
    for state_obj in get_area_state_index(hass).states_for_domain("media_player"):
        if state_obj.state in ("unavailable", "unknown"):
            continue
        ent_id = state_obj.entity_id
        if has_local_esphome and ent_id in local_ma_ids and ent_id != local_speaker:
            continue
        is_local = ent_id in local_ids
        if not is_local:
            reg_ent = ent_reg.async_get(ent_id)
            if (
                reg_ent is None
                or reg_ent.platform != "music_assistant"
                or is_ma_non_speaker_entity(hass, reg_ent)
            ):
                continue

        friendly = (
            _format_local_speaker_name(hass, state_obj)
            if is_local
            else resolve_entity_display_name(
                hass, ent_id, state_obj, ent_reg.async_get(ent_id)
            )
        )
        is_active = (active_speaker in local_ids) if is_local else (ent_id == active_speaker)
        is_last = (last_speaker in local_ids) if is_local else (ent_id == last_speaker)
        vol_pct, can_group = _speaker_volume_and_grouping(
            hass, state_obj, is_local=is_local, local_ma=local_ma
        )
        in_group = bool(active_group & local_ids) if is_local else (ent_id in active_group)
        slot_type = (
            "speaker_grouped"
            if in_group
            else ("speaker" if can_group else "speaker_nogroup")
        )
        sort_key = (not is_local, not is_active, not is_last, friendly.lower())
        ranked_rows.append(
            (
                sort_key,
                {
                    "name": friendly,
                    "id": local_speaker if (is_local and local_speaker) else ent_id,
                    "type": slot_type,
                    "active": is_active,
                    "level": vol_pct,
                },
            )
        )

    ranked_rows.sort(key=lambda pair: pair[0])
    return [slot for _key, slot in ranked_rows]


async def _browse_favorites(
    hass: HomeAssistant, config_entry_id: str
) -> list[dict[str, Any]]:
    batches = await asyncio.gather(
        *(
            call_ma_get_library(hass, config_entry_id, mtype, favorite=True, limit=100)
            for mtype in _FAVORITE_MEDIA_TYPES
        )
    )
    out: list[dict[str, Any]] = []
    for mtype, raw_items in zip(_FAVORITE_MEDIA_TYPES, batches, strict=True):
        for item in raw_items:
            uri = str(item.get("uri") or item.get("media_content_id") or "")
            name = str(item.get("name") or item.get("title") or "")
            if uri and name:
                out.append(
                    {
                        "name": name,
                        "id": uri,
                        "type": str(item.get("media_type") or mtype),
                        "active": False,
                    }
                )
    return out


async def _browse_library_category(
    hass: HomeAssistant, config_entry_id: str, mode: str, album_sort: str
) -> list[dict[str, Any]]:
    order_by = (
        album_sort
        if (mode == "album" and album_sort in ("year_desc", "year"))
        else "name"
    )
    raw_items = await call_ma_get_library(
        hass, config_entry_id, mode, limit=500, order_by=order_by
    )
    # Trust Music Assistant's native SQL `year`/`year_desc` ordering (HA strips `year`
    # from get_library responses); only apply case-insensitive name sort for `name` mode.
    if mode == "album" and album_sort not in ("year_desc", "year"):
        raw_items.sort(key=lambda x: str(x.get("name") or x.get("title") or "").lower())

    results: list[dict[str, Any]] = []
    for item in raw_items:
        uri = str(item.get("uri") or item.get("media_content_id") or "")
        name = str(item.get("name") or item.get("title") or "")
        if not uri or not name:
            continue
        results.append({"name": name, "id": uri, "type": mode, "active": False})
    return results


def _album_matches_artist(item: dict[str, Any], artist_low: str, artist_uri: str) -> bool:
    if artist_uri and any(
        extract_item_dict(x).get("uri") == artist_uri for x in (item.get("artists") or [])
    ):
        return True
    if not artist_low:
        return False
    if extract_artist_name(item).strip().lower() == artist_low:
        return True
    return any(
        str(extract_item_dict(x).get("name") or "").strip().lower() == artist_low
        for x in (item.get("artists") or [])
    )


async def _browse_artist_albums(
    hass: HomeAssistant,
    config_entry_id: str,
    browse_entity: str,
    artist_search: str,
    artist_album_sort: str,
) -> list[dict[str, Any]]:
    artist_query = artist_search.strip()
    if not artist_query:
        return []
    order_by = artist_album_sort if artist_album_sort in ("year", "year_desc") else "name"

    # Single-query native MA library path when browsing by artist name (works without a live player).
    if "://" not in artist_query:
        artist_low = artist_query.lower()
        raw_albums = await call_ma_get_library(
            hass, config_entry_id, "album", search=artist_query, limit=500, order_by=order_by
        )
        matched = [
            a for a in raw_albums if _album_matches_artist(a, artist_low, "")
        ]
        if matched:
            rows = [
                (
                    strip_artist_prefix(str(a.get("name") or a.get("title") or "").strip(), artist_query),
                    str(a.get("uri") or a.get("media_content_id") or "").strip(),
                )
                for a in matched
            ]
            rows = [(n, u) for n, u in rows if n and u]
            if order_by == "name":
                rows.sort(key=lambda r: r[0].lower())
            return [{"name": n, "id": u, "type": "album", "active": False} for n, u in rows]

    # URI-based or fallback browse_media path when artist_query is a URI or unmatched by album search.
    if not browse_entity:
        return text_slot(NO_MA_PLAYER_TEXT)
    artist_uri = artist_query if "://" in artist_query else ""
    if not artist_uri:
        artists = await call_ma_get_library(
            hass, config_entry_id, "artist", search=artist_query, limit=25
        )
        q_low = artist_query.lower()
        artist_uri = next(
            (
                str(a.get("uri") or "")
                for a in artists
                if str(a.get("name") or "").strip().lower() == q_low
            ),
            "",
        )
        if not artist_uri:
            return text_slot("Artist not found in the library")

    node = await _browse_ma_node(hass, browse_entity, "artist", artist_uri)
    if node is None:
        return []
    artist_name = str(node.get("title") or "")
    year_order: list[str] = []
    if artist_album_sort in ("year", "year_desc") and artist_name:
        ranked = await call_ma_get_library(
            hass,
            config_entry_id,
            "album",
            search=artist_name,
            limit=500,
            order_by=artist_album_sort,
        )
        year_order = [
            str(a.get("uri") or "")
            for a in ranked
            if _album_matches_artist(a, artist_name.lower(), artist_uri)
        ]
    return artist_album_slots(node["children"], artist_name, artist_album_sort, year_order)


async def _browse_album_tracks(
    hass: HomeAssistant,
    config_entry_id: str,
    browse_entity: str,
    album_ref: str,
    current_meta: tuple[str, str],
) -> list[dict[str, Any]]:
    current_track_title, current_artist = current_meta
    album_ref = album_ref.strip()
    if not album_ref:
        return []
    album_uri = album_ref if "://" in album_ref else ""
    if not album_uri:
        matches = [
            alb
            for alb in await call_ma_get_library(
                hass, config_entry_id, "album", search=album_ref, limit=50
            )
            if str(alb.get("name") or "").strip().lower() == album_ref.lower()
        ]
        artist_low = current_artist.strip().lower()
        by_artist = [
            a
            for a in matches
            if artist_low and extract_artist_name(a).strip().lower() == artist_low
        ]
        chosen = (by_artist or matches)[:1]
        album_uri = str(chosen[0].get("uri") or "") if chosen else ""
        if not album_uri:
            return text_slot("Album not found in the library")

    container_type = parse_media_uri_type(album_uri) or "album"
    node = await _browse_ma_node(hass, browse_entity, container_type, album_uri)
    if not node:
        return []
    slots = album_track_slots(node["children"], current_track_title)
    for slot in slots:
        slot["container_id"] = album_uri
        slot["container_type"] = container_type
    return slots


async def _browse_active_queue(
    hass: HomeAssistant,
    speaker: str,
    current_track_title: str,
    *,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    ma_target = resolve_ma_counterpart_entity(hass, speaker)
    if not ma_target:
        return []
    page = await async_get_queue_items_page(hass, ma_target, limit=limit, offset=offset)
    q_counts = get_domain_data(hass).ma_queue_counts
    if page.total_items > 0 or offset == 0:
        q_counts[ma_target] = max(0, page.total_items)

    cur_lower = current_track_title.strip().lower()
    results: list[dict[str, Any]] = []
    for item in page.items:
        media_item = extract_item_dict(item.get("media_item") or {})
        name = str(
            item.get("media_title")
            or media_item.get("name")
            or media_item.get("title")
            or item.get("name")
            or item.get("title")
            or ""
        ).strip()
        uri = str(
            media_item.get("uri")
            or item.get("media_content_id")
            or item.get("uri")
            or item.get("queue_item_id")
            or ""
        ).strip()
        artist = (
            str(item.get("media_artist") or "").strip()
            or extract_artist_name(media_item).strip()
            or extract_artist_name(item).strip()
        )
        if not name or not uri:
            continue
        queue_item_id = str(item.get("queue_item_id") or "").strip()
        is_current = (
            bool(queue_item_id and queue_item_id == page.current_item_id)
            if page.current_item_id
            else bool(cur_lower and name.lower() == cur_lower)
        )
        results.append(
            {
                "name": f"{name} — {artist}" if artist else name,
                "id": uri,
                "type": "track",
                "queue_item_id": queue_item_id,
                "is_current": is_current,
                "active": is_current,
            }
        )
    return results


async def _browse_podcast_episodes(
    hass: HomeAssistant,
    config_entry_id: str | None,
    browse_entity: str,
    podcast_ref: str,
    sort_and_title: tuple[str, str],
) -> list[dict[str, Any]]:
    podcast_sort, current_track_title = sort_and_title
    podcast_ref = podcast_ref.strip()
    if not podcast_ref:
        return []
    podcast_uri = podcast_ref if "://" in podcast_ref else ""
    if not podcast_uri and config_entry_id:
        podcasts = await call_ma_get_library(
            hass, config_entry_id, "podcast", search=podcast_ref, limit=25
        )
        ref_low = podcast_ref.lower()
        podcast_uri = next(
            (
                str(pod.get("uri") or "")
                for pod in podcasts
                if str(pod.get("name") or "").strip().lower() == ref_low
            ),
            str(podcasts[0].get("uri") or "") if podcasts else "",
        )
    podcast_uri = podcast_uri or podcast_ref

    node = await _browse_ma_node(hass, browse_entity, "podcast", podcast_uri)
    raw_episodes = list(node["children"]) if node else []
    if podcast_sort == "oldest":
        raw_episodes.reverse()

    cur_lower = current_track_title.strip().lower()
    results: list[dict[str, Any]] = []
    for ep in raw_episodes:
        name = str(ep.get("name") or ep.get("title") or "")
        uri = str(ep.get("uri") or ep.get("media_content_id") or "")
        if not name or not uri:
            continue
        clean_name = re.sub(r"^\d{4}-\d{2}-\d{2}\s*[-:]\s*", "", name)
        results.append(
            {
                "name": clean_name,
                "id": uri,
                "type": "podcast_episode",
                "active": bool(cur_lower and cur_lower in (name.strip().lower(), clean_name.strip().lower())),
                "container_id": podcast_uri,
                "container_type": "podcast",
            }
        )
    return results


async def _dispatch_library_browse_mode(
    hass: HomeAssistant,
    mode: str,
    config_entry_id: str,
    browse_entity: str,
    params: tuple[str, str, str, str, str],
) -> list[dict[str, Any]]:
    search, album_sort, artist_album_sort, current_title, current_artist = params
    if mode == "favorites":
        return await _browse_favorites(hass, config_entry_id)
    if mode == "recently_played":
        return await async_get_recently_played_items(hass, config_entry_id, limit=40)
    if mode in LIBRARY_MEDIA_TYPES:
        return await _browse_library_category(hass, config_entry_id, mode, album_sort)
    if mode == "artist_albums":
        return await _browse_artist_albums(
            hass, config_entry_id, browse_entity, search, artist_album_sort
        )
    if mode in ("album_tracks", "current_album_tracks"):
        return await _browse_album_tracks(
            hass,
            config_entry_id,
            browse_entity,
            search,
            (current_title, current_artist),
        )
    _LOGGER.warning("Unknown Latter music_browse mode: %s", mode)
    return []


def _refresh_cached_active_flags(
    mode: str, cached_rows: list[dict[str, Any]], current_title: str
) -> list[dict[str, Any]]:
    if mode not in ("album_tracks", "current_album_tracks", "podcast_episodes"):
        return [dict(r) for r in cached_rows]
    cur_low = current_title.strip().lower()
    out: list[dict[str, Any]] = []
    for row in cached_rows:
        copy = dict(row)
        if copy.get("type") in ("track", "podcast_episode"):
            raw_name = str(copy.get("name") or "").strip().lower()
            stripped = re.sub(r"^\d+\.\s*", "", raw_name)
            copy["active"] = bool(cur_low and cur_low in (raw_name, stripped))
        out.append(copy)
    return out


def _browse_cache_key(
    mode: str,
    config_entry_id: str | None,
    params: tuple[str, str, str, str, str, str, str],
) -> tuple[str, ...] | None:
    if mode not in _CACHEABLE_BROWSE_MODES:
        return None
    search, album_sort, artist_album_sort, podcast_sort, _cur_t, cur_artist, cur_album = params
    eff_search = (search.strip() or cur_album.strip()) if mode == "current_album_tracks" else search.strip()
    sort_tok = (
        album_sort
        if mode == "album"
        else (
            artist_album_sort
            if mode == "artist_albums"
            else (podcast_sort if mode == "podcast_episodes" else "")
        )
    )
    artist_tok = cur_artist.strip().lower() if mode == "current_album_tracks" else ""
    return (mode, str(config_entry_id or ""), eff_search.lower(), sort_tok, artist_tok)


def _put_browse_cache(
    hass: HomeAssistant, cache_key: tuple[str, ...], items: list[dict[str, Any]]
) -> None:
    if not items or (len(items) == 1 and items[0].get("type") == "text"):
        return
    cache = get_domain_data(hass).ma_browse_cache
    cache.pop(cache_key, None)
    cache[cache_key] = (time.monotonic(), [dict(r) for r in items])
    while len(cache) > _BROWSE_CACHE_MAX_ENTRIES:
        cache.pop(next(iter(cache)), None)


async def _dispatch_ma_browse_tail(
    hass: HomeAssistant,
    mode: str,
    config_entry_id: str | None,
    speakers: tuple[str, str, str],
    params: tuple[str, str, str, str, str, str, str],
) -> list[dict[str, Any]]:
    local_speaker, default_speaker, speaker = speakers
    search, album_sort, artist_album_sort, podcast_sort, cur_title, cur_artist, cur_album = params

    cache_key = _browse_cache_key(mode, config_entry_id, params)
    if cache_key is not None:
        cache = get_domain_data(hass).ma_browse_cache
        if (entry := cache.get(cache_key)) is not None:
            cached_ts, cached_rows = entry
            if (time.monotonic() - cached_ts) < _BROWSE_CACHE_TTL_S:
                return _refresh_cached_active_flags(mode, cached_rows, cur_title)
            cache.pop(cache_key, None)

    browse_entity = ""
    if mode in ("podcast_episodes", "album_tracks", "current_album_tracks"):
        browse_entity = _ma_browse_entity(hass, [local_speaker, default_speaker, speaker]) or ""
        if not browse_entity:
            return text_slot(NO_MA_PLAYER_TEXT)
    elif mode == "artist_albums":
        browse_entity = _ma_browse_entity(hass, [local_speaker, default_speaker, speaker]) or ""

    if mode == "podcast_episodes":
        result = await _browse_podcast_episodes(
            hass, config_entry_id, browse_entity, search, (podcast_sort, cur_title)
        )
    elif not config_entry_id:
        _LOGGER.warning("Music Assistant integration not found or not loaded in Home Assistant.")
        return []
    else:
        eff_search = (search.strip() or cur_album) if mode == "current_album_tracks" else search
        result = await _dispatch_library_browse_mode(
            hass,
            mode,
            config_entry_id,
            browse_entity,
            (eff_search, album_sort, artist_album_sort, cur_title, cur_artist),
        )

    if cache_key is not None:
        _put_browse_cache(hass, cache_key, result)
    return result


async def async_browse_media_items(
    hass: HomeAssistant,
    mode: str,
    speaker: str,
    last_speaker: str,
    local_speaker: str,
    search: str = "",
    default_speaker: str = "",
    album_sort: str = "name",
    artist_album_sort: str = "year",
    podcast_sort: str = "newest",
    fallback_title: str = "",
    fallback_artist: str = "",
    fallback_album: str = "",
    *,
    offset: int = 0,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Execute the requested browse mode and return a flat list of slot dicts."""
    mode = mode.strip().lower()
    if mode == "speakers":
        return await _browse_speakers(hass, speaker, last_speaker, local_speaker)

    cur_title, cur_artist, cur_album = resolve_speaker_playing_metadata(hass, speaker)
    current_title = cur_title or fallback_title
    current_artist = cur_artist or fallback_artist
    current_album = cur_album or fallback_album

    if mode == "active_queue":
        return await _browse_active_queue(
            hass,
            speaker,
            current_title,
            limit=max(1, parse_round_int(limit, 50)),
            offset=max(0, parse_round_int(offset, 0)),
        )

    config_entry_id = get_ma_config_entry_id(hass)
    if mode == "bio":
        return await browse_track_bio(
            hass,
            config_entry_id,
            speaker,
            search,
            current_title,
            current_artist,
            current_album,
        )

    return await _dispatch_ma_browse_tail(
        hass,
        mode,
        config_entry_id,
        (local_speaker, default_speaker, speaker),
        (
            search,
            album_sort,
            artist_album_sort,
            podcast_sort,
            current_title,
            current_artist,
            current_album,
        ),
    )
