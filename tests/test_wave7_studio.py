"""Wave 7 Studio hardening, cleaner grammar, concurrency, command gate, and payload-diet tests."""

from __future__ import annotations

from typing import Any

import pytest

from custom_components.latter.const import (
    ADMIN_UI_ONLY_STUDIO_COMMANDS,
    CONF_WEATHER_ENTITY,
    STUDIO_REV,
)
from custom_components.latter.hub_registry import get_system_config_rev
from custom_components.latter.protocol_specs import normalize_alarms_summary
from custom_components.latter.studio.commands import async_execute_studio_command
from custom_components.latter.studio.domains.common import StudioCommandError
from custom_components.latter.studio.domains.presence import _cmd_add_ble_device
from custom_components.latter.studio.domains.system import build_studio_state_payload
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_device_settings,
    clean_entity_id,
    clean_system_backup_settings,
    clean_system_settings,
)
from custom_components.latter.studio.state_gates import (
    HEAVY_SUBSCRIPTION_SECTIONS,
    ActorContext,
    SectionHashGate,
    SectionTokenGate,
    SubscriptionTokenSnapshot,
)
from custom_components.latter.wallpapers.models import _MAX_CROP_ZOOM, normalize_crop


def test_clean_entity_id_and_settings_cleaners_reject_malformed_ids_and_scope_ignored_devices() -> None:
    """Verify Wave 7 clean_entity_id grammar/length/domain checks and ignored_discovered_devices backup scope."""
    long_id = f"camera.{'a' * 125}"
    assert len(long_id) > 128

    # Direct clean_entity_id strict vs non-strict validation
    assert clean_entity_id("camera.front_door", ("camera",), strict=True, label="cam") == "camera.front_door"
    assert clean_entity_id("", ("camera",), strict=True, label="cam", allow_empty=True) == ""
    assert clean_entity_id("camera.foo|bar", ("camera",), strict=False, label="cam") == ""
    assert clean_entity_id(long_id, ("camera",), strict=False, label="cam") == ""

    for bad_raw in ("", "camera.foo|bar", long_id, "light.porch", "camera.Upper"):
        with pytest.raises(SettingsScopeError):
            clean_entity_id(bad_raw, ("camera",), strict=True, label="cam")

    # System settings reject malformed entity IDs and wrong domains in volume_overrides / remote_groups
    for bad_sys in (
        {"camera_entities": ["camera.foo|bar"]},
        {"camera_entities": [long_id]},
        {"weather_entity": "weather.bad|pipe"},
        {"volume_overrides": [{"speaker": "media_player.tv", "target": "light.avr_vol"}]},
        {"volume_overrides": [{"speaker": "light.lamp", "target": "media_player.avr"}]},
        {"volume_overrides": [{"speaker": "media_player.a|b", "target": "remote.tv"}]},
        {"remote_groups": [{"id": "lr", "remotes": ["light.lamp"]}]},
        {"remote_groups": [{"id": "lr", "remotes": ["remote.tv|bad"]}]},
        {"remote_groups": [{"id": "lr", "remotes": [f"remote.{'x' * 125}"]}]},
    ):
        with pytest.raises(SettingsScopeError):
            clean_system_settings(bad_sys)

    # Valid volume_overrides and remote_groups pass strict validation
    ok_sys = clean_system_settings(
        {
            "volume_overrides": [
                {"speaker": "media_player.living_tv", "target": "remote.living_avr"},
                {"speaker": "media_player.office_tv", "target": "number.office_avr_vol"},
            ],
            "remote_groups": [
                {"id": "lr", "name": "Living Room", "remotes": ["remote.living_tv", "media_player.living_avr"]}
            ],
        }
    )
    assert ok_sys["volume_overrides"] == [
        {"speaker": "media_player.living_tv", "target": "remote.living_avr"},
        {"speaker": "media_player.office_tv", "target": "number.office_avr_vol"},
    ]
    assert ok_sys["remote_groups"] == [
        {
            "id": "lr",
            "name": "Living Room",
            "area_id": "",
            "remotes": ["remote.living_tv", "media_player.living_avr"],
        }
    ]

    # Device settings reject malformed entity IDs across single and list fields
    for bad_dev in (
        {"default_speaker": "media_player.foo|bar"},
        {"default_speaker": f"media_player.{'s' * 120}"},
        {"assigned_person": "person.alex|bad"},
        {"camera_pinned_entity": "camera.front|bad"},
        {"camera_visible_entities": ["camera.foo|bar"]},
        {"screensaver_camera_entity": long_id},
        {"broadcast_speaker_entities": ["light.not_speaker"]},
        {"device_custom_color": "#ZZZZZZ"},
    ):
        with pytest.raises(SettingsScopeError):
            clean_device_settings(bad_dev)

    # ignored_discovered_devices rejected by clean_system_settings, accepted by clean_system_backup_settings
    with pytest.raises(SettingsScopeError):
        clean_system_settings({"ignored_discovered_devices": ["esp_dev_1"]})

    backup_out = clean_system_backup_settings(
        {"ignored_discovered_devices": ["esp_dev_1", "esp_dev_1", "esp_dev_2"]}
    )
    assert backup_out["ignored_discovered_devices"] == ["esp_dev_1", "esp_dev_2"]


def test_section_token_gate_ble_signatures_and_wallpapers_precision() -> None:
    """SectionTokenGate skips ble_area_signatures on ble_dirty_rev and wallpapers on unrelated fields."""
    base: dict[str, Any] = {
        "wallpaper_token": 1,
        "hmac_secret": b"secret_a",
        "utc_day": 20000,
        "system_config_rev": 1,
        "subentry_id": "sub_a",
        "display_shape": "circle",
        "language": "en",
        "locales_loaded": True,
        "registry_rev": 3,
        "ble_dirty_rev": 1,
        "coordinator_ids": ("sub_a",),
        "controls_signature": (),
        "ble_discovery_bucket": 10,
        "volume_overrides_sig": (),
        "ble_proxy_areas": frozenset({"living_room"}),
    }

    def _snap(**overrides: Any) -> SubscriptionTokenSnapshot:
        return SubscriptionTokenSnapshot(**(base | overrides))

    gate = SectionTokenGate(include_discovered_ble=True, include_controls=True)
    snap0 = _snap()
    gate.record_initial(snap0, {k: [] for k in (*HEAVY_SUBSCRIPTION_SECTIONS, "device_photo_previews")})

    # ble_dirty_rev bump dirties discovered_ble_devices when opted in, NOT ble_area_signatures
    skip_ble_dirty = gate.compute_skip_sections(_snap(ble_dirty_rev=2))
    assert "ble_area_signatures" in skip_ble_dirty
    assert "discovered_ble_devices" not in skip_ble_dirty

    # Opt-out default always skips discovered_ble_devices and system_controls
    gate_opt_out = SectionTokenGate()
    gate_opt_out.record_initial(snap0, {})
    opt_out_skip = gate_opt_out.compute_skip_sections(_snap(ble_dirty_rev=2, system_config_rev=9))
    assert "discovered_ble_devices" in opt_out_skip
    assert "system_controls" in opt_out_skip

    # ble_proxy_areas change dirties ble_area_signatures
    skip_proxy_areas = gate.compute_skip_sections(
        _snap(ble_proxy_areas=frozenset({"living_room", "kitchen"}))
    )
    assert "ble_area_signatures" not in skip_proxy_areas

    # subentry_id change invalidates per-device photo previews; unrelated ble_dirty_rev keeps it skipped
    assert "device_photo_previews" not in gate.compute_skip_sections(_snap(subentry_id="sub_b"))
    assert "device_photo_previews" in gate.compute_skip_sections(_snap(ble_dirty_rev=9))


def test_section_hash_gate_live_area_presence_grid_dedup() -> None:
    """SectionHashGate.record_initial_live_key / filter_live_key strips unchanged live.area_presence_grid."""
    gate = SectionHashGate()
    grid_v1 = [{"area_id": "living_room", "occupied": True, "occupants": ["pocket_dev"]}]
    grid_v2 = [{"area_id": "living_room", "occupied": False, "occupants": []}]

    initial = {"live": {"active_area_id": "living_room", "area_presence_grid": grid_v1}}
    gate.record_initial_live_key(initial, "area_presence_grid")
    assert "area_presence_grid" in initial["live"]

    # Unchanged grid is stripped while sibling live keys survive
    push_same = {"live": {"active_area_id": "living_room", "area_presence_grid": list(grid_v1)}}
    gate.filter_live_key(push_same, "area_presence_grid")
    assert "area_presence_grid" not in push_same["live"]
    assert push_same["live"]["active_area_id"] == "living_room"

    # Changed grid is sent and becomes the new baseline
    push_changed = {"live": {"active_area_id": "living_room", "area_presence_grid": grid_v2}}
    gate.filter_live_key(push_changed, "area_presence_grid")
    assert push_changed["live"]["area_presence_grid"] == grid_v2

    # Subsequent identical push strips grid_v2 again
    push_same_v2 = {"live": {"area_presence_grid": list(grid_v2)}}
    gate.filter_live_key(push_same_v2, "area_presence_grid")
    assert "area_presence_grid" not in push_same_v2["live"]


def test_alarms_trailing_semicolon_and_crop_zoom_cap() -> None:
    """Non-strict normalize_alarms_summary tolerates trailing ';', strict rejects it; _MAX_CROP_ZOOM == 3.0."""
    assert normalize_alarms_summary("07:00|1|0;", strict=False) == "07:00|1|0"
    with pytest.raises(ValueError, match="Invalid alarm record"):
        normalize_alarms_summary("07:00|1|0;", strict=True)

    assert _MAX_CROP_ZOOM == 3.0
    assert normalize_crop(0.5, 0.5, 5.0).zoom == 3.0
    assert STUDIO_REV == 90


async def test_wave7_command_guards_concurrency_and_square_wallpaper_dedup(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify _cmd_add_ble_device person check, photo pool conflict rev, allow_sensitive gate, and square wallpaper dedup."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    assert coord is not None

    # 1) _cmd_add_ble_device rejects non-existent person.ghost
    with pytest.raises(StudioCommandError) as exc_ghost:
        await _cmd_add_ble_device(
            hass,
            None,
            {
                "name": "Ghost Tag",
                "target_address": "11:22:33:44:55:66",
                "assigned_person": "person.ghost",
            },
            {},
            {},
        )
    assert exc_ghost.value.code == "invalid_format"

    # 2) set_device_photo_pool rejects stale expected_config_rev with conflict
    stale_rev = coord.prefs.device_config_rev + 99
    with pytest.raises(StudioCommandError) as exc_conflict:
        await async_execute_studio_command(
            hass,
            "set_device_photo_pool",
            {
                "target": "wallpaper",
                "mode": "single",
                "source_id": "preset:ocean_waves",
                "expected_config_rev": stale_rev,
            },
            scope="device",
            coordinator=coord,
        )
    assert exc_conflict.value.code == "conflict"

    # 3) MCP actor rejects all admin_ui_only_commands with not_allowed
    mcp_actor = ActorContext(origin="mcp")
    assert {"set_security_pin", "rotate_signing_key", "remove_device"} <= set(
        ADMIN_UI_ONLY_STUDIO_COMMANDS
    )
    for sensitive_cmd, payload in (
        ("set_security_pin", {"pin": "1234"}),
        ("rotate_signing_key", {}),
        ("remove_device", {"subentry_id": coord.subentry_id}),
    ):
        with pytest.raises(StudioCommandError) as exc_sens:
            await async_execute_studio_command(
                hass,
                sensitive_cmd,
                payload,
                scope="system",
                actor=mcp_actor,
            )
        assert exc_sens.value.code == "not_allowed"

    # 4) Allowed mutations return system_config_rev and (for device scope) device_config_rev
    sys_extra = await async_execute_studio_command(
        hass,
        "save_system_config",
        {"config": {CONF_WEATHER_ENTITY: ""}},
        scope="system",
        actor=mcp_actor,
    )
    assert sys_extra["system_config_rev"] == get_system_config_rev(hass)

    dev_extra = await async_execute_studio_command(
        hass,
        "set_device_photo_pool",
        {
            "target": "wallpaper",
            "mode": "single",
            "source_id": "preset:ocean_waves",
            "expected_config_rev": coord.prefs.device_config_rev,
        },
        scope="device",
        coordinator=coord,
        actor=mcp_actor,
    )
    assert dev_extra["system_config_rev"] == get_system_config_rev(hass)
    assert dev_extra["device_config_rev"] == coord.prefs.device_config_rev

    # 5) Square display omits full wallpaper catalogs in favor of compact previews & library counts
    coord.runtime.hello_manifest = {"v": 1, "w": 720, "h": 720, "shape": "square"}
    sq_payload = build_studio_state_payload(hass, coord, include_catalog=False)
    assert "system_wallpapers" not in sq_payload
    assert "wallpapers" not in sq_payload
    assert "device_photo_previews" in sq_payload
    assert sq_payload["photo_library_counts"]["__defaults__"] >= 1
    assert isinstance(sq_payload["wallpaper_token"], int)

    assert await hass.config_entries.async_unload(entry.entry_id) is True
