"""Studio `groups` domain: Device Groups, Shared Controls, and atomic staged Batch Apply."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
import contextlib
import re
from typing import Any, Final, TypedDict, Unpack

from homeassistant.core import HomeAssistant
import probatio as vol

from ...const import (
    CONF_ACTIVITY_CARD,
    CONF_ACTIVITY_SOURCES,
    CONF_AREA_CATEGORIES,
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_HANDOFF,
    CONF_BLE_AUTO_SWITCH,
    CONF_DEVICE_CUSTOM_COLOR,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_GROUPS,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_GAMES_ITEMS,
    CONF_HOME_CATEGORIES,
    CONF_NATIVE_BLE_TRACKING,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_PHOTO_MODE,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SECURITY_PIN_POLICY,
    CONF_SYNC_DEVICE_AREA,
    CONF_TOOLS_ITEMS,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_MODE,
    CONF_WALLPAPER_SOURCE,
    DEFAULT_DEVICE_GROUP,
)
from ...coordinator import LatterCoordinator
from ...groups.device_groups import (
    BATCH_ALL_DEVICE_KEYS,
    DEFAULT_DEVICE_GROUPS,
    GROUP_ALL_DEVICE_KEYS,
    async_apply_group_baseline_to_coordinators,
    coordinator_supports_group_key,
    coordinator_supports_pref,
    default_group_baseline_config,
    get_device_groups,
    get_device_groups_readonly,
    reset_builtin_group_entry,
    resolve_behavior_key_value,
    resolve_effective_device_group,
    seed_group_baseline_from_coordinator,
)
from ...hub_registry import (
    get_global_config,
    get_system_config_lock,
    iter_coordinators,
    peek_global_config,
)
from ...hub_sync import async_broadcast_global_config, async_save_global_config
from ...presence.ble_math import DWELL_MAX_S, DWELL_MIN_S
from ...protocol_specs import (
    ACTIVITY_SOURCES_CATALOG,
    AREA_CATEGORIES_CATALOG,
    DEVICE_PREF_SPECS,
    GAMES_ITEMS_CATALOG,
    HOME_CATEGORIES_CATALOG,
    STUDIO_LIMITS,
    TOOLS_ITEMS_CATALOG,
    resolve_device_pref_value,
)
from ...wallpapers.models import (
    BUILTIN_WALLPAPER_PRESETS,
    VIRTUAL_COLLECTION_ALL,
    VIRTUAL_COLLECTION_DEFAULTS,
    VIRTUAL_COLLECTION_UNCATEGORIZED,
    VIRTUAL_COLLECTION_UPLOADS,
)
from ...wallpapers.pools import list_photo_collections
from ..schema_helpers import (
    non_bool_int as _non_bool_int,
    str_cap as _str_cap,
    strict_schema as _schema,
)
from ..settings_cleaners import clean_device_settings, system_settings_view
from ..state_gates import (
    DEFAULT_STUDIO_ACTOR,
    SENSITIVE_PERIMETER_CONFIG_KEYS,
    ActorContext,
    actor_allows_site,
    find_by_subentry_id,
)
from .common import (
    STUDIO_BULK_CONTROL_DOMAINS,
    CommandHandler,
    StudioCommandError,
    _DeviceEntityLookup,
    build_device_entity_lookups,
    check_expected_system_rev_locked,
    evaluate_bedtime_if_ready,
    is_coordinator_online_for_studio,
    log_studio_event,
    strip_sensitive_keys_inplace,
    validate_device_camera_lists,
    validate_remote_group_choice,
)

_GROUP_ID_MAX_LEN: Final = int(STUDIO_LIMITS["device_group_id_max_len"])
_GROUP_NAME_MAX_LEN: Final = int(STUDIO_LIMITS["device_group_name_max_len"])
_GROUP_DESC_MAX_LEN: Final = int(STUDIO_LIMITS["device_group_desc_max_len"])
_GROUP_PREFIX_LEN: Final = 6
_SHARED_SECTION_FALLBACK_ORDER: Final = 99

_SHARED_SECTION_TITLES: Final[dict[str, str]] = {
    "display": "Display",
    "interface": "Interface",
    "audio": "Audio",
    "power": "Power",
    "presence": "Presence",
    "system": "System",
}

_SHARED_SECTION_ORDER: Final[dict[str, int]] = {
    "display": 0,
    "interface": 1,
    "audio": 2,
    "power": 3,
    "presence": 4,
    "system": 5,
}

_SHARED_CONTROL_FALLBACK_LAYOUT: Final[tuple[str, int]] = ("", 999)

_SHARED_CONTROL_LAYOUT: Final[dict[str, tuple[str, int]]] = {
    # Display
    "auto_brightness_mode": ("brightness", 10),
    "manual_brightness": ("brightness", 20),
    "day_brightness": ("brightness", 30),
    "night_brightness": ("brightness", 40),
    "day_start_hour": ("brightness", 50),
    "night_start_hour": ("brightness", 60),
    "screensaver_mode": ("screensaver", 110),
    "screensaver_style": ("screensaver", 120),
    "screensaver_clock_face": ("screensaver", 125),
    "screensaver_camera_layout": ("screensaver", 126),
    "screensaver_brightness": ("screensaver", 130),
    "screensaver_photo_collection": ("screensaver", 140),
    "screensaver_cycle_minutes": ("screensaver", 150),
    "screensaver_shuffle": ("screensaver", 160),
    "screensaver_photo_clock": ("screensaver", 170),
    "screensaver_camera_clock": ("screensaver", 172),
    "accent_color": ("colors_wallpapers", 210),
    "device_custom_color": ("colors_wallpapers", 220),
    "glass_style": ("colors_wallpapers", 230),
    "wallpaper_source": ("colors_wallpapers", 240),
    "wallpaper_collection": ("colors_wallpapers", 250),
    "wallpaper_cycle_minutes": ("colors_wallpapers", 260),
    "wallpaper_scrim": ("colors_wallpapers", 270),
    "va_visual_profile": ("voice_visuals", 310),
    # Interface
    "home_screen_enabled": ("home_screen", 10),
    "start_screen": ("home_screen", 20),
    "return_to_home_timeout": ("home_screen", 30),
    "home_show_time": ("home_screen", 40),
    "home_clock_tap_action": ("home_screen", 50),
    "home_show_date": ("home_screen", 60),
    "home_date_tap_action": ("home_screen", 70),
    "home_show_weather": ("home_screen", 80),
    "home_weather_tap_action": ("home_screen", 90),
    "home_show_battery": ("home_screen", 100),
    "wake_greeting": ("home_screen", 110),
    "weather_background": ("home_screen", 120),
    "home_sun": ("home_screen", 130),
    "home_moon": ("home_screen", 140),
    "activity_card": ("home_screen", 150),
    "activity_sources": ("home_screen", 160),
    "time_format": ("clock_time", 210),
    "clock_face": ("clock_time", 220),
    "show_clock_seconds": ("clock_time", 230),
    "clock_show_weather": ("clock_time", 232),
    "clock_show_alarm": ("clock_time", 234),
    "show_utc_clock": ("clock_time", 240),
    "calendar_default_tab": ("calendar", 310),
    "calendar_lookahead_days": ("calendar", 320),
    "calendar_week_start": ("calendar", 330),
    "music_default_tab": ("music", 410),
    "album_art_style": ("music", 420),
    "music_overlay_style": ("music", 430),
    "music_auto_open": ("music", 440),
    "album_sort_order": ("music", 450),
    "artist_album_sort_order": ("music", 460),
    "podcast_sort_order": ("music", 470),
    "camera_default_view": ("cameras", 510),
    "camera_framing": ("cameras", 520),
    "camera_carousel_interval": ("cameras", 530),
    "camera_stream_mode": ("cameras", 540),
    "camera_hud_timeout": ("cameras", 550),
    "camera_doorbell_popup": ("cameras", 560),
    "weather_app_background": ("weather_sky", 610),
    "nav_bar_overflow": ("apps_launchers", 705),
    "home_categories": ("apps_launchers", 710),
    "area_categories": ("apps_launchers", 720),
    "device_remote_group": ("apps_launchers", 730),
    "tools_items": ("apps_launchers", 740),
    "games_items": ("apps_launchers", 750),
    # Audio
    "wake_word_mode": ("voice_assistant", 10),
    "wake_screen_on_assist": ("voice_assistant", 20),
    "sync_device_area": ("voice_assistant", 30),
    "area_follow_dwell_s": ("voice_assistant", 40),
    "ww_sens_okay_nabu": ("wake_word_sensitivity", 110),
    "ww_cutoff_okay_nabu": ("wake_word_sensitivity", 111),
    "ww_sens_hey_jarvis": ("wake_word_sensitivity", 120),
    "ww_cutoff_hey_jarvis": ("wake_word_sensitivity", 121),
    "ww_sens_hey_mycroft": ("wake_word_sensitivity", 130),
    "ww_cutoff_hey_mycroft": ("wake_word_sensitivity", 131),
    "area_handoff": ("sound_playback", 210),
    "alert_volume": ("sound_playback", 220),
    "volume_step_size": ("sound_playback", 230),
    "game_sound_effects": ("sound_playback", 240),
    # Power
    "tap_to_wake": ("sleep_wake", 10),
    "pickup_to_wake": ("sleep_wake", 20),
    "battery_screen_timeout": ("sleep_wake", 30),
    "docked_idle_timeout": ("sleep_wake", 40),
    "battery_hibernate_timeout": ("sleep_wake", 50),
    "do_not_disturb": ("dnd_notifications", 110),
    "notify_wake_policy": ("dnd_notifications", 120),
    "dnd_allow_critical": ("dnd_notifications", 130),
    "bedtime_active": ("bedtime", 210),
    "bedtime_display": ("bedtime", 220),
    "bedtime_brightness": ("bedtime", 230),
    "bedtime_mute_wake_word": ("bedtime", 240),
    "bedtime_schedule": ("bedtime", 250),
    "bedtime_start_hour": ("bedtime", 260),
    "bedtime_end_hour": ("bedtime", 270),
    # Presence
    "native_ble_tracking": ("area_tracking", 10),
    "ble_auto_switch": ("area_tracking", 20),
    "ble_beacon_mode": ("area_tracking", 30),
    # System
    "security_pin_policy": ("security", 10),
    "settings_access_policy": ("security", 20),
}

_CoordMeta = list[tuple[LatterCoordinator, bool, bool, str]]


class _ControlExtraOpts(TypedDict, total=False):
    state: str
    options: list[str]
    option_labels: dict[str, str]
    min_val: int | float | None
    max_val: int | float | None
    step: int | float | None
    unit: str


# ---------------------------------------------------------------------------
# System Shared Controls & Signature Builders
# ---------------------------------------------------------------------------


def compute_controls_signature(
    hass: HomeAssistant,
    coords: list[LatterCoordinator],
    *,
    lookups_by_sub: dict[str, _DeviceEntityLookup] | None = None,
    lookup_cache: dict[tuple[int, str], _DeviceEntityLookup] | None = None,
    registry_rev: int = -1,
) -> tuple[
    tuple[tuple[Any, ...], ...],
    dict[str, bool],
    dict[str, _DeviceEntityLookup],
]:
    """Compute O(N) `system_controls` token tuple plus reusable per-device online/entity lookups."""
    lookups = (
        lookups_by_sub
        if lookups_by_sub is not None
        else build_device_entity_lookups(
            hass, coords, lookup_cache=lookup_cache, registry_rev=registry_rev
        )
    )
    online_by_sub: dict[str, bool] = {}
    sig_rows: list[tuple[Any, ...]] = []
    for coord in coords:
        is_online = is_coordinator_online_for_studio(
            hass, coord, lookup=lookups.get(coord.subentry_id)
        )
        online_by_sub[coord.subentry_id] = is_online
        if not coord.is_ble_tag:
            sig_rows.append(
                (
                    coord.subentry_id,
                    coord.prefs.device_config_rev,
                    is_online,
                    coord.is_roaming_device,
                    coord.is_round_display,
                    coord.has_imu,
                    coord.has_battery,
                    coord.has_ble_beacon,
                    coord.supports_hw_jpeg,
                    coord.visuals.wallpaper_source,
                )
            )
    return tuple(sig_rows), online_by_sub, lookups


def _make_shared_control(
    ident: tuple[str, str, str],
    name: str,
    targets: list[dict[str, Any]],
    **opts: Unpack[_ControlExtraOpts],
) -> dict[str, Any]:
    """Construct a canonical shared control entry for `system_controls`."""
    pref_key, section, domain = ident
    subgroup, _order = _SHARED_CONTROL_LAYOUT.get(
        pref_key, _SHARED_CONTROL_FALLBACK_LAYOUT
    )
    entry: dict[str, Any] = {
        "key": f"{section}:{domain}:{name.lower()}",
        "pref_key": pref_key,
        "section": section,
        "section_title": _SHARED_SECTION_TITLES.get(section, section.title()),
        "subgroup": subgroup,
        "name": name,
        "domain": domain,
        "state": opts.get("state", ""),
        "options": opts.get("options", []),
        "min": opts.get("min_val"),
        "max": opts.get("max_val"),
        "step": opts.get("step"),
        "unit": opts.get("unit", ""),
        "targets": targets,
    }
    if "option_labels" in opts:
        entry["option_labels"] = opts["option_labels"]
    return entry


def _targets_for_shared_control(
    coord_meta: _CoordMeta,
    conf_key: str,
    state_fn: Callable[[LatterCoordinator], str],
    *,
    roaming_only: bool = False,
) -> list[dict[str, Any]]:
    """Collect per-Device state targets for a shared System control."""
    return [
        {
            "device_slug": coord.device_slug,
            "device_group": device_group,
            "is_online": is_online,
            "is_roaming": is_roaming,
            "pref_key": conf_key,
            "state": str(state_fn(coord)),
        }
        for coord, is_online, is_roaming, device_group in coord_meta
        if not roaming_only or is_roaming
    ]


def _append_pref_spec_shared_controls(
    controls: list[dict[str, Any]], coord_meta: _CoordMeta
) -> None:
    """Append native `DEVICE_PREF_SPECS` entries into `controls`."""
    for spec in DEVICE_PREF_SPECS:
        if (
            spec.section == "developer"
            or spec.domain not in STUDIO_BULK_CONTROL_DOMAINS
        ):
            continue
        targets: list[dict[str, Any]] = []
        for coord, is_online, is_roaming, device_group in coord_meta:
            if not coordinator_supports_pref(coord, spec):
                continue
            cur_val = resolve_device_pref_value(coord.device_data, spec.key)
            state_val = (
                ("on" if cur_val else "off")
                if spec.domain == "switch"
                else str(cur_val)
            )
            targets.append(
                {
                    "device_slug": coord.device_slug,
                    "device_group": device_group,
                    "is_online": is_online,
                    "is_roaming": is_roaming,
                    "pref_key": spec.key,
                    "state": state_val,
                }
            )
        if targets:
            def_state = (
                ("on" if spec.default else "off")
                if spec.domain == "switch"
                else str(spec.default)
            )
            controls.append(
                _make_shared_control(
                    (spec.key, spec.section, spec.domain),
                    spec.label,
                    targets,
                    state=def_state,
                    options=list(spec.options),
                    min_val=spec.min_val,
                    max_val=spec.max_val,
                    step=spec.step,
                    unit=spec.unit,
                )
            )


def _append_behavior_shared_controls(
    controls: list[dict[str, Any]], coord_meta: _CoordMeta
) -> None:
    """Append presence, audio handoff, dwell, and perimeter security controls."""
    for conf_key, label, sec_id, roaming_only in (
        (CONF_NATIVE_BLE_TRACKING, "BLE Area tracking", "presence", False),
        (CONF_BLE_AUTO_SWITCH, "Auto-switch active Area", "presence", False),
        (CONF_SYNC_DEVICE_AREA, "Voice Follows Me", "audio", True),
        (CONF_AREA_HANDOFF, "Media Area handoff", "audio", False),
    ):
        def _switch_val(
            coord: LatterCoordinator, ck: str = conf_key
        ) -> str:
            return (
                "on"
                if bool(resolve_behavior_key_value(coord.device_data, ck))
                else "off"
            )

        targets = _targets_for_shared_control(
            coord_meta,
            conf_key,
            _switch_val,
            roaming_only=roaming_only,
        )
        if targets:
            controls.append(
                _make_shared_control(
                    (conf_key, sec_id, "switch"),
                    label,
                    targets,
                    state="off",
                )
            )

    dwell_targets = _targets_for_shared_control(
        coord_meta,
        CONF_AREA_FOLLOW_DWELL_S,
        lambda c: str(resolve_behavior_key_value(c.device_data, CONF_AREA_FOLLOW_DWELL_S)),
        roaming_only=True,
    )
    if dwell_targets:
        controls.append(
            _make_shared_control(
                (CONF_AREA_FOLLOW_DWELL_S, "audio", "number"),
                "Area follow dwell",
                dwell_targets,
                state="10",
                min_val=DWELL_MIN_S,
                max_val=DWELL_MAX_S,
                step=1,
                unit="s",
            )
        )

    pin_targets = _targets_for_shared_control(
        coord_meta,
        CONF_SECURITY_PIN_POLICY,
        lambda c: str(resolve_behavior_key_value(c.device_data, CONF_SECURITY_PIN_POLICY)),
    )
    if pin_targets:
        controls.append(
            _make_shared_control(
                (CONF_SECURITY_PIN_POLICY, "system", "select"),
                "Perimeter security policy",
                pin_targets,
                state="auto",
                options=["auto", "allow", "require_pin", "block"],
            )
        )


def _build_wallpaper_option_pairs() -> tuple[list[str], dict[str, str]]:
    """Build `(options, option_labels)` for the shared System Wallpaper select."""
    wp_opts: list[str] = [""]
    wp_labels: dict[str, str] = {"": "None (weather or solid)"}
    for preset in BUILTIN_WALLPAPER_PRESETS:
        pid = str(preset.get("id") or "").strip()
        if pid and pid not in wp_labels:
            wp_opts.append(pid)
            wp_labels[pid] = str(preset.get("name") or pid)
    return wp_opts, wp_labels


def _build_collection_option_pairs(
    hass: HomeAssistant,
) -> tuple[list[str], dict[str, str]]:
    """Build `(options, option_labels)` for the shared System Photo Collection select."""
    col_opts = [
        VIRTUAL_COLLECTION_ALL,
        VIRTUAL_COLLECTION_DEFAULTS,
        VIRTUAL_COLLECTION_UPLOADS,
        VIRTUAL_COLLECTION_UNCATEGORIZED,
    ]
    col_labels: dict[str, str] = {
        VIRTUAL_COLLECTION_ALL: "All photos",
        VIRTUAL_COLLECTION_DEFAULTS: "Defaults",
        VIRTUAL_COLLECTION_UPLOADS: "My photos",
        VIRTUAL_COLLECTION_UNCATEGORIZED: "Uncategorized",
    }
    for col in list_photo_collections(hass):
        cid = str(col.get("id") or "").strip()
        if cid and cid not in col_labels:
            col_opts.append(cid)
            col_labels[cid] = str(col.get("name") or cid)
    return col_opts, col_labels


def _append_display_shared_controls(
    hass: HomeAssistant, controls: list[dict[str, Any]], coord_meta: _CoordMeta
) -> None:
    """Append custom color, wallpaper, and Photo Frame screensaver controls."""
    color_targets = _targets_for_shared_control(
        coord_meta, CONF_DEVICE_CUSTOM_COLOR, lambda c: c.prefs.device_custom_color
    )
    if color_targets:
        controls.append(
            _make_shared_control(
                (CONF_DEVICE_CUSTOM_COLOR, "display", "color"),
                "Custom accent color",
                color_targets,
                state="#3898FF",
            )
        )

    wp_targets = _targets_for_shared_control(
        coord_meta, CONF_WALLPAPER_SOURCE, lambda c: c.visuals.wallpaper_source
    )
    if wp_targets:
        wp_opts, wp_labels = _build_wallpaper_option_pairs()
        controls.append(
            _make_shared_control(
                (CONF_WALLPAPER_SOURCE, "display", "select"),
                "Wallpaper",
                wp_targets,
                options=wp_opts,
                option_labels=wp_labels,
            )
        )

    wp_rot_targets = _targets_for_shared_control(
        coord_meta,
        CONF_WALLPAPER_CYCLE_MINUTES,
        lambda c: str(c.visuals.wallpaper_cycle_minutes),
    )
    if wp_rot_targets:
        controls.append(
            _make_shared_control(
                (CONF_WALLPAPER_CYCLE_MINUTES, "display", "select"),
                "Wallpaper rotation",
                wp_rot_targets,
                state="0",
                options=["0", "5", "15", "30", "60", "360", "1440"],
                option_labels={
                    "0": "Off (static)",
                    "5": "Every 5 minutes",
                    "15": "Every 15 minutes",
                    "30": "Every 30 minutes",
                    "60": "Every hour",
                    "360": "Every 6 hours",
                    "1440": "Every 24 hours",
                },
            )
        )

    col_opts, col_labels = _build_collection_option_pairs(hass)

    wp_col_targets = _targets_for_shared_control(
        coord_meta, CONF_WALLPAPER_COLLECTION, lambda c: c.visuals.wallpaper_collection
    )
    if wp_col_targets:
        controls.append(
            _make_shared_control(
                (CONF_WALLPAPER_COLLECTION, "display", "select"),
                "Wallpaper collection",
                wp_col_targets,
                options=["", *col_opts],
                option_labels={"": "Not using a collection", **col_labels},
            )
        )

    ss_col_targets = _targets_for_shared_control(
        coord_meta,
        CONF_SCREENSAVER_PHOTO_COLLECTION,
        lambda c: c.visuals.screensaver_photo_collection,
    )
    if ss_col_targets:
        controls.append(
            _make_shared_control(
                (CONF_SCREENSAVER_PHOTO_COLLECTION, "display", "select"),
                "Photo Frame collection",
                ss_col_targets,
                state=VIRTUAL_COLLECTION_ALL,
                options=col_opts,
                option_labels=col_labels,
            )
        )

    ss_rot_targets = _targets_for_shared_control(
        coord_meta,
        CONF_SCREENSAVER_CYCLE_MINUTES,
        lambda c: str(c.visuals.screensaver_cycle_minutes),
    )
    if ss_rot_targets:
        controls.append(
            _make_shared_control(
                (CONF_SCREENSAVER_CYCLE_MINUTES, "display", "select"),
                "Photo Frame rotation",
                ss_rot_targets,
                state="5",
                options=["0", "1", "5", "15", "30", "60", "360", "1440"],
                option_labels={
                    "0": "Off (static)",
                    "1": "Every minute",
                    "5": "Every 5 minutes",
                    "15": "Every 15 minutes",
                    "30": "Every 30 minutes",
                    "60": "Every hour",
                    "360": "Every 6 hours",
                    "1440": "Every 24 hours",
                },
            )
        )

    ss_shuf_targets = _targets_for_shared_control(
        coord_meta,
        CONF_SCREENSAVER_SHUFFLE,
        lambda c: "on" if c.visuals.screensaver_shuffle else "off",
    )
    if ss_shuf_targets:
        controls.append(
            _make_shared_control(
                (CONF_SCREENSAVER_SHUFFLE, "display", "switch"),
                "Shuffle Photo Frame photos",
                ss_shuf_targets,
                state="off",
            )
        )


def _append_interface_shared_controls(
    hass: HomeAssistant, controls: list[dict[str, Any]], coord_meta: _CoordMeta
) -> None:
    """Append interface pill catalogs and remote control scope controls."""
    act_card_targets = _targets_for_shared_control(
        coord_meta,
        CONF_ACTIVITY_CARD,
        lambda c: "on" if c.prefs.activity_card_enabled else "off",
    )
    if act_card_targets:
        controls.append(
            _make_shared_control(
                (CONF_ACTIVITY_CARD, "interface", "switch"),
                "Home activity card",
                act_card_targets,
                state="on",
            )
        )

    for conf_key, label, min_count, catalog, getter in (
        (
            CONF_ACTIVITY_SOURCES,
            "Activity card sources",
            0,
            ACTIVITY_SOURCES_CATALOG,
            lambda c: c.prefs.activity_sources_csv,
        ),
        (
            CONF_HOME_CATEGORIES,
            "Home Hub categories",
            1,
            HOME_CATEGORIES_CATALOG,
            lambda c: c.prefs.home_categories_csv,
        ),
        (
            CONF_AREA_CATEGORIES,
            "Area control categories",
            1,
            AREA_CATEGORIES_CATALOG,
            lambda c: c.prefs.area_categories_csv,
        ),
        (CONF_TOOLS_ITEMS, "Tools", 1, TOOLS_ITEMS_CATALOG, lambda c: c.prefs.tools_items_csv),
        (CONF_GAMES_ITEMS, "Games", 1, GAMES_ITEMS_CATALOG, lambda c: c.prefs.games_items_csv),
    ):
        targets = _targets_for_shared_control(coord_meta, conf_key, getter)
        if targets:
            controls.append(
                _make_shared_control(
                    (conf_key, "interface", "pills"),
                    label,
                    targets,
                    options=[str(c["token"]) for c in catalog],
                    option_labels={str(c["token"]): str(c["label"]) for c in catalog},
                    min_val=min_count,
                )
            )

    rem_targets = _targets_for_shared_control(
        coord_meta, CONF_DEVICE_REMOTE_GROUP, lambda c: c.prefs.device_remote_group
    )
    if rem_targets:
        raw_global_cfg = peek_global_config(hass)
        rem_groups = system_settings_view(raw_global_cfg).get("remote_groups") or []
        rem_opts: list[str] = ["area_auto"]
        rem_labels: dict[str, str] = {"area_auto": "Follow the active Area"}
        for rg in rem_groups:
            rg_id = f"group:{rg['id']}"
            rem_opts.append(rg_id)
            rem_labels[rg_id] = f"Group: {rg['name']}"
        rem_opts.append("all")
        rem_labels["all"] = "All System remotes"
        controls.append(
            _make_shared_control(
                (CONF_DEVICE_REMOTE_GROUP, "interface", "select"),
                "Remote control scope",
                rem_targets,
                state="area_auto",
                options=rem_opts,
                option_labels=rem_labels,
            )
        )


def build_system_shared_controls(
    hass: HomeAssistant,
    coords: list[LatterCoordinator] | None = None,
    *,
    device_groups: list[dict[str, Any]] | None = None,
    precomputed_meta: _CoordMeta | None = None,
) -> list[dict[str, Any]]:
    """Build tab-aligned shared controls across all onboarded Latter Devices."""
    if precomputed_meta is not None:
        coord_meta = precomputed_meta
    else:
        all_coords = [
            c
            for c in (coords if coords is not None else iter_coordinators(hass))
            if not c.is_ble_tag
        ]
        groups = (
            device_groups
            if device_groups is not None
            else get_device_groups_readonly(hass)
        )
        lookups = build_device_entity_lookups(hass, all_coords)
        coord_meta = [
            (
                c,
                is_coordinator_online_for_studio(
                    hass, c, lookup=lookups.get(c.subentry_id)
                ),
                c.is_roaming_device,
                resolve_effective_device_group(hass, c, groups),
            )
            for c in all_coords
        ]
    controls: list[dict[str, Any]] = []
    _append_pref_spec_shared_controls(controls, coord_meta)
    _append_behavior_shared_controls(controls, coord_meta)
    _append_display_shared_controls(hass, controls, coord_meta)
    _append_interface_shared_controls(hass, controls, coord_meta)

    return sorted(
        controls,
        key=lambda x: (
            _SHARED_SECTION_ORDER.get(x["section"], _SHARED_SECTION_FALLBACK_ORDER),
            _SHARED_CONTROL_LAYOUT.get(
                x["pref_key"], _SHARED_CONTROL_FALLBACK_LAYOUT
            )[1],
            x["name"].lower(),
        ),
    )


# ---------------------------------------------------------------------------
# Device Group & Atomic Staged Batch Command Handlers
# ---------------------------------------------------------------------------


async def _cmd_create_device_group(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    g_name = str(body.get("name") or "").strip()[:_GROUP_NAME_MAX_LEN]
    g_desc = str(body.get("description") or "").strip()[:_GROUP_DESC_MAX_LEN]
    if not g_name:
        raise StudioCommandError("invalid_format", "A Device Group needs a name")
    g_id = (
        re.sub(r"[^a-z0-9]+", "_", g_name.lower()).strip("_")[:_GROUP_ID_MAX_LEN]
        or "group"
    )
    if g_id in (
        "auto",
        DEFAULT_DEVICE_GROUP,
        "all",
        "online",
        "roaming",
        "stationary",
    ):
        raise StudioCommandError(
            "invalid_format", f"'{g_name}' is a reserved Device Group name"
        )
    source_sub_id = str(body.get("source_subentry_id") or "").strip()
    assign_source = bool(body.get("assign_source"))
    include_display = bool(body.get("include_display", False))
    include_interface = bool(body.get("include_interface", False))
    source_coord: LatterCoordinator | None = None
    if source_sub_id:
        source_coord = find_by_subentry_id(iter_coordinators(hass), source_sub_id)
        if source_coord is None or source_coord.is_ble_tag:
            raise StudioCommandError(
                "not_found", f"No Latter Device with subentry_id '{source_sub_id}'"
            )

    allow_sensitive = actor.can_modify_perimeter
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        groups = get_device_groups(hass)
        if any(g.get("id") == g_id for g in groups):
            raise StudioCommandError(
                "already_configured", f"A group named '{g_name}' already exists"
            )
        new_group: dict[str, Any] = {
            "id": g_id,
            "name": g_name,
            "description": g_desc or f"Custom group ({g_name})",
            "builtin": False,
            "include_display": include_display,
            "include_interface": include_interface,
            "device_config": default_group_baseline_config(
                include_display=include_display,
                include_interface=include_interface,
            ),
        }
        if source_coord is not None:
            seed_group_baseline_from_coordinator(new_group, source_coord)
        if not allow_sensitive and isinstance(new_group.get("device_config"), dict):
            strip_sensitive_keys_inplace(new_group["device_config"])

        groups.append(new_group)
        _, changed_keys = await async_save_global_config(
            hass, {CONF_DEVICE_GROUPS: groups}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
    if assign_source and source_coord is not None:
        async with source_coord.config_lock:
            source_coord.update_device_config(
                {**source_coord.device_data, CONF_DEVICE_GROUP: g_id},
                preserve_group=True,
                mark_applied=True,
            )
        source_coord.async_notify_listeners()


async def _cmd_delete_device_group(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    g_id = str(body.get("group_id") or "").strip()
    if not g_id:
        raise StudioCommandError("invalid_format", "group_id is required")
    if any(b["id"] == g_id for b in DEFAULT_DEVICE_GROUPS):
        raise StudioCommandError(
            "not_allowed", "Built-in Device Groups cannot be deleted"
        )
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        existing_groups = get_device_groups(hass)
        if not any(g.get("id") == g_id for g in existing_groups):
            raise StudioCommandError("not_found", f"Unknown Device Group '{g_id}'")
        groups = [g for g in existing_groups if g.get("id") != g_id]
        _, changed_keys = await async_save_global_config(
            hass, {CONF_DEVICE_GROUPS: groups}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)
    for c in iter_coordinators(hass):
        if (
            not c.is_ble_tag
            and str(c.get_opt(CONF_DEVICE_GROUP) or "").strip() == g_id
        ):
            async with c.config_lock:
                c.update_device_config(
                    {**c.device_data, CONF_DEVICE_GROUP: DEFAULT_DEVICE_GROUP},
                    mark_applied=True,
                )
            c.async_notify_listeners()


def _apply_group_scope_and_seed(
    grp: dict[str, Any],
    body: dict[str, Any],
    all_coords: list[LatterCoordinator],
    *,
    allow_sensitive: bool = True,
) -> bool:
    """Update scope flags and optional source-device seeding on `grp`, returning `did_update`."""
    prev_cfg = grp.get("device_config")
    prev_sensitive = (
        {
            k: prev_cfg[k]
            for k in SENSITIVE_PERIMETER_CONFIG_KEYS
            if k in prev_cfg
        }
        if isinstance(prev_cfg, Mapping)
        else {}
    )
    did_update = False
    if "include_display" in body:
        grp["include_display"] = bool(body["include_display"])
        did_update = True
    if "include_interface" in body:
        grp["include_interface"] = bool(body["include_interface"])
        did_update = True
    if "include_display" in body or "include_interface" in body:
        seeded_defs = default_group_baseline_config(
            include_display=bool(grp.get("include_display", False)),
            include_interface=bool(grp.get("include_interface", False)),
        )
        cur_cfg = dict(grp.get("device_config") or {})
        for k, v in seeded_defs.items():
            cur_cfg.setdefault(k, v)
        grp["device_config"] = cur_cfg

    source_sub_id = str(body.get("source_subentry_id") or "").strip()
    raw_copy_keys = body.get("copy_keys")
    if source_sub_id:
        source_coord = find_by_subentry_id(all_coords, source_sub_id)
        if source_coord is None or source_coord.is_ble_tag:
            raise StudioCommandError(
                "not_found", f"No Latter Device with subentry_id '{source_sub_id}'"
            )
        only_keys: list[str] | None = None
        if raw_copy_keys is not None:
            if not isinstance(raw_copy_keys, list):
                raise StudioCommandError("invalid_format", "copy_keys must be a list")
            only_keys = [
                str(k).strip()
                for k in raw_copy_keys
                if str(k).strip() in GROUP_ALL_DEVICE_KEYS
                and (
                    allow_sensitive
                    or str(k).strip() not in SENSITIVE_PERIMETER_CONFIG_KEYS
                )
            ]
            if not only_keys:
                raise StudioCommandError(
                    "invalid_format", "copy_keys contains no supported group keys"
                )
        seed_group_baseline_from_coordinator(
            grp, source_coord, only_keys=only_keys
        )
        did_update = True
    if not allow_sensitive and isinstance(grp.get("device_config"), dict):
        strip_sensitive_keys_inplace(grp["device_config"])
        for skey, sval in prev_sensitive.items():
            grp["device_config"][skey] = sval
    return did_update


def _apply_group_config_updates(
    grp: dict[str, Any],
    raw_updates: dict[str, Any],
    global_cfg: dict[str, Any],
) -> bool:
    """Validate and merge `raw_updates` into `grp['device_config']`."""
    filtered = {k: v for k, v in raw_updates.items() if k in GROUP_ALL_DEVICE_KEYS}
    if not filtered:
        raise StudioCommandError(
            "invalid_format",
            "No supported Device Group baseline settings in payload",
        )
    cleaned = clean_device_settings(filtered, current=grp.get("device_config"))
    validate_remote_group_choice(cleaned, global_cfg)
    validate_device_camera_lists(cleaned, global_cfg)
    group_updates = {k: v for k, v in cleaned.items() if k in GROUP_ALL_DEVICE_KEYS}
    if not group_updates:
        return False
    dev_cfg = dict(
        grp.get("device_config")
        or default_group_baseline_config(
            include_display=bool(grp.get("include_display", False)),
            include_interface=bool(grp.get("include_interface", False)),
        )
    )
    dev_cfg.update(group_updates)
    grp["device_config"] = dev_cfg
    return True


def _replace_builtin_group_with_default(
    groups: list[dict[str, Any]], g_id: str
) -> dict[str, Any]:
    """Reset built-in `g_id` in `groups` in place and return the reset entry."""
    reset_grp = reset_builtin_group_entry(g_id)
    if reset_grp is None:
        raise StudioCommandError(
            "not_allowed",
            "Only built-in Device Groups can be reset to preset defaults",
        )
    for idx_g, existing_g in enumerate(groups):
        if existing_g.get("id") == g_id:
            groups[idx_g] = reset_grp
            break
    return reset_grp


async def _cmd_update_group_baseline(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    g_id = str(body.get("group_id") or "").strip()
    is_reset = body.get("reset_to_default") is True
    allow_sensitive = actor.can_modify_perimeter
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_global_cfg = get_global_config(hass)
        groups = get_device_groups(hass)
        grp = next((g for g in groups if g.get("id") == g_id), None)
        if grp is None:
            raise StudioCommandError("not_found", f"Unknown Device Group '{g_id}'")

        all_coords = [
            c
            for c in iter_coordinators(hass)
            if actor_allows_site(actor, c.site_id)
        ]
        member_targets = [
            c for c in all_coords if not c.is_ble_tag and c.device_group == g_id
        ]

        if is_reset:
            prev_cfg = grp.get("device_config")
            prev_sensitive = (
                {
                    k: prev_cfg[k]
                    for k in SENSITIVE_PERIMETER_CONFIG_KEYS
                    if k in prev_cfg
                }
                if isinstance(prev_cfg, Mapping)
                else {}
            )
            grp = _replace_builtin_group_with_default(groups, g_id)
            if not allow_sensitive and isinstance(grp.get("device_config"), dict):
                strip_sensitive_keys_inplace(grp["device_config"])
                if grp.get("include_interface"):
                    grp["device_config"].update(prev_sensitive)
        else:
            did_update = _apply_group_scope_and_seed(
                grp, body, all_coords, allow_sensitive=allow_sensitive
            )
            raw_updates = dict(body.get("config") or {})
            if not allow_sensitive:
                strip_sensitive_keys_inplace(raw_updates)
            if raw_updates and _apply_group_config_updates(
                grp, raw_updates, live_global_cfg
            ):
                did_update = True
            if not did_update:
                raise StudioCommandError(
                    "invalid_format",
                    "Provide baseline settings, scope toggles, or a source Device to update the group",
                )
        _, changed_keys = await async_save_global_config(
            hass, {CONF_DEVICE_GROUPS: groups}
        )
    if changed_keys:
        await async_broadcast_global_config(hass, changed_keys)

    if member_targets:
        apply_grp = (
            grp
            if allow_sensitive
            else {
                **grp,
                "device_config": {
                    k: v
                    for k, v in (grp.get("device_config") or {}).items()
                    if k not in SENSITIVE_PERIMETER_CONFIG_KEYS
                },
            }
        )
        await async_apply_group_baseline_to_coordinators(apply_grp, member_targets)
    await evaluate_bedtime_if_ready(hass)
    verb = "Reset preset defaults" if is_reset else "Updated baseline"
    log_studio_event(
        hass,
        "INFO",
        "studio",
        f"{verb} for '{grp.get('name', g_id)}' ({len(member_targets)} Device(s))",
    )


def _extract_batch_updates_payload(
    body: dict[str, Any],
    all_coords_full: list[LatterCoordinator],
    global_cfg: dict[str, Any],
    *,
    allow_sensitive: bool = True,
    allow_empty: bool = False,
) -> dict[str, Any]:
    """Resolve and validate shared batch updates from `config` and optional `source_subentry_id`."""
    raw_updates = dict(body.get("config") or {})
    source_sub_id = str(body.get("source_subentry_id") or "").strip()
    raw_copy_keys = body.get("copy_keys")
    allowed_keys = (
        BATCH_ALL_DEVICE_KEYS
        if allow_sensitive
        else (BATCH_ALL_DEVICE_KEYS - SENSITIVE_PERIMETER_CONFIG_KEYS)
    )

    if source_sub_id:
        source_coord = find_by_subentry_id(all_coords_full, source_sub_id)
        if source_coord is None or source_coord.is_ble_tag:
            raise StudioCommandError(
                "not_found", f"No Latter Device with subentry_id '{source_sub_id}'"
            )
        if not isinstance(raw_copy_keys, list) or not raw_copy_keys:
            raise StudioCommandError(
                "invalid_format",
                "copy_keys is required when copying batch settings from a Device",
            )
        src_data = source_coord.device_data
        for raw_k in raw_copy_keys:
            ck = str(raw_k or "").strip()
            if ck in allowed_keys and coordinator_supports_group_key(
                source_coord, ck
            ):
                raw_updates[ck] = (
                    source_coord.visuals.wallpaper_source
                    if ck == CONF_WALLPAPER_SOURCE
                    else resolve_behavior_key_value(src_data, ck)
                )

    filtered = {k: v for k, v in raw_updates.items() if k in allowed_keys}
    if not filtered:
        if allow_empty:
            return {}
        raise StudioCommandError(
            "invalid_format", "No supported batch device settings in payload"
        )
    validated_once = clean_device_settings(filtered, current=None)
    validate_remote_group_choice(validated_once, global_cfg)
    validate_device_camera_lists(validated_once, global_cfg)
    return filtered


def _extract_per_device_batch_patches(
    body: dict[str, Any],
    all_coords: list[LatterCoordinator],
    global_cfg: dict[str, Any],
    *,
    allow_sensitive: bool = True,
) -> dict[str, tuple[LatterCoordinator, dict[str, Any]]]:
    """Validate optional `per_device_patches` mapping `subentry_id -> patch` before mutating any Device."""
    raw_map = body.get("per_device_patches")
    if not raw_map:
        return {}
    if not isinstance(raw_map, Mapping):
        raise StudioCommandError(
            "invalid_format", "per_device_patches must be a mapping"
        )
    allowed_keys = (
        BATCH_ALL_DEVICE_KEYS
        if allow_sensitive
        else (BATCH_ALL_DEVICE_KEYS - SENSITIVE_PERIMETER_CONFIG_KEYS)
    )
    resolved: dict[str, tuple[LatterCoordinator, dict[str, Any]]] = {}
    for raw_sub_id, raw_patch in raw_map.items():
        sub_id = str(raw_sub_id or "").strip()
        coord = find_by_subentry_id(all_coords, sub_id)
        if coord is None or coord.is_ble_tag:
            raise StudioCommandError(
                "not_found", f"No Latter Device with subentry_id '{sub_id}'"
            )
        if not isinstance(raw_patch, Mapping):
            raise StudioCommandError(
                "invalid_format", f"Patch for Device '{sub_id}' must be an object"
            )
        dev_filtered = {
            k: v for k, v in raw_patch.items() if k in allowed_keys
        }
        if not dev_filtered:
            raise StudioCommandError(
                "invalid_format",
                f"No supported batch settings for Device '{sub_id}'",
            )
        validated = clean_device_settings(
            dev_filtered,
            current=None,
            supports_hw_jpeg=coord.supports_hw_jpeg,
        )
        validate_remote_group_choice(validated, global_cfg)
        validate_device_camera_lists(validated, global_cfg)
        resolved[coord.subentry_id] = (coord, dev_filtered)
    return resolved


def _select_batch_target_coordinators(
    hass: HomeAssistant,
    all_coords: list[LatterCoordinator],
    raw_target: str,
) -> list[LatterCoordinator]:
    """Filter non-BLE coordinators matching `raw_target`, rejecting unknown group targets."""
    if raw_target == "all":
        return all_coords
    if raw_target == "online":
        return [c for c in all_coords if is_coordinator_online_for_studio(hass, c)]
    if raw_target == "roaming":
        return [c for c in all_coords if c.is_roaming_device]
    if raw_target == "stationary":
        return [c for c in all_coords if not c.is_roaming_device]
    target_id = (
        raw_target[_GROUP_PREFIX_LEN:].strip()
        if raw_target.startswith("group:")
        else raw_target
    )
    known_group_ids = {DEFAULT_DEVICE_GROUP} | {
        str(g.get("id") or "").strip()
        for g in get_device_groups_readonly(hass)
        if str(g.get("id") or "").strip()
    }
    if not target_id or target_id not in known_group_ids:
        raise StudioCommandError("not_found", f"Unknown batch target '{raw_target}'")
    return [c for c in all_coords if c.device_group == target_id]


def _stage_batch_merge(
    coord: LatterCoordinator,
    filtered: dict[str, Any],
    global_cfg: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], bool] | None:
    """Phase 1 pure validation & merge staging for one target coordinator."""
    dev_filtered = {
        k: v for k, v in filtered.items() if coordinator_supports_group_key(coord, k)
    }
    if not dev_filtered:
        return None
    dev_cleaned = clean_device_settings(
        dev_filtered,
        current=coord.device_data,
        supports_hw_jpeg=coord.supports_hw_jpeg,
    )
    validate_remote_group_choice(dev_cleaned, global_cfg)
    validate_device_camera_lists(dev_cleaned, global_cfg)
    merged = {**coord.device_data, **dev_cleaned}
    wp_override = CONF_WALLPAPER_SOURCE in dev_cleaned
    if wp_override and CONF_WALLPAPER_MODE not in dev_cleaned:
        wp_val = str(merged.get(CONF_WALLPAPER_SOURCE) or "").strip()
        merged[CONF_WALLPAPER_MODE] = "single" if wp_val else "off"
    if (
        CONF_WALLPAPER_COLLECTION in dev_cleaned
        and CONF_WALLPAPER_MODE not in dev_cleaned
    ):
        col_val = str(merged.get(CONF_WALLPAPER_COLLECTION) or "").strip()
        merged[CONF_WALLPAPER_MODE] = "collection" if col_val else "off"
    if (
        CONF_SCREENSAVER_PHOTO_COLLECTION in dev_cleaned
        and CONF_SCREENSAVER_PHOTO_MODE not in dev_cleaned
    ):
        ss_col = str(merged.get(CONF_SCREENSAVER_PHOTO_COLLECTION) or "").strip()
        merged[CONF_SCREENSAVER_PHOTO_MODE] = "collection" if ss_col else "off"
    return dev_cleaned, merged, wp_override


async def _async_apply_batch_to_coordinator_locked(
    coord: LatterCoordinator,
    staged: tuple[dict[str, Any], dict[str, Any], bool] | None,
    prev_snap: dict[str, Any],
    mutated_records: list[tuple[LatterCoordinator, dict[str, Any]]],
) -> dict[str, Any]:
    """Commit pre-staged batch settings assuming caller holds `coord.config_lock`."""
    if staged is None:
        return {
            "subentry_id": coord.subentry_id,
            "device_slug": coord.device_slug,
            "status": "skipped",
            "changed_keys": [],
        }
    dev_cleaned, merged, wp_override = staged
    if merged != coord.device_data or wp_override:
        mutated_records.append((coord, prev_snap))
        if wp_override:
            wp_val = str(merged.get(CONF_WALLPAPER_SOURCE) or "").strip()
            coord.visuals.current_wallpaper = wp_val
            coord.visuals.set_configured_wallpaper_source(wp_val)
        await coord.prefs.async_mutate_device_config_locked(
            lambda _cur: merged,
            apply_options=True,
        )
        return {
            "subentry_id": coord.subentry_id,
            "device_slug": coord.device_slug,
            "status": "updated",
            "changed_keys": sorted(dev_cleaned.keys()),
        }
    return {
        "subentry_id": coord.subentry_id,
        "device_slug": coord.device_slug,
        "status": "unchanged",
        "changed_keys": [],
    }


async def _cmd_apply_batch_device_setting(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    global_cfg: dict[str, Any],
    extra: dict[str, Any],
    actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    if body.get("expected_config_rev") is not None:
        async with get_system_config_lock(hass):
            check_expected_system_rev_locked(hass, body)
    allow_sensitive = actor.can_modify_perimeter
    raw_target = str(body.get("target") or "all").strip() or "all"
    all_coords_full = [
        c for c in iter_coordinators(hass) if actor_allows_site(actor, c.site_id)
    ]
    all_coords = [c for c in all_coords_full if not c.is_ble_tag]
    per_device = _extract_per_device_batch_patches(
        body, all_coords, global_cfg, allow_sensitive=allow_sensitive
    )
    filtered = _extract_batch_updates_payload(
        body,
        all_coords_full,
        global_cfg,
        allow_sensitive=allow_sensitive,
        allow_empty=bool(per_device),
    )
    raw_dev_revs = body.get("expected_device_revs")
    expected_dev_revs: dict[str, int] = (
        {str(k): int(v) for k, v in raw_dev_revs.items()}
        if isinstance(raw_dev_revs, Mapping)
        else {}
    )
    planned: dict[str, tuple[LatterCoordinator, dict[str, Any]]] = {}
    if filtered:
        for c in _select_batch_target_coordinators(hass, all_coords, raw_target):
            planned[c.subentry_id] = (c, dict(filtered))
    for sub_id, (c, dev_patch) in per_device.items():
        if sub_id in planned:
            planned[sub_id][1].update(dev_patch)
        else:
            planned[sub_id] = (c, dict(dev_patch))

    ordered_plan = sorted(planned.items(), key=lambda kv: kv[0])
    outcomes: list[dict[str, Any]] = []
    async with contextlib.AsyncExitStack() as stack:
        for _sub_id, (c, _patch) in ordered_plan:
            await stack.enter_async_context(c.config_lock)

        # Phase 1: locked validation + optimistic rev checks + rollback snapshots before ANY write
        staged_plan: list[
            tuple[
                LatterCoordinator,
                tuple[dict[str, Any], dict[str, Any], bool] | None,
                dict[str, Any],
            ]
        ] = []
        for sub_id, (c, patch) in ordered_plan:
            if (
                exp_rev := expected_dev_revs.get(sub_id)
            ) is not None and exp_rev != c.prefs.device_config_rev:
                raise StudioCommandError(
                    "conflict",
                    "Settings changed in another session; refreshed latest state.",
                )
            staged = _stage_batch_merge(c, patch, global_cfg)
            staged_plan.append((c, staged, c.prefs.capture_rollback_snapshot()))

        # Phase 2: locked parallel commit with atomic rollback if any coordinator fails mid-commit
        mutated_records: list[tuple[LatterCoordinator, dict[str, Any]]] = []
        results = await asyncio.gather(
            *(
                _async_apply_batch_to_coordinator_locked(
                    c, staged, prev_snap, mutated_records
                )
                for c, staged, prev_snap in staged_plan
            ),
            return_exceptions=True,
        )
        first_err = next(
            (res for res in results if isinstance(res, BaseException)), None
        )
        if first_err is not None:
            if mutated_records:
                await asyncio.gather(
                    *(
                        prev_coord.prefs.async_restore_rollback_snapshot_locked(
                            prev_snap
                        )
                        for prev_coord, prev_snap in reversed(mutated_records)
                    ),
                    return_exceptions=True,
                )
            raise first_err
        outcomes.extend(res for res in results if not isinstance(res, BaseException))

    updated_count = sum(1 for row in outcomes if row.get("status") == "updated")
    extra["per_device_outcomes"] = outcomes
    extra["updated_devices"] = updated_count
    if updated_count > 0:
        await evaluate_bedtime_if_ready(hass)


GROUPS_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "create_device_group": _schema({
        vol.Optional("name"): _str_cap(_GROUP_NAME_MAX_LEN),
        vol.Optional("description"): _str_cap(_GROUP_DESC_MAX_LEN),
        vol.Optional("source_subentry_id"): _str_cap(128),
        vol.Optional("assign_source"): bool,
        vol.Optional("include_display"): bool,
        vol.Optional("include_interface"): bool,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "delete_device_group": _schema({
        vol.Required("group_id"): _str_cap(64),
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "update_group_baseline": _schema({
        vol.Required("group_id"): _str_cap(64),
        vol.Optional("include_display"): bool,
        vol.Optional("include_interface"): bool,
        vol.Optional("source_subentry_id"): _str_cap(128),
        vol.Optional("copy_keys"): [_str_cap(64)],
        vol.Optional("config"): dict,
        vol.Optional("reset_to_default"): bool,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "apply_batch_device_setting": _schema({
        vol.Optional("target"): _str_cap(96),
        vol.Optional("config"): dict,
        vol.Optional("source_subentry_id"): _str_cap(128),
        vol.Optional("copy_keys"): [_str_cap(64)],
        vol.Optional("per_device_patches"): {_str_cap(128): dict},
        vol.Optional("expected_device_revs"): {_str_cap(128): _non_bool_int},
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
}

GROUPS_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "create_device_group": _cmd_create_device_group,
    "delete_device_group": _cmd_delete_device_group,
    "update_group_baseline": _cmd_update_group_baseline,
    "apply_batch_device_setting": _cmd_apply_batch_device_setting,
}
