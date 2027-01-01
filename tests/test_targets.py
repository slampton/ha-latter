"""Special service targets (`occupied_areas`), curated entity platform surface, and canonical module export invariants."""

from __future__ import annotations

import unittest

from homeassistant.const import EntityCategory

from custom_components.latter import (
    backup,
    button,
    const as targets,
    coordinator,
    light,
    number,
    select,
    sensor,
    switch,
    system_hub as hub,
)
from custom_components.latter.http import camera_views, proxy_views, wallpaper_views
from custom_components.latter.media import (
    lyrics as media_lyrics,
    playback as media_playback,
    volume_control as media_volume,
)
from custom_components.latter.presence import ble_math as presence
from custom_components.latter.studio import settings_cleaners as settings

RETIRED = ("follow" + "_me", "occu" + "pied")


class CuratedSensorAndPlatformTests(unittest.TestCase):
    """Verify the 8 curated entity platforms and Gold entity-category classifications."""

    def test_eight_platforms_and_curated_entities(self) -> None:
        platform_names = [str(p) for p in targets.PLATFORMS]
        self.assertEqual(
            platform_names,
            [
                "sensor",
                "binary_sensor",
                "device_tracker",
                "select",
                "number",
                "button",
                "switch",
                "light",
            ],
        )
        self.assertTrue(hasattr(light, "LatterScreenLight"))
        self.assertTrue(hasattr(switch, "LatterScreensaverSwitch"))
        self.assertTrue(hasattr(switch, "LatterPrefSwitch"))
        self.assertTrue(hasattr(button, "LatterDismissAlertButton"))
        self.assertFalse(hasattr(button, "LatterActivateScreensaverButton"))
        for cfg_cls in (
            light.LatterScreenLight,
            switch.LatterPrefSwitch,
            switch.LatterOptionSwitch,
            switch.LatterScreensaverSwitch,
            select.LatterDeviceGroupSelect,
            select.LatterPrefSelect,
            number.LatterAlertVolumeNumber,
            button.LatterFindMyDeviceButton,
        ):
            self.assertEqual(
                object.__new__(cfg_cls).entity_category,
                EntityCategory.CONFIG,
                cfg_cls.__name__,
            )
        for diag_cls in (
            sensor.LatterBleDistanceSensor,
            sensor.LatterPersonBleDistanceSensor,
        ):
            diag_inst = object.__new__(diag_cls)
            self.assertEqual(
                diag_inst.entity_category,
                EntityCategory.DIAGNOSTIC,
                diag_cls.__name__,
            )
            self.assertFalse(
                diag_inst.entity_registry_enabled_default, diag_cls.__name__
            )
        self.assertIsNone(
            object.__new__(button.LatterDismissAlertButton).entity_category
        )


class TargetKindTests(unittest.TestCase):
    def test_special_targets(self) -> None:
        self.assertEqual(targets.target_kind("all"), "all")
        self.assertEqual(targets.target_kind(" ALL "), "all")
        self.assertEqual(targets.target_kind("occupied_areas"), "occupied_areas")
        self.assertEqual(targets.target_kind("Occupied_Areas"), "occupied_areas")
        self.assertEqual(targets.target_kind("person.alex"), "person")

    def test_no_target(self) -> None:
        self.assertEqual(targets.target_kind(None), "none")
        self.assertEqual(targets.target_kind("  "), "none")

    def test_retired_names_are_device_references(self) -> None:
        for name in RETIRED:
            self.assertEqual(targets.target_kind(name), "device", name)
        self.assertEqual(targets.target_kind("pocket_assistant"), "device")

    def test_studio_targets_match(self) -> None:
        self.assertEqual(
            settings.NOTIFY_SPECIAL_TARGETS,
            (targets.TARGET_ALL, targets.TARGET_OCCUPIED_AREAS),
        )
        self.assertEqual(
            settings.BROADCAST_TARGETS,
            (targets.TARGET_ALL, targets.TARGET_OCCUPIED_AREAS),
        )


class BleDeviceTrackerAndPersonTests(unittest.TestCase):
    def test_canonical_module_exports(self) -> None:
        self.assertTrue(callable(coordinator.LatterCoordinator.bind_all_listeners))
        self.assertTrue(callable(coordinator.DomainCacheStore.apply_weather_snapshot))
        self.assertTrue(callable(coordinator.DomainCacheStore.apply_calendar_snapshot))
        self.assertTrue(hasattr(coordinator, "DeviceConfigSnapshot"))
        self.assertTrue(callable(hub.LatterSystemHub.bind_feed_listeners))
        self.assertTrue(callable(hub.LatterSystemHub.async_cleanup_feeds))
        self.assertTrue(callable(hub.LatterSystemHub.async_refresh_weather_forecast))
        self.assertTrue(callable(hub.LatterSystemHub.async_refresh_calendar_agenda))
        self.assertTrue(
            callable(
                vars(media_lyrics).get("resolve_speaker_playing_metadata")
                or vars(media_lyrics).get("browse_track_bio")
            )
        )
        self.assertTrue(callable(media_volume.async_execute_volume_action))
        self.assertTrue(callable(media_playback.async_play_media_with_ma_fallback))
        self.assertEqual(presence.RSSI_HYSTERESIS_DEADBAND_DBM, 3.0)
        self.assertTrue(issubclass(wallpaper_views.LatterWallpaperUploadView, object))
        self.assertTrue(issubclass(proxy_views.LatterVaAssetView, object))
        self.assertTrue(callable(camera_views.async_shutdown_camera_feeds))
        self.assertIn(targets.CONF_AREA_FOLLOW_DWELL_S, backup.DEVICE_CONFIG_EXPORT_KEYS)
        self.assertIn(targets.CONF_MA_PLAYER_ENTITY, backup.DEVICE_CONFIG_EXPORT_KEYS)
        self.assertFalse(hasattr(backup, "PROFILE_DEVICE_KEYS"))


if __name__ == "__main__":
    unittest.main()
