"""Studio `groups` domain shared System controls & signature builders."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final, TypedDict, Unpack

from homeassistant.core import HomeAssistant

from ...const import (
    CONF_ACTIVITY_CARD,
    CONF_ACTIVITY_SOURCES,
    CONF_AREA_CATEGORIES,
    CONF_AREA_FOLLOW_DWELL_S,
    CONF_AREA_HANDOFF,
    CONF_BLE_AUTO_SWITCH,
    CONF_DEVICE_CUSTOM_COLOR,
    CONF_DEVICE_REMOTE_GROUP,
    CONF_GAMES_ITEMS,
    CONF_HOME_CATEGORIES,
    CONF_NATIVE_BLE_TRACKING,
    CONF_SCREENSAVER_CYCLE_MINUTES,
    CONF_SCREENSAVER_PHOTO_COLLECTION,
    CONF_SCREENSAVER_SHUFFLE,
    CONF_SECURITY_PIN_POLICY,
    CONF_SYNC_DEVICE_AREA,
    CONF_TOOLS_ITEMS,
    CONF_WALLPAPER_COLLECTION,
    CONF_WALLPAPER_CYCLE_MINUTES,
    CONF_WALLPAPER_SOURCE,
)
from ...coordinator import LatterCoordinator
from ...groups.device_groups import (
    coordinator_supports_pref,
    get_device_groups_readonly,
    resolve_behavior_key_value,
    resolve_effective_device_group,
)
from ...hub_registry import iter_coordinators, peek_global_config
from ...presence.ble_math import DWELL_MAX_S, DWELL_MIN_S
from ...protocol_specs import (
    ACTIVITY_SOURCES_CATALOG,
    AREA_CATEGORIES_CATALOG,
    DEVICE_PREF_SPECS,
    GAMES_ITEMS_CATALOG,
    HOME_CATEGORIES_CATALOG,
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
from ..settings_cleaners import system_settings_view
from .common import (
    STUDIO_BULK_CONTROL_DOMAINS,
    _DeviceEntityLookup,
    build_device_entity_lookups,
    is_coordinator_online_for_studio,
)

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
