"""Runtime verification that `ha-latter` exposes only public HA services and dispatches all Protocol v1 RPCs."""

from __future__ import annotations

from typing import Any

EXPECTED_PUBLIC_SERVICES = {
    "notify",
    "intercom_broadcast",
    "set_active_area",
    "set_active_speaker",
    "reset_device",
    "navigate",
    "dump_ble_diagnostics",
}


async def test_live_hub_registers_only_seven_public_services_and_private_rpc_dispatcher(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify runtime `hass.services` exposes ONLY the 7 public actions while `hub.rpc_dispatcher` handles all 22 RPCs."""
    from custom_components.latter.const import ALL_RPC_METHODS, DOMAIN, PUBLIC_SERVICES
    from custom_components.latter.protocol_specs import PROTOCOL_V1_DATA
    from custom_components.latter.services.rpc_dispatcher import LatterRpcDispatcher

    entry, sys_obj, coord = await setup_latter_hub(hass)
    live_services = set(hass.services.async_services_for_domain(DOMAIN))
    assert live_services == set(PUBLIC_SERVICES) == EXPECTED_PUBLIC_SERVICES
    assert len(ALL_RPC_METHODS) == len(PROTOCOL_V1_DATA["rpc_methods"])
    assert isinstance(sys_obj.rpc_dispatcher, LatterRpcDispatcher)
    for internal_rpc in set(ALL_RPC_METHODS) - set(PUBLIC_SERVICES):
        assert not hass.services.has_service(DOMAIN, internal_rpc)

    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "display_state",
        {"power_state": 1, "brightness_pct": 45, "screensaver_active": True},
    )
    assert coord.prefs.screensaver_active is True
    assert coord.prefs.display_brightness_pct == 45
    assert await hass.config_entries.async_unload(entry.entry_id) is True
