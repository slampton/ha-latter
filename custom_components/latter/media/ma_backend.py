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
from dataclasses import dataclass, field
import logging
from typing import Any, Final

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir

from ..const import DEFAULT_SITE_ID, DOMAIN
from ..repairs_keys import (
    ISSUE_MA_CAPABILITIES_DEGRADED,
    ma_capabilities_degraded_issue_id,
)
from ..site_runtime import get_site_runtime, peek_site_runtime

_LOGGER = logging.getLogger(__name__)
_MAX_GET_QUEUE_LIMIT: Final[int] = 500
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
_NON_MA_URI_SCHEMES: Final[frozenset[str]] = frozenset(
    {"http", "https", "rtsp", "rtsps", "media-source"}
)
_NON_AUDIO_MA_PLAYER_TYPES: Final[frozenset[str]] = frozenset(
    {"display", "light", "controller"}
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


def parse_media_uri_type(uri: str | None, *, play_media_safe: bool = False) -> str:
    """Extract canonical Music Assistant `media_type` from a `provider://type/id` URI."""
    raw = str(uri or "").strip()
    if "://" not in raw:
        return ""
    scheme, rest = raw.split("://", 1)
    if scheme.lower() in _NON_MA_URI_SCHEMES:
        return ""
    tok = rest.split("/", 1)[0].strip().lower()
    if tok.endswith("s") and tok[:-1] in _KNOWN_MEDIA_TYPES:
        tok = tok[:-1]
    if play_media_safe and tok == "podcast_episode":
        return "track"
    return tok if tok in _KNOWN_MEDIA_TYPES else ""


def is_ma_non_speaker_entity(hass: HomeAssistant, entry: er.RegistryEntry) -> bool:
    """Return True when a Music Assistant `media_player` is a non-audio device (dashboard, display, light, or controller)."""
    if entry.platform != "music_assistant":
        return False
    uid = str(entry.unique_id or "").strip()
    if uid.lower().startswith("dashboard:"):
        return True
    dev_cls = str(entry.device_class or entry.original_device_class or "").strip().lower()
    if dev_cls == "tv":
        return True
    st = hass.states.get(entry.entity_id)
    if st is not None:
        if str(st.attributes.get("device_class") or "").strip().lower() == "tv":
            return True
        raw_ptype = st.attributes.get("mass_player_type")
        if raw_ptype is not None:
            norm_ptype = str(getattr(raw_ptype, "value", raw_ptype) or "").strip().lower()
            return norm_ptype in _NON_AUDIO_MA_PLAYER_TYPES
    if uid and (p_obj := lookup_mass_player(hass, uid)) is not None:
        raw_model_type = attr_or_key(p_obj, "type")
        norm_model_type = str(getattr(raw_model_type, "value", raw_model_type) or "").strip().lower()
        return norm_model_type in _NON_AUDIO_MA_PLAYER_TYPES
    return False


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


@dataclass(slots=True, frozen=True)
class MaCapabilityReport:
    """Connect-time and runtime health snapshot of the 7 private `mass.*` entrypoints."""

    connected: bool = False
    capabilities: dict[str, bool] = field(default_factory=dict)
    degraded: tuple[str, ...] = ()
    runtime_errors: dict[str, str] = field(default_factory=dict)

    @property
    def is_degraded(self) -> bool:
        """Return True when MA is connected and at least one capability is unavailable or failing."""
        return self.connected and bool(self.degraded or self.runtime_errors)

    def as_dict(self) -> dict[str, Any]:
        """Serialize capability report for Diagnostics and Latter Studio."""
        return {
            "connected": self.connected,
            "degraded": list(self.degraded),
            "capabilities": dict(self.capabilities),
            "runtime_errors": dict(self.runtime_errors),
        }


MA_PRIVATE_CAPABILITY_KEYS: Final[tuple[str, ...]] = (
    "players_lookup",
    "queue_state",
    "queue_mutations",
    "item_favorite",
    "item_hydration",
    "track_lyrics",
    "library_and_recents",
)


def _sync_ma_capabilities_repair(
    hass: HomeAssistant, report: MaCapabilityReport
) -> None:
    issue_id = ma_capabilities_degraded_issue_id()
    if report.is_degraded:
        degraded_names = sorted(
            set(report.degraded) | set(report.runtime_errors.keys())
        )
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_MA_CAPABILITIES_DEGRADED,
            translation_placeholders={
                "degraded_capabilities": ", ".join(degraded_names)
            },
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, issue_id)


def _evaluate_mass_capabilities(mass: Any) -> dict[str, bool]:
    players = getattr(mass, "players", None)
    pqs = getattr(mass, "player_queues", None)
    music = getattr(mass, "music", None)
    metadata = getattr(mass, "metadata", None)
    return {
        "players_lookup": players is not None
        and (
            callable(getattr(players, "get", None))
            or (
                isinstance(players, Iterable)
                and not isinstance(players, (str, bytes, Mapping))
            )
        ),
        "queue_state": pqs is not None
        and (callable(getattr(pqs, "get", None)) or isinstance(pqs, Mapping)),
        "queue_mutations": pqs is not None
        and all(
            callable(getattr(pqs, fn, None))
            for fn in ("play_index", "delete_item", "move_item")
        ),
        "item_favorite": callable(getattr(music, "set_item_favorite", None)),
        "item_hydration": callable(getattr(music, "get_item_by_uri", None))
        and callable(getattr(music, "get_track", None)),
        "track_lyrics": callable(getattr(metadata, "get_track_lyrics", None))
        or callable(getattr(mass, "send_command", None)),
        "library_and_recents": callable(getattr(music, "recently_played", None))
        and all(
            callable(getattr(music, fn, None))
            for fn in (
                "get_library_tracks",
                "get_library_artists",
                "get_library_albums",
            )
        ),
    }


def _resolve_raw_mass_client(hass: HomeAssistant) -> Any | None:
    for entry in sorted(
        hass.config_entries.async_entries("music_assistant"),
        key=lambda e: 0 if e.state is ConfigEntryState.LOADED else 1,
    ):
        if (runtime_data := getattr(entry, "runtime_data", None)) is None:
            continue
        if (mass := getattr(runtime_data, "mass", None)) is not None:
            return mass
    return None


def probe_ma_capabilities(
    hass: HomeAssistant, *, force: bool = False, site_id: str = DEFAULT_SITE_ID
) -> MaCapabilityReport:
    """Probe the 7 private `mass.*` entrypoints once per connected client, surfacing degradation."""
    mass = _resolve_raw_mass_client(hass)
    site = get_site_runtime(hass, site_id)
    if mass is None:
        if site.ma_probed_client_id != 0 or site.ma_capability_report is None:
            empty = MaCapabilityReport(connected=False)
            site.ma_capability_report = empty
            site.ma_probed_client_id = 0
            site.ma_logged_degraded_keys.clear()
            _sync_ma_capabilities_repair(hass, empty)
        return site.ma_capability_report  # type: ignore[no-any-return]

    client_id = id(mass)
    if (
        not force
        and site.ma_probed_client_id == client_id
        and isinstance(site.ma_capability_report, MaCapabilityReport)
    ):
        return site.ma_capability_report

    caps = _evaluate_mass_capabilities(mass)
    degraded = tuple(k for k in MA_PRIVATE_CAPABILITY_KEYS if not caps.get(k, False))
    prior_errors = (
        dict(site.ma_capability_report.runtime_errors)
        if (
            not force
            and site.ma_probed_client_id == client_id
            and isinstance(site.ma_capability_report, MaCapabilityReport)
        )
        else {}
    )
    if force or site.ma_probed_client_id != client_id:
        site.ma_logged_degraded_keys.clear()
    report = MaCapabilityReport(
        connected=True,
        capabilities=caps,
        degraded=degraded,
        runtime_errors=prior_errors,
    )
    site.ma_capability_report = report
    site.ma_probed_client_id = client_id
    if degraded:
        new_keys = [k for k in degraded if k not in site.ma_logged_degraded_keys]
        if new_keys:
            site.ma_logged_degraded_keys.update(new_keys)
            _LOGGER.warning(
                "Music Assistant private client is missing capabilities %s; "
                "falling back to public HA services where available",
                ", ".join(new_keys),
            )
    _sync_ma_capabilities_repair(hass, report)
    return report


def _record_ma_capability_error(
    hass: HomeAssistant, cap_key: str, detail: str, err: Exception
) -> None:
    """Log a deduplicated WARNING and record runtime MA capability degradation."""
    report = probe_ma_capabilities(hass)
    site = peek_site_runtime(hass)
    err_summary = f"{type(err).__name__}: {err}"
    if site is not None:
        log_key = f"runtime:{cap_key}"
        if log_key not in site.ma_logged_degraded_keys:
            site.ma_logged_degraded_keys.add(log_key)
            _LOGGER.warning(
                "Music Assistant capability '%s' degraded during %s: %s",
                cap_key,
                detail,
                err,
            )
        if report.runtime_errors.get(cap_key) != err_summary:
            updated_errors = {**report.runtime_errors, cap_key: err_summary}
            updated_report = MaCapabilityReport(
                connected=report.connected,
                capabilities=dict(report.capabilities),
                degraded=report.degraded,
                runtime_errors=updated_errors,
            )
            site.ma_capability_report = updated_report
            _sync_ma_capabilities_repair(hass, updated_report)
    else:
        _LOGGER.warning(
            "Music Assistant capability '%s' degraded during %s: %s",
            cap_key,
            detail,
            err,
        )


def _clear_ma_capability_error(hass: HomeAssistant, cap_key: str) -> None:
    """Clear a transient runtime MA capability error after a subsequent call succeeds."""
    site = peek_site_runtime(hass)
    if site is None or not isinstance(site.ma_capability_report, MaCapabilityReport):
        return
    report = site.ma_capability_report
    if cap_key not in report.runtime_errors:
        return
    updated_errors = {k: v for k, v in report.runtime_errors.items() if k != cap_key}
    updated_report = MaCapabilityReport(
        connected=report.connected,
        capabilities=dict(report.capabilities),
        degraded=report.degraded,
        runtime_errors=updated_errors,
    )
    site.ma_capability_report = updated_report
    site.ma_logged_degraded_keys.discard(f"runtime:{cap_key}")
    _sync_ma_capabilities_repair(hass, updated_report)


def get_ma_mass_client(hass: HomeAssistant) -> Any | None:
    """Resolve the active Music Assistant runtime client and run the connect-time capability probe once."""
    mass = _resolve_raw_mass_client(hass)
    if mass is not None:
        site = peek_site_runtime(hass)
        if site is None or site.ma_probed_client_id != id(mass):
            probe_ma_capabilities(hass)
    return mass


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
                _clear_ma_capability_error(hass, "players_lookup")
                return found
            _clear_ma_capability_error(hass, "players_lookup")
        except (AttributeError, KeyError, TypeError, ValueError, RuntimeError) as err:
            _record_ma_capability_error(
                hass, "players_lookup", f"players.get({player_id})", err
            )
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
            _record_ma_capability_error(
                hass, "players_lookup", f"resolve_ma_queue_id_sync({ma_target})", err
            )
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
        _clear_ma_capability_error(hass, "queue_state")
    except (AttributeError, KeyError, TypeError, ValueError, RuntimeError) as err:
        _record_ma_capability_error(
            hass, "queue_state", f"player_queues.get({queue_id})", err
        )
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


def is_radio_stream_song(
    media_uri: str | None, title: str | None, artist: str | None
) -> bool:
    """Return True when a radio stream is reporting a recognized song (`title` and `artist`)."""
    return (
        parse_media_uri_type(media_uri) == "radio"
        and bool(str(title or "").strip())
        and bool(str(artist or "").strip())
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
    hass: HomeAssistant, music_ctrl: Any, item_uri: str, *, target_fav: bool
) -> bool:
    if music_ctrl is None or not item_uri:
        return False
    set_fav = getattr(music_ctrl, "set_item_favorite", None)
    if not callable(set_fav):
        return False
    try:
        # MA 2.11.3 (#9423): True likes, None clears (False would record a dislike).
        await set_fav(item_uri, True if target_fav else None)
        _clear_ma_capability_error(hass, "item_favorite")
        return True
    except Exception as err:  # noqa: BLE001
        _record_ma_capability_error(
            hass, "item_favorite", f"set_item_favorite({item_uri})", err
        )
        return False


async def async_set_favorite(
    hass: HomeAssistant,
    ma_target: str | None,
    item_uri: str,
    *,
    target_fav: bool,
    is_current_track: bool,
    allow_now_playing_button: bool = True,
) -> bool:
    """Set favorite state: native MA Favorite button for adding current song, else `mass.music.set_item_favorite`."""
    if (
        allow_now_playing_button
        and target_fav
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
        hass, getattr(mass, "music", None), item_uri, target_fav=target_fav
    )


async def async_fetch_native_get_queue_dict(
    hass: HomeAssistant,
    ma_target: str,
    *,
    limit: int = 0,
    offset: int = 0,
) -> dict[str, Any]:
    """Call native HA `music_assistant.get_queue` (header-only when `limit <= 0`, paginated when `limit > 0`)."""
    if not ma_target or not hass.services.has_service("music_assistant", "get_queue"):
        return {}
    payload: dict[str, Any] = {ATTR_ENTITY_ID: ma_target}
    if limit > 0:
        payload["limit"] = min(_MAX_GET_QUEUE_LIMIT, int(limit))
        payload["offset"] = max(0, int(offset))
    try:
        resp = await hass.services.async_call(
            "music_assistant",
            "get_queue",
            payload,
            blocking=True,
            return_response=True,
        )
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("music_assistant.get_queue(%s) failed: %s", ma_target, err)
        return {}
    return _extract_queue_response_body(resp, ma_target)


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
    mass = get_ma_mass_client(hass)
    pqs = getattr(mass, "player_queues", None) if mass is not None else None
    queue_id = (
        resolve_ma_queue_id_sync(hass, ma_target, mass)
        or str((await async_fetch_native_get_queue_dict(hass, ma_target)).get("queue_id") or "").strip()
        or ma_target
    )
    if pqs is None or not queue_id:
        return False
    try:
        if action in ("queue_play", "play_index") and hasattr(pqs, "play_index"):
            await pqs.play_index(queue_id, clean_qid)
            _clear_ma_capability_error(hass, "queue_mutations")
            return True
        if action in ("queue_delete", "delete_item") and hasattr(pqs, "delete_item"):
            await pqs.delete_item(queue_id, item_id_or_index=clean_qid)
            _clear_ma_capability_error(hass, "queue_mutations")
            return True
        if action in ("queue_move", "move_item") and hasattr(pqs, "move_item") and pos_shift is not None:
            raw_shift_str = str(pos_shift).strip().lower()
            if raw_shift_str == "next":
                await pqs.move_item(queue_id, clean_qid, pos_shift=0)
                _clear_ma_capability_error(hass, "queue_mutations")
                return True
            try:
                shift_int = int(raw_shift_str)
            except ValueError:
                return False
            if shift_int != 0:
                await pqs.move_item(queue_id, clean_qid, pos_shift=shift_int)
                _clear_ma_capability_error(hass, "queue_mutations")
                return True
    except Exception as err:  # noqa: BLE001
        _record_ma_capability_error(
            hass, "queue_mutations", f"{action}({clean_qid})", err
        )
    return False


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


async def async_get_queue_items_page(
    hass: HomeAssistant,
    ma_target: str,
    *,
    limit: int,
    offset: int,
) -> MaQueuePage:
    """Fetch a paginated slice of MA queue items natively via `music_assistant.get_queue` (HA 2026.12+)."""
    if not ma_target:
        return MaQueuePage(items=[], total_items=0)
    eff_limit = max(1, min(_MAX_GET_QUEUE_LIMIT, int(limit)))
    eff_offset = max(0, int(offset))
    body = await async_fetch_native_get_queue_dict(
        hass, ma_target, limit=eff_limit, offset=eff_offset
    )
    if not body:
        return MaQueuePage(items=[], total_items=0)

    cur_raw = body.get("current_item")
    cur_item_id = (
        str(extract_item_dict(cur_raw).get("queue_item_id") or "").strip()
        if cur_raw is not None
        else ""
    )
    raw_cur_idx = body.get("current_index")
    cur_idx = (
        int(raw_cur_idx)
        if isinstance(raw_cur_idx, int) and not isinstance(raw_cur_idx, bool)
        else None
    )
    raw_total = body.get("items")
    total_count = (
        max(0, raw_total)
        if isinstance(raw_total, int) and not isinstance(raw_total, bool)
        else None
    )
    raw_q_items = body.get("queue_items")
    items = (
        [extract_item_dict(it) for it in raw_q_items]
        if isinstance(raw_q_items, list)
        else []
    )
    return MaQueuePage(
        items=items,
        total_items=total_count if total_count is not None else (eff_offset + len(items)),
        current_index=cur_idx,
        current_item_id=cur_item_id,
        source="ha_service",
    )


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
        _record_ma_capability_error(
            hass, "queue_state", f"current_item.media_item({qid})", err
        )
    return None


async def async_hydrate_item_by_uri(
    hass: HomeAssistant, uri: str
) -> dict[str, Any] | None:
    """Hydrate full Music Assistant metadata (lyrics, bio, year) by URI via `mass.music`."""
    if not uri or "://" not in uri:
        return None
    mass = get_ma_mass_client(hass)
    get_by_uri = getattr(getattr(mass, "music", None), "get_item_by_uri", None) if mass is not None else None
    if not callable(get_by_uri):
        return None
    try:
        raw = await get_by_uri(uri)
        _clear_ma_capability_error(hass, "item_hydration")
    except Exception as err:  # noqa: BLE001
        _record_ma_capability_error(
            hass, "item_hydration", f"get_item_by_uri({uri})", err
        )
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
    get_track = getattr(getattr(mass, "music", None), "get_track", None) if mass is not None else None
    if not callable(get_track):
        return None
    try:
        raw = await get_track(item_id, provider_instance)
        _clear_ma_capability_error(hass, "item_hydration")
    except Exception as err:  # noqa: BLE001
        _record_ma_capability_error(
            hass, "item_hydration", f"get_track({provider_instance}/{item_id})", err
        )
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
            res = await get_lyr(track_item)
            _clear_ma_capability_error(hass, "track_lyrics")
            return res
        except Exception as err:  # noqa: BLE001
            _record_ma_capability_error(
                hass, "track_lyrics", "metadata.get_track_lyrics", err
            )
        return None
    send_cmd = getattr(mass, "send_command", None)
    if callable(send_cmd):
        try:
            res = await send_cmd("metadata/get_track_lyrics", track=track_item)
            _clear_ma_capability_error(hass, "track_lyrics")
            return res
        except Exception as err:  # noqa: BLE001
            _record_ma_capability_error(
                hass, "track_lyrics", "send_command(metadata/get_track_lyrics)", err
            )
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
            _clear_ma_capability_error(hass, "library_and_recents")
            if isinstance(res, Sequence) and not isinstance(res, (str, bytes)) and res:
                return [extract_item_dict(x) for x in res]
        except Exception as err:  # noqa: BLE001
            _record_ma_capability_error(
                hass, "library_and_recents", f"music.{method_name}({search!r})", err
            )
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


async def _async_query_mass_recently_played(
    hass: HomeAssistant, mass: Any, limit: int
) -> list[dict[str, Any]]:
    recent_fn = getattr(getattr(mass, "music", None), "recently_played", None) if mass is not None else None
    if not callable(recent_fn):
        return []
    try:
        raw_items = await recent_fn(limit=limit)
        _clear_ma_capability_error(hass, "library_and_recents")
    except Exception as err:  # noqa: BLE001
        _record_ma_capability_error(
            hass, "library_and_recents", "music.recently_played", err
        )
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
    mass_items = await _async_query_mass_recently_played(
        hass, get_ma_mass_client(hass), limit
    )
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
