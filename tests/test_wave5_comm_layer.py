"""Wave 5 Communication Layer hardening, transport, sync, and security regression tests."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.recorder import DATA_INSTANCE as RECORDER_DATA_INSTANCE
import pytest

from custom_components.latter.cameras.stream_hub import (
    MAX_STREAM_SUBSCRIBERS_PER_DEVICE,
    MAX_TOTAL_STREAM_SUBSCRIBERS,
    get_camera_stream_hub,
)
from custom_components.latter.const import (
    CONF_ALARM_ENTITIES,
    CONF_SECURITY_PIN_HASH,
    RPC_AREA_ACTION,
    RPC_DEVICE_HELLO,
    RPC_DISPLAY_STATE,
    SUPPORTED_PROTOCOL_REV,
)
from custom_components.latter.http.signing import UrlSigner
from custom_components.latter.http.wallpaper_views import LatterWallpaperProxyView
from custom_components.latter.hub_registry import (
    get_domain_data,
    get_global_config,
)
from custom_components.latter.identity import peek_unbound_hello_manifest
from custom_components.latter.protocol_policy import (
    hash_security_pin,
    wrap_pin_code,
)
from custom_components.latter.services.rpc_dispatcher import async_dispatch_bound_rpc
from custom_components.latter.services.rpc_receiver import (
    ensure_rpc_event_excluded_from_recorder,
)
from tests.helpers import (
    TEST_CORE_REV,
    fire_latter_rpc,
    flush_debouncers,
    get_service_calls,
    mock_service,
    set_esphome_available,
)


async def test_wave5_b1_rpc_event_keys_unbound_lru_and_fallback_availability(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [B-1] strict event key validation, 32-entry unbound hello cache, and fallback availability."""
    fake_rec = SimpleNamespace(exclude_event_types=set())
    hass.data[RECORDER_DATA_INSTANCE] = fake_rec

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert ensure_rpc_event_excluded_from_recorder(hass) is True
    assert "esphome.latter_rpc" in fake_rec.exclude_event_types

    # Events missing required `device_id` or `p` keys are silently ignored; extra HA metadata keys remain forward-compatible
    orig_area = coord.presence.active_area_id
    spoof_body = json.dumps(
        {"s": "set_active_area", "d": {"area_id": "kitchen"}}, separators=(",", ":")
    )
    hass.bus.async_fire(
        "esphome.latter_rpc",
        {"device_id": str(coord.esphome_device_id)},
    )
    hass.bus.async_fire(
        "esphome.latter_rpc",
        {"p": f"abcd0001:1|{spoof_body}"},
    )
    await hass.async_block_till_done()
    assert coord.presence.active_area_id == orig_area

    hass.bus.async_fire(
        "esphome.latter_rpc",
        {
            "device_id": str(coord.esphome_device_id),
            "p": f"abcd0001:1|{spoof_body}",
            "device_name": "pocket_assistant",
        },
    )
    await hass.async_block_till_done()
    assert coord.presence.active_area_id == "kitchen"
    coord.async_set_active_area(orig_area, sync_device_registry=False)

    # Unbound `device_hello` LRU cache stays bounded to 32 entries
    for idx in range(36):
        dev_id = f"unbound_dev_{idx:02d}"
        manifest = {
            "v": 2,
            "w": 466,
            "h": 466,
            "shape": "circle",
            "core_rev": TEST_CORE_REV,
            "proto_rev": SUPPORTED_PROTOCOL_REV,
            "minor": idx,
        }
        fire_latter_rpc(
            hass,
            dev_id,
            "cafe0001",
            1,
            RPC_DEVICE_HELLO,
            {"boot_id": "cafe0001", "manifest": manifest},
        )
    await hass.async_block_till_done()
    cache = get_domain_data(hass).unbound_hello_manifests
    assert len(cache) == 32
    assert peek_unbound_hello_manifest(hass, "unbound_dev_00") == {}
    assert peek_unbound_hello_manifest(hass, "unbound_dev_35").get("w") == 466

    # Unloaded/missing ESPHome `runtime_data` is treated as unavailable (`HS-15`, no entity suffix probe)
    esp_entry = hass.config_entries.async_get_entry(f"esp_entry_{coord.device_slug}")
    assert esp_entry is not None
    orig_rt = esp_entry.runtime_data
    try:
        esp_entry.runtime_data = None
        assert coord.transport.rpc_receiver is not None
        coord.transport.rpc_receiver.rebind()
        assert coord.is_transport_unavailable() is True
        esp_entry.runtime_data = SimpleNamespace(available=True)
        assert coord.is_transport_unavailable() is False
    finally:
        esp_entry.runtime_data = orig_rt

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wave5_b2_same_boot_delta_sync_vs_cold_boot(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [B-2] same-boot reconnect skips unchanged domains while re-provisioning PIN session key."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    calls = get_service_calls(hass)
    manifest_raw = json.dumps(coord.hardware_manifest, separators=(",", ":"))

    with patch(
        "custom_components.latter.coordinator.protocol_transport.async_call_later",
        return_value=lambda: None,
    ):
        # Initial cold boot `b007aa01` pushes all domains and provisions PIN key
        calls.clear()
        await coord.async_handle_device_hello(
            boot_id="b007aa01",
            manifest_raw=manifest_raw,
            prefs_seq=coord.prefs.prefs_seq,
            dirty_prefs="",
        )
        await flush_debouncers(hass)
        initial_domains = {
            c.data.get("domain")
            for c in calls
            if c.service.endswith("_latter_push_v1")
        }
        assert {"area_telemetry", "device_media_urls", "device_runtime_config", "active_media", "weather_forecast", "device_prefs"} <= initial_domains
        boot1_kid = coord.transport.pin_key_id
        assert len(boot1_kid) == 8

        # Transient Wi-Fi drop + reconnect with SAME `boot_id` -> retains _last_pushed_proto AND keeps derived PIN key without any set_pin_key RPC!
        set_esphome_available(hass, coord.device_slug, False)
        await hass.async_block_till_done()
        calls.clear()

        set_esphome_available(hass, coord.device_slug, True)
        fire_latter_rpc(
            hass,
            str(coord.esphome_device_id),
            "b007aa01",
            2,
            RPC_DEVICE_HELLO,
            {
                "boot_id": "b007aa01",
                "manifest": manifest_raw,
                "prefs_seq": coord.prefs.prefs_seq,
                "dirty_prefs": "",
            },
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        same_boot_pushes = [c for c in calls if c.service.endswith("_latter_push_v1")]
        same_boot_pin_keys = [
            c
            for c in calls
            if c.service.endswith("_latter_device_command")
            and str(c.data.get("command") or "").startswith("set_pin_key:")
        ]
        assert same_boot_pushes == []
        assert same_boot_pin_keys == []
        assert coord.transport.pin_key_id == boot1_kid

        # New `boot_id` (`b007aa02`) forces full snapshot push of all domains and derives a fresh HKDF key_id
        calls.clear()
        fire_latter_rpc(
            hass,
            str(coord.esphome_device_id),
            "b007aa02",
            1,
            RPC_DEVICE_HELLO,
            {
                "boot_id": "b007aa02",
                "manifest": manifest_raw,
                "prefs_seq": coord.prefs.prefs_seq,
                "dirty_prefs": "",
            },
        )
        await hass.async_block_till_done()
        await flush_debouncers(hass)
        reboot_domains = {
            c.data.get("domain")
            for c in calls
            if c.service.endswith("_latter_push_v1")
        }
        assert {"area_telemetry", "device_media_urls", "device_runtime_config", "active_media", "weather_forecast", "device_prefs"} <= reboot_domains
        assert coord.transport.pin_key_id != boot1_kid

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wave5_b4_battery_display_off_deferral_and_wake_flush(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [B-4] battery screen-off defers non-wake pushes and flushes on wake while device_prefs pushes immediately."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord.has_battery is True
    calls = get_service_calls(hass)

    # Report display off (`power_state == 2`)
    await async_dispatch_bound_rpc(
        hass,
        coord,
        RPC_DISPLAY_STATE,
        {"power_state": 2, "brightness_pct": 0, "screensaver_active": False},
    )
    assert coord.prefs.is_battery_display_off_deferral_active() is True
    calls.clear()

    # Non-wake weather/media push is deferred while screen is off
    coord.cached_weather_payload = None
    coord.transport.clear_last_pushed_proto()
    await coord.transport.async_push_dirty_proto_domains()
    pushed_while_off = [
        c.data.get("domain")
        for c in calls
        if c.service.endswith("_latter_push_v1")
    ]
    assert "device_prefs" in pushed_while_off
    assert "weather_forecast" not in pushed_while_off
    assert "active_media" not in pushed_while_off

    # Wake display (`power_state == 0`) flushes deferred domains cleanly
    calls.clear()
    await async_dispatch_bound_rpc(
        hass,
        coord,
        RPC_DISPLAY_STATE,
        {"power_state": 0, "brightness_pct": 70, "screensaver_active": False},
    )
    await hass.async_block_till_done()
    await flush_debouncers(hass)
    assert coord.prefs.is_battery_display_off_deferral_active() is False
    flushed_domains = {
        c.data.get("domain")
        for c in calls
        if c.service.endswith("_latter_push_v1")
    }
    assert {"weather_forecast", "active_media"} <= flushed_domains
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wave5_a7_a8_zero_seq_dirty_merge_and_client_ack_guard(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [A-7] prefs_seq==0 dirty merge and [A-8] record_pref_client_ack rejects client_seq==0."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    coord.prefs.prefs_seq = 0
    coord.prefs.prefs_key_seq.clear()

    # [A-8] client_seq == 0 returns False and does not clobber ack state
    assert coord.prefs.record_pref_client_ack("1001", 0) is False
    assert coord.prefs.record_pref_client_ack("1001", 5) is True

    # [A-7] prefs_seq == 0 with non-empty dirty_prefs merges offline edit instead of dropping it
    manifest_raw = json.dumps(coord.hardware_manifest, separators=(",", ":"))
    await coord.async_handle_device_hello(
        boot_id="boot_zero_seq",
        manifest_raw=manifest_raw,
        prefs_seq=0,
        dirty_prefs=json.dumps({"night_brightness": 42}),
        client_seq=3,
    )
    assert coord.get_device_pref("night_brightness") == 42
    assert coord.prefs.prefs_seq >= 1
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_wave5_a12_a13_transactional_pin_key_and_isolated_lockout(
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


async def test_wave5_b5_a14_hkdf_subkeys_stream_caps_and_lan_wallpaper(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify [B-5] HKDF assets vs privacy subkeys and [A-14] stream caps, revocation & LAN-only wallpaper."""
    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    secret = bytes.fromhex("ab" * 32)
    signer = UrlSigner(hass, "sub_pocket", secret)

    asset_sig = signer.sign_payload_resource("wallpaper:preset:ocean|466|466|circle|wallpaper")
    cam_sig = signer.sign_payload_resource("camera:camera.porch|466|466|circle")
    assert signer.verify_resource("wallpaper:preset:ocean|466|466|circle|wallpaper", asset_sig) is True
    assert signer.verify_resource("camera:camera.porch|466|466|circle", cam_sig) is True

    # Rotating `privacy_subkey_epoch` invalidates camera URLs while keeping wallpaper/asset URLs valid
    get_domain_data(hass).privacy_subkey_epoch += 1
    assert signer.verify_resource("wallpaper:preset:ocean|466|466|circle|wallpaper", asset_sig) is True
    assert signer.verify_resource("camera:camera.porch|466|466|circle", cam_sig) is False

    # [A-14] CameraStreamHub enforces per-Device (2, evicts oldest) & global (32) subscriber caps and revokes cleanly
    hub = get_camera_stream_hub(hass)
    assert MAX_STREAM_SUBSCRIBERS_PER_DEVICE == 2
    assert MAX_TOTAL_STREAM_SUBSCRIBERS == 32
    ev1 = hub._register_stream_handle(coord.subentry_id)
    ev2 = hub._register_stream_handle(coord.subentry_id)
    assert not ev1.is_set() and not ev2.is_set()
    # 3rd handle for same device evicts oldest (ev1)
    ev3 = hub._register_stream_handle(coord.subentry_id)
    assert ev1.is_set() and not ev2.is_set() and not ev3.is_set()
    assert hub.revoke_device_streams(coord.subentry_id) == 2
    assert ev2.is_set() and ev3.is_set()
    hub._unregister_stream_handle(coord.subentry_id, ev2)
    hub._unregister_stream_handle(coord.subentry_id, ev3)

    # [A-14] Device wallpaper view rejects non-LAN client IPs with 403 while `"system"` preview allows Studio
    view = LatterWallpaperProxyView(hass)
    req_wan_dev = SimpleNamespace(
        remote="8.8.8.8",
        headers={},
        query={"src": "preset:ocean_waves", "sig": "bad"},
        match_info={"target_device": coord.subentry_id},
    )
    resp = await view.get(req_wan_dev, coord.subentry_id)
    assert resp.status == 403

    assert await hass.config_entries.async_unload(entry.entry_id) is True
