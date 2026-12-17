from datetime import datetime, timedelta, timezone
from pathlib import Path
import importlib.util
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".github" / "scripts"))
from tailscale_health import confirmed_offline, current_state, device_state

spec = importlib.util.spec_from_file_location("manage_linux", Path(__file__).resolve().parents[1] / ".github" / "scripts" / "manage-linux.py")
manage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manage)


class DeviceHealthTests(unittest.TestCase):
    now = datetime(2026, 12, 17, tzinfo=timezone.utc)

    def device(self, connected=False, seconds=300):
        return {"id": "device-1", "nodeId": "node-1", "connectedToControl": connected,
                "lastSeen": (self.now - timedelta(seconds=seconds)).isoformat()}

    def status(self, online=False, backend="Running", identity="node-1"):
        return {"BackendState": backend, "Self": {"ID": identity, "Online": online}}

    def test_api_online_always_preserved_even_if_timestamp_stale(self):
        self.assertFalse(confirmed_offline(self.device(True), self.now))

    def test_recently_disconnected_preserved(self):
        self.assertFalse(confirmed_offline(self.device(seconds=179), self.now))

    def test_stale_explicit_disconnect_eligible(self):
        self.assertTrue(confirmed_offline(self.device(seconds=180), self.now))

    def test_unknown_online_flag_preserved(self):
        for value in (None, "false", 0):
            self.assertFalse(confirmed_offline(self.device(value), self.now))

    def test_invalid_missing_or_future_time_preserved(self):
        for value in (None, "", "bad", "2026-12-17T00:00:00", "2027-01-01T00:00:00Z"):
            device = self.device()
            device["lastSeen"] = value
            self.assertFalse(confirmed_offline(device, self.now))

    def test_local_online_wins_over_stale_api(self):
        self.assertEqual("online", device_state(self.status(True), self.device(), self.now))

    def test_api_online_wins_over_local_disconnect(self):
        self.assertEqual("online", device_state(self.status(), self.device(True), self.now))

    def test_dual_confirmed_offline(self):
        self.assertEqual("offline", device_state(self.status(), self.device(), self.now))

    def test_missing_status_or_api_is_unknown(self):
        self.assertEqual("unknown", device_state({}, self.device(), self.now))
        self.assertEqual("unknown", device_state(self.status(), None, self.now))

    def test_different_device_cannot_authorize_cleanup(self):
        self.assertEqual("unknown", device_state(self.status(identity="other"), self.device(), self.now))

    @patch("tailscale_health.subprocess.check_output", side_effect=OSError)
    def test_failed_cli_preserves_registration(self, _):
        self.assertEqual("unknown", current_state())

    @patch("tailscale_health.subprocess.check_output", return_value=b'{"BackendState":"Running","Self":{"ID":"node-1","Online":true}}')
    @patch("tailscale_health.api", side_effect=AssertionError("No API needed"))
    def test_local_online_does_not_depend_on_api(self, _, __):
        self.assertEqual("online", current_state())


class CleanupTests(unittest.TestCase):
    def device(self, connected=False, **changes):
        result = {"id": "old", "hostname": "ski", "os": "linux",
                  "lastSeen": "2020-01-01T00:00:00Z", "connectedToControl": connected}
        result.update(changes)
        return result

    @patch.object(manage, "api")
    def test_online_and_current_and_other_devices_are_never_touched(self, api):
        manage.cleanup_old_devices([
            self.device(True), self.device(id="current"),
            self.device(os="windows"), self.device(hostname="other"),
            self.device(lastSeen="2999-01-01T00:00:00Z"), self.device(None),
        ], "current")
        api.assert_not_called()

    @patch.object(manage, "api")
    def test_local_online_peer_preserved_despite_stale_api(self, api):
        manage.cleanup_old_devices([self.device(nodeId="online-peer")], "current", {"online-peer"})
        api.assert_not_called()

    @patch.object(manage, "api")
    def test_reconnected_device_is_not_deleted(self, api):
        api.return_value = self.device(True)
        manage.cleanup_old_devices([self.device()], "current")
        self.assertEqual(["GET"], [call.args[0] for call in api.call_args_list])

    @patch.object(manage, "api", side_effect=RuntimeError("Status unavailable"))
    def test_api_failure_never_deletes(self, api):
        manage.cleanup_old_devices([self.device()], "current")
        self.assertEqual(["GET"], [call.args[0] for call in api.call_args_list])

    @patch.object(manage, "api")
    def test_changed_device_identity_never_deletes(self, api):
        api.return_value = self.device(id="different")
        manage.cleanup_old_devices([self.device()], "current")
        self.assertEqual(["GET"], [call.args[0] for call in api.call_args_list])

    @patch.object(manage, "api")
    def test_only_twice_confirmed_stale_old_device_can_be_deleted(self, api):
        api.return_value = self.device()
        manage.cleanup_old_devices([self.device()], "current")
        self.assertEqual(["GET", "DELETE"], [call.args[0] for call in api.call_args_list])
        api.assert_called_with("DELETE", "/device/old")


if __name__ == "__main__":
    unittest.main()
