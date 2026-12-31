"""Wave 8 community, security boundary, service validation, and repair binding tests."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers import issue_registry as ir
import probatio as vol
import pytest

from custom_components.latter.const import (
    CONF_DEFAULT_SPEAKER,
    DOMAIN,
    SERVICE_SET_ACTIVE_AREA,
    SERVICE_SET_ACTIVE_SPEAKER,
)
from custom_components.latter.coordinator.hello_manifest import (
    apply_device_health_update,
    sync_outdated_firmware_issue,
)
from custom_components.latter.repairs import async_audit_coordinator_health
from custom_components.latter.repairs_keys import (
    ISSUE_CRASHED,
    device_health_issue_id,
    missing_mapped_entity_issue_id,
    outdated_firmware_issue_id,
)
from custom_components.latter.studio.commands import async_execute_studio_command
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.state_gates import ActorContext
from tests.helpers import TEST_CORE_REV


async def test_studio_allow_sensitive_false_rejects_preview_and_perimeter_policy(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Automated MCP sessions reject camera preview minting and perimeter policy edits."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    mcp_actor = ActorContext(origin="mcp")

    with pytest.raises(StudioCommandError) as exc_preview:
        await async_execute_studio_command(
            hass,
            "mint_camera_preview_url",
            {"camera_entity": "camera.front_door"},
            actor=mcp_actor,
        )
    assert exc_preview.value.code == "not_allowed"

    for policy_key, policy_val in (
        ("security_pin_policy", "allow"),
        ("settings_access_policy", "open"),
    ):
        with pytest.raises(StudioCommandError) as exc_dev:
            await async_execute_studio_command(
                hass,
                "save_device_config",
                {"config": {policy_key: policy_val}},
                subentry_id=coord.subentry_id,
                actor=mcp_actor,
            )
        assert exc_dev.value.code == "not_allowed"

        with pytest.raises(StudioCommandError) as exc_batch:
            await async_execute_studio_command(
                hass,
                "apply_batch_device_setting",
                {"target": "all", "config": {policy_key: policy_val}},
                actor=mcp_actor,
            )
        assert exc_batch.value.code == "not_allowed"

        with pytest.raises(StudioCommandError) as exc_group:
            await async_execute_studio_command(
                hass,
                "update_group_baseline",
                {"group_id": "pocket_carry", "config": {policy_key: policy_val}},
                actor=mcp_actor,
            )
        assert exc_group.value.code == "not_allowed"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_public_services_reject_blank_area_and_non_media_player_speaker(
    hass: Any, setup_latter_hub: Any
) -> None:
    """`latter.set_active_area` rejects blank area_id and `latter.set_active_speaker` rejects non-media_player entities."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)

    for bad_area in ("", "   "):
        with pytest.raises(vol.Invalid):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_ACTIVE_AREA,
                {"target_device": coord.device_slug, "area_id": bad_area},
                blocking=True,
            )

    for bad_speaker in ("light.living_room", "switch.kitchen", "", "   "):
        with pytest.raises(vol.Invalid):
            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_ACTIVE_SPEAKER,
                {"target_device": coord.device_slug, "entity_id": bad_speaker},
                blocking=True,
            )

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_repair_issues_record_config_entry_id(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Repair issues created via `repairs.py` and `hello_prefs.py` bind `config_entry_id == entry.entry_id`."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    issue_reg = ir.async_get(hass)

    # 1. repairs.py: missing_mapped_entity
    coord.update_device_config(
        {**coord.device_data, CONF_DEFAULT_SPEAKER: "media_player.nonexistent_ghost"},
        bump_prefs_seq=False,
        mark_applied=True,
    )
    async_audit_coordinator_health(hass, coord)
    missing_issue = issue_reg.async_get_issue(
        DOMAIN, missing_mapped_entity_issue_id(coord.subentry_id)
    )
    assert missing_issue is not None
    assert missing_issue.config_entry_id == entry.entry_id

    # 2. hello_prefs.py: device_crashed
    apply_device_health_update(
        coord,
        {"core_rev": TEST_CORE_REV, "reset": "panic", "crash": 1},
        "boot_wave8_crash",
    )
    crash_issue = issue_reg.async_get_issue(
        DOMAIN, device_health_issue_id(ISSUE_CRASHED, coord.subentry_id)
    )
    assert crash_issue is not None
    assert crash_issue.config_entry_id == entry.entry_id

    # 3. hello_prefs.py: outdated_firmware (proto_rev < MIN_PROTOCOL_REV)
    coord.runtime.hello_manifest = {"core_rev": TEST_CORE_REV, "proto_rev": 0}
    sync_outdated_firmware_issue(coord)
    outdated_issue = issue_reg.async_get_issue(
        DOMAIN, outdated_firmware_issue_id(coord.subentry_id)
    )
    assert outdated_issue is not None
    assert outdated_issue.config_entry_id == entry.entry_id

    assert await hass.config_entries.async_unload(entry.entry_id) is True
