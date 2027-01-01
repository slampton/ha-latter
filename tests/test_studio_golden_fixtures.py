"""In-memory real-HA `QueryBus` <-> Studio E2E `buildPayloadFromHub` contract and key parity suite."""

from __future__ import annotations

from typing import Any

from custom_components.latter.const import (
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_BEACON_ENABLED,
    CONF_BLE_BEACON_UUID,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_SYNC_DEVICE_AREA,
    DOMAIN,
    STUDIO_REV,
    SUBENTRY_DEVICE,
)
from custom_components.latter.studio.bus import get_query_bus
from custom_components.latter.studio.state_gates import ActorContext
from tests.conftest import NODE_BIN, run_studio_node_esm
from tests.helpers import (
    add_mock_entry,
    ensure_area,
    ensure_bluetooth_manager,
    ensure_floor,
    flush_debouncers,
    get_test_manifest,
    make_subentry_dict,
    prepare_latter_dependencies,
    seed_ble_proxies,
    seed_device_hello_manifest,
)


async def build_golden_querybus_snapshots(
    hass: Any, make_esphome_device: Any
) -> tuple[Any, dict[str, dict[str, Any]]]:
    """Spin up a real multi-device Latter hub and capture in-memory `QueryBus` snapshots."""
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)

    f1 = ensure_floor(hass, "Main Floor", floor_id="main_floor", level=1)
    ensure_area(hass, "Harbor Studio", area_id="harbor_studio", floor_id=f1.floor_id)
    ensure_area(hass, "Kitchen", area_id="kitchen", floor_id=f1.floor_id)
    await seed_ble_proxies(
        hass,
        [
            ("harbor_proxy", "aa:bb:cc:00:00:11", "Harbor Proxy", "harbor_studio"),
            ("kitchen_proxy", "aa:bb:cc:00:00:22", "Kitchen Proxy", "kitchen"),
        ],
    )

    hass.states.async_set(
        "person.alex",
        "home",
        {"friendly_name": "Alex"},
    )
    hass.states.async_set(
        "weather.harbor",
        "sunny",
        {"temperature": 70, "humidity": 52, "friendly_name": "Harbor Weather"},
    )

    desk_dev, desk_mac = make_esphome_device(
        hass,
        slug="desk_assistant",
        mac="aa:bb:cc:11:22:01",
        name="Desk Assistant",
        area_id="harbor_studio",
        stationary=1,
        w=720,
        h=720,
        shape="square",
    )
    pocket_dev, pocket_mac = make_esphome_device(
        hass,
        slug="pocket_assistant",
        mac="aa:bb:cc:11:22:02",
        name="Pocket Assistant",
        area_id="kitchen",
        stationary=0,
        w=466,
        h=466,
        shape="circle",
    )

    subentries_data = [
        make_subentry_dict(
            {
                CONF_ESPHOME_DEVICE_ID: desk_dev.id,
                "mac": desk_mac,
                CONF_DEVICE_SLUG: "desk_assistant",
                CONF_DEFAULT_AREA: "harbor_studio",
                CONF_DEFAULT_SPEAKER: "media_player.desk_assistant_music",
                CONF_BLE_BEACON_ENABLED: False,
                CONF_BLE_AUTO_SWITCH: False,
                CONF_BLE_BEACON_UUID: "11111111-2222-4333-8444-555555555501",
                CONF_SYNC_DEVICE_AREA: False,
            },
            subentry_type=SUBENTRY_DEVICE,
            title="Desk Assistant",
            unique_id=desk_mac,
            subentry_id="sub_desk",
        ),
        make_subentry_dict(
            {
                CONF_ESPHOME_DEVICE_ID: pocket_dev.id,
                "mac": pocket_mac,
                CONF_DEVICE_SLUG: "pocket_assistant",
                CONF_DEFAULT_AREA: "kitchen",
                CONF_DEFAULT_SPEAKER: "media_player.pocket_assistant_music",
                CONF_ASSIGNED_PERSON: "person.alex",
                CONF_BLE_BEACON_ENABLED: True,
                CONF_BLE_AUTO_SWITCH: True,
                CONF_BLE_BEACON_UUID: "11111111-2222-4333-8444-555555555502",
                CONF_SYNC_DEVICE_AREA: True,
            },
            subentry_type=SUBENTRY_DEVICE,
            title="Pocket Assistant",
            unique_id=pocket_mac,
            subentry_id="sub_pocket",
        ),
    ]
    await seed_device_hello_manifest(
        hass, "sub_desk", get_test_manifest(hass, desk_dev.id)
    )
    await seed_device_hello_manifest(
        hass, "sub_pocket", get_test_manifest(hass, pocket_dev.id)
    )

    entry = add_mock_entry(
        hass,
        entry_id="entry_latter_hub",
        domain=DOMAIN,
        title="Latter",
        data={},
        subentries_data=subentries_data,
        unique_id=DOMAIN,
    )
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()
    await flush_debouncers(hass)

    qbus = get_query_bus(hass)
    admin = ActorContext(
        user_id="golden_admin", role="admin", site_scope="*", origin="studio"
    )

    snapshots: dict[str, dict[str, Any]] = {
        "desk_full": qbus.query(
            "resource_snapshot",
            {
                "resources": [
                    "system",
                    "device/sub_desk",
                    "groups",
                    "presence",
                    "photos",
                    "discovered",
                ],
                "subentry_id": "sub_desk",
                "include_catalog": True,
                "include_locale": False,
            },
            actor=admin,
        ),
        "pocket_nocat": qbus.query(
            "resource_snapshot",
            {
                "resources": [
                    "system",
                    "device/sub_pocket",
                    "groups",
                    "presence",
                    "photos",
                ],
                "subentry_id": "sub_pocket",
                "include_catalog": False,
                "include_locale": False,
            },
            actor=admin,
        ),
        "system_only": qbus.query(
            "resource_snapshot",
            {
                "resources": ["system", "groups", "discovered", "photos"],
                "include_catalog": True,
                "include_locale": False,
            },
            actor=admin,
        ),
        "presence": qbus.query(
            "resource_snapshot",
            {
                "resources": ["presence"],
                "include_catalog": False,
                "include_locale": False,
            },
            actor=admin,
        ),
        "photos": qbus.query(
            "resource_snapshot",
            {
                "resources": ["photos"],
                "include_catalog": False,
                "include_locale": False,
            },
            actor=admin,
        ),
    }
    return entry, snapshots


async def test_in_memory_querybus_and_e2e_payload_contract_parity(
    hass: Any, make_esphome_device: Any
) -> None:
    """Assert live `QueryBus` snapshots and `buildPayloadFromHub` share canonical payload keys in memory."""
    entry, snapshots = await build_golden_querybus_snapshots(hass, make_esphome_device)
    try:
        desk = snapshots["desk_full"]
        pocket = snapshots["pocket_nocat"]
        sys_only = snapshots["system_only"]
        presence = snapshots["presence"]
        photos = snapshots["photos"]

        assert desk["studio_rev"] == STUDIO_REV
        assert desk["subentry_id"] == "sub_desk"
        assert desk["session"]["role"] == "admin"
        assert "system.read" in desk["session"]["permissions"]
        assert "device/sub_desk" in desk["subscribed_resources"]
        assert "catalog" in desk
        assert "discovered_ble_devices" in desk

        assert pocket["subentry_id"] == "sub_pocket"
        assert "catalog" not in pocket
        assert "discovered_ble_devices" not in pocket

        assert sys_only["subentry_id"] == ""
        assert sys_only.get("device_photo_previews") is None
        assert len(presence["live"]["area_presence_grid"]) >= 2
        assert isinstance(photos["photo_collections"], list)
        assert isinstance(photos["photo_library_counts"], dict)
        assert isinstance(photos["wallpaper_token"], (int, str))

        if NODE_BIN:
            mock_shape = run_studio_node_esm(
                """
                import { createDefaultMockHubState } from "./e2e/studio-fixtures.js";
                import { buildPayloadFromHub } from "./e2e/studio-payload.js";
                const hub = createDefaultMockHubState();
                const full = buildPayloadFromHub(hub, "sub_desk", {
                  includeLogs: true,
                  includeCatalog: true,
                  includeDiscoveredBle: true,
                });
                const nocat = buildPayloadFromHub(hub, "sub_pocket", {
                  includeCatalog: false,
                  includeDiscoveredBle: false,
                });
                process.stdout.write(JSON.stringify({
                  studioRev: full.studio_rev,
                  fullKeys: Object.keys(full).sort(),
                  nocatKeys: Object.keys(nocat).sort(),
                  catalogKeys: Object.keys(full.catalog || {}).sort(),
                  systemInfoKeys: Object.keys(full.system_info || {}).sort(),
                  sessionKeys: Object.keys(full.session || {}).sort(),
                  linksKeys: Object.keys(full.links || {}).sort(),
                  previewKeys: Object.keys(full.device_photo_previews || {}).sort(),
                }));
                """
            )
            assert mock_shape["studioRev"] == STUDIO_REV
            live_full_keys = set(desk.keys()) - {"locale_strings"}
            mock_full_keys = set(mock_shape["fullKeys"])
            missing_in_mock = sorted(live_full_keys - mock_full_keys)
            assert not missing_in_mock, (
                f"studio-payload.ts is missing canonical QueryBus keys: {missing_in_mock}"
            )
            live_nocat_keys = set(pocket.keys()) - {"locale_strings"}
            mock_nocat_keys = set(mock_shape["nocatKeys"])
            assert not sorted(live_nocat_keys - mock_nocat_keys)
            assert "catalog" not in mock_nocat_keys
            assert "discovered_ble_devices" not in mock_nocat_keys
            assert set(mock_shape["catalogKeys"]) <= set(desk["catalog"].keys())
            assert set(mock_shape["systemInfoKeys"]) <= set(desk["system_info"].keys())
            assert set(mock_shape["sessionKeys"]) == set(desk["session"].keys())
            assert set(mock_shape["linksKeys"]) == set(desk["links"].keys())
            assert set(mock_shape["previewKeys"]) == set(
                desk["device_photo_previews"].keys()
            )
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
