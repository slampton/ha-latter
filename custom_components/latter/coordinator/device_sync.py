"""Home Assistant Device/Entity Registry synchronization and capability entity reconciliation."""

from __future__ import annotations

from collections.abc import Callable, Mapping
import logging
from typing import TYPE_CHECKING, Any, Final

from homeassistant.config_entries import ConfigSubentry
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
from ..identity import get_bound_esphome_device
from ..media.playback import bind_coordinator_speaker_listener
from ..repairs import async_audit_coordinator_health

if TYPE_CHECKING:
    from .core import LatterCoordinator

_LOGGER = logging.getLogger(__name__)

CAPABILITY_GATED_ENTITIES: Final[tuple[tuple[str, str, str], ...]] = (
    ("sensor", "timer_ends", "display"),
    ("binary_sensor", "timer_active", "display"),
    ("binary_sensor", "alarm_ringing", "display"),
    ("light", "screen", "display"),
    ("button", "dismiss_alert", "display"),
    ("select", "glass_style", "display"),
    ("select", "screensaver_mode", "display"),
    ("select", "screensaver_style", "display"),
    ("select", "screensaver_clock_face", "display"),
    ("select", "screensaver_camera_layout", "display"),
    ("select", "auto_brightness_mode", "display"),
    ("select", "color_profile", "display"),
    ("select", "start_screen", "display"),
    ("select", "bedtime_display", "display"),
    ("select", "music_auto_open", "display"),
    ("select", "clock_face", "display"),
    ("select", "tap_to_wake", "touch"),
    ("select", "pickup_to_wake", "display_imu"),
    ("switch", "bedtime_mode", "display"),
    ("switch", "screensaver", "display"),
    ("switch", "home_screen", "display"),
    ("switch", "wake_screen_on_assist", "display_mic"),
    ("switch", "ble_auto_switch", "portable_ble"),
    ("switch", "voice_follows_me", "portable_mic"),
    ("switch", "media_handoff", "speaker"),
    ("number", "bedtime_brightness", "display"),
    ("select", "wake_word_mode", "mic"),
    ("button", "find_my_device", "speaker"),
    ("number", "alert_volume", "speaker"),
    ("switch", "do_not_disturb", "display_or_speaker"),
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


def finalize_ha_device_name_sync(
    coord: LatterCoordinator,
    live_name: str,
    *,
    title_changed: bool,
) -> bool:
    """Mirror `live_name` onto the child Latter Device and invalidate cached payloads on change."""
    changed = title_changed
    latter_dev = find_latter_device_entry(coord)
    if latter_dev is not None and latter_dev.name != live_name:
        dr.async_get(coord.hass).async_update_device(latter_dev.id, name=live_name)
        changed = True
    if changed:
        coord.cached_media_payload = None
        for other in iter_coordinators(coord.hass):
            other.cached_area_payload = None
            other.async_notify_listeners()
    return changed


def _persist_device_config_fields(
    coord: LatterCoordinator,
    updates: Mapping[str, Any],
    *,
    task_name: str,
    bump_prefs_seq: bool = False,
    mark_applied: bool = True,
    on_applied: Callable[[], None] | None = None,
) -> None:
    """Persist subentry fields immediately when unlocked, or serialize behind `config_lock`."""
    lock = getattr(coord, "config_lock", None)
    if lock is not None and lock.locked():
        patch = dict(updates)

        async def _deferred() -> None:
            await coord.async_mutate_device_config(
                lambda cur: {**cur, **patch},
                bump_prefs_seq=bump_prefs_seq,
                mark_applied=mark_applied,
            )
            if on_applied is not None:
                on_applied()

        coord.create_background_task(_deferred(), task_name)
        return
    coord.update_device_config(
        {**coord.device_data, **updates},
        bump_prefs_seq=bump_prefs_seq,
        mark_applied=mark_applied,
    )
    if on_applied is not None:
        on_applied()


def heal_renamed_local_speaker(
    coord: LatterCoordinator,
    *,
    live_subentry: Callable[[], ConfigSubentry],
    refresh_default_speaker: Callable[[], None],
) -> bool:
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
            normalize_device_slug(str(live_subentry().title or "")),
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
        _persist_device_config_fields(
            coord,
            {CONF_DEFAULT_SPEAKER: local_spk},
            task_name=f"latter_heal_speaker_{coord.subentry_id}",
            bump_prefs_seq=False,
            mark_applied=True,
            on_applied=refresh_default_speaker,
        )
        healed = True

    runtime_changed = False
    if _is_stale_local(coord.active_speaker):
        coord.apply_active_speaker_change(
            local_spk,
            update_last_speaker=False,
            clear_transfer_hold=False,
            reset_lyrics=False,
            persist=False,
        )
        runtime_changed = True
    if _is_stale_local(coord.last_speaker):
        coord.last_speaker = local_spk
        runtime_changed = True
    if runtime_changed:
        coord.cached_media_payload = None
        coord.schedule_persist_runtime_state()
        healed = True
    return healed


def migrate_renamed_speaker_refs(
    coord: LatterCoordinator,
    old_entity_id: str,
    new_entity_id: str,
    *,
    refresh_default_speaker: Callable[[], None],
) -> bool:
    """Migrate Device default/MA/active/last speaker references after an HA entity rename."""
    changed = False
    cfg_updates: dict[str, Any] = {}
    if str(coord.get_opt(CONF_DEFAULT_SPEAKER) or "").strip() == old_entity_id:
        cfg_updates[CONF_DEFAULT_SPEAKER] = new_entity_id
    if str(coord.get_opt(CONF_MA_PLAYER_ENTITY) or "").strip() == old_entity_id:
        cfg_updates[CONF_MA_PLAYER_ENTITY] = new_entity_id
    if cfg_updates:
        _persist_device_config_fields(
            coord,
            cfg_updates,
            task_name=f"latter_migrate_speaker_{coord.subentry_id}",
            bump_prefs_seq=False,
            mark_applied=True,
            on_applied=(
                refresh_default_speaker
                if CONF_DEFAULT_SPEAKER in cfg_updates
                else None
            ),
        )
        changed = True

    runtime_changed = False
    if coord.active_speaker == old_entity_id:
        coord.apply_active_speaker_change(
            new_entity_id,
            update_last_speaker=False,
            clear_transfer_hold=False,
            reset_lyrics=False,
            persist=False,
        )
        runtime_changed = True
    if coord.last_speaker == old_entity_id:
        coord.last_speaker = new_entity_id
        runtime_changed = True
    if runtime_changed:
        coord.schedule_persist_runtime_state()
        changed = True
    return changed


def on_ha_entity_renamed(
    coord: LatterCoordinator,
    old_entity_id: str,
    new_entity_id: str,
    entity_device_id: str | None,
    *,
    refresh_default_speaker: Callable[[], None],
) -> bool:
    """Migrate Device speaker/MA references and rebind listeners when an HA entity is renamed."""
    if (
        coord.is_ble_tag
        or not old_entity_id
        or not new_entity_id
        or old_entity_id == new_entity_id
    ):
        return False
    changed = migrate_renamed_speaker_refs(
        coord,
        old_entity_id,
        new_entity_id,
        refresh_default_speaker=refresh_default_speaker,
    )
    is_own_device = bool(
        entity_device_id
        and coord.esphome_device_id
        and entity_device_id == coord.esphome_device_id
    )
    if changed or is_own_device:
        coord.invalidate_bound_entity_cache()
        coord.cached_media_payload = None
        bind_coordinator_speaker_listener(coord)
        try:
            async_audit_coordinator_health(coord.hass, coord)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Repairs audit after rename skipped: %s", err)
        coord.async_notify_listeners()
    return changed or is_own_device


def sync_ha_device_areas(coord: LatterCoordinator) -> tuple[str, str] | None:
    """Mirror the authoritative Area across bound ESPHome and child Latter Devices; return `(esp, latter)`."""
    if coord.is_ble_tag:
        return None
    esp_id = coord.esphome_device_id
    esp_dev = get_bound_esphome_device(coord.hass, esp_id)
    esp_area = str(esp_dev.area_id or "").strip() if esp_dev else ""
    latter_dev = find_latter_device_entry(coord)
    latter_area = str(latter_dev.area_id or "").strip() if latter_dev else ""
    if esp_id:
        if not coord.native_ble_tracking_enabled:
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
    return esp_area, latter_area


def on_ha_device_area_updated(
    coord: LatterCoordinator,
    updated_device_id: str,
    new_area_id: str,
    *,
    last_esp_area: str,
    last_latter_area: str,
    set_last_areas: Callable[[str, str], None],
    set_configured_default_area: Callable[[str], None],
    clear_active_area: Callable[[], None],
) -> None:
    """React live when an administrator reassigns the ESPHome or Latter Device Area in HA."""
    if coord.is_ble_tag:
        return
    clean_area = str(new_area_id or "").strip()
    expected_prev = (
        last_esp_area
        if updated_device_id == coord.esphome_device_id
        else last_latter_area
    )
    if clean_area == expected_prev:
        return
    set_last_areas(clean_area, clean_area)
    if coord.esphome_device_id:
        sync_esphome_device_area(
            coord.hass,
            coord.esphome_device_id,
            clean_area,
            require_ble_proxy_area=False,
            allow_clear=True,
        )
    if not coord.native_ble_tracking_enabled:
        cur_conf = str(coord.get_opt(CONF_DEFAULT_AREA) or "").strip()
        if clean_area != cur_conf:
            _persist_device_config_fields(
                coord,
                {CONF_DEFAULT_AREA: clean_area},
                task_name=f"latter_sync_area_{coord.subentry_id}",
                bump_prefs_seq=False,
                mark_applied=True,
            )
        set_configured_default_area(clean_area)
        if clean_area:
            coord.async_set_active_area(clean_area, sync_device_registry=False)
        else:
            clear_active_area()
        return
    ble_tracker = coord.ble_tracker
    has_ble_lock = bool(ble_tracker and ble_tracker.current_area_id)
    explicit_default = str(coord.get_opt(CONF_DEFAULT_AREA) or "").strip()
    if not has_ble_lock and not explicit_default:
        if clean_area:
            coord.async_set_active_area(clean_area, sync_device_registry=False)
        else:
            clear_active_area()
    else:
        coord.async_notify_listeners()


def capability_fingerprint(
    coord: LatterCoordinator,
) -> tuple[bool, bool, bool, bool, bool, bool, bool, bool]:
    """Return the canonical hardware capability tuple for change detection."""
    return (
        coord.has_display,
        coord.has_touch,
        coord.has_mic,
        coord.has_speaker,
        coord.has_imu,
        coord.has_battery,
        coord.has_ble_beacon,
        coord.is_roaming_device,
    )


def supports_entity_capability(coord: LatterCoordinator, cap: str) -> bool:
    """Return True when `coord`'s reported hardware capabilities support entity class `cap`."""
    if cap == "display":
        return coord.has_display
    if cap == "touch":
        return coord.has_display and coord.has_touch
    if cap == "display_imu":
        return coord.has_display and coord.has_imu
    if cap == "display_mic":
        return coord.has_display and coord.has_mic
    if cap == "mic":
        return coord.has_mic
    if cap == "speaker":
        return coord.has_speaker
    if cap == "display_or_speaker":
        return coord.has_display or coord.has_speaker
    if cap == "portable_ble":
        return coord.has_ble_beacon and coord.is_roaming_device
    if cap == "portable_mic":
        return coord.has_mic and coord.is_roaming_device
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
