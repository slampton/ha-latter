"""Studio `system` domain: System state aggregation, entity catalog, issues, and System config commands."""

from __future__ import annotations

import asyncio
from collections.abc import Collection, Mapping
import re
from typing import Any, Final

import homeassistant.const as ha_const
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
import probatio as vol

from ...areas.catalogs import get_area_entities
from ...areas.registry import (
    all_climate_sensor_choices,
    all_illuminance_sensor_choices,
)
from ...cameras.capabilities import resolve_camera_capabilities
from ...const import (
    CONF_CAMERA_CONFIGS,
    CONF_CAMERA_ENTITIES,
    CONF_SECURITY_PIN_HASH,
    DOMAIN,
    INTEGRATION_VERSION,
    MIN_PROTOCOL_REV,
    STUDIO_REV,
    SUPPORTED_PROTOCOL_REV,
)
from ...coordinator import LatterCoordinator
from ...doorbell import resolve_doorbell_ring_entities
from ...groups.device_groups import (
    get_device_groups_readonly,
    resolve_effective_device_group,
)
from ...groups.esphome_inspector import get_esphome_device_entities
from ...hub_registry import (
    get_area_state_index,
    get_domain_data,
    get_global_config,
    get_system_config_lock,
    get_system_config_rev,
    iter_coordinators,
    notify_studio_subscribers,
    peek_global_config,
    resolve_entity_display_name,
)
from ...hub_sync import async_broadcast_global_config, async_save_global_config
from ...identity import device_entities
from ...media.linking import (
    compatible_ma_player_entries,
    is_music_assistant_player,
    ma_player_entities,
    resolve_local_ma_speaker_ids,
)
from ...media.ma_backend import is_ma_non_speaker_entity, probe_ma_capabilities
from ...presence.ble_fabric import get_all_areas_presence_summary
from ...presence.ble_registry import (
    count_area_ble_proxies,
    get_area_signatures_summary,
)
from ...protocol_shortcuts import resolve_shortcut_entity_icon
from ...protocol_specs import SHORTCUT_SUPPORTED_DOMAINS
from ...repairs_keys import parse_device_issue_id
from ...wallpapers.pools import list_photo_collections, photo_library_counts
from ...wallpapers.store import wallpaper_snapshot_token
from ..schema_helpers import (
    non_bool_int as _non_bool_int,
    strict_schema as _schema,
)
from ..settings_cleaners import clean_system_settings, system_settings_view
from ..state_gates import DEFAULT_STUDIO_ACTOR, ActorContext
from .common import (
    CATALOG_DOMAINS,
    CommandHandler,
    StudioCommandError,
    _DeviceEntityLookup,
    build_device_entity_lookups,
    check_expected_system_rev_locked,
    get_combined_system_and_studio_logs,
    is_coordinator_online_for_studio,
    log_studio_event,
    resolve_studio_locale_strings,
)
from .devices import (
    build_device_capabilities,
    build_device_config_data,
    build_device_live_payload,
    build_device_prefs_payload,
    build_discovered_latter_devices,
    build_quick_actions_payload,
    build_speaker_volume_payload,
    build_system_device_item,
)
from .groups import _CoordMeta, build_system_shared_controls
from .photos import resolve_device_photo_pools_and_previews
from .presence import build_discovered_ble_devices

_MUSIC_SUFFIX_LEN: Final = 6
_UPDATE_ENTITY_TIMEOUT_S: Final = 30.0


# ---------------------------------------------------------------------------
# Issues & Entity Catalog Builders
# ---------------------------------------------------------------------------


def build_issues(
    hass: HomeAssistant, coords: list[LatterCoordinator]
) -> list[dict[str, str]]:
    """Return Latter's active Home Assistant repairs (the same ones Settings -> Repairs shows)."""
    by_sub = {c.subentry_id: c for c in coords}
    out: list[dict[str, str]] = []
    for issue in ir.async_get(hass).issues.values():
        if (
            issue.domain != DOMAIN
            or not issue.active
            or issue.dismissed_version is not None
        ):
            continue
        parsed = parse_device_issue_id(issue.issue_id, set(by_sub))
        kind, sub_id = (
            parsed if parsed else (str(issue.translation_key or issue.issue_id), "")
        )
        placeholders = issue.translation_placeholders or {}
        severity = getattr(issue.severity, "value", issue.severity)
        detail = str(
            placeholders.get("reason")
            or placeholders.get("missing_list")
            or (
                f"Protocol rev {placeholders['proto_rev']} < {placeholders['min_proto_rev']}"
                if kind == "outdated_firmware"
                and "proto_rev" in placeholders
                and "min_proto_rev" in placeholders
                else (
                    f"Protocol rev {placeholders['proto_rev']} > {placeholders['supported_proto_rev']}"
                    if kind == "integration_update_recommended"
                    and "proto_rev" in placeholders
                    and "supported_proto_rev" in placeholders
                    else ""
                )
            )
        )
        out.append(
            {
                "kind": kind,
                "severity": str(severity or "warning"),
                "subentry_id": sub_id,
                "device_title": by_sub[sub_id].device_title if sub_id else "",
                "detail": detail,
            }
        )
    out.sort(key=lambda i: (i["device_title"].lower(), i["kind"]))
    return out


def _is_garage_cover_state(state_obj: Any, hass: HomeAssistant | None = None) -> bool:
    """Return True strictly for garage door `cover.*` entities."""
    dev_class = str(state_obj.attributes.get("device_class") or "").strip().lower()
    if dev_class == "garage":
        return True
    if dev_class != "":
        return False
    friendly = resolve_entity_display_name(hass, state_obj.entity_id, state_obj, fallback="")
    return "garage" in f"{state_obj.entity_id} {friendly}".lower()


def _enrich_hub_catalog_item(
    base_item: dict[str, str], state_obj: Any, idx: Any, area_reg: ar.AreaRegistry
) -> dict[str, Any]:
    """Attach `area_name` for Studio Home Hub & Camera catalog entries."""
    enriched: dict[str, Any] = dict(base_item)
    area_id = idx.resolve_entity_area_id(state_obj.entity_id) or ""
    area_entry = area_reg.async_get_area(area_id) if area_id else None
    if area_entry is not None:
        enriched["area_name"] = area_entry.name
    return enriched


def _extract_volume_overrides_map(hass: HomeAssistant) -> dict[str, str]:
    """Read System `volume_overrides` into a `{speaker_entity: target_entity}` map."""
    global_cfg = peek_global_config(hass)
    raw_vol_ov = global_cfg.get("volume_overrides")
    vol_overrides_map: dict[str, str] = {}
    if isinstance(raw_vol_ov, list):
        for ov in raw_vol_ov:
            if isinstance(ov, dict):
                spk = str(ov.get("speaker") or "").strip()
                tgt = str(ov.get("target") or "").strip()
                if spk and tgt:
                    vol_overrides_map[spk] = tgt
    return vol_overrides_map


def _build_ma_players_catalog(hass: HomeAssistant) -> list[dict[str, str]]:
    """Build sorted Music Assistant player entity options."""
    ma_players: list[dict[str, str]] = []
    for ma_entry in ma_player_entities(hass):
        ma_st = hass.states.get(ma_entry.entity_id)
        ma_name = resolve_entity_display_name(
            hass, ma_entry.entity_id, ma_st, ma_entry
        )
        ma_suffix = (
            " (unavailable)"
            if ma_st is not None and ma_st.state == STATE_UNAVAILABLE
            else ""
        )
        ma_players.append(
            {
                "id": ma_entry.entity_id,
                "name": f"{ma_name} ({ma_entry.entity_id}){ma_suffix}",
            }
        )
    ma_players.sort(key=lambda item: item["name"].lower())
    return ma_players


def _build_shortcut_entities_catalog(
    hass: HomeAssistant,
    idx: Any,
    area_name_by_id: dict[str, str],
    ent_reg: er.EntityRegistry,
) -> list[dict[str, str]]:
    """Build sorted shortcut entity picker entries from `AreaStateIndex`."""
    shortcut_entities: list[dict[str, str]] = []
    seen_sc_ids: set[str] = set()
    for sc_dom in sorted(SHORTCUT_SUPPORTED_DOMAINS):
        for st_obj in idx.states_for_domain(sc_dom):
            eid = st_obj.entity_id
            if eid in seen_sc_ids:
                continue
            seen_sc_ids.add(eid)
            friendly_lbl = resolve_entity_display_name(
                hass, eid, st_obj, ent_reg.async_get(eid)
            )
            dclass = str(st_obj.attributes.get("device_class") or "")
            ent_icon = resolve_shortcut_entity_icon(
                sc_dom,
                device_class=dclass,
                entity_icon=str(st_obj.attributes.get("icon") or ""),
                state=str(st_obj.state or ""),
            )
            aid = idx.resolve_entity_area_id(eid) or ""
            shortcut_entities.append(
                {
                    "id": eid,
                    "name": friendly_lbl,
                    "domain": sc_dom,
                    "device_class": dclass,
                    "icon": ent_icon,
                    "area_name": area_name_by_id.get(aid, ""),
                }
            )
    shortcut_entities.sort(
        key=lambda item: (
            item["area_name"] == "",
            item["area_name"].lower(),
            item["name"].lower(),
            item["id"],
        )
    )
    return shortcut_entities


def _build_local_speaker_catalog_item(
    hass: HomeAssistant, state_obj: Any, idx: Any, area_reg: ar.AreaRegistry
) -> dict[str, Any]:
    """Build the enriched built-in speaker picker item for a coordinator's local `media_player`."""
    ent_id = state_obj.entity_id
    friendly = resolve_entity_display_name(hass, ent_id, state_obj)
    suffix_state = " (unavailable)" if state_obj.state == STATE_UNAVAILABLE else ""
    clean_lbl = (
        friendly[:-_MUSIC_SUFFIX_LEN].strip()
        if friendly.lower().endswith(" music") and len(friendly) > _MUSIC_SUFFIX_LEN
        else friendly
    )
    return _enrich_hub_catalog_item(
        {
            "id": ent_id,
            "name": f"{clean_lbl} — built-in speaker ({ent_id}){suffix_state}",
        },
        state_obj,
        idx,
        area_reg,
    )


def build_base_entity_catalog(hass: HomeAssistant) -> dict[str, Any]:
    """Build the device-independent Studio entity catalog using `AreaStateIndex`."""
    area_reg = ar.async_get(hass)
    ent_reg = er.async_get(hass)
    areas_list = [
        {"id": a.id, "name": a.name}
        for a in sorted(area_reg.async_list_areas(), key=lambda x: x.name.lower())
    ]

    buckets: dict[str, list[Any]] = {
        "ma_speakers": [],
        "remotes": [],
        "volume_targets": [],
        "alarms": [],
        "cameras": [],
        "climates": [],
        "locks": [],
        "garages": [],
        "vacuums": [],
        "weathers": [],
        "calendars": [],
        "persons": [],
        "tts_engines": [],
    }
    enriched_domain_map: dict[str, str] = {
        "alarm_control_panel": "alarms",
        "climate": "climates",
        "lock": "locks",
        "vacuum": "vacuums",
        "weather": "weathers",
    }

    idx = get_area_state_index(hass)
    catalog_states = [
        st_obj for dom in CATALOG_DOMAINS for st_obj in idx.states_for_domain(dom)
    ]
    all_cam_ids = [s.entity_id for s in catalog_states if s.domain == "camera"]
    doorbell_ring_map = (
        resolve_doorbell_ring_entities(hass, all_cam_ids) if all_cam_ids else {}
    )
    vol_overrides_map = _extract_volume_overrides_map(hass)

    for state_obj in sorted(catalog_states, key=lambda s: s.entity_id):
        ent_id = state_obj.entity_id
        domain = state_obj.domain
        reg_ent = ent_reg.async_get(ent_id)
        friendly = resolve_entity_display_name(hass, ent_id, state_obj, reg_ent)
        suffix_state = " (unavailable)" if state_obj.state == STATE_UNAVAILABLE else ""
        item = {"id": ent_id, "name": f"{friendly} ({ent_id}){suffix_state}"}

        if domain == "media_player":
            if not (reg_ent is not None and is_ma_non_speaker_entity(hass, reg_ent)):
                buckets["remotes"].append(item)
                buckets["volume_targets"].append(item)
            if is_music_assistant_player(hass, state_obj):
                buckets["ma_speakers"].append(
                    _enrich_hub_catalog_item(item, state_obj, idx, area_reg)
                )
        elif domain == "remote":
            buckets["remotes"].append(item)
        elif domain in ("number", "input_number"):
            buckets["volume_targets"].append(item)
        elif domain in enriched_domain_map:
            buckets[enriched_domain_map[domain]].append(
                _enrich_hub_catalog_item(item, state_obj, idx, area_reg)
            )
        elif domain == "camera":
            enriched_cam = _enrich_hub_catalog_item(item, state_obj, idx, area_reg)
            cam_caps = resolve_camera_capabilities(
                hass,
                ent_id,
                doorbell_ring_map=doorbell_ring_map,
                volume_overrides=vol_overrides_map,
            )
            enriched_cam["stream_kind"] = cam_caps["stream_kind"]
            enriched_cam["has_audio"] = cam_caps["has_audio"]
            enriched_cam["has_talkback"] = cam_caps["has_talkback"]
            enriched_cam["is_doorbell"] = cam_caps["is_doorbell"]
            buckets["cameras"].append(enriched_cam)
        elif domain == "cover" and _is_garage_cover_state(state_obj, hass):
            buckets["garages"].append(
                _enrich_hub_catalog_item(item, state_obj, idx, area_reg)
            )
        elif domain == "calendar":
            buckets["calendars"].append(item)
        elif domain == "tts":
            buckets["tts_engines"].append(item)
        elif domain == "person":
            p_slug = re.sub(
                r"[^a-z0-9]+", "_", ent_id.split(".", 1)[-1].lower()
            ).strip("_")
            p_area_eid = (
                ent_reg.async_get_entity_id(
                    "sensor", DOMAIN, f"{DOMAIN}_person_{p_slug}_current_area"
                )
                or f"sensor.latter_system_{p_slug}_current_area"
            )
            buckets["persons"].append(
                {"id": ent_id, "name": f"{friendly} ({p_area_eid})"}
            )

    area_name_by_id = {a["id"]: a["name"] for a in areas_list}
    area_entities: dict[str, list[dict[str, str]]] = {}
    for a_item in areas_list:
        aid = a_item["id"]
        ents = get_area_entities(hass, area_id=aid, domain_filter="all")
        if ents:
            area_entities[aid] = [
                {
                    "id": str(e["id"]),
                    "name": str(e["name"]),
                    "domain": str(e["type"]),
                }
                for e in ents
            ]
    temp_sensors, hum_sensors = all_climate_sensor_choices(hass)
    return {
        "areas": areas_list,
        "area_entities": area_entities,
        "ma_speakers": buckets["ma_speakers"],
        "ma_players": _build_ma_players_catalog(hass),
        "volume_targets": buckets["volume_targets"],
        "remotes": buckets["remotes"],
        "alarms": buckets["alarms"],
        "cameras": buckets["cameras"],
        "climates": buckets["climates"],
        "locks": buckets["locks"],
        "garages": buckets["garages"],
        "vacuums": buckets["vacuums"],
        "weathers": buckets["weathers"],
        "calendars": buckets["calendars"],
        "persons": buckets["persons"],
        "tts_engines": buckets["tts_engines"],
        "illuminance_sensors": all_illuminance_sensor_choices(hass),
        "temperature_sensors": temp_sensors,
        "humidity_sensors": hum_sensors,
        "shortcut_entities": _build_shortcut_entities_catalog(
            hass, idx, area_name_by_id, ent_reg
        ),
    }


def tailor_catalog_for_coordinator(
    hass: HomeAssistant,
    base_catalog: Mapping[str, Any],
    coordinator: LatterCoordinator | None,
) -> dict[str, Any]:
    """Customize `ma_speakers` and `ma_players` in `base_catalog` for `coordinator`'s built-in speaker."""
    local_spk_id = coordinator.local_speaker if coordinator is not None else ""
    if not local_spk_id:
        return dict(base_catalog)
    excluded = {local_spk_id} | resolve_local_ma_speaker_ids(hass, local_spk_id)
    tailored = [
        entry
        for entry in base_catalog.get("ma_speakers", ())
        if entry.get("id") not in excluded
    ]
    local_state = hass.states.get(local_spk_id)
    if local_state is not None and local_state.domain == "media_player":
        tailored.append(
            _build_local_speaker_catalog_item(
                hass, local_state, get_area_state_index(hass), ar.async_get(hass)
            )
        )
        tailored.sort(key=lambda item: str(item.get("id") or ""))
    allowed_ma = {e.entity_id for e in compatible_ma_player_entries(hass, coordinator)}
    tailored_ma_players = [
        entry
        for entry in base_catalog.get("ma_players", ())
        if entry.get("id") in allowed_ma
    ]
    return {**base_catalog, "ma_speakers": tailored, "ma_players": tailored_ma_players}


def build_entity_catalog(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
) -> dict[str, Any]:
    """Build the entity pickers for Studio using `AreaStateIndex` (zero full-state scans)."""
    return tailor_catalog_for_coordinator(
        hass, build_base_entity_catalog(hass), coordinator
    )


# ---------------------------------------------------------------------------
# System Section & Full / Partial Studio State Payload Aggregators
# ---------------------------------------------------------------------------


def _populate_optional_system_sections(
    hass: HomeAssistant,
    section: dict[str, Any],
    coords: list[LatterCoordinator],
    raw_global_cfg: Mapping[str, Any],
    *,
    coord_meta: _CoordMeta,
    skip_sections: Collection[str],
) -> None:
    """Populate gated heavy System sections only when absent from `skip_sections`."""
    if "locale_strings" not in skip_sections:
        section["locale_strings"] = resolve_studio_locale_strings(hass)
    if "discovered_latter_devices" not in skip_sections:
        section["discovered_latter_devices"] = build_discovered_latter_devices(hass)
    if "ignored_latter_devices" not in skip_sections:
        section["ignored_latter_devices"] = build_discovered_latter_devices(
            hass, only_ignored=True
        )
    if "system_controls" not in skip_sections:
        section["system_controls"] = build_system_shared_controls(
            hass, coords, precomputed_meta=coord_meta
        )
    if "ble_area_signatures" not in skip_sections:
        section["ble_area_signatures"] = get_area_signatures_summary(hass)
    if "discovered_ble_devices" not in skip_sections:
        section["discovered_ble_devices"] = build_discovered_ble_devices(
            hass, coords, raw_global_cfg
        )
    if "photo_collections" not in skip_sections:
        section["photo_collections"] = list_photo_collections(hass)
        section["photo_library_counts"] = photo_library_counts(hass=hass)


def build_system_section(
    hass: HomeAssistant,
    current_subentry_id: str,
    *,
    all_coords: list[LatterCoordinator] | None = None,
    include_logs: bool = False,
    skip_sections: Collection[str] = (),
    online_by_sub: Mapping[str, bool] | None = None,
    lookups_by_sub: Mapping[str, _DeviceEntityLookup] | None = None,
    registries: tuple[ar.AreaRegistry, dr.DeviceRegistry, er.EntityRegistry] | None = None,
    survey_subentry_id: str | None = None,
    audit_site_id: str | None = None,
) -> dict[str, Any]:
    """Build the System-scoped part of the Studio payload (no Device needed)."""
    device_groups = get_device_groups_readonly(hass)
    group_name_map = {
        g["id"]: g["name"]
        for g in device_groups
        if isinstance(g, dict) and g.get("id")
    }
    regs = (
        registries
        if registries is not None
        else (ar.async_get(hass), dr.async_get(hass), er.async_get(hass))
    )
    coords = all_coords if all_coords is not None else list(iter_coordinators(hass))
    lookups = (
        lookups_by_sub
        if lookups_by_sub is not None
        else build_device_entity_lookups(hass, coords, regs[2])
    )
    system_devices: list[dict[str, Any]] = []
    coord_meta: _CoordMeta = []
    for coord in coords:
        lookup = lookups.get(coord.subentry_id)
        is_online = (
            online_by_sub[coord.subentry_id]
            if online_by_sub is not None and coord.subentry_id in online_by_sub
            else is_coordinator_online_for_studio(hass, coord, lookup=lookup)
        )
        dev_grp = (
            ""
            if coord.is_ble_tag
            else resolve_effective_device_group(hass, coord, device_groups)
        )
        if not coord.is_ble_tag:
            coord_meta.append((coord, is_online, coord.is_roaming_device, dev_grp))
        system_devices.append(
            build_system_device_item(
                hass,
                coord,
                current_subentry_id,
                group_name_map,
                regs,
                is_online=is_online,
                device_group=dev_grp,
                lookup=lookup,
                survey_subentry_id=survey_subentry_id,
            )
        )
    raw_global_cfg = peek_global_config(hass)
    section: dict[str, Any] = {
        "internal_logs": (
            get_combined_system_and_studio_logs(hass, site_id=audit_site_id)
            if include_logs
            else []
        ),
        "system_info": {
            "ha_version": str(
                getattr(ha_const, "__version__", "")
                or getattr(getattr(hass, "config", None), "version", "")
                or ""
            ),
            "integration_version": INTEGRATION_VERSION,
            "min_protocol_rev": MIN_PROTOCOL_REV,
            "supported_protocol_rev": SUPPORTED_PROTOCOL_REV,
            "studio_rev": STUDIO_REV,
            "ma_capabilities": probe_ma_capabilities(hass).as_dict(),
        },
        "system_devices": system_devices,
        "issues": build_issues(hass, coords),
        "ble_proxy_count": count_area_ble_proxies(hass),
        "has_security_pin": bool(raw_global_cfg.get(CONF_SECURITY_PIN_HASH)),
        "wallpaper_token": wallpaper_snapshot_token(hass),
    }
    if "device_groups" not in skip_sections:
        section["device_groups"] = device_groups
    if "system_config" not in skip_sections:
        section["system_config"] = system_settings_view(raw_global_cfg)
    _populate_optional_system_sections(
        hass,
        section,
        coords,
        raw_global_cfg,
        coord_meta=coord_meta,
        skip_sections=skip_sections,
    )
    return section


def _extract_selected_device_meta(
    system_devices: Any, subentry_id: str
) -> tuple[str | None, str | None, bool | None]:
    """Reuse `(device_group, ble_category, is_online)` already computed in `system_devices`."""
    if not isinstance(system_devices, list):
        return None, None, None
    for row in system_devices:
        if isinstance(row, Mapping) and row.get("subentry_id") == subentry_id:
            raw_grp = row.get("device_group")
            raw_cat = row.get("ble_category")
            raw_online = row.get("is_online")
            return (
                str(raw_grp) if raw_grp is not None else None,
                str(raw_cat) if raw_cat is not None else None,
                bool(raw_online) if raw_online is not None else None,
            )
    return None, None, None


def build_studio_state_payload(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    *,
    include_catalog: bool = True,
    include_logs: bool = False,
    skip_sections: Collection[str] = (),
    online_by_sub: Mapping[str, bool] | None = None,
    lookups_by_sub: Mapping[str, _DeviceEntityLookup] | None = None,
    system_section_override: Mapping[str, Any] | None = None,
    presence_grid_override: list[dict[str, Any]] | None = None,
    catalog_override: Mapping[str, Any] | None = None,
    survey_subentry_id: str | None = None,
) -> dict[str, Any]:
    """Build the Studio payload: the System part always, plus the Device part when a Device is targeted."""
    all_coords = list(iter_coordinators(hass))
    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    lookups = (
        lookups_by_sub
        if lookups_by_sub is not None
        else (
            {}
            if system_section_override is not None
            else build_device_entity_lookups(hass, all_coords, ent_reg)
        )
    )
    target_sub_id = coordinator.subentry_id if coordinator is not None else ""
    if system_section_override is not None:
        system_part: dict[str, Any] = dict(system_section_override)
        if isinstance(system_part.get("system_devices"), list):
            system_part["system_devices"] = [
                {**d, "is_current": d.get("subentry_id") == target_sub_id}
                for d in system_part["system_devices"]
            ]
    else:
        system_part = build_system_section(
            hass,
            target_sub_id,
            all_coords=all_coords,
            include_logs=include_logs,
            skip_sections=skip_sections,
            online_by_sub=online_by_sub,
            lookups_by_sub=lookups,
            registries=(ar.async_get(hass), dev_reg, ent_reg),
            survey_subentry_id=survey_subentry_id,
        )
    base: dict[str, Any] = {
        "type": "state",
        "subentry_id": target_sub_id,
        "title": coordinator.device_title if coordinator is not None else "",
        "version": INTEGRATION_VERSION,
        "studio_rev": STUDIO_REV,
        "system_config_rev": get_system_config_rev(hass),
        "device_config_rev": (
            coordinator.prefs.device_config_rev if coordinator is not None else 0
        ),
        **system_part,
    }
    if include_catalog:
        base["catalog"] = (
            dict(catalog_override)
            if catalog_override is not None
            else build_entity_catalog(hass, coordinator)
        )
    skip_presence = "area_presence_grid" in skip_sections
    presence_grid: list[dict[str, Any]] | None
    if skip_presence:
        presence_grid = None
    elif presence_grid_override is not None:
        presence_grid = presence_grid_override
    else:
        presence_grid = get_all_areas_presence_summary(hass)
    if coordinator is None:
        latter_entries = hass.config_entries.async_entries(DOMAIN)
        sys_entry_id = latter_entries[0].entry_id if latter_entries else ""
        live_sys: dict[str, Any] = {}
        if presence_grid is not None:
            live_sys["area_presence_grid"] = presence_grid
        out_sys: dict[str, Any] = {
            **base,
            "quick_actions": [],
            "speaker_volume": None,
            "esphome": {"device": {}, "sections": []},
            "links": {
                "entry_id": sys_entry_id,
                "esphome_device_id": "",
                "latter_device_id": "",
            },
            "live": live_sys,
        }
        if "capabilities" not in skip_sections:
            out_sys["capabilities"] = {}
        if "config" not in skip_sections:
            out_sys["config"] = {}
        if "device_prefs" not in skip_sections:
            out_sys["device_prefs"] = []
        if "device_photo_previews" not in skip_sections:
            out_sys["device_photo_previews"] = None
        return out_sys

    esphome_inspector = get_esphome_device_entities(
        hass, coordinator.esphome_device_id, coordinator.device_slug
    )
    skip_previews = "device_photo_previews" in skip_sections
    skip_cfg = "config" in skip_sections
    if skip_previews and skip_cfg:
        device_photo_previews: dict[str, Any] | None = None
        clean_wp_favs: list[str] = []
        clean_ss_ids: list[str] = []
    else:
        device_photo_previews, clean_wp_favs, clean_ss_ids = (
            resolve_device_photo_pools_and_previews(
                hass, coordinator, include_previews=not skip_previews
            )
        )
    latter_idents = coordinator.device_identifiers
    latter_dev = next(
        (
            dev
            for ident in latter_idents
            if (
                dev := dev_reg.async_get_device_by_identifier(
                    ident, coordinator.entry.entry_id
                )
            )
            is not None
        ),
        None,
    )
    sel_grp, sel_ble_cat, sel_online = _extract_selected_device_meta(
        base.get("system_devices"), target_sub_id
    )
    sel_lookup = lookups.get(target_sub_id)

    payload: dict[str, Any] = {
        **base,
        "quick_actions": build_quick_actions_payload(
            hass, coordinator, is_online=sel_online
        ),
        "speaker_volume": build_speaker_volume_payload(hass, coordinator),
        "esphome": esphome_inspector,
        "links": {
            "entry_id": coordinator.entry.entry_id,
            "esphome_device_id": coordinator.esphome_device_id or "",
            "latter_device_id": latter_dev.id if latter_dev is not None else "",
        },
        "live": build_device_live_payload(
            hass,
            coordinator,
            esphome_inspector,
            presence_grid,
            lookup=sel_lookup,
        ),
    }
    if "capabilities" not in skip_sections:
        payload["capabilities"] = build_device_capabilities(coordinator)
    if not skip_cfg:
        payload["config"] = build_device_config_data(
            hass,
            coordinator,
            clean_wp_favs,
            clean_ss_ids,
            dev_reg=dev_reg,
            resolved_device_group=sel_grp,
            resolved_ble_category=sel_ble_cat,
        )
    if "device_prefs" not in skip_sections:
        payload["device_prefs"] = build_device_prefs_payload(coordinator)
    if device_photo_previews is not None:
        payload["device_photo_previews"] = device_photo_previews
    return payload


def _populate_partial_system_slices(
    hass: HomeAssistant,
    out: dict[str, Any],
    requested: set[str],
    all_coords: list[LatterCoordinator],
    target_sub_id: str,
) -> None:
    """Populate System-scoped slices requested by `build_partial_studio_state_payload`."""
    raw_global_cfg = peek_global_config(hass)
    if "discovered_latter_devices" in requested:
        out["discovered_latter_devices"] = build_discovered_latter_devices(hass)
    if "ignored_latter_devices" in requested:
        out["ignored_latter_devices"] = build_discovered_latter_devices(
            hass, only_ignored=True
        )
    if "discovered_ble_devices" in requested:
        out["discovered_ble_devices"] = build_discovered_ble_devices(
            hass, all_coords, raw_global_cfg
        )
    if "ble_area_signatures" in requested:
        out["ble_area_signatures"] = get_area_signatures_summary(hass)
    if "photo_collections" in requested:
        out["photo_collections"] = list_photo_collections(hass)
        out["photo_library_counts"] = photo_library_counts(hass=hass)
        out["wallpaper_token"] = wallpaper_snapshot_token(hass)
    if "photo_library_counts" in requested:
        out["photo_library_counts"] = photo_library_counts(hass=hass)
        out["wallpaper_token"] = wallpaper_snapshot_token(hass)
    if "locale_strings" in requested:
        out["locale_strings"] = resolve_studio_locale_strings(hass)
    if "device_groups" in requested:
        out["device_groups"] = get_device_groups_readonly(hass)
    if "system_config" in requested:
        out["system_config"] = system_settings_view(raw_global_cfg)
    if "issues" in requested:
        out["issues"] = build_issues(hass, all_coords)
    if "system_devices" in requested or "system_controls" in requested:
        skip_heavy = {
            "locale_strings",
            "discovered_latter_devices",
            "ignored_latter_devices",
            "discovered_ble_devices",
            "ble_area_signatures",
            "photo_collections",
            "device_groups",
            "system_config",
        }
        if "system_controls" not in requested:
            skip_heavy.add("system_controls")
        sys_built = build_system_section(
            hass,
            target_sub_id,
            all_coords=all_coords,
            include_logs=False,
            skip_sections=skip_heavy,
            survey_subentry_id="",
        )
        if "system_devices" in requested:
            out["system_devices"] = sys_built["system_devices"]
        if "system_controls" in requested:
            out["system_controls"] = sys_built["system_controls"]


def build_partial_studio_state_payload(
    hass: HomeAssistant,
    coordinator: LatterCoordinator | None,
    sections: Collection[str],
    *,
    all_coords: list[LatterCoordinator] | None = None,
    include_logs: bool = False,
    include_catalog: bool = False,
    audit_site_id: str | None = None,
) -> dict[str, Any]:
    """Build a lightweight partial `get_state` response containing only requested top-level slices."""
    requested = {str(s).strip() for s in sections if str(s or "").strip()}
    target_sub_id = coordinator.subentry_id if coordinator is not None else ""
    out: dict[str, Any] = {
        "type": "state",
        "studio_rev": STUDIO_REV,
        "subentry_id": target_sub_id,
        "system_config_rev": get_system_config_rev(hass),
        "device_config_rev": (
            coordinator.prefs.device_config_rev if coordinator is not None else 0
        ),
        "partial_sections": True,
    }
    if include_logs or "system_log" in requested or "internal_logs" in requested:
        out["internal_logs"] = get_combined_system_and_studio_logs(
            hass, site_id=audit_site_id
        )

    needs_coords = bool(
        requested
        & {
            "discovered_ble_devices",
            "issues",
            "system_devices",
            "system_controls",
        }
    )
    coords = (
        (
            list(all_coords)
            if all_coords is not None
            else list(iter_coordinators(hass))
        )
        if needs_coords
        else []
    )
    _populate_partial_system_slices(hass, out, requested, coords, target_sub_id)
    if "device_photo_previews" in requested:
        if coordinator is None:
            out["device_photo_previews"] = None
        else:
            previews, _favs, _ss = resolve_device_photo_pools_and_previews(
                hass, coordinator, include_previews=True
            )
            out["device_photo_previews"] = previews
    if include_catalog or "catalog" in requested:
        out["catalog"] = build_entity_catalog(hass, coordinator)
    if "area_presence_grid" in requested:
        out["live"] = {"area_presence_grid": get_all_areas_presence_summary(hass)}
    return out


# ---------------------------------------------------------------------------
# System Command Handlers (`save_system_config`, `check_system_updates`, `clear_internal_logs`)
# ---------------------------------------------------------------------------


async def _cmd_save_system_config(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    updates: dict[str, Any] = dict(clean_system_settings(dict(body.get("config") or {})))
    changed_keys: set[str] = set()
    async with get_system_config_lock(hass):
        check_expected_system_rev_locked(hass, body)
        live_cfg = get_global_config(hass)
        eff_cams_raw = (
            updates[CONF_CAMERA_ENTITIES]
            if CONF_CAMERA_ENTITIES in updates
            else live_cfg.get(CONF_CAMERA_ENTITIES)
        )
        valid_cams = set(eff_cams_raw) if isinstance(eff_cams_raw, list) else set()
        if CONF_CAMERA_CONFIGS in updates and isinstance(
            updates[CONF_CAMERA_CONFIGS], Mapping
        ):
            updates[CONF_CAMERA_CONFIGS] = {
                cid: cfg
                for cid, cfg in updates[CONF_CAMERA_CONFIGS].items()
                if cid in valid_cams
            }
        elif CONF_CAMERA_ENTITIES in updates:
            raw_cfgs = live_cfg.get(CONF_CAMERA_CONFIGS)
            if isinstance(raw_cfgs, Mapping):
                pruned_cfgs = {
                    cid: cfg for cid, cfg in raw_cfgs.items() if cid in valid_cams
                }
                if pruned_cfgs != dict(raw_cfgs):
                    updates[CONF_CAMERA_CONFIGS] = pruned_cfgs
        changed = {k: v for k, v in updates.items() if live_cfg.get(k) != v}
        if changed:
            _, changed_keys = await async_save_global_config(hass, changed)
    if changed_keys:
        if "camera_entities" in changed_keys:
            dd = get_domain_data(hass)
            revoke_all = getattr(dd.camera_hub, "async_revoke_all_streams", None)
            if callable(revoke_all):
                await revoke_all()
            for site in list(dd.sites.values()):
                call_hub = getattr(site, "call_hub", None)
                shutdown_calls = getattr(call_hub, "async_shutdown", None)
                if callable(shutdown_calls):
                    await shutdown_calls()
        await async_broadcast_global_config(hass, changed_keys)
        log_studio_event(hass, "INFO", "studio", "Saved System settings")


async def _cmd_check_system_updates(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    _body: dict[str, Any],
    _global_cfg: dict[str, Any],
    extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    coords = [c for c in iter_coordinators(hass) if not c.is_ble_tag]
    update_ids = {
        c.subentry_id: [
            e.entity_id for e in device_entities(hass, c.esphome_device_id, domain="update")
        ]
        for c in coords
    }
    all_ids = [eid for ids in update_ids.values() for eid in ids]
    if all_ids:
        try:
            async with asyncio.timeout(_UPDATE_ENTITY_TIMEOUT_S):
                await hass.services.async_call(
                    "homeassistant", "update_entity", {"entity_id": all_ids}, blocking=True
                )
        except TimeoutError:
            raise StudioCommandError(
                "timeout", "The firmware check took longer than 30 seconds; try again"
            ) from None
    extra["update_check"] = {
        "checked": sum(1 for ids in update_ids.values() if ids),
        "available": sum(
            1
            for ids in update_ids.values()
            if any((st := hass.states.get(eid)) is not None and st.state == "on" for eid in ids)
        ),
    }


async def _cmd_clear_internal_logs(
    hass: HomeAssistant,
    _coordinator: LatterCoordinator | None,
    _body: dict[str, Any],
    _global_cfg: dict[str, Any],
    _extra: dict[str, Any],
    _actor: ActorContext = DEFAULT_STUDIO_ACTOR,
) -> None:
    get_domain_data(hass).internal_logs.clear()
    log_studio_event(hass, "INFO", "studio", "Cleared internal diagnostic log")
    notify_studio_subscribers(hass)


SYSTEM_DOMAIN_COMMAND_SCHEMAS: dict[str, vol.Schema] = {
    "save_system_config": _schema({
        vol.Optional("config"): dict,
        vol.Optional("expected_config_rev"): vol.Any(_non_bool_int, None),
    }),
    "check_system_updates": _schema({}),
    "clear_internal_logs": _schema({}),
}

SYSTEM_DOMAIN_COMMAND_HANDLERS: dict[str, CommandHandler] = {
    "save_system_config": _cmd_save_system_config,
    "check_system_updates": _cmd_check_system_updates,
    "clear_internal_logs": _cmd_clear_internal_logs,
}

__all__ = [
    "SYSTEM_DOMAIN_COMMAND_HANDLERS",
    "SYSTEM_DOMAIN_COMMAND_SCHEMAS",
    "_cmd_check_system_updates",
    "_cmd_clear_internal_logs",
    "_cmd_save_system_config",
    "build_base_entity_catalog",
    "build_entity_catalog",
    "build_issues",
    "build_partial_studio_state_payload",
    "build_studio_state_payload",
    "build_system_section",
    "tailor_catalog_for_coordinator",
]
