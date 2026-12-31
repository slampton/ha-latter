"""Studio entity labels, ESPHome entity section classifier, pure catalog/time helpers, and live Studio state payloads."""

from __future__ import annotations

import json
from typing import Any
import unittest

from tests.conftest import (
    FRONTEND_SRC,
    NODE_BIN as NODE,
    read_py_tree,
    read_studio_js_bundle,
    read_ts_tree,
    run_studio_node_esm as _run_node_esm,
)

STUDIO_JS = read_studio_js_bundle()


@unittest.skipUnless(NODE, "node is not installed")
class TestEntityLabels(unittest.TestCase):
    """D-061: labels from entity names use HA Sentence case while preserving acronyms & parenthesized units."""

    def test_entity_label_sentence_case(self) -> None:
        cases = {
            "Wake word": "Wake word",
            "Wake word 2": "Wake word 2",
            "Finished speaking detection": "Finished speaking detection",
            "Assist satellite": "Assist satellite",
            "wifi signal": "Wi-Fi signal",
            "BLE presence beacon": "BLE presence beacon",
            "iBeacon uuid": "iBeacon UUID",
            "Ram low water": "RAM low water",
            "Latency (ms)": "Latency (ms)",
            "Signal (dBm)": "Signal (dBm)",
            "ESPHome node": "ESPHome node",
            "security pin": "Security PIN",
        }
        got = _run_node_esm(
            f"""
            import {{ entityLabel }} from "./src/utils/format.js";
            const inputs = {json.dumps(list(cases))};
            process.stdout.write(JSON.stringify(inputs.map(entityLabel)));
            """
        )
        self.assertEqual(dict(zip(cases, got, strict=True)), cases)

    def test_every_entity_label_goes_through_it(self) -> None:
        format_ts = read_ts_tree("utils/format.ts")
        controls_ts = read_ts_tree("components/controls.ts", "components/controls")
        shared_ts = (FRONTEND_SRC / "views" / "system-shared-view.ts").read_text(encoding="utf-8")
        self.assertIn("export function entityLabel(", format_ts)
        self.assertIn("export function formatCatalogEntityLabel(", format_ts)
        self.assertIn("entityLabel(", controls_ts)
        self.assertIn("formatCatalogEntityLabel(", shared_ts)
        self.assertNotIn("window.entityLabel", STUDIO_JS)


class TestEntitySections(unittest.TestCase):
    """Which Studio section a Device entity lands in."""

    def classify(
        self, entity_id: str, name: str, domain: str = "select", key: str | None = None
    ) -> str:
        from custom_components.latter.groups import esphome_inspector as entity_sections

        return entity_sections.classify_esphome_entity_section(
            entity_id,
            name,
            domain,
            "",
            "config",
            translation_key=key,
            device_object_prefixes=("latter_desk_display", "desk_display"),
        )

    def test_assist_satellite_entities_are_voice(self) -> None:
        self.assertEqual(
            self.classify("select.desk_display_assistant", "Assistant", key="pipeline"), "voice"
        )
        self.assertEqual(
            self.classify(
                "select.desk_display_finished_speaking_detection",
                "Finished speaking detection",
                key="vad_sensitivity",
            ),
            "voice",
        )
        self.assertEqual(
            self.classify("select.desk_display_wake_word", "Wake word", key="wake_word"), "voice"
        )
        self.assertEqual(
            self.classify("select.desk_display_wake_word_2", "Wake word 2", key="wake_word_n"),
            "voice",
        )
        self.assertEqual(
            self.classify(
                "assist_satellite.desk_display_assist_satellite",
                "Assist satellite",
                domain="assist_satellite",
            ),
            "voice",
        )
        self.assertEqual(
            self.classify(
                "timer_list.desk_display_timers",
                "Timers",
                domain="timer_list",
                key="timers",
            ),
            "voice",
        )

    def test_device_prefix_never_decides(self) -> None:
        self.assertEqual(
            self.classify("switch.desk_display_mute", "Mute", domain="switch"), "other"
        )
        self.assertEqual(
            self.classify("select.desk_display_voice_visual_profile", "Voice: Visual Profile"),
            "other",
        )
        self.assertEqual(
            self.classify("select.desk_display_display_clock_face", "Display: Clock Face"),
            "other",
        )

    def test_desk_power_and_battery_page_regression(self) -> None:
        from custom_components.latter.groups import esphome_inspector as entity_sections

        desk = [
            ("sensor.desk_assistant_battery_level", "Battery Level"),
            ("binary_sensor.desk_assistant_battery_charging", "Battery Charging"),
            ("switch.desk_assistant_speaker_enable", "Speaker Enable"),
            ("binary_sensor.desk_assistant_boot_button", "Boot Button"),
        ]
        sections: dict[str, list[dict[str, str]]] = {}
        for ent, name in desk:
            sec = entity_sections.classify_esphome_entity_section(
                ent,
                name,
                ent.split(".")[0],
                "",
                "config",
                device_object_prefixes=("desk_assistant",),
            )
            sections.setdefault(sec, []).append({"entity_id": ent})
        self.assertEqual(set(sections), {"other", "battery"})
        payload_src = read_py_tree(
            "studio/domains/devices.py",
            "studio/domains/devices_queries.py",
            "studio/domains/system.py",
        )
        self.assertIn('"has_battery": coordinator.has_battery', payload_src)
        self.assertNotIn('("sleep" in sec_ids)', payload_src)
        self.assertNotIn('s.get("count"', payload_src)

    def test_ha_wake_word_is_the_one_wake_word_control(self) -> None:
        self.assertNotIn("active_wake", STUDIO_JS)
        self.assertNotIn("active wake", STUDIO_JS)
        audio_ts = (FRONTEND_SRC / "views" / "device-audio-view.ts").read_text(encoding="utf-8")
        self.assertIn('it.key === "wake_word"', audio_ts)
        self.assertIn('it.key === "wake_word_n"', audio_ts)

    def test_quick_action_buttons_always_classify_as_actions(self) -> None:
        from custom_components.latter.groups import esphome_inspector as entity_sections

        cases = [
            ("button.desk_display_actions_hibernate_device", "Actions: Hibernate Device"),
            ("button.desk_display_actions_restart_device", "Actions: Restart Device"),
            ("button.desk_display_restart", "Restart"),
        ]
        for ent_id, friendly in cases:
            with self.subTest(entity_id=ent_id, friendly=friendly):
                self.assertEqual(self.classify(ent_id, friendly, domain="button"), "actions")
        self.assertEqual(
            entity_sections.classify_esphome_entity_section(
                "sensor.desk_display_wi_fi_signal",
                "Wi-Fi Signal",
                "sensor",
                "signal_strength",
                "diagnostic",
                device_object_prefixes=("desk_display",),
            ),
            "network",
        )
        self.assertEqual(
            entity_sections.classify_esphome_entity_section(
                "sensor.desk_display_timer_ends",
                "Timer Ends",
                "sensor",
                "timestamp",
                "diagnostic",
                device_object_prefixes=("desk_display",),
            ),
            "network",
        )
        self.assertEqual(
            self.classify(
                "switch.desk_display_speaker_enable",
                "Speaker Enable",
                domain="switch",
            ),
            "other",
        )


@unittest.skipUnless(NODE, "node is not installed")
class TestStudioTimeAndCatalogLogic(unittest.TestCase):
    """Pure Studio TypeScript time formatting, alarm slots, capability catalog gates, and pref section overlay."""

    def test_universal_12h_vs_24h_time_and_alarm_formatters(self) -> None:
        got = _run_node_esm(
            """
            import {
              formatClockDuration,
              parseAlarmsSummary,
              serializeAlarmsSummary,
            } from "./src/domain/alarms.js";
            import {
              defaultLocaleTimeFormat,
              formatClockHhMm,
              formatHourSlot,
            } from "./src/utils/format.js";
            const slots = parseAlarmsSummary("19:30|1|0;08:30|0|2;09:00|0|2");
            const hours12 = Array.from({ length: 24 }, (_, h) => formatHourSlot(h, false));
            const hours24 = Array.from({ length: 24 }, (_, h) => formatHourSlot(h, true));
            process.stdout.write(JSON.stringify({
              tf24: defaultLocaleTimeFormat({ locale: { language: "en", time_format: "24" } }),
              tf12: defaultLocaleTimeFormat({ locale: { language: "en", time_format: "am_pm" } }),
              alarm12: formatClockHhMm(slots[0].time, false),
              alarm24: formatClockHhMm(slots[0].time, true),
              roundtrip: serializeAlarmsSummary(slots),
              hours12Sample: [hours12[0], hours12[7], hours12[12], hours12[22]],
              hours24Sample: [hours24[0], hours24[7], hours24[12], hours24[22]],
              durShort: formatClockDuration(125),
              durLong: formatClockDuration(3665),
            }));
            """
        )
        self.assertEqual(got["tf24"], "24-Hour")
        self.assertEqual(got["tf12"], "12-Hour (AM/PM)")
        self.assertEqual(got["alarm12"], "7:30 PM")
        self.assertEqual(got["alarm24"], "19:30")
        self.assertEqual(got["roundtrip"], "19:30|1|0;08:30|0|2;09:00|0|2")
        self.assertEqual(
            got["hours12Sample"], ["12:00 AM", "7:00 AM", "12:00 PM", "10:00 PM"]
        )
        self.assertEqual(got["hours24Sample"], ["00:00", "07:00", "12:00", "22:00"])
        self.assertEqual(got["durShort"], "02:05")
        self.assertEqual(got["durLong"], "01:01:05")

    def test_capability_catalog_filtering_and_pref_section_overlay(self) -> None:
        got = _run_node_esm(
            """
            import { GAMES_ITEMS_CATALOG, SHORTCUT_ROUTES_CATALOG, TOOLS_ITEMS_CATALOG } from "./src/constants.js";
            import {
              applyDevicePatchToPayload,
              isCatalogItemSupported,
            } from "./src/state/group-overlay.js";
            const roundImuCaps = { is_round: true, has_imu: true };
            const rectWallCaps = { is_round: false, has_imu: false };
            const unknownImuCaps = {};
            const roundTools = TOOLS_ITEMS_CATALOG.filter((it) => isCatalogItemSupported(it, roundImuCaps)).map((it) => it.token);
            const rectTools = TOOLS_ITEMS_CATALOG.filter((it) => isCatalogItemSupported(it, rectWallCaps)).map((it) => it.token);
            const imuGames = GAMES_ITEMS_CATALOG.filter((it) => isCatalogItemSupported(it, roundImuCaps)).map((it) => it.token);
            const noImuGames = GAMES_ITEMS_CATALOG.filter((it) => isCatalogItemSupported(it, rectWallCaps)).map((it) => it.token);
            const unknownGames = GAMES_ITEMS_CATALOG.filter((it) => isCatalogItemSupported(it, unknownImuCaps)).map((it) => it.token);
            const imuGameRoutes = SHORTCUT_ROUTES_CATALOG.filter((it) => it.group === "Games" && isCatalogItemSupported(it, roundImuCaps)).map((it) => it.token);
            const noImuGameRoutes = SHORTCUT_ROUTES_CATALOG.filter((it) => it.group === "Games" && isCatalogItemSupported(it, rectWallCaps)).map((it) => it.token);
            const payload = {
              subentry_id: "sub_1",
              config: {
                kind: "device",
                device_group: "pocket_carry",
                home_screen_enabled: true,
                start_screen: "Home",
                is_roaming: true,
              },
              capabilities: rectWallCaps,
              device_groups: [
                { id: "pocket_carry", name: "Pocket Carry", device_config: { sync_device_area: false } },
              ],
              device_prefs: [
                { key: "sync_device_area", label: "Voice Follows Me", section: "audio", group_tier: "behavior", domain: "switch", value: false },
                { key: "bedtime_brightness", label: "Bedtime brightness", section: "power", group_tier: "behavior", domain: "number", value: 15 },
              ],
            };
            applyDevicePatchToPayload(payload, { home_screen_enabled: false, bedtime_brightness: 25 });
            const startAfterSingleApp = payload.config.start_screen;
            const bedtimePrefValue = payload.device_prefs.find((p) => p.key === "bedtime_brightness")?.value;
            applyDevicePatchToPayload(payload, { sync_device_area: true });
            const detachedGroup = payload.config.device_group;
            process.stdout.write(JSON.stringify({
              roundTools,
              rectTools,
              imuGames,
              noImuGames,
              unknownGames,
              imuGameRoutes,
              noImuGameRoutes,
              startAfterSingleApp,
              bedtimePrefValue,
              detachedGroup,
            }));
            """
        )
        self.assertIn("level", got["roundTools"])
        self.assertNotIn("level", got["rectTools"])
        self.assertIn("flashlight", got["rectTools"])
        self.assertEqual(got["imuGames"], ["marbles", "archery", "bricks"])
        self.assertEqual(got["noImuGames"], ["blocks", "drop_four", "bricks"])
        self.assertEqual(
            got["unknownGames"],
            ["blocks", "drop_four", "marbles", "archery", "bricks"],
        )
        self.assertEqual(
            got["imuGameRoutes"],
            ["games:marbles", "games:archery", "games:bricks"],
        )
        self.assertEqual(
            got["noImuGameRoutes"],
            ["games:bricks", "games:blocks", "games:drop_four"],
        )
        self.assertEqual(got["startAfterSingleApp"], "Time App")
        self.assertEqual(got["bedtimePrefValue"], 25)
        self.assertEqual(got["detachedGroup"], "custom")


async def test_build_studio_state_payload_device_ble_tag_and_system_scopes(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify real Home Assistant Studio state payload builder across Device, BLE Tag, and System scopes."""
    from custom_components.latter.studio.domains.system import build_studio_state_payload
    from tests.helpers.ha_setup import register_entity

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    tag_coord = sys_obj.coordinators["sub_tag"]

    # Seed representative ESPHome entities on the bound device
    esp_dev_id = coord.esphome_device_id
    assert esp_dev_id is not None
    for eid, name, state in (
        ("select.pocket_assistant_wake_word", "Wake word", "okay_nabu"),
        ("button.pocket_assistant_actions_find_my_device", "Actions: Find My Device", "unknown"),
        ("sensor.pocket_assistant_battery_level", "Battery level", "84"),
    ):
        register_entity(
            hass,
            eid,
            platform="esphome",
            device_id=esp_dev_id,
            original_name=name,
            translation_key="wake_word" if eid.endswith("_wake_word") else None,
        )
        hass.states.async_set(eid, state)

    dev_payload = build_studio_state_payload(hass, coord, include_catalog=True)
    assert dev_payload["config"]["kind"] == "device"
    assert "catalog" in dev_payload
    assert "has_display" not in dev_payload["capabilities"]
    sys_dev_map = {d["subentry_id"]: d for d in dev_payload["system_devices"]}
    assert sys_dev_map[coord.subentry_id]["has_imu"] is coord.has_imu
    assert sys_dev_map[tag_coord.subentry_id]["has_imu"] is False
    assert any(p["key"] == "time_format" for p in dev_payload["device_prefs"])
    sec_by_id = {s["id"]: s["items"] for s in dev_payload["esphome"]["sections"]}
    assert any(it["entity_id"] == "select.pocket_assistant_wake_word" for it in sec_by_id["voice"])
    assert any(
        it["entity_id"] == "button.pocket_assistant_actions_find_my_device"
        for it in sec_by_id["actions"]
    )

    # Diet payload omits catalog while preserving device sections & system_devices
    diet_payload = build_studio_state_payload(hass, coord, include_catalog=False)
    assert "catalog" not in diet_payload
    assert len(diet_payload["system_devices"]) == 2

    # BLE tag payload marks kind="ble_tag"
    ble_payload = build_studio_state_payload(hass, tag_coord, include_catalog=False)
    assert ble_payload["config"]["kind"] == "ble_tag"
    assert "has_display" not in ble_payload["capabilities"]

    # System-only payload (coordinator=None) works cleanly without an active device
    sys_payload = build_studio_state_payload(hass, None, include_catalog=True)
    assert "system_config" in sys_payload
    assert "catalog" in sys_payload
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_studio_payload_skip_sections_and_single_pass_optimizations(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify skip_sections omits all 9 heavy sections without HMAC-signing catalogs, computes device_group once per device, and caches BLE tag model lookups."""
    from unittest.mock import patch

    from custom_components.latter.const import (
        CONF_SCREENSAVER_PHOTO_IDS,
        CONF_WALLPAPER_FAVORITES,
        CONF_WALLPAPER_MODE,
        CONF_WALLPAPER_SOURCE,
    )
    from custom_components.latter.studio.domains import (
        photos as photos_domain,
        presence as presence_domain,
        system as system_domain,
    )

    entry, sys_obj, coord = await setup_latter_hub(hass, with_device=True, with_ble_tag=True)
    assert coord is not None
    tag_coord = sys_obj.coordinators["sub_tag"]
    coord.update_device_config(
        {
            **coord.device_data,
            CONF_WALLPAPER_MODE: "single",
            CONF_WALLPAPER_SOURCE: "preset:ocean_waves",
            CONF_WALLPAPER_FAVORITES: ["preset:ocean_waves", "missing_photo_id"],
            CONF_SCREENSAVER_PHOTO_IDS: ["preset:ocean_waves", "missing_ss_id"],
        }
    )
    coord.visuals.current_wallpaper = "preset:ocean_waves"

    # 1) Skipping all heavy sections + device_photo_previews omits them, skips build_photo_pool_preview,
    #    yet still computes active thumb URL and cleans favorite/screensaver ID lists.
    all_skipped = (
        "discovered_ble_devices",
        "discovered_latter_devices",
        "ignored_latter_devices",
        "ble_area_signatures",
        "photo_collections",
        "system_controls",
        "locale_strings",
        "device_photo_previews",
    )
    with patch.object(
        photos_domain, "build_photo_pool_preview", side_effect=AssertionError("should not be called")
    ):
        slim = system_domain.build_studio_state_payload(
            hass,
            coord,
            include_catalog=True,
            skip_sections=all_skipped,
        )
    for skipped_key in all_skipped:
        assert skipped_key not in slim
    assert "catalog" in slim
    assert slim["config"]["wallpaper_favorites"] == ["preset:ocean_waves"]
    assert slim["config"]["screensaver_photo_ids"] == ["preset:ocean_waves"]
    assert "preset%3Aocean_waves" in slim["live"]["active_wallpaper_thumb_url"]
    assert "&sig=" in slim["live"]["active_wallpaper_thumb_url"]

    # 2) Full payload resolves device_group ONCE per non-BLE-tag coordinator (not 300+ times)
    from custom_components.latter.groups.device_groups import resolve_effective_device_group

    grp_calls: list[str] = []

    def _spy_resolve_grp(*args: Any, **kwargs: Any) -> str:
        grp_calls.append(args[1].subentry_id)
        return resolve_effective_device_group(*args, **kwargs)

    with patch.object(system_domain, "resolve_effective_device_group", side_effect=_spy_resolve_grp):
        system_domain.build_studio_state_payload(hass, coord, include_catalog=False)
    assert grp_calls == [coord.subentry_id]

    # 3) BLE tag model description is cached on coord.presence across repeated pushes (zero repeated BT scans)
    tag_coord.presence.cached_ble_model = None
    with patch.object(
        presence_domain, "describe_ble_target_model", return_value="Apple AirTag"
    ) as mock_desc:
        p1 = system_domain.build_studio_state_payload(hass, tag_coord, include_catalog=False)
        p2 = system_domain.build_studio_state_payload(hass, tag_coord, include_catalog=False)
    assert mock_desc.call_count == 1
    row1 = next(d for d in p1["system_devices"] if d["subentry_id"] == tag_coord.subentry_id)
    row2 = next(d for d in p2["system_devices"] if d["subentry_id"] == tag_coord.subentry_id)
    assert row1["model_label"] == "Apple AirTag"
    assert row2["model_label"] == "Apple AirTag"

    # 4) Stationary mains-powered display sets has_battery=False; security_pin_policy shared control omits inverted option_labels
    coord.runtime.hello_manifest = {
        "v": 1,
        "w": 720,
        "h": 720,
        "battery": 0,
        "stationary": 1,
    }
    wall_payload = system_domain.build_studio_state_payload(
        hass, coord, include_catalog=False
    )
    assert wall_payload["capabilities"]["has_battery"] is False
    pin_ctrl = next(
        c
        for c in wall_payload["system_controls"]
        if c.get("pref_key") == "security_pin_policy"
    )
    assert pin_ctrl["name"] == "Perimeter security policy"
    assert "option_labels" not in pin_ctrl

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_system_shared_controls_subgroup_layout_and_ordering(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify every `system_controls` entry emits a canonical subgroup in deterministic section order (D-096)."""
    from custom_components.latter.studio.domains.system import build_studio_state_payload

    entry, _sys_obj, coord = await setup_latter_hub(hass, with_device=True)
    assert coord is not None
    coord.runtime.hello_manifest = {
        "display": 1,
        "w": 466,
        "h": 466,
        "shape": "circle",
        "battery": 1,
        "speaker": 1,
        "mic": 1,
        "ble": 1,
        "imu": 1,
        "stationary": 0,
    }

    payload = build_studio_state_payload(hass, coord, include_catalog=False)
    controls = payload["system_controls"]
    assert controls

    # Every control has a non-empty subgroup string
    for ctrl in controls:
        assert isinstance(ctrl.get("subgroup"), str) and ctrl["subgroup"], ctrl

    # Sections appear strictly in canonical order without interleaving
    expected_sections = ["display", "interface", "audio", "power", "presence", "system"]
    seen_sections: list[str] = []
    for ctrl in controls:
        sec = ctrl["section"]
        if not seen_sections or seen_sections[-1] != sec:
            seen_sections.append(sec)
    assert seen_sections == expected_sections

    # Within each section, subgroups are contiguous (no subgroup split across non-adjacent blocks)
    for sec in expected_sections:
        sec_ctrls = [c for c in controls if c["section"] == sec]
        seen_subs: list[str] = []
        for ctrl in sec_ctrls:
            sub = ctrl["subgroup"]
            if not seen_subs or seen_subs[-1] != sub:
                assert sub not in seen_subs, f"Subgroup {sub!r} split in section {sec!r}"
                seen_subs.append(sub)

    # Audio section mirrors Device -> Audio: voice_assistant -> wake_word_sensitivity -> sound_playback,
    # with each ww_cutoff_<m> immediately following ww_sens_<m>
    audio_ctrls = [c for c in controls if c["section"] == "audio"]
    audio_subs: list[str] = []
    for ctrl in audio_ctrls:
        if not audio_subs or audio_subs[-1] != ctrl["subgroup"]:
            audio_subs.append(ctrl["subgroup"])
    assert audio_subs == ["voice_assistant", "wake_word_sensitivity", "sound_playback"]

    ww_keys = [
        c["pref_key"]
        for c in audio_ctrls
        if c["subgroup"] == "wake_word_sensitivity"
    ]
    assert ww_keys == [
        "ww_sens_okay_nabu",
        "ww_cutoff_okay_nabu",
        "ww_sens_hey_jarvis",
        "ww_cutoff_hey_jarvis",
        "ww_sens_hey_mycroft",
        "ww_cutoff_hey_mycroft",
    ]
    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_system_devices_ble_hint_fields_for_calibration_d098(
    hass: Any, setup_latter_hub: Any
) -> None:
    """Verify `system_devices[]` emits real beacon mode, display power state, and Companion TX fields (D-098)."""
    from custom_components.latter.const import CONF_BLE_TARGET_ADDRESS
    from custom_components.latter.studio.domains.system import build_studio_state_payload

    entry, _sys_obj, coord = await setup_latter_hub(
        hass,
        with_device=True,
        with_ble_tag=True,
        extra_device_data={"ble_beacon_mode": "Handheld + Screen Off"},
    )
    assert coord is not None
    coord.runtime.hello_manifest = {
        "display": 1,
        "w": 466,
        "h": 466,
        "shape": "circle",
        "battery": 1,
        "ble": 1,
        "stationary": 0,
    }
    coord.prefs.display_power_state = 2

    payload = build_studio_state_payload(hass, coord, include_catalog=False)
    devs_by_sub = {d["subentry_id"]: d for d in payload["system_devices"]}
    latter_dev = devs_by_sub[coord.subentry_id]
    assert latter_dev["is_online"] is True
    assert latter_dev["ble_beacon_mode"] == "Handheld + Screen Off"
    assert latter_dev["display_power_state"] == 2
    assert latter_dev["ble_transmitter_state"] == ""
    assert latter_dev["ble_transmitter_low_power"] is False

    # Hardware MAC tag emits empty Companion App transmitter fields
    ble_dev_mac = devs_by_sub["sub_tag"]
    assert ble_dev_mac["kind"] == "ble_tag"
    assert ble_dev_mac["ble_beacon_mode"] == ""
    assert ble_dev_mac["display_power_state"] is None
    assert ble_dev_mac["ble_transmitter_state"] == ""
    assert ble_dev_mac["ble_transmitter_low_power"] is False

    # Offline Device clears stale display_power_state to None
    from tests.helpers import set_esphome_available

    set_esphome_available(hass, "pocket_assistant", False)
    hass.states.async_set("media_player.pocket_assistant_music", "unavailable")
    payload_offline = build_studio_state_payload(hass, coord, include_catalog=False)
    latter_offline = next(
        d for d in payload_offline["system_devices"] if d["subentry_id"] == coord.subentry_id
    )
    assert latter_offline["is_online"] is False
    assert latter_offline["display_power_state"] is None
    set_esphome_available(hass, "pocket_assistant", True)

    # Companion App BLE transmitter reflects real state & low-power flag
    tag_sub = entry.subentries["sub_tag"]
    hass.config_entries.async_update_subentry(
        entry,
        tag_sub,
        data={
            **tag_sub.data,
            CONF_BLE_TARGET_ADDRESS: "sensor.test_phone_ble_transmitter",
        },
    )
    hass.states.async_set(
        "sensor.test_phone_ble_transmitter",
        "Stopped",
        {"Transmitting power": "ultraLow", "Advertise mode": "lowPower"},
    )
    payload_tx_off = build_studio_state_payload(hass, coord, include_catalog=False)
    ble_dev_off = next(d for d in payload_tx_off["system_devices"] if d["subentry_id"] == "sub_tag")
    assert ble_dev_off["ble_beacon_mode"] == ""
    assert ble_dev_off["display_power_state"] is None
    assert ble_dev_off["ble_transmitter_state"] == "Stopped"
    assert ble_dev_off["ble_transmitter_low_power"] is True

    # Switching Companion App transmitter to balanced/high clears `ble_transmitter_low_power`
    hass.states.async_set(
        "sensor.test_phone_ble_transmitter",
        "Transmitting",
        {"Transmitting power": "high", "Advertise mode": "lowLatency"},
    )
    payload_high = build_studio_state_payload(hass, coord, include_catalog=False)
    ble_dev_high = next(d for d in payload_high["system_devices"] if d["subentry_id"] == "sub_tag")
    assert ble_dev_high["ble_transmitter_state"] == "Transmitting"
    assert ble_dev_high["ble_transmitter_low_power"] is False

    # Stationary mains Device does not emit handheld `ble_beacon_mode`
    coord.runtime.hello_manifest = {
        "display": 1,
        "w": 480,
        "h": 480,
        "shape": "rect",
        "battery": 0,
        "ble": 1,
        "stationary": 1,
    }
    payload_mains = build_studio_state_payload(hass, coord, include_catalog=False)
    mains_dev = next(
        d for d in payload_mains["system_devices"] if d["subentry_id"] == coord.subentry_id
    )
    assert mains_dev["ble_beacon_mode"] == ""

    assert await hass.config_entries.async_unload(entry.entry_id) is True


async def test_resolve_entity_display_name_and_system_scope_links_entry_id(
    hass: Any,
) -> None:
    """Verify `resolve_entity_display_name` fallback chain and System-scope `links.entry_id`."""
    from types import SimpleNamespace

    from custom_components.latter.hub_registry import resolve_entity_display_name
    from custom_components.latter.studio.domains.system import build_studio_state_payload
    from tests.helpers import add_mock_entry, prepare_latter_dependencies, register_entity

    await prepare_latter_dependencies(hass)

    # 1) Explicit `friendly_name` attribute wins over `state.name` and registry
    reg_entry = register_entity(
        hass,
        "light.kitchen_disp",
        platform="test",
        unique_id="kitchen_light_disp",
        original_name="Registry Original",
    )
    hass.states.async_set("light.kitchen_disp", "on", {"friendly_name": "Kitchen Pendant"})
    assert resolve_entity_display_name(hass, "light.kitchen_disp") == "Kitchen Pendant"

    # 2) Non-entity-id `state.name` wins when `friendly_name` attribute is absent
    fake_state = SimpleNamespace(
        entity_id="light.hall", attributes={}, name="Hallway Sconce"
    )
    assert (
        resolve_entity_display_name(
            hass, "light.hall", state=fake_state, reg_entry=reg_entry
        )
        == "Hallway Sconce"
    )

    # 3) Registry `name` / `original_name` wins when state has no display name
    blank_state = SimpleNamespace(
        entity_id="light.kitchen_disp", attributes={}, name="light.kitchen_disp"
    )
    assert (
        resolve_entity_display_name(
            hass, "light.kitchen_disp", state=blank_state, reg_entry=reg_entry
        )
        == "Registry Original"
    )

    # 4) Explicit `fallback` and finally `entity_id` when neither state nor registry has a name
    assert (
        resolve_entity_display_name(hass, "sensor.missing_xyz", fallback="Custom Fallback")
        == "Custom Fallback"
    )
    assert resolve_entity_display_name(hass, "sensor.missing_xyz") == "sensor.missing_xyz"

    # 5) System-scope Studio payload (`coordinator=None`) exposes `links.entry_id`
    entry = add_mock_entry(hass, entry_id="sys_entry_links_01", data={})
    assert await hass.config_entries.async_setup(entry.entry_id) is True
    await hass.async_block_till_done()
    sys_payload = build_studio_state_payload(hass, None, include_catalog=False)
    assert sys_payload["links"]["entry_id"] == "sys_entry_links_01"
    assert await hass.config_entries.async_unload(entry.entry_id) is True


if __name__ == "__main__":
    unittest.main()
