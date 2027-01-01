"""Unit and integration tests for Area-Aware Ambient Light Brightness."""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.latter.areas.registry import (
    all_illuminance_sensor_choices,
    apply_ambient_light_deadband,
    area_illuminance_sensor_choices,
    format_ambient_lux,
    get_tracked_illuminance_entity_ids,
    normalize_ambient_lux,
    resolve_area_ambient_light,
)
from custom_components.latter.const import (
    CONF_AREA_ILLUMINANCE_CONFIG,
    DEFAULT_AREA_BRIGHT_LUX,
    DEFAULT_AREA_DARK_LUX,
    DOMAIN,
    STUDIO_REV,
)
from custom_components.latter.hub_registry import get_global_config
from custom_components.latter.presence.ble_fabric import get_all_areas_presence_summary
from custom_components.latter.studio.domains.presence import (
    compute_illuminance_calibration_from_stats,
)
from custom_components.latter.studio.domains.system import build_studio_state_payload
from custom_components.latter.studio.settings_cleaners import (
    SettingsScopeError,
    clean_area_illuminance,
)
from tests.helpers.ble_and_ws import call_ws, make_ws_connection
from tests.helpers.ha_setup import ensure_area, register_entity


def test_normalize_and_format_ambient_lux_real_sensor_ranges() -> None:
    """Verify logarithmic perceptual curve across diffused EP1 and bare tablet lux ranges."""
    # Diffused EP1 in Living Room (dark=0.0, bright=35.0): evening 5.6 lx maps cleanly to mid-bright
    assert normalize_ambient_lux(0.0, 0.0, 35.0) == 0
    eve_pct = normalize_ambient_lux(5.6, 0.0, 35.0)
    assert 48 <= eve_pct <= 60
    assert normalize_ambient_lux(35.0, 0.0, 35.0) == 100
    assert normalize_ambient_lux(98.6, 0.0, 35.0) == 100

    # Diffused EP1 in Office (dark=0.2, bright=15.0): evening 3.8 lx maps to ~55%
    assert normalize_ambient_lux(0.1, 0.2, 15.0) == 0
    off_eve = normalize_ambient_lux(3.8, 0.2, 15.0)
    assert 50 <= off_eve <= 62
    assert normalize_ambient_lux(15.0, 0.2, 15.0) == 100

    # Bare Kitchen Tablet (dark=5.0, bright=250.0): 5.0 lx night floor = 0%, 25 lx evening ~55%
    assert normalize_ambient_lux(5.0, 5.0, 250.0) == 0
    kit_eve = normalize_ambient_lux(25.0, 5.0, 250.0)
    assert 50 <= kit_eve <= 62
    assert normalize_ambient_lux(250.0, 5.0, 250.0) == 100

    assert format_ambient_lux(0.0) == "0"
    assert format_ambient_lux(0.02) == "0"
    assert format_ambient_lux(5.63) == "5.6"
    assert format_ambient_lux(5.0) == "5"
    assert format_ambient_lux(42.4) == "42"
    assert format_ambient_lux(150000.0) == "100000"


def test_ambient_light_deadband_suppresses_jitter_and_flushes_transitions() -> None:
    """Verify scale-independent 4% deadband suppresses noise yet reacts to Area/boundary changes."""
    s0 = apply_ambient_light_deadband(("", None, ""), "living_room", 52, "52|5.6")
    assert s0 == ("living_room", 52, "52|5.6")

    # Small +/-3% jitter within same Area stays suppressed
    s1 = apply_ambient_light_deadband(s0, "living_room", 55, "55|6.2")
    assert s1 == ("living_room", 52, "52|5.6")

    # >= 4% change updates immediately
    s2 = apply_ambient_light_deadband(s0, "living_room", 56, "56|6.5")
    assert s2 == ("living_room", 56, "56|6.5")

    # Boundary crossing to 0 or 100 updates immediately even if < 4% away
    s_near_zero = ("living_room", 2, "2|0.6")
    assert apply_ambient_light_deadband(s_near_zero, "living_room", 0, "0|0") == (
        "living_room",
        0,
        "0|0",
    )

    # Area switch flushes immediately even if normalized pct matches
    s3 = apply_ambient_light_deadband(s2, "office", 56, "56|3.8")
    assert s3 == ("office", 56, "56|3.8")

    # Sensor disappearing flushes to empty string immediately
    s4 = apply_ambient_light_deadband(s3, "office", None, "")
    assert s4 == ("office", None, "")


def test_compute_illuminance_calibration_rejects_direct_sun_spikes() -> None:
    """Verify 7-day hourly statistics calibration ignores isolated direct-sunlight spikes."""
    rows = [
        {"min": 0.9, "mean": 1.18},
        {"min": 0.9, "mean": 1.18},
        {"min": 0.9, "mean": 1.18},
        {"min": 1.0, "mean": 1.2},
        {"min": 1.2, "mean": 3.4},
        {"min": 1.5, "mean": 5.5},
        {"min": 8.0, "mean": 19.0},
        {"min": 14.0, "mean": 22.0},
        {"min": 18.0, "mean": 28.0},
        {"min": 20.0, "mean": 35.0},
        {"min": 22.0, "mean": 41.0},
        {"min": 17.0, "mean": 1118.6},  # brief direct sunbeam spike
    ]
    cal = compute_illuminance_calibration_from_stats(rows)
    assert cal is not None
    dark_lux, bright_lux = cal
    assert 0.8 <= dark_lux <= 1.2
    assert 30.0 <= bright_lux <= 60.0
    assert compute_illuminance_calibration_from_stats([]) is None


def test_clean_area_illuminance_validation() -> None:
    """Verify per-Area illuminance validation enforces allowlist, sensor_bounds, reset on switch, and average mode."""
    allowed = {"sensor.living_room_ep1_illuminance", "sensor.living_room_tablet_lux"}
    cleaned = clean_area_illuminance(
        {},
        {
            "entity_id": "sensor.living_room_ep1_illuminance",
            "dark_lux": 1.0,
            "bright_lux": 35.0,
        },
        allowed,
    )
    assert cleaned == {
        "entity_id": "sensor.living_room_ep1_illuminance",
        "dark_lux": 1.0,
        "bright_lux": 35.0,
        "calibrated_entity_id": "sensor.living_room_ep1_illuminance",
        "sensor_bounds": {
            "sensor.living_room_ep1_illuminance": {"dark_lux": 1.0, "bright_lux": 35.0}
        },
    }
    assert clean_area_illuminance(cleaned, {"entity_id": "disabled"}, allowed)["entity_id"] == "disabled"
    assert clean_area_illuminance(cleaned, {"entity_id": "auto"}, allowed)["entity_id"] == "auto"
    assert clean_area_illuminance(cleaned, {"entity_id": "average"}, allowed)["entity_id"] == "average"

    # Switching to an uncalibrated sensor without explicit bounds resets to safe defaults
    switched = clean_area_illuminance(
        cleaned, {"entity_id": "sensor.living_room_tablet_lux"}, allowed
    )
    assert switched["entity_id"] == "sensor.living_room_tablet_lux"
    assert switched["dark_lux"] == DEFAULT_AREA_DARK_LUX
    assert switched["bright_lux"] == DEFAULT_AREA_BRIGHT_LUX
    assert switched["calibrated_entity_id"] == ""
    assert "sensor.living_room_ep1_illuminance" in switched["sensor_bounds"]

    # Switching back to a previously calibrated sensor restores its saved bounds
    restored = clean_area_illuminance(
        switched, {"entity_id": "sensor.living_room_ep1_illuminance"}, allowed
    )
    assert restored["dark_lux"] == 1.0
    assert restored["bright_lux"] == 35.0
    assert restored["calibrated_entity_id"] == "sensor.living_room_ep1_illuminance"

    # Rejects dark_lux >= bright_lux, bool, NaN, Inf, and disallowed entities
    for bad_update in (
        {"dark_lux": 20.0, "bright_lux": 10.0},
        {"dark_lux": 20.0, "bright_lux": 20.0},
        {"dark_lux": True, "bright_lux": 35.0},
        {"dark_lux": 1.0, "bright_lux": False},
        {"dark_lux": float("nan"), "bright_lux": 35.0},
        {"dark_lux": 1.0, "bright_lux": float("inf")},
        {"entity_id": "sensor.other_area_lux"},
    ):
        with pytest.raises(SettingsScopeError):
            clean_area_illuminance({}, bad_update, allowed)


async def test_area_ambient_light_wire_packing_and_studio_command(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify Area illuminance discovery, wire field 42 packing, and set_area_illuminance WS command."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    ensure_area(hass, "Living Room", area_id="living_room")

    e1_id = "sensor.living_room_ep1_illuminance"
    register_entity(hass, e1_id, platform="esphome", area_id="living_room")
    hass.states.async_set(
        e1_id,
        "5.6",
        {
            "device_class": "illuminance",
            "unit_of_measurement": "lx",
            "friendly_name": "Living Room EP1 Illuminance",
        },
    )

    e_unavail_id = "sensor.a_tablet_illuminance"
    register_entity(hass, e_unavail_id, platform="esphome", area_id="living_room")
    hass.states.async_set(
        e_unavail_id,
        "unavailable",
        {
            "device_class": "illuminance",
            "unit_of_measurement": "lx",
            "friendly_name": "Tablet Illuminance",
        },
    )

    # Latter's own platform entities never leak into Area illuminance choices
    register_entity(
        hass,
        "sensor.living_room_latter_own_lux",
        platform=DOMAIN,
        area_id="living_room",
    )
    hass.states.async_set(
        "sensor.living_room_latter_own_lux",
        "12.0",
        {"device_class": "illuminance", "unit_of_measurement": "lx"},
    )

    # Auto-discovery skips unavailable & own-platform sensors and picks the live EP1 sensor
    choices = area_illuminance_sensor_choices(hass, "living_room")
    assert len(choices) == 2
    assert all(c["entity_id"] != "sensor.living_room_latter_own_lux" for c in choices)
    amb = resolve_area_ambient_light(hass, "living_room")
    assert amb["resolved_entity"] == e1_id
    assert amb["lux_display"] == "5.6"
    assert amb["ambient_pct"] is not None

    coord.async_set_active_area("living_room")
    coord.domain_cache.clear("area_telemetry")
    _state, area_attrs = coord.domain_cache.get_area_telemetry_payload()
    wire_d = json.loads(area_attrs["payload"])["d"]
    assert wire_d["area_id"] == "living_room"
    assert wire_d["area_ambient_light"] == {"pct": amb["ambient_pct"], "lux": "5.6"}

    # Update per-Area calibration via Studio WebSocket command and confirm immediate refresh
    conn = make_ws_connection(hass)
    res1 = await call_ws(
        hass,
        conn,
        1,
        "latter/system/command",
        command="set_area_illuminance",
        payload={
            "area_id": "living_room",
            "entity_id": e1_id,
            "dark_lux": 0.0,
            "bright_lux": 35.0,
        },
        studio_rev=STUDIO_REV,
    )
    assert res1["success"] is True

    saved_cfg = get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG]
    assert saved_cfg["living_room"]["bright_lux"] == 35.0
    _state2, area_attrs2 = coord.domain_cache.get_area_telemetry_payload()
    wire2_d = json.loads(area_attrs2["payload"])["d"]
    assert wire2_d["area_ambient_light"] == {
        "pct": normalize_ambient_lux(5.6, 0.0, 35.0),
        "lux": "5.6",
    }

    # Disabling the Area sensor omits wire field cleanly
    res2 = await call_ws(
        hass,
        conn,
        2,
        "latter/system/command",
        command="set_area_illuminance",
        payload={"area_id": "living_room", "entity_id": "disabled"},
        studio_rev=STUDIO_REV,
    )
    assert res2["success"] is True
    _state3, area_attrs3 = coord.domain_cache.get_area_telemetry_payload()
    assert json.loads(area_attrs3["payload"])["d"].get("area_ambient_light") is None
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_calibrate_area_illuminance_with_real_recorder(
    recorder_mock: Any, hass: Any, setup_latter_hub: Any
) -> None:
    """Exercise `calibrate_area_illuminance` end-to-end against real Home Assistant SQLite recorder statistics."""
    from homeassistant.components.recorder.models import (
        StatisticData,
        StatisticMeanType,
        StatisticMetaData,
    )
    from homeassistant.components.recorder.statistics import async_import_statistics
    from homeassistant.helpers.recorder import get_instance

    _ = recorder_mock
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    ensure_area(hass, "Living Room", area_id="living_room")

    e1_id = "sensor.living_room_ep1_illuminance"
    register_entity(hass, e1_id, platform="esphome", area_id="living_room")
    hass.states.async_set(
        e1_id,
        "5.6",
        {
            "device_class": "illuminance",
            "unit_of_measurement": "lx",
            "friendly_name": "Living Room EP1 Illuminance",
        },
    )

    base_hour = (dt_util.utcnow() - timedelta(hours=25)).replace(
        minute=0, second=0, microsecond=0
    )
    hourly_samples = [
        *[(0.9, 0.95, 1.1)] * 10,
        (2.0, 6.0, 10.0),
        (5.0, 12.0, 18.0),
        (10.0, 18.0, 24.0),
        (14.0, 22.0, 28.0),
        (18.0, 26.0, 32.0),
        (22.0, 30.0, 36.0),
        (25.0, 34.0, 40.0),
        (28.0, 38.0, 45.0),
        (30.0, 41.0, 48.0),
        (32.0, 44.0, 50.0),
        (34.0, 46.0, 54.0),
        (35.0, 48.0, 56.0),
        (20.0, 35.0, 42.0),
        (17.0, 950.0, 1100.0),
    ]
    metadata = StatisticMetaData(
        has_mean=True,
        has_sum=False,
        mean_type=StatisticMeanType.ARITHMETIC,
        name="Living Room EP1 Illuminance",
        source="recorder",
        statistic_id=e1_id,
        unit_class=None,
        unit_of_measurement="lx",
    )
    stats = [
        StatisticData(
            start=base_hour + timedelta(hours=idx),
            min=mn,
            mean=mean,
            max=mx,
        )
        for idx, (mn, mean, mx) in enumerate(hourly_samples)
    ]
    async_import_statistics(hass, metadata, stats)
    await get_instance(hass).async_block_till_done()

    conn = make_ws_connection(hass)
    res = await call_ws(
        hass,
        conn,
        10,
        "latter/system/command",
        command="calibrate_area_illuminance",
        payload={"area_id": "living_room"},
        studio_rev=STUDIO_REV,
    )
    assert res["success"] is True
    saved_cfg = get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG]
    assert 0.8 <= saved_cfg["living_room"]["dark_lux"] <= 1.2
    assert 25.0 <= saved_cfg["living_room"]["bright_lux"] <= 65.0
    assert saved_cfg["living_room"]["calibrated_entity_id"] == e1_id
    assert e1_id in saved_cfg["living_room"]["sensor_bounds"]
    assert res["result"]["calibrated"][0]["unit"] == "lx"
    assert await hass.config_entries.async_unload(entry.entry_id) is True


def test_sparse_windowless_area_calibration_uses_hourly_max_p75() -> None:
    """Verify sporadically lit windowless Areas leverage hourly max p75 when positive means are sparse."""
    rows = [
        *[{"min": 0.0, "mean": 0.0, "max": 0.0}] * 20,
        {"min": 0.0, "mean": 6.0, "max": 42.0},
        {"min": 0.0, "mean": 8.0, "max": 48.0},
        {"min": 0.0, "mean": 7.0, "max": 46.0},
        {"min": 0.0, "mean": 9.0, "max": 50.0},
    ]
    cal = compute_illuminance_calibration_from_stats(rows)
    assert cal is not None
    dark_lux, bright_lux = cal
    assert dark_lux == 0.0
    assert bright_lux >= 45.0


async def test_d094_illuminance_discovery_average_failover_cross_area_and_ws_stream(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify D-094 diagnostic/onboard/fc discovery, averaging, scale-safe failover, cross-Area binding, and WS push."""
    entry, _sys_obj, coord = await setup_latter_hub(hass)
    ensure_area(hass, "Office", area_id="office")
    ensure_area(hass, "Hallway", area_id="hallway")
    ent_reg = er.async_get(hass)

    # 1) Diagnostic sensor (fc), onboard Latter ESPHome lux sensor, config sensor (excluded), and unassigned outdoor sensor
    diag_fc = "sensor.office_diag_light"
    reg_diag = register_entity(hass, diag_fc, platform="zwave_js", area_id="office")
    ent_reg.async_update_entity(
        reg_diag.entity_id, entity_category=EntityCategory.DIAGNOSTIC
    )
    hass.states.async_set(
        diag_fc,
        "10.0",
        {
            "unit_of_measurement": "fc",
            "state_class": "measurement",
            "friendly_name": "Office Diagnostic FC",
        },
    )

    onboard_lux = "sensor.pocket_assistant_ambient_light"
    register_entity(
        hass,
        onboard_lux,
        platform="esphome",
        device_id=coord.esphome_device_id,
        area_id="office",
    )
    hass.states.async_set(
        onboard_lux,
        "20.0",
        {
            "device_class": "illuminance",
            "unit_of_measurement": "lx",
            "friendly_name": "Onboard Lux",
        },
    )

    cfg_excluded = "sensor.office_config_lux"
    reg_cfg = register_entity(hass, cfg_excluded, platform="esphome", area_id="office")
    ent_reg.async_update_entity(
        reg_cfg.entity_id, entity_category=EntityCategory.CONFIG
    )
    hass.states.async_set(
        cfg_excluded,
        "5.0",
        {"device_class": "illuminance", "unit_of_measurement": "lx"},
    )

    outdoor_lux = "sensor.outdoor_weather_lux"
    register_entity(hass, outdoor_lux, platform="template")
    hass.states.async_set(
        outdoor_lux,
        "42.1",
        {
            "device_class": "illuminance",
            "unit_of_measurement": "lx",
            "state_class": "measurement",
            "friendly_name": "Outdoor Lux",
        },
    )

    office_choices = area_illuminance_sensor_choices(hass, "office")
    office_ids = [c["entity_id"] for c in office_choices]
    assert diag_fc in office_ids
    assert onboard_lux in office_ids
    assert cfg_excluded not in office_ids

    diag_item = next(c for c in office_choices if c["entity_id"] == diag_fc)
    assert diag_item["unit"] == "fc"
    assert diag_item["has_statistics"] is True
    assert diag_item["area_id"] == "office"
    assert diag_item["area_name"] == "Office"

    all_choices = all_illuminance_sensor_choices(hass)
    assert {c["entity_id"] for c in all_choices} >= {diag_fc, onboard_lux, outdoor_lux}
    outdoor_item = next(c for c in all_choices if c["entity_id"] == outdoor_lux)
    assert outdoor_item["area_id"] == ""
    assert outdoor_item["area_name"] == ""

    # 2) Auto mode prefers has_statistics=True (diag_fc) over onboard_lux (no state_class)
    auto_res = resolve_area_ambient_light(hass, "office")
    assert auto_res["resolved_entity"] == diag_fc
    assert auto_res["unit"] == "fc"

    # 3) Scale-safe failover: calibrate diag_fc to [5..250], then make diag_fc unavailable -> onboard_lux uses safe defaults!
    get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG] = {
        "office": {
            "entity_id": "auto",
            "dark_lux": 5.0,
            "bright_lux": 250.0,
            "calibrated_entity_id": diag_fc,
            "sensor_bounds": {diag_fc: {"dark_lux": 5.0, "bright_lux": 250.0}},
        }
    }
    hass.states.async_set(
        diag_fc,
        "unavailable",
        {"unit_of_measurement": "fc", "state_class": "measurement"},
    )
    failover_res = resolve_area_ambient_light(hass, "office")
    assert failover_res["resolved_entity"] == onboard_lux
    assert failover_res["dark_lux"] == DEFAULT_AREA_DARK_LUX
    assert failover_res["bright_lux"] == DEFAULT_AREA_BRIGHT_LUX
    assert failover_res["is_calibrated"] is False
    assert failover_res["ambient_pct"] == normalize_ambient_lux(
        20.0, DEFAULT_AREA_DARK_LUX, DEFAULT_AREA_BRIGHT_LUX
    )
    assert failover_res["ambient_pct"] != normalize_ambient_lux(20.0, 5.0, 250.0)

    # 4) Multi-sensor "average" mode normalizes each sensor with its own bounds and computes median lux
    hass.states.async_set(
        diag_fc,
        "10.0",
        {"unit_of_measurement": "fc", "state_class": "measurement"},
    )
    get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG]["office"] = {
        "entity_id": "average",
        "dark_lux": 0.0,
        "bright_lux": 20.0,
        "calibrated_entity_id": diag_fc,
        "sensor_bounds": {
            diag_fc: {"dark_lux": 0.0, "bright_lux": 20.0},
            onboard_lux: {"dark_lux": 0.0, "bright_lux": 100.0},
        },
    }
    avg_res = resolve_area_ambient_light(hass, "office")
    expected_avg_pct = round(
        (normalize_ambient_lux(10.0, 0.0, 20.0) + normalize_ambient_lux(20.0, 0.0, 100.0))
        / 2
    )
    assert avg_res["mode_average_active"] is True
    assert avg_res["is_calibrated"] is True
    assert avg_res["resolved_name"] == "Average (2 sensors)"
    assert avg_res["lux"] == 15.0
    assert avg_res["ambient_pct"] == expected_avg_pct
    assert avg_res["wire"] == {"pct": expected_avg_pct, "lux": "15"}

    # 5) Cross-Area / shared outdoor sensor assigned to sensorless Hallway via WS command & live listener rebind
    coord.async_set_active_area("hallway")
    conn = make_ws_connection(hass)
    res_cross = await call_ws(
        hass,
        conn,
        20,
        "latter/system/command",
        command="set_area_illuminance",
        payload={"area_id": "hallway", "entity_id": outdoor_lux},
        studio_rev=STUDIO_REV,
    )
    assert res_cross["success"] is True
    assert outdoor_lux in get_tracked_illuminance_entity_ids(hass)
    assert any(r["area_id"] == "hallway" for r in get_all_areas_presence_summary(hass))

    # Studio payload includes catalog.illuminance_sensors and live.active_area_id / unit
    studio_payload = build_studio_state_payload(hass, coord)
    assert any(
        item["entity_id"] == outdoor_lux
        for item in studio_payload["catalog"]["illuminance_sensors"]
    )
    assert studio_payload["live"]["active_area_id"] == "hallway"
    assert studio_payload["live"]["active_area_illuminance_unit"] == "lx"
    assert studio_payload["live"]["active_area_illuminance_name"] == "Outdoor Lux"
    hallway_row = next(
        r
        for r in studio_payload["live"]["area_presence_grid"]
        if r["area_id"] == "hallway"
    )
    assert hallway_row["illuminance_calibrated"] is False

    # 6) WS subscription live lux streaming: ignores sub-display jitter, pushes on display change
    sub_conn = make_ws_connection(hass)
    await call_ws(
        hass,
        sub_conn,
        21,
        "latter/system/subscribe",
        subentry_id=coord.subentry_id,
        studio_rev=STUDIO_REV,
    )
    initial_events = len(sub_conn.messages)
    hass.states.async_set(
        outdoor_lux,
        "42.3",  # still formats to "42"
        {"device_class": "illuminance", "unit_of_measurement": "lx"},
    )
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=1))
    await hass.async_block_till_done()
    assert len(sub_conn.messages) == initial_events

    hass.states.async_set(
        outdoor_lux,
        "85.0",  # display changes "42" -> "85"
        {"device_class": "illuminance", "unit_of_measurement": "lx"},
    )
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=2))
    await hass.async_block_till_done()
    assert len(sub_conn.messages) > initial_events
    latest_event = sub_conn.messages[-1]["event"]
    assert latest_event["live"]["active_area_lux_display"] == "85"

    # Clean up subscription
    sub_conn.subscriptions[21]()
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_calibrate_area_illuminance_history_fallback_and_multi_sensor(
    recorder_mock: Any, hass: Any, setup_latter_hub: Any, monkeypatch: Any
) -> None:
    """Verify 7-day history bucketing fallback when statistics are empty, plus multi-sensor calibration."""
    from homeassistant.core import State

    _ = recorder_mock
    entry, _sys_obj, _coord = await setup_latter_hub(hass)
    ensure_area(hass, "Studio", area_id="studio")

    s1 = "sensor.studio_lux_a"
    s2 = "sensor.studio_lux_b"
    register_entity(hass, s1, platform="esphome", area_id="studio")
    register_entity(hass, s2, platform="esphome", area_id="studio")
    hass.states.async_set(
        s1, "10.0", {"device_class": "illuminance", "unit_of_measurement": "lx"}
    )
    hass.states.async_set(
        s2, "12.0", {"device_class": "illuminance", "unit_of_measurement": "fc"}
    )
    get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG] = {
        "studio": {"entity_id": "average"}
    }

    base_dt = (dt_util.utcnow() - timedelta(hours=10)).replace(
        minute=15, second=0, microsecond=0
    )

    def _fake_stats(*_args: Any, **_kwargs: Any) -> dict[str, list[dict[str, Any]]]:
        return {}

    def _fake_history(
        _hass: Any,
        _start: Any,
        _end: Any,
        entity_ids: list[str] | None = None,
        *_args: Any,
        **_kwargs: Any,
    ) -> dict[str, list[State]]:
        out: dict[str, list[State]] = {}
        for eid in entity_ids or []:
            scale = 1.0 if eid == s1 else 2.0
            st_list: list[State] = []
            for h, val in enumerate((0.2, 0.2, 0.3, 5.0, 15.0, 30.0, 45.0, 50.0)):
                st = State(eid, str(val * scale), last_updated=base_dt + timedelta(hours=h))
                st_list.append(st)
            out[eid] = st_list
        return out

    monkeypatch.setattr(
        "homeassistant.components.recorder.statistics.statistics_during_period",
        _fake_stats,
    )
    monkeypatch.setattr(
        "homeassistant.components.recorder.history.get_significant_states",
        _fake_history,
    )

    conn = make_ws_connection(hass)
    res = await call_ws(
        hass,
        conn,
        30,
        "latter/system/command",
        command="calibrate_area_illuminance",
        payload={"area_id": "studio"},
        studio_rev=STUDIO_REV,
    )
    assert res["success"] is True
    saved = get_global_config(hass)[CONF_AREA_ILLUMINANCE_CONFIG]["studio"]
    assert s1 in saved["sensor_bounds"]
    assert s2 in saved["sensor_bounds"]
    assert saved["sensor_bounds"][s2]["bright_lux"] > saved["sensor_bounds"][s1]["bright_lux"]
    assert saved["calibrated_entity_id"] == s1
    assert res["result"]["calibrated"][0]["unit"] == "lx"
    assert await hass.config_entries.async_unload(entry.entry_id) is True
