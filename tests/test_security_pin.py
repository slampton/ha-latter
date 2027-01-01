"""Tests for 3-tier security PIN policy, PBKDF2 verification, Sendspin MA auto-linking, and MA cache coalescing."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, issue_registry as ir
import pytest

from custom_components.latter.config_flow import _apply_onboarding_profile_and_defaults
from custom_components.latter.const import (
    CONF_ALARM_ENTITIES,
    CONF_DEFAULT_AREA,
    CONF_DEVICE_SLUG,
    CONF_ESPHOME_DEVICE_ID,
    CONF_GARAGE_ENTITIES,
    CONF_LOCK_ENTITIES,
    CONF_MA_PLAYER_ENTITY,
    CONF_SECURITY_PIN_HASH,
    CONF_SECURITY_PIN_POLICY,
    RPC_AREA_ACTION,
    STUDIO_REV,
    SUBENTRY_DEVICE,
)
from custom_components.latter.coordinator.protocol_transport import CoordinatorTransport
from custom_components.latter.coordinator.runtime import apply_stored_runtime, build_persisted_snapshot
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.media import (
    linking as linking_mod,
    state_payload as state_payload_mod,
)
from custom_components.latter.media.linking import (
    async_heal_coordinator_ma_links,
    async_set_ma_player_link,
    clear_ma_counterpart_cache,
    resolve_ma_counterpart_entity,
)
from custom_components.latter.media.state_payload import build_active_media_payload
from custom_components.latter.protocol_policy import (
    MAX_PIN_LEN,
    MIN_PIN_LEN,
    PinLockoutTracker,
    PinWrapError,
    check_perimeter_action_allowed,
    derive_pin_session_key,
    hash_security_pin,
    is_sensitive_perimeter_action,
    unwrap_pin_code,
    verify_security_pin,
    wrap_pin_code,
)
from custom_components.latter.services.rpc_dispatcher import async_dispatch_bound_rpc
from tests.helpers import (
    TEST_CORE_REV,
    add_mock_entry,
    call_ws,
    get_service_calls,
    make_subentry,
    make_ws_connection,
    mock_service,
    register_device,
    register_entity,
)


async def test_three_tier_security_pin_policy_and_pbkdf2_verification(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify auto/allow/require_pin/block policies across locks, alarms, and garage covers."""
    entry, sys_obj, coord = await setup_latter_hub(hass)
    hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})
    hass.states.async_set(
        "alarm_control_panel.home_alarm", "armed_away", {"friendly_name": "Home Alarm"}
    )
    hass.states.async_set(
        "cover.garage_door",
        "closed",
        {"device_class": "garage", "friendly_name": "Garage Door"},
    )

    # Hash & verify PBKDF2-HMAC-SHA256 PIN
    pin_hash = hash_security_pin("2580")
    assert verify_security_pin("2580", pin_hash) is True
    assert verify_security_pin("9999", pin_hash) is False
    assert verify_security_pin("abcd", pin_hash) is False
    with pytest.raises(ValueError):
        hash_security_pin("12")  # <4 digits rejected

    # Store system PIN hash and authorize perimeter entities in Home Hub
    global_cfg = get_global_config(hass)
    global_cfg[CONF_SECURITY_PIN_HASH] = pin_hash
    global_cfg[CONF_LOCK_ENTITIES] = ["lock.front_door"]
    global_cfg[CONF_ALARM_ENTITIES] = ["alarm_control_panel.home_alarm"]
    global_cfg[CONF_GARAGE_ENTITIES] = ["cover.garage_door"]

    # Stationary hardware manifest with "auto" -> requires PIN on unlock/disarm/open_cover(garage)
    coord.runtime.hello_manifest = {**coord.hardware_manifest, "stationary": 1}
    assert coord.prefs.security_pin_policy == "require_pin"

    # Closing/locking/arming verbs NEVER require a PIN
    assert is_sensitive_perimeter_action("lock", "lock") is False
    assert is_sensitive_perimeter_action("alarm_control_panel", "arm_away") is False
    assert (
        is_sensitive_perimeter_action("cover", "close_cover", device_class="garage")
        is False
    )
    assert is_sensitive_perimeter_action("lock", "unlock") is True
    assert check_perimeter_action_allowed(
        "require_pin", provided_code="2580", stored_pin_hash=pin_hash
    ) == (True, "")

    assert coord.transport.refresh_pin_session_key() is True
    nonce_seq = 0

    def _wrap(ent: str, act: str, pin: str) -> str:
        nonlocal nonce_seq
        nonce_seq += 1
        return wrap_pin_code(
            coord.transport.pin_key_id,
            coord.transport.pin_key_bytes,
            nonce_seq,
            ent,
            act,
            pin,
        )

    # Unlock without PIN -> security_pin_required
    with pytest.raises(ServiceValidationError) as exc_req:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "action": "unlock",
                "entity_id": "lock.front_door",
            },
        )
    assert exc_req.value.translation_key == "security_pin_required"

    # Unlock with wrong PIN -> security_pin_invalid
    with pytest.raises(ServiceValidationError) as exc_bad:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "action": "unlock",
                "entity_id": "lock.front_door",
                "code": _wrap("lock.front_door", "unlock", "0000"),
            },
        )
    assert exc_bad.value.translation_key == "security_pin_invalid"

    # Unlock with valid PIN -> succeeds!
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        "area_action",
        {
            "action": "unlock",
            "entity_id": "lock.front_door",
            "code": _wrap("lock.front_door", "unlock", "2580"),
        },
    )
    assert any(
        c.domain == "lock" and c.service == "unlock" for c in get_service_calls(hass)
    )

    # Policy = "block" rejects even when valid PIN is supplied
    sub = entry.subentries["sub_pocket"]
    blocked_data = {**sub.data, CONF_SECURITY_PIN_POLICY: "block"}
    hass.config_entries.async_update_subentry(entry, sub, data=blocked_data)
    await hass.async_block_till_done()
    coord.subentry = entry.subentries["sub_pocket"]
    await coord.async_apply_options()

    with pytest.raises(ServiceValidationError) as exc_blk:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            "area_action",
            {
                "action": "open_cover",
                "entity_id": "cover.garage_door",
                "code": _wrap("cover.garage_door", "open_cover", "2580"),
            },
        )
    assert exc_blk.value.translation_key == "security_action_blocked"

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_sendspin_mass_players_mac_auto_links_twin_boards_and_heals_cross_link(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify MA 2.10 `universal_player` (`up...`) auto-links twin same-model boards via `mass.players` MACs without cross-linking."""
    entry, _sys_obj_init, _pocket_coord = await setup_latter_hub(hass)
    issue_reg = ir.async_get(hass)

    # Set up Music Assistant entry with runtime `mass.players` holding Sendspin MACs (HA Device Registry has connections=[])
    mass_players: dict[str, Any] = {
        "up4a1a675f": SimpleNamespace(
            player_id="up4a1a675f",
            device_info=SimpleNamespace(
                mac_address="E8:F6:0A:E0:F2:FE",
                identifiers={"mac_address": "E8:F6:0A:E0:F2:FE"},
            ),
            protocols=[],
            output_protocols=[],
        ),
        "up94060b4a": SimpleNamespace(
            player_id="up94060b4a",
            device_info=SimpleNamespace(
                mac_address="E8:F6:0A:E0:F2:DA",
                identifiers={"mac_address": "E8:F6:0A:E0:F2:DA"},
            ),
            protocols=[],
            output_protocols=[],
        ),
    }
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="ma_sendspin_twins",
        data={},
    )
    ma_entry.runtime_data = SimpleNamespace(mass=SimpleNamespace(players=mass_players))

    ma_desk_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        entry_domain="music_assistant",
        identifiers={("music_assistant", "up4a1a675f")},
        name="Desk Assistant",
        manufacturer="Latter",
        model="desk-assistant-p4-86",
    )
    ma_garage_dev = register_device(
        hass,
        config_entry_id=ma_entry.entry_id,
        entry_domain="music_assistant",
        identifiers={("music_assistant", "up94060b4a")},
        name="Garage Assistant",
        manufacturer="Latter",
        model="desk-assistant-p4-86",
    )
    register_entity(
        hass,
        "media_player.desk_assistant",
        platform="music_assistant",
        unique_id="up4a1a675f",
        device_id=ma_desk_dev.id,
        config_entry=ma_entry,
    )
    register_entity(
        hass,
        "media_player.garage_assistant",
        platform="music_assistant",
        unique_id="up94060b4a",
        device_id=ma_garage_dev.id,
        config_entry=ma_entry,
    )

    # Board 1: Desk Assistant (offline while Garage Assistant's Sendspin player comes online first!)
    esp_desk_entry = add_mock_entry(
        hass,
        domain="esphome",
        title="Desk Assistant",
        entry_id="esp_desk_p4",
        data={"device_name": "desk_assistant"},
    )
    esp_desk_dev = register_device(
        hass,
        config_entry_id=esp_desk_entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "e8:f6:0a:e0:f2:fe")},
        name="Desk Assistant",
        manufacturer="Latter",
        model="desk-assistant-p4-86",
        area_id="living_room",
    )
    register_entity(
        hass,
        "media_player.desk_assistant_music",
        platform="esphome",
        device_id=esp_desk_dev.id,
        config_entry=esp_desk_entry,
    )
    hass.states.async_set("media_player.desk_assistant_music", "unavailable", {})
    hass.states.async_set("media_player.desk_assistant", "unavailable", {})
    hass.states.async_set("media_player.garage_assistant", "idle", {})

    # Even before Garage Assistant is added to ESPHome, Pass 3 MUST NOT cross-link Desk Assistant to Garage Assistant!
    sub_desk = make_subentry(
        {
            CONF_ESPHOME_DEVICE_ID: esp_desk_dev.id,
            "mac": "e8:f6:0a:e0:f2:fe",
            CONF_DEVICE_SLUG: "desk_assistant",
            CONF_DEFAULT_AREA: "living_room",
            CONF_MA_PLAYER_ENTITY: "media_player.garage_assistant",
        },
        subentry_type=SUBENTRY_DEVICE,
        title="Desk Assistant",
        unique_id="latter_e8:f6:0a:e0:f2:fe",
        subentry_id="sub_desk_p4",
    )
    hass.config_entries.async_add_subentry(entry, sub_desk)
    await hass.async_block_till_done()

    # Board 2: Garage Assistant (exact same manufacturer & model: Latter / desk-assistant-p4-86)
    esp_garage_entry = add_mock_entry(
        hass,
        domain="esphome",
        title="Garage Assistant",
        entry_id="esp_garage_p4",
        data={"device_name": "garage_assistant"},
    )
    esp_garage_dev = register_device(
        hass,
        config_entry_id=esp_garage_entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "e8:f6:0a:e0:f2:da")},
        name="Garage Assistant",
        manufacturer="Latter",
        model="desk-assistant-p4-86",
        area_id="garage",
    )
    register_entity(
        hass,
        "media_player.garage_assistant_music",
        platform="esphome",
        device_id=esp_garage_dev.id,
        config_entry=esp_garage_entry,
    )
    hass.states.async_set("media_player.garage_assistant_music", "idle", {})

    # Onboarding Garage Assistant auto-populates `ma_player_entity` directly from Sendspin MAC!
    clear_ma_counterpart_cache(hass)
    onboarded_data = _apply_onboarding_profile_and_defaults(
        hass, esp_garage_dev, {"device_group": "auto"}, rebind_hardware=True
    )
    assert onboarded_data[CONF_MA_PLAYER_ENTITY] == "media_player.garage_assistant"

    sub_garage = make_subentry(
        {k: v for k, v in onboarded_data.items() if k != CONF_MA_PLAYER_ENTITY},
        subentry_type=SUBENTRY_DEVICE,
        title="Garage Assistant",
        unique_id="latter_e8:f6:0a:e0:f2:da",
        subentry_id="sub_garage_p4",
    )
    hass.config_entries.async_add_subentry(entry, sub_garage)
    await hass.async_block_till_done()

    async_heal_coordinator_ma_links(hass)
    sys_obj = entry.runtime_data
    coord_desk = sys_obj.coordinators["sub_desk_p4"]
    coord_garage = sys_obj.coordinators["sub_garage_p4"]

    assert (
        resolve_ma_counterpart_entity(hass, "media_player.garage_assistant_music")
        == "media_player.garage_assistant"
    )
    assert coord_garage.get_opt(CONF_MA_PLAYER_ENTITY) == "media_player.garage_assistant"
    assert not any("sub_garage_p4" in k[1] for k in issue_reg.issues)

    # And Desk Assistant's cross-linked `media_player.garage_assistant` self-healed back to `media_player.desk_assistant`!
    assert (
        resolve_ma_counterpart_entity(hass, "media_player.desk_assistant_music")
        == "media_player.desk_assistant"
    )
    assert coord_desk.get_opt(CONF_MA_PLAYER_ENTITY) == "media_player.desk_assistant"
    assert not any("sub_desk_p4" in k[1] for k in issue_reg.issues)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_firmware_flash_and_reboot_stagger_never_flashes_transient_ma_repair(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify firmware flash / restart staggered reconnects never briefly raise `link_ma_player`."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    issue_reg = ir.async_get(hass)

    # Register another always-online MA speaker in the Site so `live_candidates` is non-empty
    ma_entry = add_mock_entry(
        hass,
        domain="music_assistant",
        title="Music Assistant",
        entry_id="ma_reboot_test",
        data={},
    )
    mass_players: dict[str, Any] = {
        "up_pocket": SimpleNamespace(
            player_id="up_pocket",
            device_info=SimpleNamespace(
                mac_address="AA:BB:CC:DD:EE:01",
                identifiers={"mac_address": "AA:BB:CC:DD:EE:01"},
            ),
            protocols=[],
            output_protocols=[],
        ),
        "up_hifi": SimpleNamespace(
            player_id="up_hifi",
            device_info=SimpleNamespace(mac_address=None, identifiers={}),
            protocols=[],
            output_protocols=[],
        ),
    }
    ma_entry.runtime_data = SimpleNamespace(mass=SimpleNamespace(players=mass_players))

    for uid, eid, name in (
        ("up_pocket", "media_player.pocket_ma", "Pocket Assistant"),
        ("up_hifi", "media_player.site_hifi", "Site HiFi"),
    ):
        d = register_device(
            hass,
            config_entry_id=ma_entry.entry_id,
            entry_domain="music_assistant",
            identifiers={("music_assistant", uid)},
            name=name,
            manufacturer="Latter",
        )
        register_entity(
            hass,
            eid,
            platform="music_assistant",
            unique_id=uid,
            device_id=d.id,
            config_entry=ma_entry,
        )

    hass.states.async_set(coord.local_speaker, "idle", {})
    hass.states.async_set("media_player.site_hifi", "idle", {})
    hass.states.async_set("media_player.pocket_ma", "idle", {})
    await hass.async_block_till_done()

    assert (
        resolve_ma_counterpart_entity(hass, coord.local_speaker)
        == "media_player.pocket_ma"
    )
    assert not any("link_ma_player" in k[1] for k in issue_reg.issues)

    # 1) Simulate Sendspin detaching on reboot (`device_info` loses MAC while detached, MA entity goes `unavailable`
    #    BEFORE ESPHome's `local_speaker` marks itself `unavailable`):
    mass_players["up_pocket"].device_info = SimpleNamespace(
        mac_address=None, identifiers={}
    )
    hass.states.async_set("media_player.pocket_ma", "unavailable", {})
    await hass.async_block_till_done()
    assert not any("link_ma_player" in k[1] for k in issue_reg.issues)

    # 2) ESPHome Native API drops, then reconnects FIRST (`unavailable` -> `idle`) while Sendspin is still `unavailable`:
    hass.states.async_set(coord.local_speaker, "unavailable", {})
    await hass.async_block_till_done()
    hass.states.async_set(coord.local_speaker, "idle", {})
    await hass.async_block_till_done()
    assert (
        resolve_ma_counterpart_entity(hass, coord.local_speaker)
        == "media_player.pocket_ma"
    )
    assert not any("link_ma_player" in k[1] for k in issue_reg.issues)

    # 3) Also test a manually-linked non-MAC MA speaker (`media_player.site_hifi`) bouncing across reboot:
    await async_set_ma_player_link(hass, coord, "media_player.site_hifi")
    hass.states.async_set("media_player.site_hifi", "unavailable", {})
    await hass.async_block_till_done()
    assert (
        resolve_ma_counterpart_entity(hass, coord.local_speaker)
        == "media_player.site_hifi"
    )
    assert not any("link_ma_player" in k[1] for k in issue_reg.issues)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_ma_2_10_encrypted_sendspin_client_id_and_nth_twin_bijection(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify MA 2.10.12 encrypted Sendspin (`output_protocols` client_id, empty `identifiers`) + Nth twin bijection."""
    entry, _sys_obj_init, _pocket_coord = await setup_latter_hub(hass)
    issue_reg = ir.async_get(hass)

    # Exact MA 2.10.12 shape: `device_info.identifiers == {}` (no MAC!), encrypted Sendspin `client_id` in `output_protocols`
    mass_players: dict[str, Any] = {
        "up4a1a675f": SimpleNamespace(
            player_id="up4a1a675f",
            provider="universal_player--inst",
            device_info=SimpleNamespace(mac_address=None, identifiers={}),
            protocols=[],
            output_protocols=[
                SimpleNamespace(
                    output_protocol_id="ss_noise_key_desk_01",
                    protocol_domain="sendspin",
                    derived_from=None,
                )
            ],
        ),
        "up94060b4a": SimpleNamespace(
            player_id="up94060b4a",
            provider="universal_player--inst",
            device_info=SimpleNamespace(mac_address=None, identifiers={}),
            protocols=[],
            output_protocols=[
                SimpleNamespace(
                    output_protocol_id="ss_noise_key_garage_02",
                    protocol_domain="sendspin",
                    derived_from=None,
                )
            ],
        ),
        "upefc5c691": SimpleNamespace(
            player_id="upefc5c691",
            provider="universal_player--inst",
            device_info=SimpleNamespace(mac_address=None, identifiers={}),
            protocols=[],
            output_protocols=[
                SimpleNamespace(
                    output_protocol_id="ss_noise_key_test_03",
                    protocol_domain="sendspin",
                    derived_from=None,
                )
            ],
        ),
    }
    ma_entry = add_mock_entry(
        hass, domain="music_assistant", title="Music Assistant", entry_id="ma_210_sendspin", data={}
    )
    ma_entry.runtime_data = SimpleNamespace(mass=SimpleNamespace(players=mass_players))

    boards = [
        ("desk_assistant", "Desk Assistant", "e8:f6:0a:e0:f2:fe", "ss_noise_key_desk_01", "up4a1a675f", "media_player.desk_assistant", "unavailable"),
        ("garage_assistant", "Garage Assistant", "e8:f6:0a:e0:f2:da", "ss_noise_key_garage_02", "up94060b4a", "media_player.garage_assistant", "idle"),
        ("test_assistant", "Test Assistant", "30:ed:a0:e2:3d:92", "ss_noise_key_test_03", "upefc5c691", "media_player.desk_assistant_2", "idle"),
    ]
    esp_devs: dict[str, Any] = {}
    for slug, title, mac, ss_cid, ma_uid, ma_eid, st in boards:
        ma_dev = register_device(
            hass, config_entry_id=ma_entry.entry_id, entry_domain="music_assistant",
            identifiers={("music_assistant", ma_uid)}, name=title, manufacturer="Latter", model="desk-assistant-p4-86",
        )
        register_entity(
            hass, ma_eid, platform="music_assistant", unique_id=ma_uid, device_id=ma_dev.id, config_entry=ma_entry,
        )
        hass.states.async_set(ma_eid, st, {"friendly_name": title})

        esp_ce = add_mock_entry(hass, domain="esphome", title=title, entry_id=f"esp_{slug}", data={"device_name": slug})
        esp_ce.runtime_data = SimpleNamespace(
            device_capabilities=SimpleNamespace(sendspin=SimpleNamespace(client_id=ss_cid, feature_flags=1))
        )
        esp_d = register_device(
            hass, config_entry_id=esp_ce.entry_id, connections={(dr.CONNECTION_NETWORK_MAC, mac)},
            name=title, manufacturer="Latter", model="desk-assistant-p4-86",
        )
        esp_devs[slug] = esp_d
        register_entity(hass, f"media_player.{slug}_music", platform="esphome", device_id=esp_d.id, config_entry=esp_ce)
        hass.states.async_set(f"media_player.{slug}_music", st, {})

    # 1) Even when ALL THREE `desk-assistant-p4-86` boards are unbound simultaneously, encrypted Sendspin `client_id`
    #    auto-discovers each board's exact `universal_player` entity 1-to-1 with zero ambiguity!
    clear_ma_counterpart_cache(hass)
    for slug, _title, _mac, _ss_cid, _ma_uid, expected_ma_eid, _st in boards:
        onboarded = _apply_onboarding_profile_and_defaults(
            hass, esp_devs[slug], {"device_group": "auto"}, rebind_hardware=True
        )
        assert onboarded[CONF_MA_PLAYER_ENTITY] == expected_ma_eid

    # 2) Also verify Nth-twin unbound bijection when `mass` client is temporarily unavailable during onboarding
    #    while Desk Assistant (offline) and Garage Assistant (online) are already bound in Latter:
    ma_entry.runtime_data = None
    clear_ma_counterpart_cache(hass)
    for slug, title, mac, ma_eid in (
        (
            "desk_assistant",
            "Desk Assistant",
            "e8:f6:0a:e0:f2:fe",
            "media_player.desk_assistant",
        ),
        (
            "garage_assistant",
            "Garage Assistant",
            "e8:f6:0a:e0:f2:da",
            "media_player.garage_assistant",
        ),
    ):
        sub = make_subentry(
            {
                CONF_ESPHOME_DEVICE_ID: esp_devs[slug].id,
                "mac": mac,
                CONF_DEVICE_SLUG: slug,
                CONF_MA_PLAYER_ENTITY: ma_eid,
            },
            subentry_type=SUBENTRY_DEVICE,
            title=title,
            unique_id=f"latter_{mac}",
            subentry_id=f"sub_{slug}",
        )
        hass.config_entries.async_add_subentry(entry, sub)
    await hass.async_block_till_done()

    onboarded_test = _apply_onboarding_profile_and_defaults(
        hass, esp_devs["test_assistant"], {"device_group": "auto"}, rebind_hardware=True
    )
    assert onboarded_test[CONF_MA_PLAYER_ENTITY] == "media_player.desk_assistant_2"

    sub_test = make_subentry(
        {k: v for k, v in onboarded_test.items() if k != CONF_MA_PLAYER_ENTITY},
        subentry_type=SUBENTRY_DEVICE,
        title="Test Assistant",
        unique_id="latter_30:ed:a0:e2:3d:92",
        subentry_id="sub_test_assistant",
    )
    hass.config_entries.async_add_subentry(entry, sub_test)
    await hass.async_block_till_done()
    async_heal_coordinator_ma_links(hass)

    c_test = entry.runtime_data.coordinators["sub_test_assistant"]
    assert c_test.get_opt(CONF_MA_PLAYER_ENTITY) == "media_player.desk_assistant_2"
    assert not any("sub_test_assistant" in k[1] for k in issue_reg.issues)

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_sendspin_uses_config_entry_id_and_caches_ma_misses(
    hass: Any, setup_latter_hub: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Prevent MainThread CPU storms: never touch deprecated DeviceEntry.config_entries, cache offline/None MA lookups, and coalesce active_media builds."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)

    def _forbid_deprecated_config_entries(_self: Any) -> set[str]:
        raise AssertionError(
            "Must not access deprecated DeviceEntry.config_entries"
        )

    esp_ce = add_mock_entry(
        hass, domain="esphome", title="Strict", entry_id="esp_strict_entry", data={}
    )
    esp_ce.runtime_data = SimpleNamespace(
        device_capabilities=SimpleNamespace(
            sendspin=SimpleNamespace(client_id="ss_strict_client_123", feature_flags=1)
        )
    )
    strict_dev = register_device(
        hass,
        config_entry_id=esp_ce.entry_id,
        identifiers={("esphome", "strict_no_legacy")},
        name="Strict",
        manufacturer="Latter",
    )
    with monkeypatch.context() as mp:
        mp.setattr(
            dr.DeviceEntry,
            "config_entries",
            property(_forbid_deprecated_config_entries),
            raising=False,
        )
        extract_fn = (
            vars(linking_mod).get("extract_esphome_sendspin_info")
            or linking_mod._extract_esphome_sendspin_info
        )
        cids, pending = extract_fn(hass, [strict_dev.id])
    assert cids == {"ss_strict_client_123"}
    assert pending is False

    # Unmatched / offline speaker must be cached so repeated calls do not rescan MA candidates
    clear_ma_counterpart_cache(hass)
    scan_calls = 0
    cand_attr = (
        "build_ma_candidates"
        if "build_ma_candidates" in vars(linking_mod)
        else "_build_ma_candidates"
    )
    orig_build_candidates = vars(linking_mod)[cand_attr]

    def _counting_build_candidates(h: Any) -> Any:
        nonlocal scan_calls
        scan_calls += 1
        return orig_build_candidates(h)

    monkeypatch.setattr(linking_mod, cand_attr, _counting_build_candidates)

    assert resolve_ma_counterpart_entity(hass, coord.local_speaker) is None
    assert resolve_ma_counterpart_entity(hass, coord.local_speaker) is None
    assert scan_calls == 1

    # build_active_media_payload must call resolve_ma_counterpart_entity once per build and coalesce back-to-back reads
    resolve_calls = 0
    orig_resolve = linking_mod.resolve_ma_counterpart_entity

    def _counting_resolve(h: Any, spk: str) -> Any:
        nonlocal resolve_calls
        resolve_calls += 1
        return orig_resolve(h, spk)

    monkeypatch.setattr(
        linking_mod, "resolve_ma_counterpart_entity", _counting_resolve
    )
    monkeypatch.setattr(
        state_payload_mod, "resolve_ma_counterpart_entity", _counting_resolve
    )
    coord.domain_cache.clear("active_media")
    _state1, _attrs1 = build_active_media_payload(coord)
    _state2, _attrs2 = build_active_media_payload(coord)
    assert resolve_calls == 1

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_set_security_pin_inheritance_noop_clear_lockout_reset_and_ble_reject(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify has_device_security_pin vs System fallback, no-op clear, lockout reset, and BLE tag rejection."""
    from custom_components.latter.const import STUDIO_REV
    from custom_components.latter.hub_registry import get_system_config_rev
    from custom_components.latter.studio.domains.system import build_studio_state_payload
    from tests.helpers import call_ws, make_ws_connection

    entry, sys_obj, coord = await setup_latter_hub(
        hass, with_device=True, with_ble_tag=True
    )
    tag_coord = sys_obj.coordinators["sub_tag"]
    conn = make_ws_connection(hass)

    # 1) BLE tag rejected with not_supported
    await call_ws(
        hass,
        conn,
        1,
        "latter/system/command",
        command="set_security_pin",
        payload={"subentry_id": tag_coord.subentry_id, "pin": "1234"},
        studio_rev=STUDIO_REV,
    )
    assert conn.errors[-1][1] == "not_supported"
    conn.errors.clear()

    # 2) No-op clear when already unset does not bump config rev or write ""
    sys_rev_0 = get_system_config_rev(hass)
    dev_rev_0 = coord.prefs.device_config_rev
    await call_ws(
        hass,
        conn,
        2,
        "latter/system/command",
        command="set_security_pin",
        payload={"clear": True},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert get_system_config_rev(hass) == sys_rev_0
    assert CONF_SECURITY_PIN_HASH not in get_global_config(hass)

    await call_ws(
        hass,
        conn,
        3,
        "latter/system/command",
        command="set_security_pin",
        payload={"subentry_id": coord.subentry_id, "clear": True},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert coord.prefs.device_config_rev == dev_rev_0

    # 3) System PIN set -> device inherits has_security_pin=True while has_device_security_pin=False
    await call_ws(
        hass,
        conn,
        4,
        "latter/system/command",
        command="set_security_pin",
        payload={"pin": "2468"},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    payload_inherited = build_studio_state_payload(hass, coord, include_catalog=False)
    assert payload_inherited["config"]["has_security_pin"] is True
    assert payload_inherited["config"]["has_device_security_pin"] is False

    # 4) Lock out device (5 tries), then update Device PIN -> lockout cleared & has_device_security_pin=True
    for _ in range(6):
        coord.prefs.pin_lockout.record_failure(coord.subentry_id)
    assert coord.prefs.pin_lockout.is_locked_out(coord.subentry_id) is True

    await call_ws(
        hass,
        conn,
        5,
        "latter/system/command",
        command="set_security_pin",
        payload={"subentry_id": coord.subentry_id, "pin": "1357"},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert coord.prefs.pin_lockout.is_locked_out(coord.subentry_id) is False
    payload_override = build_studio_state_payload(hass, coord, include_catalog=False)
    assert payload_override["config"]["has_security_pin"] is True
    assert payload_override["config"]["has_device_security_pin"] is True

    # 5) System PIN clear resets all per-Device trackers too
    for _ in range(6):
        coord.prefs.pin_lockout.record_failure(coord.subentry_id)
    await call_ws(
        hass,
        conn,
        6,
        "latter/system/command",
        command="set_security_pin",
        payload={"clear": True},
        studio_rev=STUDIO_REV,
    )
    assert not conn.errors
    assert coord.prefs.pin_lockout.is_locked_out(coord.subentry_id) is False

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_hkdf_pin_derivation_persistent_lockout_and_protocol_skew(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify HKDF-SHA256 PSK validation, persistent PIN lockout survival across restarts, and proto_rev skew repairs."""
    import base64

    from custom_components.latter.const import DOMAIN, SUPPORTED_PROTOCOL_REV
    from custom_components.latter.coordinator.runtime import (
        apply_stored_runtime,
        build_persisted_snapshot,
    )
    from custom_components.latter.identity import resolve_esphome_noise_psk
    from custom_components.latter.protocol_policy import (
        PinLockoutTracker,
        derive_pin_session_key,
    )
    from custom_components.latter.repairs_keys import (
        ISSUE_INTEGRATION_UPDATE_RECOMMENDED,
        ISSUE_OUTDATED_FIRMWARE,
        device_health_issue_id,
    )

    # 1. Pure HKDF-SHA256 derivation & rejection of invalid PSKs / boot IDs
    valid_psk = bytes(range(1, 33))
    kid1, key1 = derive_pin_session_key(valid_psk, "boot_alpha")
    kid2, key2 = derive_pin_session_key(valid_psk, "boot_beta")
    assert len(kid1) == 8 and len(key1) == 32
    assert (kid1, key1) != (kid2, key2)
    for bad_psk in (b"", b"\x01" * 16, b"\x00" * 32):
        with pytest.raises(ValueError):
            derive_pin_session_key(bad_psk, "boot_alpha")
    for bad_boot in ("", "   ", "bad|pipe", "a" * 80):
        with pytest.raises(ValueError):
            derive_pin_session_key(valid_psk, bad_boot)

    # 2. Pure PinLockoutTracker export/load persistence & wall-clock skew clamping
    mono_t = [100.0]
    wall_t = [1_700_000_000.0]
    tracker = PinLockoutTracker(
        max_failures=3,
        base_cooldown_s=60.0,
        max_cooldown_s=300.0,
        clock=lambda: mono_t[0],
        wall_clock=lambda: wall_t[0],
    )
    for _ in range(3):
        tracker.record_failure("sub_1")
    tracker.record_failure("sub_2")
    exported = tracker.export_state()
    assert exported["sub_1"]["failures"] == 3
    assert exported["sub_1"]["locked_until_wall"] > wall_t[0]
    assert exported["sub_2"]["failures"] == 1
    assert exported["sub_2"]["locked_until_wall"] == 0.0

    # Simulate HA restart 15 seconds later: lockout survives with ~45 s remaining!
    mono_t[0] = 5.0
    wall_t[0] = 1_700_000_015.0
    restored = PinLockoutTracker(
        max_failures=3,
        base_cooldown_s=60.0,
        max_cooldown_s=300.0,
        clock=lambda: mono_t[0],
        wall_clock=lambda: wall_t[0],
    )
    restored.load_state(exported)
    assert restored.failure_count("sub_1") == 3
    assert 40.0 <= restored.remaining_cooldown("sub_1") <= 50.0
    assert restored.failure_count("sub_2") == 1
    assert restored.is_locked_out("sub_2") is False
    # Malformed / future-skewed persistence data is clamped cleanly
    restored.load_state(
        {
            "bad_entry": "not-a-dict",
            "": {"failures": 2},
            "skewed": {
                "failures": True,
                "locked_until_wall": wall_t[0] + 99_999.0,
            },
        }
    )
    assert restored.remaining_cooldown("skewed") == 300.0
    assert restored.failure_count("skewed") == 0
    restored.load_state(None)
    assert restored.export_state() == {}

    # 3. Coordinator runtime snapshot round-trip + resolve_esphome_noise_psk edge cases + protocol_rev skew repairs
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    try:
        assert resolve_esphome_noise_psk(hass, None) is None
        assert resolve_esphome_noise_psk(hass, "nonexistent_dev_id") is None
        assert resolve_esphome_noise_psk(hass, coord.esphome_device_id) is not None

        esp_entry = hass.config_entries.async_get_entry(
            dr.async_get(hass).async_get(coord.esphome_device_id).config_entry_id
        )
        assert esp_entry is not None
        orig_psk = esp_entry.data.get("noise_psk")
        for bad_val in ("", "not-base64!!!", base64.b64encode(b"\x00" * 32).decode("ascii"), base64.b64encode(b"\x01" * 16).decode("ascii")):
            hass.config_entries.async_update_entry(
                esp_entry, data={**esp_entry.data, "noise_psk": bad_val}
            )
            assert resolve_esphome_noise_psk(hass, coord.esphome_device_id) is None
            assert coord.transport.refresh_pin_session_key() is False
        hass.config_entries.async_update_entry(
            esp_entry, data={**esp_entry.data, "noise_psk": orig_psk}
        )
        assert coord.transport.refresh_pin_session_key() is True

        # Lockout persists via runtime snapshot across coordinator restart
        for _ in range(5):
            coord.prefs.pin_lockout.record_failure(coord.subentry_id)
        snap = build_persisted_snapshot(coord)
        assert coord.subentry_id in snap["pin_lockout"]
        coord.prefs.pin_lockout.reset()
        assert coord.prefs.pin_lockout.is_locked_out(coord.subentry_id) is False
        apply_stored_runtime(coord, snap)
        assert coord.prefs.pin_lockout.is_locked_out(coord.subentry_id) is True

        # Bidirectional protocol_rev skew: newer firmware raises `integration_update_recommended`, compatible clears it
        issue_reg = ir.async_get(hass)
        future_id = device_health_issue_id(
            ISSUE_INTEGRATION_UPDATE_RECOMMENDED, coord.subentry_id
        )
        outdated_id = device_health_issue_id(ISSUE_OUTDATED_FIRMWARE, coord.subentry_id)
        await coord.async_handle_device_hello(
            boot_id="boot_future_proto",
            manifest_raw={
                "v": 2,
                "w": 466,
                "h": 466,
                "shape": "circle",
                "core_rev": TEST_CORE_REV,
                "proto_rev": SUPPORTED_PROTOCOL_REV + 1,
                "proto_caps": 3,
            },
        )
        assert issue_reg.async_get_issue(DOMAIN, future_id) is not None
        assert issue_reg.async_get_issue(DOMAIN, outdated_id) is None

        await coord.async_handle_device_hello(
            boot_id="boot_matching_proto",
            manifest_raw={
                "v": 2,
                "w": 466,
                "h": 466,
                "shape": "circle",
                "core_rev": TEST_CORE_REV,
                "proto_rev": SUPPORTED_PROTOCOL_REV,
                "proto_caps": 3,
            },
        )
        assert issue_reg.async_get_issue(DOMAIN, future_id) is None
        assert issue_reg.async_get_issue(DOMAIN, outdated_id) is None
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_pin_session_key_crypto_bounds_and_exponential_lockout(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify v1 session-key PIN wrap/unwrap, 4..12 digit bounds, anti-replay, and 5-try lockout."""
    assert (MIN_PIN_LEN, MAX_PIN_LEN) == (4, 12)
    psk = bytes(range(1, 33))
    key_id, key_bytes = derive_pin_session_key(psk, "boot-sec-1")
    assert len(key_id) == 8 and key_id == key_id.lower()
    assert len(key_bytes) == 32

    # 1. Round-trip 4-digit and 12-digit PINs
    w4 = wrap_pin_code(key_id, key_bytes, 1, "lock.front_door", "unlock", "2468")
    assert w4.startswith(f"v1:{key_id}:00000001:")
    pin4, n1 = unwrap_pin_code(key_id, key_bytes, 0, "lock.front_door", "unlock", w4)
    assert (pin4, n1) == ("2468", 1)

    w12 = wrap_pin_code(
        key_id, key_bytes, 2, "alarm_control_panel.main", "disarm", "987654321012"
    )
    pin12, n2 = unwrap_pin_code(
        key_id, key_bytes, n1, "alarm_control_panel.main", "disarm", w12
    )
    assert (pin12, n2) == ("987654321012", 2)

    # 2. Out-of-bounds / non-digit PINs rejected
    for bad_pin in ("123", "1234567890123", "12a4", ""):
        with pytest.raises(ValueError):
            wrap_pin_code(key_id, key_bytes, 3, "lock.front_door", "unlock", bad_pin)
        with pytest.raises(ValueError):
            hash_security_pin(bad_pin)
    assert hash_security_pin("987654321012").startswith("pbkdf2_sha256$")

    # 3. Replay, key mismatch, entity/action binding mismatch, tampered MAC, and plaintext rejection
    with pytest.raises(PinWrapError) as err_replay:
        unwrap_pin_code(key_id, key_bytes, n2, "alarm_control_panel.main", "disarm", w12)
    assert err_replay.value.reason == "replay"

    other_id, other_bytes = derive_pin_session_key(psk, "boot-sec-2")
    with pytest.raises(PinWrapError) as err_kid:
        unwrap_pin_code(
            other_id, other_bytes, 0, "lock.front_door", "unlock", w4
        )
    assert err_kid.value.reason == "key_mismatch"

    with pytest.raises(PinWrapError) as err_ent:
        unwrap_pin_code(key_id, key_bytes, 0, "lock.back_door", "unlock", w4)
    assert err_ent.value.reason == "bad_mac"

    with pytest.raises(PinWrapError) as err_act:
        unwrap_pin_code(key_id, key_bytes, 0, "lock.front_door", "open", w4)
    assert err_act.value.reason == "bad_mac"

    tampered = w4[:-2] + ("00" if w4[-2:] != "00" else "ff")
    with pytest.raises(PinWrapError) as err_mac:
        unwrap_pin_code(key_id, key_bytes, 0, "lock.front_door", "unlock", tampered)
    assert err_mac.value.reason == "bad_mac"

    with pytest.raises(PinWrapError) as err_plain:
        unwrap_pin_code(key_id, key_bytes, 0, "lock.front_door", "unlock", "2468")
    assert err_plain.value.reason == "malformed"

    # 4. PinLockoutTracker deterministic 5-try lockout + 60s exponential backoff up to 900s
    fake_now = 1000.0
    tracker = PinLockoutTracker(clock=lambda: fake_now)
    for attempt in range(1, 5):
        assert tracker.record_failure("dev1") == 0.0
        assert tracker.failure_count("dev1") == attempt
        assert tracker.is_locked_out("dev1") is False

    assert tracker.record_failure("dev1") == 60.0
    assert tracker.is_locked_out("dev1") is True
    assert tracker.remaining_cooldown("dev1") == 60.0

    # Persistence round-trip preserves failure count & remaining cooldown across restart
    exported = tracker.export_state(now=fake_now)
    restored = PinLockoutTracker(clock=lambda: fake_now)
    restored.load_state(exported, now=fake_now)
    assert restored.failure_count("dev1") == 5
    assert restored.is_locked_out("dev1") is True
    assert restored.remaining_cooldown("dev1") > 55.0

    fake_now += 61.0
    assert tracker.is_locked_out("dev1") is False
    # 6th consecutive failure doubles cooldown to 120s; subsequent failures cap at 900s
    assert tracker.record_failure("dev1") == 120.0
    fake_now += 121.0
    for expected_cd in (240.0, 480.0, 900.0, 900.0):
        assert tracker.record_failure("dev1") == expected_cd
        fake_now += expected_cd + 1.0
    tracker.record_success("dev1")
    assert tracker.failure_count("dev1") == 0

    # 5. End-to-end RPC enforcement: plaintext rejected, 5 bad tries trigger security_pin_locked_out
    entry, sys_obj, coord = await setup_latter_hub(hass, stationary=1)
    hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})
    unlocked_calls: list[dict[str, Any]] = []
    mock_service(
        hass, "lock", "unlock", lambda call: unlocked_calls.append(dict(call.data))
    )
    global_cfg = get_global_config(hass)
    global_cfg[CONF_SECURITY_PIN_HASH] = hash_security_pin("135790123456")
    global_cfg[CONF_LOCK_ENTITIES] = ["lock.front_door"]
    coord.update_device_config(
        {**coord.device_data, CONF_SECURITY_PIN_POLICY: "require_pin"}
    )

    assert coord.transport.refresh_pin_session_key() is True
    clock_val = 5000.0
    coord.prefs.pin_lockout._clock = lambda: clock_val

    # Plaintext PIN over RPC is rejected (counts as failure 1)
    with pytest.raises(ServiceValidationError) as exc_plain:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_AREA_ACTION,
            {
                "entity_id": "lock.front_door",
                "action": "unlock",
                "code": "135790123456",
            },
        )
    assert exc_plain.value.translation_key == "security_pin_invalid"

    # Attempts 2..4 with wrong wrapped PIN -> security_pin_invalid
    for nonce in (1, 2, 3):
        bad_wrapped = wrap_pin_code(
            coord.transport.pin_key_id,
            coord.transport.pin_key_bytes,
            nonce,
            "lock.front_door",
            "unlock",
            "0000",
        )
        with pytest.raises(ServiceValidationError) as exc_bad:
            await sys_obj.rpc_dispatcher.async_dispatch(
                coord,
                RPC_AREA_ACTION,
                {
                    "entity_id": "lock.front_door",
                    "action": "unlock",
                    "code": bad_wrapped,
                },
            )
        assert exc_bad.value.translation_key == "security_pin_invalid"

    # 5th failure triggers security_pin_locked_out
    bad_wrapped_5 = wrap_pin_code(
        coord.transport.pin_key_id,
        coord.transport.pin_key_bytes,
        4,
        "lock.front_door",
        "unlock",
        "1111",
    )
    with pytest.raises(ServiceValidationError) as exc_lock5:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_AREA_ACTION,
            {
                "entity_id": "lock.front_door",
                "action": "unlock",
                "code": bad_wrapped_5,
            },
        )
    assert exc_lock5.value.translation_key == "security_pin_locked_out"

    # Even the VALID 12-digit PIN is blocked while locked out!
    valid_during_lockout = wrap_pin_code(
        coord.transport.pin_key_id,
        coord.transport.pin_key_bytes,
        5,
        "lock.front_door",
        "unlock",
        "135790123456",
    )
    with pytest.raises(ServiceValidationError) as exc_still_locked:
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord,
            RPC_AREA_ACTION,
            {
                "entity_id": "lock.front_door",
                "action": "unlock",
                "code": valid_during_lockout,
            },
        )
    assert exc_still_locked.value.translation_key == "security_pin_locked_out"
    assert unlocked_calls == []

    # Advance past 60s cooldown -> valid 12-digit wrapped PIN succeeds and resets failure count
    clock_val += 61.0
    valid_after_cooldown = wrap_pin_code(
        coord.transport.pin_key_id,
        coord.transport.pin_key_bytes,
        6,
        "lock.front_door",
        "unlock",
        "135790123456",
    )
    await sys_obj.rpc_dispatcher.async_dispatch(
        coord,
        RPC_AREA_ACTION,
        {
            "entity_id": "lock.front_door",
            "action": "unlock",
            "code": valid_after_cooldown,
        },
    )
    assert unlocked_calls == [{"entity_id": "lock.front_door"}]
    assert coord.prefs.pin_lockout.failure_count(coord.subentry_id) == 0
    assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_pin_nonce_persists_across_same_boot_reload(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Persisted (pin_key_id, pin_last_nonce) survives HA reload for same boot_id."""
    monkeypatch.setattr(
        "custom_components.latter.coordinator.protocol_transport.resolve_esphome_noise_psk",
        lambda _h, _d: b"\x11" * 32,
    )
    sched_calls = 0

    def _make_coord(boot_id: str) -> SimpleNamespace:
        nonlocal sched_calls

        def _sched() -> None:
            nonlocal sched_calls
            sched_calls += 1

        c = SimpleNamespace(
            hass=hass,
            subentry_id="sub_1",
            esphome_device_id="esp_1",
            is_ble_tag=False,
            is_cleaned_up=False,
            last_boot_id=boot_id,
            schedule_persist_runtime_state=_sched,
            intercom=SimpleNamespace(alert_id=0),
            media=SimpleNamespace(
                active_speaker="",
                last_speaker="",
                active_remote_slot=1,
                remote_session_active=False,
                remote_session_area_id="",
                last_media_uri="",
                last_media_type="music",
                last_media_title="",
                last_media_artist="",
                last_media_album="",
                last_media_duration=0.0,
                last_media_position=0.0,
                persisted_media_position=0.0,
                apply_active_speaker_change=lambda *_a, **_k: None,
                restore_remote_session_state=lambda *_a, **_k: None,
            ),
            prefs=SimpleNamespace(
                last_device_health=None,
                prefs_seq=1,
                prefs_key_seq={},
                device_config_rev=1,
                pin_lockout=SimpleNamespace(
                    export_state=lambda: {}, load_state=lambda _s: None
                ),
            ),
            presence=SimpleNamespace(
                active_area_id="", matched_ble_addresses=[]
            ),
            visuals=SimpleNamespace(
                current_wallpaper="", current_screensaver_photo=""
            ),
            runtime=SimpleNamespace(hello_manifest={}, last_boot_id=boot_id),
        )
        c.transport = CoordinatorTransport(c, b"\x22" * 32)  # type: ignore[arg-type]
        return c

    c1 = _make_coord("123456")
    assert c1.transport.refresh_pin_session_key()
    c1.transport.record_pin_nonce(42)
    assert sched_calls == 1
    snap = build_persisted_snapshot(c1)  # type: ignore[arg-type]
    assert snap["pin_key_id"] == c1.transport.pin_key_id
    assert snap["pin_last_nonce"] == 42

    # Same boot_id after HA reload restores pin_last_nonce == 42
    c2 = _make_coord("123456")
    apply_stored_runtime(c2, snap)  # type: ignore[arg-type]
    assert c2.transport.refresh_pin_session_key()
    assert c2.transport.pin_last_nonce == 42

    # New ESP32 boot_id resets pin_last_nonce to 0
    c3 = _make_coord("999999")
    apply_stored_runtime(c3, snap)  # type: ignore[arg-type]
    c3.last_boot_id = "999999"
    assert c3.transport.refresh_pin_session_key()
    assert c3.transport.pin_last_nonce == 0


async def test_per_device_pin_lockout_isolation(
    hass: Any, setup_latter_hub: Any, make_esphome_device: Any
) -> None:
    """Verify failed PIN attempts on Device A never lock out Device B sharing the System PIN."""
    entry, _sys_obj, _coord_a = await setup_latter_hub(hass)
    try:
        dev_b, _ = make_esphome_device(
            hass,
            slug="hall_panel",
            mac="aa:bb:cc:dd:ee:09",
            name="Hall Panel",
            area_id="living_room",
            stationary=1,
            w=720,
            h=720,
            shape="square",
        )
        hass.config_entries.async_add_subentry(
            entry,
            make_subentry(
                subentry_id="sub_hall",
                subentry_type=SUBENTRY_DEVICE,
                title="Hall Panel",
                data={
                    CONF_DEVICE_SLUG: "hall_panel",
                    CONF_ESPHOME_DEVICE_ID: dev_b.id,
                },
            ),
        )
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

        sys_obj = entry.runtime_data
        coord_a = sys_obj.coordinators["sub_pocket"]
        coord_b = sys_obj.coordinators["sub_hall"]
        global_cfg = get_global_config(hass)
        global_cfg[CONF_SECURITY_PIN_HASH] = hash_security_pin("2468")
        global_cfg[CONF_LOCK_ENTITIES] = ["lock.front_door"]
        for c in (coord_a, coord_b):
            c.update_device_config(
                {**c.device_data, CONF_SECURITY_PIN_POLICY: "require_pin"}
            )
            if not c.last_boot_id:
                c.runtime.last_boot_id = f"boot_{c.subentry_id}"
            assert c.transport.refresh_pin_session_key() is True

        hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})
        unlocks: list[dict[str, Any]] = []
        mock_service(hass, "lock", "unlock", lambda call: unlocks.append(dict(call.data)))

        # Exhaust lockout on Device A (6 consecutive failures -> locked out)
        for nonce in range(1, 7):
            bad_code = wrap_pin_code(
                coord_a.transport.pin_key_id,
                coord_a.transport.pin_key_bytes,
                nonce,
                "lock.front_door",
                "unlock",
                "9999",
            )
            with pytest.raises(ServiceValidationError):
                await sys_obj.rpc_dispatcher.async_dispatch(
                    coord_a,
                    RPC_AREA_ACTION,
                    {"entity_id": "lock.front_door", "action": "unlock", "code": bad_code},
                )
        assert coord_a.prefs.pin_lockout.is_locked_out(coord_a.subentry_id) is True

        # Device B sharing the exact same System PIN is NOT locked out and unlocks cleanly!
        assert coord_b.prefs.pin_lockout.is_locked_out(coord_b.subentry_id) is False
        good_b = wrap_pin_code(
            coord_b.transport.pin_key_id,
            coord_b.transport.pin_key_bytes,
            1,
            "lock.front_door",
            "unlock",
            "2468",
        )
        await sys_obj.rpc_dispatcher.async_dispatch(
            coord_b,
            RPC_AREA_ACTION,
            {"entity_id": "lock.front_door", "action": "unlock", "code": good_b},
        )
        assert len(unlocks) == 1

        # Changing System PIN resets per-Device lockout across all coordinators
        conn = make_ws_connection(hass)
        await call_ws(
            hass,
            conn,
            1,
            "latter/system/command",
            command="set_security_pin",
            payload={"pin": "1357"},
            studio_rev=STUDIO_REV,
        )
        assert not conn.errors
        assert coord_a.prefs.pin_lockout.is_locked_out(coord_a.subentry_id) is False
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_transactional_pin_key_and_isolated_lockout(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [A-12] transactional PIN provisioning and [A-13] per-Device lockout isolation & native alarm failures."""
    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True)

    # [A-12] HKDF PIN session key fails closed when Noise PSK is absent and derives cleanly when present
    esp_entry = hass.config_entries.async_get_entry(f"esp_entry_{coord.device_slug}")
    assert esp_entry is not None
    orig_data = dict(esp_entry.data)
    hass.config_entries.async_update_entry(esp_entry, data={"device_name": coord.device_slug})
    assert coord.transport.refresh_pin_session_key() is False
    assert coord.transport.pin_key_id == ""
    assert coord.transport.pin_key_bytes == b""

    hass.config_entries.async_update_entry(esp_entry, data=orig_data)
    assert coord.transport.refresh_pin_session_key() is True
    assert len(coord.transport.pin_key_id) == 8
    assert len(coord.transport.pin_key_bytes) == 32

    # [A-13] Per-Device PIN failure does NOT increment System lockout tracker
    coord.update_device_config(
        {
            **coord.device_data,
            CONF_SECURITY_PIN_HASH: hash_security_pin("1234"),
            "security_pin_policy": "require_pin",
        },
        bump_prefs_seq=False,
        mark_applied=True,
    )
    assert coord.prefs.has_device_security_pin is True
    hass.states.async_set("lock.front_door", "locked", {"friendly_name": "Front Door"})
    kid = coord.transport.pin_key_id
    kbytes = coord.transport.pin_key_bytes
    assert kid and kbytes
    bad_wrapped = wrap_pin_code(kid, kbytes, 1, "lock.front_door", "unlock", "9999")
    with pytest.raises(ServiceValidationError) as err:
        await async_dispatch_bound_rpc(
            hass,
            coord,
            RPC_AREA_ACTION,
            {"entity_id": "lock.front_door", "action": "unlock", "code": bad_wrapped},
        )
    assert err.value.translation_key == "security_pin_invalid"
    assert coord.prefs.pin_lockout.failure_count(coord.subentry_id) == 1
    assert not hasattr(sys_obj, "pin_lockout")

    # [A-13] Native alarm_control_panel service rejection increments lockout counter
    get_global_config(hass)[CONF_ALARM_ENTITIES] = ["alarm_control_panel.home"]
    hass.states.async_set(
        "alarm_control_panel.home",
        "armed_away",
        {"code_format": "number", "supported_features": 3},
    )

    def _reject_alarm(_call: Any) -> None:
        raise HomeAssistantError("Invalid alarm code")

    mock_service(hass, "alarm_control_panel", "alarm_disarm", _reject_alarm)
    alarm_wrapped = wrap_pin_code(kid, kbytes, 2, "alarm_control_panel.home", "disarm", "0000")
    with pytest.raises(HomeAssistantError):
        await async_dispatch_bound_rpc(
            hass,
            coord,
            RPC_AREA_ACTION,
            {"entity_id": "alarm_control_panel.home", "action": "disarm", "code": alarm_wrapped},
        )
    assert coord.prefs.pin_lockout.failure_count(coord.subentry_id) == 2
    assert await hass.config_entries.async_unload(entry.entry_id) is True
