"""Standalone tests for Latter Studio: catalog/resource gates, brand assets, RBAC session, and Activity Card."""

from __future__ import annotations

from types import SimpleNamespace
import unittest

from custom_components.latter import (
    backup,
    const as latter_const,
    protocol_policy,
    protocol_shortcuts,
    protocol_specs,
)
from custom_components.latter.groups import (
    device_groups,
    esphome_inspector as entity_sections,
)
from custom_components.latter.studio import (
    settings_cleaners as settings,
    state_gates as scope,
)
from tests.conftest import LATTER_DIR

activity_policy = SimpleNamespace(
    **(vars(protocol_specs) | vars(protocol_policy) | vars(protocol_shortcuts))
)
groups = SimpleNamespace(**(vars(device_groups) | vars(entity_sections)))
catalog_gate = scope


class TestPayloadDiet(unittest.TestCase):
    """The entity catalog travels only with get_state, the first subscription answer, and after a registry change."""

    def test_gate_opens_once_per_registry_change(self) -> None:
        gate = catalog_gate.CatalogGate()
        self.assertFalse(gate.take())
        gate.mark_dirty()
        gate.mark_dirty()
        self.assertTrue(gate.take())
        self.assertFalse(gate.take())


class TestViewLayout(unittest.TestCase):
    """Behavioral Studio entity classification and Hassfest PNG brand asset verification."""

    def test_home_sun_and_moon_switches_in_home_section(self) -> None:
        self.assertEqual(
            entity_sections.classify_esphome_entity_section(
                "switch.pocket_home_sun", "Home: Sun", "switch", "", "config"
            ),
            "other",
        )
        self.assertEqual(
            entity_sections.classify_esphome_entity_section(
                "switch.pocket_home_moon", "Home: Moon", "switch", "", "config"
            ),
            "other",
        )

    def test_brand_images_are_valid_png(self) -> None:
        raw_by_name: dict[str, bytes] = {}
        sizes: dict[str, int] = {}
        for name in (
            "icon.png",
            "icon@2x.png",
            "dark_icon.png",
            "dark_icon@2x.png",
        ):
            data = (LATTER_DIR / "brand" / name).read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"), name)
            self.assertNotIn(b"\xef\xbf\xbd", data[:64], name)
            self.assertEqual(
                data[25],
                6,
                f"{name} must be RGBA (color type 6) with transparent background",
            )
            raw_by_name[name] = data
            sizes[name] = int.from_bytes(data[16:20], "big")
        self.assertEqual((sizes["icon.png"], sizes["icon@2x.png"]), (256, 512))
        self.assertEqual(
            (sizes["dark_icon.png"], sizes["dark_icon@2x.png"]), (256, 512)
        )
        self.assertNotEqual(raw_by_name["icon.png"], raw_by_name["dark_icon.png"])
        self.assertNotEqual(
            raw_by_name["icon@2x.png"], raw_by_name["dark_icon@2x.png"]
        )

        # Hassfest [BRAND_IMAGES]: reject logo assets that duplicate the fallback icon bytes.
        for logo_name, icon_name in (
            ("logo.png", "icon.png"),
            ("logo@2x.png", "icon@2x.png"),
            ("dark_logo.png", "dark_icon.png"),
            ("dark_logo@2x.png", "dark_icon@2x.png"),
        ):
            logo_path = LATTER_DIR / "brand" / logo_name
            if logo_path.exists():
                logo_data = logo_path.read_bytes()
                self.assertTrue(logo_data.startswith(b"\x89PNG\r\n\x1a\n"), logo_name)
                self.assertEqual(
                    logo_data[25],
                    6,
                    f"{logo_name} must be RGBA (color type 6) with transparent background",
                )
                self.assertNotEqual(
                    logo_data,
                    raw_by_name[icon_name],
                    f"{logo_name} must not duplicate {icon_name}",
                )


class TestActivityCard(unittest.TestCase):
    """The Home Activity Card: a Device setting, carried as area_context.activity_card / activity_sources."""

    def setUp(self) -> None:
        self.policy = activity_policy

    def test_normalize_sources(self) -> None:
        n = self.policy.normalize_activity_sources
        self.assertEqual(n("timers, Calendar,timers"), "calendar,timers")
        self.assertEqual(n(["alarms", "music_queue"]), "music_queue,alarms")
        self.assertEqual(n(""), "")
        with self.assertRaises(ValueError):
            n("calendar,weather")

    def test_payload_never_sends_an_on_card_without_sources(self) -> None:
        p = self.policy.activity_payload
        self.assertEqual(p(True, "calendar,timers"), (1, "calendar,timers"))
        self.assertEqual(p(False, "calendar,timers"), (0, "calendar,timers"))
        self.assertEqual(p(True, ""), (0, ""))

    def test_defaults_match_the_protocol_and_the_setting_is_everywhere(self) -> None:
        protocol = protocol_specs.PROTOCOL_V1_DATA
        self.assertEqual(protocol["defaults"]["activity_card"], "1")
        self.assertEqual(
            protocol["defaults"]["activity_sources"],
            ",".join(self.policy.ACTIVITY_SOURCE_KEYS),
        )
        self.assertIs(latter_const.DEFAULT_ACTIVITY_CARD, True)
        self.assertEqual(
            latter_const.DEFAULT_ACTIVITY_SOURCES,
            protocol["defaults"]["activity_sources"],
        )
        fields = {
            f["name"]: f for f in protocol["domains"]["device_runtime_config"]["fields"]
        }
        self.assertEqual(fields["activity_card"]["type"], "bool")
        self.assertEqual(fields["activity_sources"]["type"], "csv")
        self.assertIn("activity_card", settings.DEVICE_BOOL_KEYS)
        self.assertIn("activity_sources", settings.DEVICE_TEXT_KEYS)
        self.assertNotIn(
            "activity_card",
            groups.reset_subentry_data(
                {"activity_card": False}, {}, groups.DEVICE_IDENTITY_KEYS
            ),
        )
        self.assertIn("activity_card", backup.DEVICE_CONFIG_EXPORT_KEYS)
        self.assertIn("activity_sources", backup.DEVICE_CONFIG_EXPORT_KEYS)
        self.assertIn("activity_sources", groups.GROUP_INTERFACE_DEVICE_KEYS)


class TestResourceGatesAndSession(unittest.TestCase):
    """Pure-Python unit tests for resource-scoped subscriptions, ResourceChangeGate, and RBAC session permissions."""

    def test_studio_rev_matches_contract(self) -> None:
        self.assertEqual(
            latter_const.STUDIO_REV,
            int(protocol_specs.STUDIO_CONTRACT["studio_rev"]),
        )

    def test_parse_subscription_resources_and_validation(self) -> None:
        spec = catalog_gate.parse_subscription_resources(
            ["system", "site/primary", "device/sub_a", "presence", "photos"]
        )
        self.assertTrue(spec.include_system)
        self.assertEqual(spec.site_id, "primary")
        self.assertEqual(spec.device_subentry_id, "sub_a")
        self.assertTrue(spec.include_presence)
        self.assertTrue(spec.include_photos)
        self.assertFalse(spec.include_discovered)
        self.assertFalse(spec.include_groups)
        self.assertFalse(spec.include_logs)

        default_spec = catalog_gate.parse_subscription_resources(
            None, fallback_subentry_id="sub_b"
        )
        self.assertTrue(default_spec.include_system)
        self.assertEqual(default_spec.device_subentry_id, "sub_b")

        for bad in (
            ["bogus"],
            ["device/"],
            ["site/a", "site/b"],
            ["device/a", "device/b"],
        ):
            with self.assertRaises(ValueError):
                catalog_gate.parse_subscription_resources(bad)

    def test_resource_change_gate_and_actor_permissions(self) -> None:
        gate = catalog_gate.ResourceChangeGate()
        init_payload: dict[str, object] = {
            "type": "state",
            "system_config_rev": 1,
            "system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -61}],
            "photo_collections": [{"id": "col_1"}],
            "live": {"area_presence_grid": [{"area_id": "kitchen"}]},
        }
        gate.record_initial(init_payload)

        # Unchanged payload (including 3 dBm RSSI deadband) is fully suppressed
        same: dict[str, object] = {
            "type": "state",
            "system_config_rev": 1,
            "system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -60}],
            "photo_collections": [{"id": "col_1"}],
            "live": {"area_presence_grid": [{"area_id": "kitchen"}]},
        }
        self.assertFalse(gate.filter_unchanged(same))
        self.assertNotIn("system_devices", same)
        self.assertNotIn("photo_collections", same)

        # Mutated slice survives while unchanged slices are stripped
        changed: dict[str, object] = {
            "type": "state",
            "system_config_rev": 2,
            "system_devices": [{"subentry_id": "sub_a", "wifi_rssi": -60}],
            "photo_collections": [{"id": "col_1"}, {"id": "col_2"}],
            "live": {"area_presence_grid": [{"area_id": "kitchen"}]},
        }
        self.assertTrue(gate.filter_unchanged(changed))
        self.assertIn("photo_collections", changed)
        self.assertNotIn("system_devices", changed)

        # RBAC permission sets by role & origin
        admin_perms = catalog_gate.compute_actor_permissions(
            catalog_gate.ActorContext(role="admin", origin="studio")
        )
        self.assertIn("privacy.shielded", admin_perms)
        self.assertIn("security.admin", admin_perms)
        self.assertIn("logs.read", admin_perms)
        self.assertIn("system.write", admin_perms)

        msp_perms = catalog_gate.compute_actor_permissions(
            catalog_gate.ActorContext(role="msp_admin", origin="studio")
        )
        self.assertNotIn("privacy.shielded", msp_perms)
        self.assertIn("security.admin", msp_perms)
        self.assertIn("logs.read", msp_perms)
        self.assertIn("system.write", msp_perms)

        mcp_perms = catalog_gate.compute_actor_permissions(
            catalog_gate.ActorContext(role="admin", origin="mcp")
        )
        self.assertNotIn("privacy.shielded", mcp_perms)
        self.assertNotIn("security.admin", mcp_perms)
        self.assertIn("devices.write", mcp_perms)

        member_perms = catalog_gate.compute_actor_permissions(
            catalog_gate.ActorContext(role="member", origin="studio")
        )
        self.assertIn("devices.operate", member_perms)
        self.assertNotIn("system.write", member_perms)

        guest_perms = catalog_gate.compute_actor_permissions(
            catalog_gate.ActorContext(role="guest", origin="studio")
        )
        self.assertEqual(guest_perms, ["system.read"])


if __name__ == "__main__":
    unittest.main()
