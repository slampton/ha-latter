"""Golden real-HA QueryBus fixture generator & drift guard for Studio E2E (`frontend_src/e2e/fixtures/`).

Run with `UPDATE_GOLDEN_FIXTURES=1 pytest tests/test_studio_golden_fixtures.py` (or
`python tools/gen_e2e_fixtures.py`) to regenerate committed JSON snapshots from live `QueryBus`.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from custom_components.latter.const import (
    CONF_ASSIGNED_PERSON,
    CONF_BLE_AUTO_SWITCH,
    CONF_BLE_BEACON_UUID,
    CONF_DEFAULT_AREA,
    CONF_DEFAULT_SPEAKER,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_NATIVE_BLE_TRACKING,
    CONF_SYNC_DEVICE_AREA,
    DOMAIN,
    STUDIO_REV,
    SUBENTRY_DEVICE,
)
from custom_components.latter.studio.bus import get_query_bus
from custom_components.latter.studio.state_gates import ActorContext
from tests.conftest import FRONTEND_DIR, NODE_BIN, run_studio_node_esm
from tests.helpers import (
    add_mock_entry,
    ensure_area,
    ensure_bluetooth_manager,
    ensure_floor,
    flush_debouncers,
    get_test_manifest,
    make_subentry_dict,
    prepare_latter_dependencies,
    seed_device_hello_manifest,
)

GOLDEN_DIR = FRONTEND_DIR / "e2e" / "fixtures"
_SIGNED_SIG_RE = re.compile(r"([?&]sig=)[^&\"]+")
_WP_TOK_RE = re.compile(r"([?&]v=)[^&\"]+")


def _sanitize_golden(obj: Any, *, key_name: str = "") -> Any:
    """Deterministically normalize volatile runtime fields (HA version, random IDs, HMAC tokens)."""
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k in sorted(obj):
            v = obj[k]
            if k == "ha_version" and isinstance(v, str):
                out[k] = "<HA_VERSION>"
            elif k in ("esphome_device_id", "latter_device_id") and isinstance(v, str) and v:
                out[k] = f"<{k}>"
            elif k == "wallpaper_token":
                out[k] = "<WALLPAPER_TOKEN>"
            elif k in ("captured_at", "ts") and isinstance(v, str) and v:
                out[k] = "<TIMESTAMP>"
            else:
                out[k] = _sanitize_golden(v, key_name=k)
        return out
    if isinstance(obj, list):
        return [_sanitize_golden(item, key_name=key_name) for item in obj]
    if isinstance(obj, str):
        s = _SIGNED_SIG_RE.sub(r"\1<SIG>", obj)
        s = _WP_TOK_RE.sub(r"\1<TOK>", s)
        return s
    return obj


async def build_golden_querybus_snapshots(
    hass: Any, make_esphome_device: Any
) -> tuple[Any, dict[str, dict[str, Any]]]:
    """Spin up a real multi-device Latter hub and capture canonical `QueryBus` snapshots."""
    await prepare_latter_dependencies(hass)
    await ensure_bluetooth_manager(hass)

    f1 = ensure_floor(hass, "Main Floor", floor_id="main_floor", level=1)
    ensure_area(hass, "Harbor Studio", area_id="harbor_studio", floor_id=f1.floor_id)
    ensure_area(hass, "Kitchen", area_id="kitchen", floor_id=f1.floor_id)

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
                CONF_NATIVE_BLE_TRACKING: False,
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
                CONF_NATIVE_BLE_TRACKING: True,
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
    admin = ActorContext(user_id="golden_admin", role="admin", site_scope="*", origin="studio")

    raw_snapshots: dict[str, dict[str, Any]] = {
        "studio_state_desk.json": qbus.query(
            "resource_snapshot",
            {
                "resources": ["system", "device/sub_desk", "groups", "presence", "photos", "discovered"],
                "subentry_id": "sub_desk",
                "include_catalog": True,
                "include_locale": False,
            },
            actor=admin,
        ),
        "studio_state_pocket.json": qbus.query(
            "resource_snapshot",
            {
                "resources": ["system", "device/sub_pocket", "groups", "presence", "photos"],
                "subentry_id": "sub_pocket",
                "include_catalog": False,
                "include_locale": False,
            },
            actor=admin,
        ),
        "studio_state_system.json": qbus.query(
            "resource_snapshot",
            {
                "resources": ["system", "groups", "discovered", "photos"],
                "include_catalog": True,
                "include_locale": False,
            },
            actor=admin,
        ),
        "query_presence.json": qbus.query("presence", {}, actor=admin),
        "query_photos.json": qbus.query("photos", {}, actor=admin),
    }
    sanitized = {name: _sanitize_golden(data) for name, data in raw_snapshots.items()}
    return entry, sanitized


async def test_golden_querybus_fixtures_match_live_output_and_e2e_mock_keys(
    hass: Any, make_esphome_device: Any
) -> None:
    """Assert committed `e2e/fixtures/*.json` stay in lockstep with live `QueryBus` and E2E mock payloads."""
    entry, snapshots = await build_golden_querybus_snapshots(hass, make_esphome_device)
    try:
        update_mode = os.environ.get("UPDATE_GOLDEN_FIXTURES") == "1"
        GOLDEN_DIR.mkdir(parents=True, exist_ok=True)

        for filename, payload in snapshots.items():
            target = GOLDEN_DIR / filename
            rendered = json.dumps(payload, indent=2, sort_keys=True) + "\n"
            if update_mode:
                target.write_text(rendered, encoding="utf-8")
                continue
            assert target.is_file(), (
                f"Missing golden E2E fixture {target.name}; run `python tools/gen_e2e_fixtures.py`"
            )
            committed = json.loads(target.read_text(encoding="utf-8"))
            assert committed == payload, (
                f"Golden QueryBus fixture {target.name} drifted from live backend output; "
                "regenerate via `python tools/gen_e2e_fixtures.py`"
            )

        # Verify studio_rev and session metadata on golden snapshots
        desk = snapshots["studio_state_desk.json"]
        assert desk["studio_rev"] == STUDIO_REV
        assert desk["session"]["role"] == "admin"
        assert "system.read" in desk["session"]["permissions"]
        assert "device/sub_desk" in desk["subscribed_resources"]

        # Verify Playwright E2E mock builder (`studio-payload.ts`) exposes all canonical top-level keys
        if NODE_BIN:
            mock_keys = set(
                run_studio_node_esm(
                    """
                    import { createDefaultMockHubState } from "./e2e/studio-fixtures.js";
                    import { buildPayloadFromHub } from "./e2e/studio-payload.js";
                    const hub = createDefaultMockHubState();
                    const payload = buildPayloadFromHub(hub, "sub_desk", { includeLogs: true });
                    process.stdout.write(JSON.stringify(Object.keys(payload).sort()));
                    """
                )
            )
            golden_keys = set(desk.keys()) - {"locale_strings"}
            missing_in_mock = sorted(golden_keys - mock_keys)
            assert not missing_in_mock, (
                f"E2E mock studio-payload.ts is missing canonical QueryBus keys: {missing_in_mock}"
            )
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True
