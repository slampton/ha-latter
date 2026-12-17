"""Pre-v0.9.0 hygiene regression tests (MA non-speaker guards, favorite double-tap, Studio errors, store pruning)."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.storage import Store
import pytest

from custom_components.latter import _async_ensure_global_store
from custom_components.latter.areas.curation import find_area_media_entities
from custom_components.latter.const import (
    CONF_MA_PLAYER_ENTITY,
    CONF_WEATHER_ENTITY,
    GLOBAL_STORAGE_KEY,
    STORAGE_VERSION,
)
from custom_components.latter.hub_registry import get_domain_data
from custom_components.latter.media.linking import (
    _collect_tracked_ma_linking_entities,
    clear_ma_counterpart_cache,
    resolve_ma_counterpart_with_source,
)
from custom_components.latter.repairs import LinkMaPlayerRepairFlow
from custom_components.latter.studio.commands import (
    _get_shared_memo,
    async_execute_studio_command,
)
from custom_components.latter.studio.payload import (
    StudioCommandError,
    build_base_entity_catalog,
)
from tests.helpers import add_mock_entry, mock_service, register_entity


async def test_ma_non_speaker_guards_across_linking_repairs_curation_and_studio(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify MA 2.11+ dashboard/display non-speaker players are rejected across all 5 surfaces."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    area_reg = ar.async_get(hass)
    kit = area_reg.async_get_area_by_name("Kitchen") or area_reg.async_create("Kitchen")

    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_hygiene_1")

    register_entity(
        hass,
        "media_player.ma_real_spk",
        platform="music_assistant",
        unique_id="up_real_spk",
        config_entry=ma_entry,
        area_id=kit.id,
    )
    hass.states.async_set(
        "media_player.ma_real_spk", "idle", {"friendly_name": "Kitchen Speaker"}
    )

    register_entity(
        hass,
        "media_player.ma_tablet_dash",
        platform="music_assistant",
        unique_id="dashboard:kitchen_tablet",
        config_entry=ma_entry,
        area_id=kit.id,
        original_device_class="tv",
    )
    hass.states.async_set(
        "media_player.ma_tablet_dash",
        "idle",
        {"friendly_name": "Kitchen Dashboard", "device_class": "tv"},
    )
    await hass.async_block_till_done()

    try:
        # 1. Direct counterpart resolution rejects MA non-speaker entities
        assert resolve_ma_counterpart_with_source(
            hass, "media_player.ma_tablet_dash"
        ) == (None, "unmatched")
        assert resolve_ma_counterpart_with_source(
            hass, "media_player.ma_real_spk"
        ) == ("media_player.ma_real_spk", "direct")

        # 2. Tracked MA linking state listener excludes MA non-speaker entities
        tracked = _collect_tracked_ma_linking_entities(hass)
        assert "media_player.ma_real_spk" in tracked
        assert "media_player.ma_tablet_dash" not in tracked

        # 3. Repairs MA player picker narrows EntitySelector via include_entities
        flow = LinkMaPlayerRepairFlow(coord.subentry_id)
        flow.hass = hass
        form = await flow.async_step_pick()
        assert form["type"] == "form"
        schema_vals = list(form["data_schema"].schema.values())
        selector_cfg = schema_vals[0].config
        assert selector_cfg.get("include_entities") == ["media_player.ma_real_spk"]

        # 4. Area media discovery never auto-selects an MA dashboard as TV remote
        area_media = find_area_media_entities(hass, kit.id, "")
        assert area_media["speaker"] == "media_player.ma_real_spk"
        assert area_media["remote"] == ""

        # 5. Studio base catalog & save_device_config exclude/reject MA non-speakers
        cat = build_base_entity_catalog(hass)
        assert all(
            item["id"] != "media_player.ma_tablet_dash" for item in cat["remotes"]
        )
        assert all(
            item["id"] != "media_player.ma_tablet_dash"
            for item in cat["volume_targets"]
        )
        with pytest.raises(StudioCommandError) as exc_ma:
            await async_execute_studio_command(
                hass,
                "save_device_config",
                {"config": {CONF_MA_PLAYER_ENTITY: "media_player.ma_tablet_dash"}},
                scope="device",
                coordinator=coord,
            )
        assert exc_ma.value.code == "invalid_format"
    finally:
        clear_ma_counterpart_cache(hass)


async def test_optimistic_favorite_double_tap_pops_override(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Rapid unfavorite -> re-favorite before MA confirms clears the override instead of pinning it."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)
    ma_entry = add_mock_entry(hass, domain="music_assistant", entry_id="ma_fav_dbl")
    register_entity(
        hass,
        "media_player.ma_fav_spk",
        platform="music_assistant",
        unique_id="up_fav_spk",
        config_entry=ma_entry,
    )
    hass.states.async_set(
        "media_player.ma_fav_spk",
        "playing",
        {
            "media_title": "Blue in Green",
            "media_artist": "Miles Davis",
            "media_content_id": "library://track/77",
            "favorite": True,
        },
    )
    coord.apply_active_speaker_change("media_player.ma_fav_spk", persist=False)
    mock_service(hass, "button", "press")

    try:
        # First tap unfavorites (source is still True -> optimistic override False)
        await coord.async_execute_media_command(
            "favorite_toggle", speaker="media_player.ma_fav_spk"
        )
        assert coord.media_favorite_overrides["library://track/77"] == (False, True)

        # Second rapid tap re-favorites back to source True -> override popped cleanly
        await coord.async_execute_media_command(
            "favorite_toggle", speaker="media_player.ma_fav_spk"
        )
        assert "library://track/77" not in coord.media_favorite_overrides
    finally:
        clear_ma_counterpart_cache(hass)


async def test_studio_command_validation_normalization_and_memo_invalidation(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify silent-success Studio commands now raise and async_execute_studio_command normalizes & invalidates."""
    _entry, _sys_obj, coord = await setup_latter_hub(hass)

    # 1. Empty/unknown group_id in delete_device_group
    with pytest.raises(StudioCommandError) as exc_empty_grp:
        await async_execute_studio_command(
            hass, "delete_device_group", {"group_id": ""}, scope="system"
        )
    assert exc_empty_grp.value.code == "invalid_format"

    with pytest.raises(StudioCommandError) as exc_bad_grp:
        await async_execute_studio_command(
            hass, "delete_device_group", {"group_id": "nonexistent_grp"}, scope="system"
        )
    assert exc_bad_grp.value.code == "not_found"

    # 2. Unknown batch target in apply_batch_device_setting
    with pytest.raises(StudioCommandError) as exc_bad_tgt:
        await async_execute_studio_command(
            hass,
            "apply_batch_device_setting",
            {"target": "group:does_not_exist", "config": {"day_brightness": 80}},
            scope="system",
        )
    assert exc_bad_tgt.value.code == "not_found"

    # 3. Unknown area_id in clear_ble_area_signature
    with pytest.raises(StudioCommandError) as exc_bad_area:
        await async_execute_studio_command(
            hass,
            "clear_ble_area_signature",
            {"area_id": "nonexistent_area"},
            scope="system",
        )
    assert exc_bad_area.value.code == "not_found"

    # 4. Direct async_execute_studio_command normalizes SettingsScopeError & TargetNotAllowed
    with pytest.raises(StudioCommandError) as exc_scope:
        await async_execute_studio_command(
            hass,
            "save_device_config",
            {"config": {"bogus_unknown_key": 1}},
            scope="device",
            coordinator=coord,
        )
    assert exc_scope.value.code == "invalid_format"

    with pytest.raises(StudioCommandError) as exc_target:
        await async_execute_studio_command(
            hass,
            "esphome_entity_action",
            {"entity_id": "switch.not_bound_to_device", "action": "turn_on"},
            scope="device",
            coordinator=coord,
        )
    assert exc_target.value.code == "not_allowed"

    # 5. Mutating command invalidates shared Studio snapshot memo directly
    memo = _get_shared_memo(hass)
    gen_before = memo.generation
    memo.system_cache[("probe",)] = (0.0, {"stale": True})
    assert ("probe",) in memo.system_cache
    await async_execute_studio_command(
        hass,
        "save_system_config",
        {"config": {CONF_WEATHER_ENTITY: ""}},
        scope="system",
    )
    assert ("probe",) not in memo.system_cache
    assert memo.generation > gen_before


async def test_global_store_prunes_stale_pre_release_keys(hass: Any) -> None:
    """Verify `.storage/latter.site` drops unrecognized legacy keys on load and saves clean."""
    store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, GLOBAL_STORAGE_KEY)
    await store.async_save(
        {
            CONF_WEATHER_ENTITY: "weather.home",
            "sip_server": "10.0.0.1",
            "vpn_enabled": True,
            "custom_palettes": [],
            "vol_speaker_main": 50,
            "doorbell_anc_mode": "strong",
            "thermostat_entity": "climate.old",
        }
    )
    domain_data = get_domain_data(hass)
    domain_data.global_store = None
    domain_data.global_config.clear()

    loaded = await _async_ensure_global_store(hass)
    assert loaded[CONF_WEATHER_ENTITY] == "weather.home"
    assert "hmac_secret_hex" in loaded
    for dead_key in (
        "sip_server",
        "vpn_enabled",
        "custom_palettes",
        "vol_speaker_main",
        "doorbell_anc_mode",
        "thermostat_entity",
    ):
        assert dead_key not in loaded

    persisted = await store.async_load()
    assert isinstance(persisted, dict)
    assert "sip_server" not in persisted
    assert persisted[CONF_WEATHER_ENTITY] == "weather.home"
