"""Home Assistant Repairs registry audit and repair fix flows for Latter."""

from __future__ import annotations

from typing import Any, Protocol

from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow
from homeassistant.components.repairs.models import RepairsFlowResult
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, issue_registry as ir, selector
import probatio as vol

from .const import (
    CONF_ALARM_ENTITIES,
    CONF_DEFAULT_SPEAKER,
    CONF_MA_PLAYER_ENTITY,
    CONF_WEATHER_ENTITY,
    DOMAIN,
)
from .hub_registry import (
    get_latter_system,
    iter_coordinators,
    peek_domain_data,
    peek_global_config,
)
from .media.linking import (
    async_set_ma_player_link,
    compatible_ma_player_entries,
    suggest_ma_player_for,
)
from .presence.ble_registry import (
    get_ble_proxy_area_ids,
    get_ble_signature_area_ids,
)
from .repairs_keys import (
    ble_no_proxies_issue_id,
    device_issue_ids,
    link_ma_player_issue_id,
    missing_mapped_entity_issue_id,
)


class _BleTrackerLike(Protocol):
    @property
    def packets_seen(self) -> int: ...


class _PresenceHealthLike(Protocol):
    @property
    def ble_tracker(self) -> _BleTrackerLike | None: ...

    @property
    def ble_scanner_offsets(self) -> dict[str, float]: ...

    @property
    def ble_area_signatures(self) -> dict[str, dict[str, Any]]: ...

    @property
    def native_ble_tracking_enabled(self) -> bool: ...


class CoordinatorHealthTarget(Protocol):
    """Structural interface audited by `async_audit_coordinator_health` (avoids `coordinator` cycle)."""

    entry: ConfigEntry[Any]
    subentry_id: str

    @property
    def device_slug(self) -> str: ...

    @property
    def presence(self) -> _PresenceHealthLike: ...

    @property
    def is_roaming_device(self) -> bool: ...

    def get_opt(self, key: str, default: Any = None) -> Any: ...


def _entity_exists_in_ha(hass: HomeAssistant, entity_id: str) -> bool:
    """Return True if an entity exists in either the state machine or the Entity Registry."""
    if not entity_id:
        return True
    if hass.states.get(entity_id) is not None:
        return True
    ent_reg = er.async_get(hass)
    return ent_reg.async_get(entity_id) is not None


_SYSTEM_MISSING_ENTITY_ISSUE_ID = missing_mapped_entity_issue_id("system")


def _resolve_active_entry_id(
    hass: HomeAssistant, entry_override: ConfigEntry[Any] | None = None
) -> str | None:
    if entry_override is not None:
        eid = getattr(entry_override, "entry_id", None)
        if isinstance(eid, str) and eid:
            return eid
    entries_fn = getattr(getattr(hass, "config_entries", None), "async_entries", None)
    if callable(entries_fn):
        for entry in entries_fn(DOMAIN):
            eid = getattr(entry, "entry_id", None)
            if isinstance(eid, str) and eid:
                return eid
    return None


@callback
def async_audit_system_health(hass: HomeAssistant) -> list[dict[str, str]]:
    """Audit System-scoped mapped entities (`weather_entity`, `alarm_entities`) independently of Device subentries."""
    global_cfg = peek_global_config(hass)
    warnings: list[dict[str, str]] = []
    repair_labels: list[str] = []

    weather_ent = str(global_cfg.get(CONF_WEATHER_ENTITY) or "").strip()
    if weather_ent and not _entity_exists_in_ha(hass, weather_ent):
        repair_labels.append(f"Weather Provider ({weather_ent})")
        warnings.append(
            {
                "code": "missing_entity",
                "message": f"Weather Provider entity '{weather_ent}' no longer exists in Home Assistant.",
            }
        )

    raw_alarms = global_cfg.get(CONF_ALARM_ENTITIES)
    if isinstance(raw_alarms, (list, tuple)):
        for raw_alarm in raw_alarms:
            ent_id = str(raw_alarm or "").strip()
            if ent_id and not _entity_exists_in_ha(hass, ent_id):
                repair_labels.append(f"Home Security Alarm ({ent_id})")
                warnings.append(
                    {
                        "code": "missing_entity",
                        "message": f"Home Security Alarm entity '{ent_id}' no longer exists in Home Assistant.",
                    }
                )

    if repair_labels:
        ir.async_create_issue(
            hass,
            DOMAIN,
            _SYSTEM_MISSING_ENTITY_ISSUE_ID,
            config_entry_id=_resolve_active_entry_id(hass),
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key="missing_mapped_entity",
            translation_placeholders={
                "device_slug": "system",
                "missing_list": ", ".join(repair_labels),
            },
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, _SYSTEM_MISSING_ENTITY_ISSUE_ID)
    return warnings


@callback
def async_audit_coordinator_health(
    hass: HomeAssistant, coordinator: CoordinatorHealthTarget
) -> list[dict[str, str]]:
    """Audit Device-scoped mapped entities and BLE proxy availability, updating HA Repairs."""
    sub_id = coordinator.subentry_id
    slug = coordinator.device_slug
    warnings: list[dict[str, str]] = []
    repair_labels: list[str] = []

    default_spk = str(coordinator.get_opt(CONF_DEFAULT_SPEAKER) or "").strip()
    if default_spk and not _entity_exists_in_ha(hass, default_spk):
        repair_labels.append(f"Default Speaker ({default_spk})")
        warnings.append(
            {
                "code": "missing_entity",
                "message": f"Default Speaker entity '{default_spk}' no longer exists in Home Assistant.",
            }
        )

    def _create_scoped_issue(
        issue_id: str, translation_key: str, placeholders: dict[str, str]
    ) -> None:
        entry_id = _resolve_active_entry_id(
            hass, getattr(coordinator, "entry", None)
        )
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            config_entry_id=entry_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=translation_key,
            translation_placeholders=placeholders,
        )

    missing_issue_id = missing_mapped_entity_issue_id(sub_id)
    if repair_labels:
        _create_scoped_issue(
            missing_issue_id,
            "missing_mapped_entity",
            {
                "device_slug": slug,
                "missing_list": ", ".join(repair_labels),
            },
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, missing_issue_id)

    ble_issue_id = ble_no_proxies_issue_id(sub_id)
    pres = coordinator.presence
    tracker = pres.ble_tracker
    has_seen_ble = bool(
        (tracker is not None and tracker.packets_seen > 0)
        or pres.ble_scanner_offsets
        or pres.ble_area_signatures
    )
    if (
        hass.is_running
        and pres.native_ble_tracking_enabled
        and coordinator.is_roaming_device
        and not has_seen_ble
    ):
        proxy_areas = get_ble_proxy_area_ids(hass) | get_ble_signature_area_ids(hass)
        if not proxy_areas:
            warnings.append(
                {
                    "code": "ble_no_proxies",
                    "message": (
                        "Built-in BLE Area Tracking is enabled, but no Bluetooth proxies "
                        "assigned to a Home Assistant Area were found."
                    ),
                }
            )
            _create_scoped_issue(
                ble_issue_id,
                "ble_no_proxies",
                {"device_slug": slug},
            )
        else:
            ir.async_delete_issue(hass, DOMAIN, ble_issue_id)
    else:
        ir.async_delete_issue(hass, DOMAIN, ble_issue_id)

    return warnings


@callback
def async_audit_all_health(hass: HomeAssistant) -> None:
    """Re-audit System-scoped and all loaded Device-scoped Repairs health issues."""
    async_audit_system_health(hass)
    for coord in iter_coordinators(hass):
        async_audit_coordinator_health(hass, coord)


@callback
def async_delete_device_issues(hass: HomeAssistant, subentry_id: str) -> None:
    """Delete every repair issue raised for one Device (called when its subentry is removed)."""
    for issue_id in device_issue_ids(subentry_id):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
    domain_data = peek_domain_data(hass)
    if domain_data is not None:
        domain_data.slot_push_failures.pop(subentry_id, None)
        domain_data.slot_push_last_warn.pop(subentry_id, None)


class LinkMaPlayerRepairFlow(RepairsFlow):
    """Pick the Music Assistant player of one Latter Device and save it as that Device's link."""

    def __init__(self, subentry_id: str) -> None:
        """Remember which Device this repair belongs to."""
        self._subentry_id = subentry_id

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Start at the player picker."""
        _ = user_input
        return await self.async_step_pick()

    async def async_step_pick(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Show the MA player picker and save the choice."""
        sys_obj = get_latter_system(self.hass)
        coordinator = sys_obj.coordinators.get(self._subentry_id) if sys_obj else None
        if coordinator is None:
            return self.async_abort(reason="device_removed")

        valid = {e.entity_id for e in compatible_ma_player_entries(self.hass, coordinator)}
        errors: dict[str, str] = {}
        if user_input is not None:
            choice = str(user_input.get(CONF_MA_PLAYER_ENTITY) or "").strip()
            if choice in valid:
                await async_set_ma_player_link(self.hass, coordinator, choice)
                ir.async_delete_issue(
                    self.hass, DOMAIN, link_ma_player_issue_id(self._subentry_id)
                )
                return self.async_create_entry(data={})
            errors[CONF_MA_PLAYER_ENTITY] = "invalid_ma_player"

        suggestion = suggest_ma_player_for(self.hass, coordinator)
        key = (
            vol.Required(CONF_MA_PLAYER_ENTITY, default=suggestion)
            if suggestion
            else vol.Required(CONF_MA_PLAYER_ENTITY)
        )
        return self.async_show_form(
            step_id="pick",
            data_schema=vol.Schema(
                {
                    key: selector.EntitySelector(
                        selector.EntitySelectorConfig(
                            domain="media_player",
                            integration="music_assistant",
                            include_entities=sorted(valid),
                        )
                    )
                }
            ),
            errors=errors,
            description_placeholders={
                "device_slug": coordinator.device_slug,
                "speaker_entity": coordinator.local_speaker or "",
            },
        )


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Create the fix flow for a Latter repair: the MA player picker, or a plain confirm."""
    _ = hass, data
    if issue_id.startswith("link_ma_player_"):
        return LinkMaPlayerRepairFlow(issue_id.removeprefix("link_ma_player_"))
    return ConfirmRepairFlow()


__all__ = [
    "CoordinatorHealthTarget",
    "LinkMaPlayerRepairFlow",
    "async_audit_all_health",
    "async_audit_coordinator_health",
    "async_audit_system_health",
    "async_create_fix_flow",
    "async_delete_device_issues",
]
