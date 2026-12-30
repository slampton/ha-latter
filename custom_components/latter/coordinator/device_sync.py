"""Home Assistant Device/Entity Registry synchronization and capability entity reconciliation."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Final

from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
)

from ..areas.sync import sync_esphome_device_area
from ..const import (
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_MA_PLAYER_ENTITY,
    DOMAIN,
    normalize_device_slug,
)
from ..hub_registry import iter_coordinators
from ..identity import esphome_service, get_bound_esphome_device
from ..media.playback import (
    bind_coordinator_speaker_listener,
    enforce_local_speaker_if_remote_idle,
)
from ..presence.ble_registry import (
    get_ble_proxy_area_ids,
    get_ble_signature_area_ids,
)
from ..repairs import async_audit_coordinator_health

if TYPE_CHECKING:
    from .core import LatterCoordinator

_LOGGER = logging.getLogger(__name__)

CAPABILITY_GATED_ENTITIES: Final[tuple[tuple[str, str, str], ...]] = (
    ("select", "pickup_to_wake", "imu"),
    ("switch", "ble_auto_switch", "portable_ble"),
    ("switch", "voice_follows_me", "portable"),
)


def find_latter_device_entry(coord: LatterCoordinator) -> dr.DeviceEntry | None:
    """Locate the child Latter Device Registry entry associated with `coord`."""
    dev_reg = dr.async_get(coord.hass)
    idents = coord.device_identifiers
    esp_id = coord.esphome_device_id
    for dev in dr.async_entries_for_config_entry(dev_reg, coord.entry.entry_id):
        if (DOMAIN, "system") in dev.identifiers:
            continue
        if (dev.identifiers & idents) or (esp_id and dev.via_device_id == esp_id):
            return dev
    return None


def resolve_live_esphome_device_name(coord: LatterCoordinator) -> str | None:
    """Return the bound ESPHome Device's live display name, or `None` when unavailable."""
    if coord.is_ble_tag or not coord.esphome_device_id:
        return None
    esp_dev = get_bound_esphome_device(coord.hass, coord.esphome_device_id)
    if esp_dev is None:
        return None
    live_name = str(esp_dev.name_by_user or esp_dev.name or "").strip()
    return live_name or None


def sync_ha_device_name(coord: LatterCoordinator) -> bool:
    """Mirror the bound ESPHome Device's live name onto the subentry and child Latter Device."""
    live_name = resolve_live_esphome_device_name(coord)
    if not live_name:
        return False
    coord.invalidate_bound_entity_cache()
    heal_renamed_local_speaker(coord)
    live_sub = coord.live_subentry()
    title_changed = False
    if live_sub.title != live_name:
        coord.prefs.applied_options_snapshot = {
            "title": live_name,
            "data": dict(live_sub.data),
        }
        coord.hass.config_entries.async_update_subentry(
            coord.entry, live_sub, title=live_name
        )
        coord.live_subentry()
        title_changed = True

    changed = title_changed
    latter_dev = find_latter_device_entry(coord)
    if latter_dev is not None and latter_dev.name != live_name:
        dr.async_get(coord.hass).async_update_device(
            latter_dev.id, name=live_name
        )
        changed = True
    if changed:
        coord.domain_cache.clear("active_media")
        for other in iter_coordinators(coord.hass):
            other.domain_cache.clear("area_telemetry")
            other.async_notify_listeners()
    return changed


def heal_renamed_local_speaker(coord: LatterCoordinator) -> bool:
    """Heal stale built-in speaker refs when the bound ESPHome node was renamed before/offline."""
    if coord.is_ble_tag:
        return False
    local_spk = coord.local_speaker
    if not local_spk:
        return False
    prior_slugs = {
        slug
        for slug in (
            coord.device_slug,
            normalize_device_slug(str(coord.live_subentry().title or "")),
        )
        if slug
    }
    old_local_candidates = {
        f"media_player.{slug}{sfx}"
        for slug in prior_slugs
        for sfx in ("", "_music", "_media_player")
    }
    old_local_candidates.discard(local_spk)
    if not old_local_candidates:
        return False

    ent_reg = er.async_get(coord.hass)

    def _is_stale_local(entity_id: str) -> bool:
        return (
            bool(entity_id)
            and entity_id in old_local_candidates
            and coord.hass.states.get(entity_id) is None
            and ent_reg.async_get(entity_id) is None
        )

    healed = False
    raw_def_spk = str(coord.get_opt(CONF_DEFAULT_SPEAKER) or "").strip()
    if _is_stale_local(raw_def_spk):
        _LOGGER.info(
            "Healed renamed built-in default_speaker for '%s': %s -> %s",
            coord.device_slug,
            raw_def_spk,
            local_spk,
        )
        coord.prefs.schedule_device_config_mutation(
            {CONF_DEFAULT_SPEAKER: local_spk},
            task_name=f"latter_heal_speaker_{coord.subentry_id}",
            bump_prefs_seq=False,
            mark_applied=True,
            on_applied=coord.media.refresh_configured_default_speaker,
        )
        healed = True

    runtime_changed = False
    if _is_stale_local(coord.media.active_speaker):
        coord.media.apply_active_speaker_change(
            local_spk,
            update_last_speaker=False,
            clear_transfer_hold=False,
            reset_lyrics=False,
            persist=False,
        )
        runtime_changed = True
    if _is_stale_local(coord.media.last_speaker):
        coord.media.last_speaker = local_spk
        runtime_changed = True
    if runtime_changed:
        coord.domain_cache.clear("active_media")
        coord.schedule_persist_runtime_state()
        healed = True
    return healed


def migrate_renamed_speaker_refs(
    coord: LatterCoordinator,
    old_entity_id: str,
    new_entity_id: str,
) -> tuple[bool, bool]:
    """Migrate Device default/MA/active/last speaker references; return `(changed, scheduled_cfg)`."""
    changed = False
    scheduled_cfg = False
    cfg_updates: dict[str, Any] = {}
    if str(coord.get_opt(CONF_DEFAULT_SPEAKER) or "").strip() == old_entity_id:
        cfg_updates[CONF_DEFAULT_SPEAKER] = new_entity_id
    if str(coord.get_opt(CONF_MA_PLAYER_ENTITY) or "").strip() == old_entity_id:
        cfg_updates[CONF_MA_PLAYER_ENTITY] = new_entity_id

    if cfg_updates:

        def _after_cfg_migration() -> None:
            if CONF_DEFAULT_SPEAKER in cfg_updates:
                coord.media.refresh_configured_default_speaker()
            coord.invalidate_bound_entity_cache()
            coord.domain_cache.clear("active_media")
            bind_coordinator_speaker_listener(coord)
            async_audit_coordinator_health(coord.hass, coord)
            coord.async_notify_listeners()

        coord.prefs.schedule_device_config_mutation(
            cfg_updates,
            task_name=f"latter_migrate_speaker_{coord.subentry_id}",
            bump_prefs_seq=False,
            mark_applied=True,
            on_applied=_after_cfg_migration,
        )
        changed = True
        scheduled_cfg = True

    runtime_changed = False
    if coord.media.active_speaker == old_entity_id:
        coord.media.apply_active_speaker_change(
            new_entity_id,
            update_last_speaker=False,
            clear_transfer_hold=False,
            reset_lyrics=False,
            persist=False,
        )
        runtime_changed = True
    if coord.media.last_speaker == old_entity_id:
        coord.media.last_speaker = new_entity_id
        runtime_changed = True
    if runtime_changed:
        coord.schedule_persist_runtime_state()
        changed = True
    return changed, scheduled_cfg


def on_ha_entity_renamed(
    coord: LatterCoordinator,
    old_entity_id: str,
    new_entity_id: str,
    entity_device_id: str | None = None,
) -> bool:
    """Migrate Device speaker/MA references and rebind listeners when an HA entity is renamed."""
    if (
        coord.is_ble_tag
        or not old_entity_id
        or not new_entity_id
        or old_entity_id == new_entity_id
    ):
        return False
    changed, _scheduled_cfg = migrate_renamed_speaker_refs(
        coord, old_entity_id, new_entity_id
    )
    is_own_device = bool(
        entity_device_id
        and coord.esphome_device_id
        and entity_device_id == coord.esphome_device_id
    )
    if changed or is_own_device:
        coord.invalidate_bound_entity_cache()
        coord.domain_cache.clear("active_media")
        bind_coordinator_speaker_listener(coord)
        async_audit_coordinator_health(coord.hass, coord)
        coord.async_notify_listeners()
    return changed or is_own_device


def sync_ha_device_areas(coord: LatterCoordinator) -> None:
    """Mirror the authoritative Area across bound ESPHome and child Latter Devices."""
    if coord.is_ble_tag:
        return
    esp_id = coord.esphome_device_id
    esp_dev = get_bound_esphome_device(coord.hass, esp_id)
    esp_area = str(esp_dev.area_id or "").strip() if esp_dev else ""
    latter_dev = find_latter_device_entry(coord)
    latter_area = str(latter_dev.area_id or "").strip() if latter_dev else ""
    if esp_id:
        if not coord.presence.native_ble_tracking_enabled:
            target = (
                str(coord.get_opt(CONF_DEFAULT_AREA) or "").strip() or esp_area
            )
            if target:
                sync_esphome_device_area(
                    coord.hass, esp_id, target, require_ble_proxy_area=False
                )
                esp_area = latter_area = target
        elif esp_area and latter_dev is not None and latter_area != esp_area:
            sync_esphome_device_area(
                coord.hass, esp_id, esp_area, require_ble_proxy_area=False
            )
            latter_area = esp_area
    coord.presence.last_esp_area = esp_area
    coord.presence.last_latter_area = latter_area


def on_ha_device_area_updated(
    coord: LatterCoordinator,
    updated_device_id: str,
    new_area_id: str,
) -> None:
    """React live when an administrator reassigns the ESPHome or Latter Device Area in HA."""
    if coord.is_ble_tag:
        return
    clean_area = str(new_area_id or "").strip()
    pres = coord.presence
    expected_prev = (
        pres.last_esp_area
        if updated_device_id == coord.esphome_device_id
        else pres.last_latter_area
    )
    if clean_area == expected_prev:
        return
    pres.last_esp_area = clean_area
    pres.last_latter_area = clean_area
    if coord.esphome_device_id:
        sync_esphome_device_area(
            coord.hass,
            coord.esphome_device_id,
            clean_area,
            require_ble_proxy_area=False,
            allow_clear=True,
        )
    if not pres.native_ble_tracking_enabled:
        cur_conf = str(coord.get_opt(CONF_DEFAULT_AREA) or "").strip()
        if clean_area != cur_conf:
            coord.prefs.schedule_device_config_mutation(
                {CONF_DEFAULT_AREA: clean_area},
                task_name=f"latter_sync_area_{coord.subentry_id}",
                bump_prefs_seq=False,
                mark_applied=True,
            )
        pres.configured_default_area = clean_area
        if clean_area:
            pres.set_active_area(clean_area, sync_device_registry=False)
        else:
            pres.clear_active_area()
        return
    ble_tracker = pres.ble_tracker
    has_ble_lock = bool(ble_tracker and ble_tracker.current_area_id)
    explicit_default = str(coord.get_opt(CONF_DEFAULT_AREA) or "").strip()
    if not has_ble_lock and not explicit_default:
        if clean_area:
            pres.set_active_area(clean_area, sync_device_registry=False)
        else:
            pres.clear_active_area()
    else:
        coord.async_notify_listeners()


def init_startup_speaker_and_area(coord: LatterCoordinator) -> None:
    """Reconcile initial active speaker and static/roaming Area state during `async_setup()`."""
    heal_renamed_local_speaker(coord)
    coord.media.refresh_configured_default_speaker()
    local_spk = coord.local_speaker
    if not (
        local_spk
        or esphome_service(
            coord.hass, coord.esphome_device_id, "latter_set_slots"
        )
    ):
        coord.media.apply_active_speaker_change(
            "", update_last_speaker=False, persist=False
        )
        coord.media.last_speaker = ""
    else:
        if not coord.media.active_speaker:
            coord.media.apply_active_speaker_change(
                coord.media.configured_default_speaker,
                update_last_speaker=False,
                persist=False,
            )
        enforce_local_speaker_if_remote_idle(coord, "ha_startup")
        if not coord.media.last_speaker:
            coord.media.last_speaker = coord.media.active_speaker

    pres = coord.presence
    prev_stored_active = pres.active_area_id
    esp_dev = get_bound_esphome_device(coord.hass, coord.esphome_device_id)
    esp_area = str(esp_dev.area_id or "").strip() if esp_dev else ""
    conf_area = str(coord.get_opt(CONF_DEFAULT_AREA) or "").strip()
    if not coord.is_ble_tag and not pres.native_ble_tracking_enabled:
        static_area = esp_area or conf_area
        pres.active_area_id = static_area or None
        if static_area != conf_area:
            coord.prefs.update_device_config(
                {**coord.device_data, CONF_DEFAULT_AREA: static_area},
                bump_prefs_seq=False,
                mark_applied=True,
            )
        pres.configured_default_area = static_area
        pres.configured_ble_tracking = False
        if static_area and coord.esphome_device_id:
            sync_esphome_device_area(
                coord.hass,
                coord.esphome_device_id,
                static_area,
                require_ble_proxy_area=False,
            )
    else:
        proxy_areas = get_ble_proxy_area_ids(
            coord.hass
        ) | get_ble_signature_area_ids(coord.hass)
        if (
            not conf_area
            and pres.active_area_id
            and proxy_areas
            and pres.active_area_id not in proxy_areas
        ):
            pres.active_area_id = None
        if not pres.active_area_id:
            pres.active_area_id = (conf_area or esp_area) or None
        pres.configured_default_area = conf_area
        pres.configured_ble_tracking = pres.native_ble_tracking_enabled
    if pres.active_area_id != prev_stored_active:
        coord.schedule_persist_runtime_state()


def capability_fingerprint(
    coord: LatterCoordinator,
) -> tuple[bool, bool, bool, bool]:
    """Return the canonical hardware capability tuple for change detection."""
    return (
        coord.has_imu,
        coord.has_battery,
        coord.has_ble_beacon,
        coord.is_roaming_device,
    )


def supports_entity_capability(coord: LatterCoordinator, cap: str) -> bool:
    """Return True when `coord`'s reported hardware capabilities support entity class `cap`."""
    if cap == "imu":
        return coord.has_imu
    if cap == "portable_ble":
        return coord.has_ble_beacon and coord.is_roaming_device
    if cap == "portable":
        return coord.is_roaming_device
    return True


def reconcile_capability_entities(coord: LatterCoordinator) -> list[str]:
    """Prune stale capability-gated Latter entities once `device_hello` reports real capabilities."""
    if coord.is_ble_tag or not coord.hardware_manifest:
        return []
    ent_reg = er.async_get(coord.hass)
    pruned: list[str] = []
    for domain, suffix, cap in CAPABILITY_GATED_ENTITIES:
        if supports_entity_capability(coord, cap):
            continue
        eid = ent_reg.async_get_entity_id(
            domain, DOMAIN, f"{coord.subentry_id}_{suffix}"
        )
        if eid is not None:
            ent_reg.async_remove(eid)
            pruned.append(eid)
    return pruned
