"""Integration tests for LatterConfigFlow, LatterDeviceSubentryFlow, LatterBleTagSubentryFlow, and hardware defaults."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import patch

from homeassistant.config_entries import (
    SOURCE_INTEGRATION_DISCOVERY,
    SOURCE_RECONFIGURE,
    SOURCE_USER,
)
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.storage import Store
import pytest

from custom_components.latter.config_defaults import (
    ble_tag_option_defaults,
    compute_hardware_defaults,
)
from custom_components.latter.config_flow import (
    LatterConfigFlow,
    _apply_onboarding_profile_and_defaults,
    _build_schema,
    _seed_global_defaults,
)
from custom_components.latter.const import (
    CONF_ASSIGNED_PERSON,
    CONF_AUTO_BLE_PENDING,
    CONF_AUTO_GROUP_PENDING,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_TARGET_ADDRESS,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_GROUP,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_SYNC_DEVICE_AREA,
    DEFAULT_DEVICE_GROUP,
    DOMAIN,
    SUBENTRY_BLE_TAG,
    SUBENTRY_DEVICE,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.groups.device_groups import (
    detect_hardware_defaults as _detect_hardware_defaults,
    device_option_defaults,
)
from custom_components.latter.hub_registry import DOMAIN_DATA_KEY, get_domain_data
from custom_components.latter.identity import peek_unbound_hello_manifest
from tests.helpers.ha_setup import (
    TEST_CORE_REV,
    add_mock_entry,
    get_test_manifest,
    make_subentry,
    prepare_latter_dependencies,
    register_device,
)


async def test_zero_display_standalone_hub_onboarding_and_global_store_seed(
    hass: Any,
) -> None:
    """Verify D-060 0-display standalone hub creation, global_store seeding, and retired hub OptionsFlow/Reconfigure."""
    await prepare_latter_dependencies(hass)
    hass.states.async_set("weather.home", "sunny", {})
    hass.states.async_set("alarm_control_panel.home_alarm", "armed_home", {})
    domain_data = get_domain_data(hass)
    domain_data.global_store = Store(hass, 1, "latter_global_test_seed")

    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert form["type"] == FlowResultType.FORM
    assert form["step_id"] == "user"

    hub_only = await hass.config_entries.flow.async_configure(form["flow_id"], {})
    await hass.async_block_till_done()
    assert hub_only["type"] == FlowResultType.CREATE_ENTRY
    assert hub_only["title"] == "Latter"
    assert hub_only["data"] == {}
    entry = hub_only["result"]
    assert list(entry.subentries) == []

    saved = await domain_data.global_store.async_load()
    assert isinstance(saved, dict)
    assert saved.get("weather_entity") == "weather.home"
    assert not hasattr(LatterConfigFlow, "async_step_reconfigure")
    assert "async_get_options_flow" not in LatterConfigFlow.__dict__

    removed = await hass.config_entries.async_remove(entry.entry_id)
    assert removed["require_restart"] is False


async def test_hub_config_flow_user_discovery_and_single_instance(
    hass: Any, make_esphome_device: Any
) -> None:
    """Test initial hub onboarding, non-Latter rejection, discovery, single-instance, and concurrent flow guards."""
    await prepare_latter_dependencies(hass)
    hass.states.async_set("weather.home", "sunny", {})
    hass.states.async_set("alarm_control_panel.home_alarm", "armed_home", {})

    dev, mac = make_esphome_device(hass, slug="wall_panel", mac="aa:bb:cc:00:11:22", stationary=1)
    esp_plain = add_mock_entry(hass, entry_id="esp_plain", domain="esphome", title="Plain Plug")
    plain_dev = register_device(
        hass,
        config_entry_id=esp_plain.entry_id,
        identifiers={("esphome", "plain_1")},
        name="Plain Plug",
    )

    disc_res = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_INTEGRATION_DISCOVERY},
        data={CONF_ESPHOME_DEVICE_ID: dev.id},
    )
    assert disc_res["type"] == FlowResultType.FORM
    assert disc_res["step_id"] == "user"

    bad_disc = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_INTEGRATION_DISCOVERY},
        data={CONF_ESPHOME_DEVICE_ID: "missing"},
    )
    assert bad_disc["type"] == FlowResultType.ABORT
    assert bad_disc["reason"] == "not_supported"

    form = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert form["type"] == FlowResultType.FORM

    bad = await hass.config_entries.flow.async_configure(
        form["flow_id"],
        {
            CONF_ESPHOME_DEVICE_ID: plain_dev.id,
            CONF_DEVICE_GROUP: "auto",
            CONF_BLE_BEACON_ENABLED: False,
        },
    )
    assert bad["type"] == FlowResultType.FORM
    assert bad["errors"][CONF_ESPHOME_DEVICE_ID] == "not_latter_device"

    ok = await hass.config_entries.flow.async_configure(
        bad["flow_id"],
        {
            CONF_ESPHOME_DEVICE_ID: dev.id,
            CONF_DEVICE_GROUP: "auto",
            CONF_BLE_BEACON_ENABLED: False,
        },
    )
    await hass.async_block_till_done()
    assert ok["type"] == FlowResultType.CREATE_ENTRY
    assert ok["title"] == "Latter"
    entry = ok["result"]
    subs = list(entry.subentries.values())
    assert len(subs) == 1
    assert subs[0].data[CONF_ESPHOME_DEVICE_ID] == dev.id
    assert subs[0].data["mac"] == mac
    assert subs[0].data[CONF_DEVICE_GROUP] == "handhelds"

    second = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert second["type"] == FlowResultType.ABORT
    assert second["reason"] == "single_instance_allowed"

    second_disc = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_INTEGRATION_DISCOVERY},
        data={CONF_ESPHOME_DEVICE_ID: dev.id},
    )
    assert second_disc["type"] == FlowResultType.ABORT
    assert second_disc["reason"] == "single_instance_allowed"

    direct_flow = LatterConfigFlow()
    direct_flow.hass = hass
    disc_abort = await direct_flow.async_step_integration_discovery({CONF_ESPHOME_DEVICE_ID: dev.id})
    assert (disc_abort["type"], disc_abort["reason"]) == (
        FlowResultType.ABORT,
        "already_configured",
    )
    user_abort = await direct_flow.async_step_user()
    assert (user_abort["type"], user_abort["reason"]) == (
        FlowResultType.ABORT,
        "single_instance_allowed",
    )

    assert set(LatterConfigFlow.async_get_supported_subentry_types(entry)) == {
        SUBENTRY_DEVICE,
        SUBENTRY_BLE_TAG,
    }
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_device_and_ble_tag_subentry_flows_guards_and_hardware_replacement(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Exercise subentry add, duplicate/non-Latter guards, in-place/MAC-swap/no-MAC rebind, and BLE tag flows."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    dev_reg = dr.async_get(hass)
    hass.states.async_set("person.alex", "home", {"friendly_name": "Alex"})
    hass.states.async_set("person.sam", "home", {"friendly_name": "Sam"})

    latter_idents = coord.get_device_info().identifiers
    assert isinstance(latter_idents, set)
    latter_dev = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers=latter_idents,
        name="Pocket Assistant",
    )

    dev2, _mac2 = make_esphome_device(
        hass,
        slug="watch_assistant",
        mac="aa:bb:cc:dd:ee:02",
        name="Watch Assistant",
        wearable=1,
    )
    esp_plain = add_mock_entry(hass, entry_id="esp_plain_cf", domain="esphome", title="Plain Node")
    plain_dev = register_device(
        hass,
        config_entry_id=esp_plain.entry_id,
        identifiers={("esphome", "plain_cf_1")},
        name="Plain Node",
    )

    assert _detect_hardware_defaults(hass, dev2)[CONF_DEVICE_GROUP] == "handhelds"
    assert _build_schema(hass, {CONF_DEVICE_GROUP: "deleted_group_id"}) is not None

    # No-MAC rebind drops stale "mac" key and discovers MA player
    no_mac_esp = add_mock_entry(hass, entry_id="esp_nomac", domain="esphome", title="No MAC Node")
    no_mac_dev = register_device(
        hass,
        config_entry_id=no_mac_esp.entry_id,
        identifiers={("esphome", "no_mac_node")},
        name="No MAC Node",
    )
    with patch(
        "custom_components.latter.config_flow.discover_ma_player_for_device",
        return_value="media_player.ma_nomac",
    ):
        merged_nomac = _apply_onboarding_profile_and_defaults(
            hass,
            no_mac_dev,
            {
                CONF_ESPHOME_DEVICE_ID: no_mac_dev.id,
                CONF_DEVICE_GROUP: "auto",
                CONF_ASSIGNED_PERSON: "person.alex",
            },
            existing={"mac": "aa:bb:cc:dd:ee:01"},
            rebind_hardware=True,
        )
    assert "mac" not in merged_nomac
    assert merged_nomac["ma_player_entity"] == "media_player.ma_nomac"
    assert merged_nomac[CONF_ASSIGNED_PERSON] == "person.alex"

    # Reject already-bound first device
    dup_form = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_DEVICE), context={"source": SOURCE_USER}
    )
    assert dup_form["type"] == FlowResultType.FORM
    dup = await hass.config_entries.subentries.async_configure(
        dup_form["flow_id"],
        {
            CONF_ESPHOME_DEVICE_ID: coord.esphome_device_id,
            CONF_DEVICE_GROUP: "auto",
            CONF_BLE_BEACON_ENABLED: True,
        },
    )
    assert (dup["type"], dup["reason"]) == (FlowResultType.ABORT, "already_configured")

    # Reject missing & non-Latter ESPHome devices, then onboard second wearable device
    add_form = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_DEVICE), context={"source": SOURCE_USER}
    )
    for bad_id in ("missing_device_id", plain_dev.id):
        add_form = await hass.config_entries.subentries.async_configure(
            add_form["flow_id"],
            {
                CONF_ESPHOME_DEVICE_ID: bad_id,
                CONF_DEVICE_GROUP: "auto",
                CONF_BLE_BEACON_ENABLED: True,
            },
        )
        assert add_form["type"] == FlowResultType.FORM
        assert add_form["errors"][CONF_ESPHOME_DEVICE_ID] == "not_latter_device"

    created = await hass.config_entries.subentries.async_configure(
        add_form["flow_id"],
        {
            CONF_ESPHOME_DEVICE_ID: dev2.id,
            CONF_DEVICE_GROUP: "auto",
            CONF_BLE_BEACON_ENABLED: True,
        },
    )
    await hass.async_block_till_done()
    assert created["type"] == FlowResultType.CREATE_ENTRY
    assert created["data"][CONF_DEVICE_GROUP] == "handhelds"

    # In-place reconfigure (same hardware) succeeds cleanly
    inplace_form = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_DEVICE),
        context={"source": SOURCE_RECONFIGURE, "subentry_id": "sub_pocket"},
    )
    inplace_res = await hass.config_entries.subentries.async_configure(
        inplace_form["flow_id"],
        {
            CONF_ESPHOME_DEVICE_ID: coord.esphome_device_id,
            CONF_DEVICE_GROUP: "handhelds",
            CONF_BLE_BEACON_ENABLED: True,
        },
    )
    await hass.async_block_till_done()
    assert (inplace_res["type"], inplace_res["reason"]) == (
        FlowResultType.ABORT,
        "reconfigure_successful",
    )

    # Reconfigure rejects non-Latter replacement and already-bound replacement
    reconf_guard = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_DEVICE),
        context={"source": SOURCE_RECONFIGURE, "subentry_id": "sub_pocket"},
    )
    bad_reconf = await hass.config_entries.subentries.async_configure(
        reconf_guard["flow_id"],
        {
            CONF_ESPHOME_DEVICE_ID: plain_dev.id,
            CONF_DEVICE_GROUP: "auto",
            CONF_BLE_BEACON_ENABLED: True,
        },
    )
    assert bad_reconf["errors"][CONF_ESPHOME_DEVICE_ID] == "not_latter_device"
    dup_reconf_dev = await hass.config_entries.subentries.async_configure(
        bad_reconf["flow_id"],
        {
            CONF_ESPHOME_DEVICE_ID: dev2.id,
            CONF_DEVICE_GROUP: "auto",
            CONF_BLE_BEACON_ENABLED: False,
        },
    )
    assert (dup_reconf_dev["type"], dup_reconf_dev["reason"]) == (
        FlowResultType.ABORT,
        "already_configured",
    )

    # Reconfigure sub_pocket with replacement hardware dev3 -> migrates Latter DeviceEntry MAC identifier
    dev3, mac3 = make_esphome_device(
        hass, slug="pocket_v2", mac="aa:bb:cc:dd:ee:03", name="Pocket Assistant V2"
    )
    reconf_form = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_DEVICE),
        context={"source": SOURCE_RECONFIGURE, "subentry_id": "sub_pocket"},
    )
    replaced = await hass.config_entries.subentries.async_configure(
        reconf_form["flow_id"],
        {
            CONF_ESPHOME_DEVICE_ID: dev3.id,
            CONF_DEVICE_GROUP: "handhelds",
            CONF_BLE_BEACON_ENABLED: True,
        },
    )
    await hass.async_block_till_done()
    assert (replaced["type"], replaced["reason"]) == (
        FlowResultType.ABORT,
        "reconfigure_successful",
    )
    updated_latter_dev = dev_reg.async_get(latter_dev.id)
    assert updated_latter_dev is not None
    assert (DOMAIN, dr.format_mac(mac3)) in updated_latter_dev.identifiers
    assert entry.subentries["sub_pocket"].data[CONF_ESPHOME_DEVICE_ID] == dev3.id

    # BLE Tag Subentry Flow: validation + creation + duplicate guard + reconfigure
    tag_form = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_BLE_TAG), context={"source": SOURCE_USER}
    )
    inc = await hass.config_entries.subentries.async_configure(
        tag_form["flow_id"], {"name": "Keys", CONF_BLE_TARGET_ADDRESS: ""}
    )
    assert inc["errors"]["base"] == "ble_tag_incomplete"

    tag_ok = await hass.config_entries.subentries.async_configure(
        inc["flow_id"],
        {
            "name": "Backpack Tag",
            CONF_BLE_TARGET_ADDRESS: "AA:11:22:33:44:55",
            CONF_ASSIGNED_PERSON: "person.sam",
        },
    )
    await hass.async_block_till_done()
    assert tag_ok["type"] == FlowResultType.CREATE_ENTRY
    backpack_sub = next(sub for sub in entry.subentries.values() if sub.title == "Backpack Tag")

    dup_tag_form = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_BLE_TAG), context={"source": SOURCE_USER}
    )
    dup_tag = await hass.config_entries.subentries.async_configure(
        dup_tag_form["flow_id"],
        {"name": "Backpack Tag", CONF_BLE_TARGET_ADDRESS: "AA:11:22:33:44:55"},
    )
    assert (dup_tag["type"], dup_tag["reason"]) == (
        FlowResultType.ABORT,
        "already_configured",
    )

    hass.config_entries.async_add_subentry(
        entry,
        make_subentry(
            ble_tag_option_defaults("Keys Tag", "BB:22:33:44:55:66"),
            subentry_type=SUBENTRY_BLE_TAG,
            title="Keys Tag",
            unique_id="latter_ble_keys_tag",
            subentry_id="sub_keys",
        ),
    )
    await hass.async_block_till_done()

    reconf_tag_form = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_BLE_TAG),
        context={"source": SOURCE_RECONFIGURE, "subentry_id": backpack_sub.subentry_id},
    )
    assert reconf_tag_form["step_id"] == "reconfigure"
    inc_reconf = await hass.config_entries.subentries.async_configure(
        reconf_tag_form["flow_id"],
        {"name": "Backpack Tag", CONF_BLE_TARGET_ADDRESS: ""},
    )
    assert inc_reconf["errors"]["base"] == "ble_tag_incomplete"
    dup_reconf = await hass.config_entries.subentries.async_configure(
        inc_reconf["flow_id"],
        {"name": "Backpack Tag", CONF_BLE_TARGET_ADDRESS: "BB:22:33:44:55:66"},
    )
    assert (dup_reconf["type"], dup_reconf["reason"]) == (
        FlowResultType.ABORT,
        "already_configured",
    )

    reconf_tag_form2 = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_BLE_TAG),
        context={"source": SOURCE_RECONFIGURE, "subentry_id": backpack_sub.subentry_id},
    )
    ok_reconf = await hass.config_entries.subentries.async_configure(
        reconf_tag_form2["flow_id"],
        {
            "name": "Travel Backpack",
            CONF_BLE_TARGET_ADDRESS: "CC:33:44:55:66:77",
            CONF_ASSIGNED_PERSON: "person.alex",
        },
    )
    await hass.async_block_till_done()
    assert (ok_reconf["type"], ok_reconf["reason"]) == (
        FlowResultType.ABORT,
        "reconfigure_successful",
    )
    updated_tag_sub = entry.subentries[backpack_sub.subentry_id]
    assert updated_tag_sub.title == "Travel Backpack"
    assert updated_tag_sub.data[CONF_DEVICE_SLUG] == "backpack_tag"
    assert updated_tag_sub.data[CONF_BLE_TARGET_ADDRESS] == "CC:33:44:55:66:77"
    assert updated_tag_sub.data[CONF_ASSIGNED_PERSON] == "person.alex"

    assert (
        device_option_defaults(hass, dev2, {"w": 466, "h": 466, "wearable": 1})[CONF_DEVICE_GROUP]
        == "wearables"
    )
    assert (
        ble_tag_option_defaults("Wallet", "11:22:33:44:55:99")[CONF_BLE_TARGET_ADDRESS] == "11:22:33:44:55:99"
    )
    assert await hass.config_entries.async_unload(entry.entry_id) is True


@pytest.mark.parametrize(
    ("manifest", "esp_area_id", "want_group", "want_ble", "want_vfm", "want_area"),
    [
        (
            {"w": 1024, "h": 600, "shape": "square", "stationary": 1, "battery": 0},
            "",
            "wall_panels",
            False,
            False,
            "",
        ),
        (
            {"w": 720, "h": 720, "shape": "square", "stationary": 1, "battery": 0},
            "office",
            "wall_panels",
            False,
            False,
            "office",
        ),
        (
            {"w": 466, "h": 466, "shape": "circle", "stationary": 0, "battery": 1},
            "garage",
            "pocket_carry",
            True,
            True,
            "",
        ),
        (
            {"w": 368, "h": 448, "shape": "square", "stationary": 0, "battery": 1},
            "",
            "handhelds",
            True,
            True,
            "",
        ),
        (
            {"w": 410, "h": 502, "shape": "square", "stationary": 0, "wearable": 1},
            "",
            "wearables",
            True,
            True,
            "",
        ),
    ],
)
def test_compute_hardware_defaults_stationary_and_portable_matrix(
    manifest: dict[str, Any],
    esp_area_id: str,
    want_group: str,
    want_ble: bool,
    want_vfm: bool,
    want_area: str,
) -> None:
    """Verify compute_hardware_defaults across stationary (with/without Area), round, handheld, and wearable traits."""
    defs = compute_hardware_defaults(
        {**manifest, "core_rev": TEST_CORE_REV, "proto_rev": SUPPORTED_PROTOCOL_REV},
        esp_area_id=esp_area_id,
    )
    assert defs[CONF_DEVICE_GROUP] == want_group
    assert defs[CONF_BLE_BEACON_ENABLED] is want_ble
    assert defs[CONF_BLE_AUTO_SWITCH] is want_ble
    assert defs[CONF_SYNC_DEVICE_AREA] is want_vfm
    assert defs[CONF_DEFAULT_AREA] == want_area
    assert defs["screensaver_mode"] == ("never" if manifest.get("stationary") else "docked_only")


async def test_onboarding_smart_area_and_roaming_overrides(hass: Any, make_esphome_device: Any) -> None:
    """Verify D-032 trait + Area onboarding smart defaults and explicit user roaming/static overrides."""
    assert LatterConfigFlow.VERSION == 1

    desk_assigned, _ = make_esphome_device(
        hass, slug="desk_assigned", mac="aa:bb:cc:11:00:01", area_id="living_room", stationary=1
    )
    desk_unassigned, _ = make_esphome_device(
        hass, slug="desk_unassigned", mac="aa:bb:cc:11:00:02", area_id=None, stationary=1
    )
    pocket_dev, _ = make_esphome_device(
        hass, slug="pocket_roam", mac="aa:bb:cc:11:00:03", area_id="garage", stationary=0
    )

    desk_assigned_manifest = get_test_manifest(hass, desk_assigned.id)
    desk_unassigned_manifest = get_test_manifest(hass, desk_unassigned.id)
    pocket_manifest = get_test_manifest(hass, pocket_dev.id)

    assert (
        _detect_hardware_defaults(hass, desk_assigned, desk_assigned_manifest)[CONF_DEFAULT_AREA]
        == "living_room"
    )

    merged_auto = _apply_onboarding_profile_and_defaults(
        hass,
        desk_unassigned,
        {CONF_ESPHOME_DEVICE_ID: desk_unassigned.id, CONF_DEVICE_GROUP: "auto"},
        manifest=desk_unassigned_manifest,
    )
    assert merged_auto[CONF_DEVICE_GROUP] == "wall_panels"
    assert merged_auto[CONF_BLE_BEACON_ENABLED] is False
    assert merged_auto[CONF_BLE_AUTO_SWITCH] is False
    assert merged_auto[CONF_SYNC_DEVICE_AREA] is False
    assert merged_auto[CONF_DEFAULT_AREA] == ""

    pinned_pocket = _apply_onboarding_profile_and_defaults(
        hass,
        pocket_dev,
        {
            CONF_ESPHOME_DEVICE_ID: pocket_dev.id,
            CONF_DEVICE_GROUP: "auto",
            CONF_BLE_BEACON_ENABLED: False,
        },
        manifest=pocket_manifest,
    )
    assert pinned_pocket[CONF_BLE_BEACON_ENABLED] is False
    assert pinned_pocket[CONF_BLE_AUTO_SWITCH] is False
    assert pinned_pocket[CONF_SYNC_DEVICE_AREA] is False
    assert pinned_pocket[CONF_DEFAULT_AREA] == "garage"

    roaming_desk = _apply_onboarding_profile_and_defaults(
        hass,
        desk_assigned,
        {
            CONF_ESPHOME_DEVICE_ID: desk_assigned.id,
            CONF_DEVICE_GROUP: "auto",
            CONF_BLE_BEACON_ENABLED: True,
        },
        manifest=desk_assigned_manifest,
    )
    assert roaming_desk[CONF_BLE_BEACON_ENABLED] is True
    assert roaming_desk[CONF_BLE_AUTO_SWITCH] is True
    assert roaming_desk[CONF_SYNC_DEVICE_AREA] is False
    assert roaming_desk[CONF_DEFAULT_AREA] == ""


async def test_fresh_auto_adoption_resolves_desk_wrist_pocket_on_hello(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify fresh `auto` adoption peeks live outbox manifests and resolves deferred hardware defaults on first `device_hello`."""
    saved_dd = hass.data.pop(DOMAIN_DATA_KEY, None)
    try:
        assert _seed_global_defaults(hass) == {}
    finally:
        if saved_dd is not None:
            hass.data[DOMAIN_DATA_KEY] = saved_dd

    entry, _sys_obj, _coord = await setup_latter_hub(hass)

    desk_live, _ = make_esphome_device(
        hass,
        slug="desk_live",
        mac="aa:bb:cc:22:00:01",
        name="Desk Live",
        area_id="office",
        stationary=1,
        shape="square",
        w=720,
        h=720,
    )
    compact_manifest = {
        "core_rev": TEST_CORE_REV,
        "proto_rev": SUPPORTED_PROTOCOL_REV,
        "w": 720,
        "h": 720,
        "shape": "square",
        "stationary": 1,
    }
    hello_env = json.dumps(
        {"s": "device_hello", "d": {"manifest": compact_manifest}},
        separators=(",", ":"),
    )
    hass.bus.async_fire(
        "esphome.latter_rpc",
        {"device_id": desk_live.id, "p": f"deadbeef:1|{hello_env}"},
    )
    await hass.async_block_till_done()
    assert peek_unbound_hello_manifest(hass, desk_live.id) == compact_manifest
    merged_live = _apply_onboarding_profile_and_defaults(
        hass,
        desk_live,
        {CONF_ESPHOME_DEVICE_ID: desk_live.id, CONF_DEVICE_GROUP: "auto"},
    )
    assert merged_live[CONF_DEVICE_GROUP] == "wall_panels"
    assert merged_live[CONF_BLE_BEACON_ENABLED] is False
    assert merged_live[CONF_DEFAULT_AREA] == "office"
    assert CONF_AUTO_GROUP_PENDING not in merged_live
    assert CONF_AUTO_BLE_PENDING not in merged_live

    merged_custom = _apply_onboarding_profile_and_defaults(
        hass,
        desk_live,
        {CONF_ESPHOME_DEVICE_ID: desk_live.id, CONF_DEVICE_GROUP: "custom"},
    )
    assert merged_custom[CONF_DEVICE_GROUP] == DEFAULT_DEVICE_GROUP

    cases = (
        (
            "desk_defer",
            "aa:bb:cc:22:00:02",
            "office",
            {"stationary": 1, "shape": "square", "w": 720, "h": 720},
            "wall_panels",
            False,
            "office",
        ),
        (
            "wrist_defer",
            "aa:bb:cc:22:00:03",
            "bedroom",
            {"stationary": 0, "wearable": 1, "shape": "rect", "w": 410, "h": 502},
            "wearables",
            True,
            "",
        ),
        (
            "pocket_defer",
            "aa:bb:cc:22:00:04",
            "kitchen",
            {"stationary": 0, "wearable": 0, "shape": "circle", "w": 466, "h": 466},
            "pocket_carry",
            True,
            "",
        ),
    )
    for slug, mac, area_id, hw_kw, want_group, want_ble, want_area in cases:
        dev, _ = make_esphome_device(hass, slug=slug, mac=mac, name=slug.title(), area_id=area_id, **hw_kw)
        res = await hass.config_entries.subentries.async_init(
            (entry.entry_id, SUBENTRY_DEVICE),
            context={"source": SOURCE_USER},
            data={CONF_ESPHOME_DEVICE_ID: dev.id, CONF_DEVICE_GROUP: "auto"},
        )
        await hass.async_block_till_done()
        assert res["type"] == FlowResultType.CREATE_ENTRY
        sub_coord = next(c for c in entry.runtime_data.coordinators.values() if c.esphome_device_id == dev.id)
        assert sub_coord.device_data.get(CONF_AUTO_GROUP_PENDING) is True
        assert sub_coord.device_data.get(CONF_AUTO_BLE_PENDING) is True

        await sub_coord.prefs.async_handle_device_hello(
            boot_id=f"boot_{slug}",
            manifest_raw=get_test_manifest(hass, dev.id),
            prefs_seq=0,
            dirty_prefs=None,
            client_seq=0,
        )
        assert sub_coord.device_group == want_group
        assert sub_coord.get_device_pref("screensaver_mode") == (
            "never" if hw_kw.get("stationary") else "docked_only"
        )
        assert sub_coord.presence.native_ble_tracking_enabled is want_ble
        assert str(sub_coord.get_opt(CONF_DEFAULT_AREA) or "") == want_area
        if not want_ble:
            assert sub_coord.presence.active_area_id == want_area
        assert CONF_AUTO_GROUP_PENDING not in sub_coord.device_data
        assert CONF_AUTO_BLE_PENDING not in sub_coord.device_data
        await hass.async_block_till_done()

    manual_desk, _ = make_esphome_device(
        hass,
        slug="manual_desk_defer",
        mac="aa:bb:cc:22:00:05",
        name="Manual Desk Defer",
        area_id="office",
        stationary=1,
        wearable=0,
        shape="square",
        w=720,
        h=720,
    )
    res_manual = await hass.config_entries.subentries.async_init(
        (entry.entry_id, SUBENTRY_DEVICE),
        context={"source": SOURCE_USER},
        data={
            CONF_ESPHOME_DEVICE_ID: manual_desk.id,
            CONF_DEVICE_GROUP: "wall_panels",
        },
    )
    await hass.async_block_till_done()
    assert res_manual["type"] == FlowResultType.CREATE_ENTRY
    manual_coord = next(
        c for c in entry.runtime_data.coordinators.values() if c.esphome_device_id == manual_desk.id
    )
    assert CONF_AUTO_GROUP_PENDING not in manual_coord.device_data
    assert manual_coord.device_data.get(CONF_AUTO_BLE_PENDING) is True
    await manual_coord.prefs.async_handle_device_hello(
        boot_id="boot_manual_desk_defer",
        manifest_raw=get_test_manifest(hass, manual_desk.id),
        prefs_seq=0,
        dirty_prefs=None,
        client_seq=0,
    )
    assert manual_coord.device_group == "wall_panels"
    assert manual_coord.get_device_pref("screensaver_mode") == "never"
    assert manual_coord.presence.native_ble_tracking_enabled is False
    assert str(manual_coord.get_opt(CONF_DEFAULT_AREA) or "") == "office"
    assert CONF_AUTO_BLE_PENDING not in manual_coord.device_data
    await hass.async_block_till_done()

    assert await hass.config_entries.async_unload(entry.entry_id) is True
