"""Tests for `async_ping_bound_devices`: Latter asks bound Devices to resend `device_hello`."""

from __future__ import annotations

import asyncio
from pathlib import Path
import unittest

from custom_components.latter import PING_ACTION, async_ping_bound_devices

REPO_ROOT = Path(__file__).resolve().parent.parent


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
        pinged, calls, errors = self._run(["dev_a", "dev_b"], {"dev_a": "pocket", "dev_b": "desk"})
        self.assertEqual(pinged, ["pocket_latter_ping", "desk_latter_ping"])
        self.assertEqual(calls, pinged)
        self.assertEqual(errors, [])

    def test_skips_offline_unbound_and_duplicate_devices(self) -> None:
        pinged, calls, _ = self._run(["dev_a", None, "", "dev_offline", "dev_a"], {"dev_a": "pocket"})
        self.assertEqual(pinged, ["pocket_latter_ping"])
        self.assertEqual(calls, ["pocket_latter_ping"])

    def test_one_failure_does_not_stop_the_rest(self) -> None:
        pinged, calls, errors = self._run(
            ["dev_a", "dev_b"], {"dev_a": "pocket", "dev_b": "desk"}, failing={"pocket_latter_ping"}
        )
        self.assertEqual(calls, ["pocket_latter_ping", "desk_latter_ping"])
        self.assertEqual(pinged, ["desk_latter_ping"])
        self.assertEqual(errors, ["pocket_latter_ping"])

    def test_no_devices(self) -> None:
        pinged, calls, errors = self._run([], {})
        self.assertEqual((pinged, calls, errors), ([], [], []))

    def test_action_matches_firmware(self) -> None:
        """The firmware's latter_ping action (id latter_ping_action) is what answers with a hello."""
        self.assertEqual(PING_ACTION, "latter_ping")
        core_repo = REPO_ROOT.parent / "esphome-latter-core"
        core_root = core_repo / "modules"
        candidate = core_root / "system_core.yaml"
        if candidate.exists():
            text = candidate.read_text(encoding="utf-8")
            self.assertIn("- action: latter_ping", text)
            block = text.split("- action: latter_ping", 1)[1].split("- action:", 1)[0]
            self.assertIn("on_api_ping()", block)
            rt_cpp = core_repo / "components" / "latter_core" / "latter_runtime.cpp"
            self.assertTrue(rt_cpp.exists())
            rt_text = rt_cpp.read_text(encoding="utf-8")
            ping_fn = rt_text.split("void LatterRuntime::on_api_ping()", 1)[1].split("\nvoid ", 1)[0]
            self.assertIn("send_device_hello_()", ping_fn)


if __name__ == "__main__":
    unittest.main()
