"""Tests for `async_ping_bound_devices`: Latter asks bound Devices to resend `device_hello`."""

from __future__ import annotations

import asyncio
import unittest

from custom_components.latter import PING_ACTION, async_ping_bound_devices
from custom_components.latter.protocol_specs import PROTOCOL_V1_DATA


class TestPingBoundDevices(unittest.TestCase):
    """After setup, every bound Device with a registered latter_ping action is pinged once."""

    def _run(self, device_ids, registered, failing=()):
        calls: list[str] = []
        errors: list[str] = []

        def resolve(dev_id: str, action: str) -> str | None:
            self.assertEqual(action, "latter_ping")
            node = registered.get(dev_id)
            return f"{node}_{action}" if node else None

        async def call(service: str) -> None:
            calls.append(service)
            if service in failing:
                raise RuntimeError("device dropped")

        pinged = asyncio.run(
            async_ping_bound_devices(
                device_ids, resolve, call, lambda service, err: errors.append(service)
            )
        )
        return pinged, calls, errors

    def test_pings_each_online_device(self) -> None:
        pinged, calls, errors = self._run(
            ["dev_a", "dev_b"], {"dev_a": "pocket", "dev_b": "desk"}
        )
        self.assertEqual(pinged, ["pocket_latter_ping", "desk_latter_ping"])
        self.assertEqual(calls, pinged)
        self.assertEqual(errors, [])

    def test_skips_offline_unbound_and_duplicate_devices(self) -> None:
        pinged, calls, _ = self._run(
            ["dev_a", None, "", "dev_offline", "dev_a"], {"dev_a": "pocket"}
        )
        self.assertEqual(pinged, ["pocket_latter_ping"])
        self.assertEqual(calls, ["pocket_latter_ping"])

    def test_one_failure_does_not_stop_the_rest(self) -> None:
        pinged, calls, errors = self._run(
            ["dev_a", "dev_b"],
            {"dev_a": "pocket", "dev_b": "desk"},
            failing={"pocket_latter_ping"},
        )
        self.assertEqual(calls, ["pocket_latter_ping", "desk_latter_ping"])
        self.assertEqual(pinged, ["desk_latter_ping"])
        self.assertEqual(errors, ["pocket_latter_ping"])

    def test_no_devices(self) -> None:
        pinged, calls, errors = self._run([], {})
        self.assertEqual((pinged, calls, errors), ([], [], []))

    def test_action_matches_protocol_contract(self) -> None:
        """`PING_ACTION` matches the canonical Protocol v1 `latter_ping` device action."""
        self.assertEqual(PING_ACTION, "latter_ping")
        self.assertIn(PING_ACTION, PROTOCOL_V1_DATA["device_actions"])


if __name__ == "__main__":
    unittest.main()
