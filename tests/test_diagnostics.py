"""Tests for the Intelite in-memory diagnostics."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/intelite/diagnostics.py"
spec = importlib.util.spec_from_file_location("intelite_diagnostics", path)
diagnostics_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnostics_module)


class InteliteDiagnosticsTests(unittest.TestCase):
    def test_bluetooth_advertisement_updates_detection_and_rssi(self):
        from types import SimpleNamespace
        diagnostics = diagnostics_module.InteliteDiagnostics()

        diagnostics.update_bluetooth(SimpleNamespace(rssi=-76, connectable=True))

        snapshot = diagnostics.as_dict()
        self.assertTrue(snapshot["detected"])
        self.assertTrue(snapshot["connectable"])
        self.assertEqual(snapshot["rssi"], -76)

    def test_unavailable_clears_live_bluetooth_state(self):
        from types import SimpleNamespace
        diagnostics = diagnostics_module.InteliteDiagnostics()
        diagnostics.update_bluetooth(SimpleNamespace(rssi=-76, connectable=True))

        diagnostics.mark_unavailable()

        snapshot = diagnostics.as_dict()
        self.assertFalse(snapshot["detected"])
        self.assertFalse(snapshot["connectable"])
        self.assertIsNone(snapshot["rssi"])

    def test_success_records_timestamp_and_operation(self):
        diagnostics = diagnostics_module.InteliteDiagnostics()

        diagnostics.record_success("read")

        snapshot = diagnostics.as_dict()
        self.assertTrue(snapshot["last_success"])
        self.assertEqual(snapshot["last_operation"], "read")
        self.assertIsNone(snapshot["last_error"])
        self.assertIsNone(snapshot["last_error_time"])

    def test_error_preserves_last_success(self):
        diagnostics = diagnostics_module.InteliteDiagnostics()
        diagnostics.record_success("read")
        last_success = diagnostics.last_success

        diagnostics.record_error("write", RuntimeError("GATT unavailable"))

        snapshot = diagnostics.as_dict()
        self.assertEqual(snapshot["last_success"], last_success)
        self.assertEqual(snapshot["last_operation"], "write")
        self.assertEqual(snapshot["last_error"], "RuntimeError: GATT unavailable")
        self.assertTrue(snapshot["last_error_time"])

    def test_success_clears_previous_error(self):
        diagnostics = diagnostics_module.InteliteDiagnostics()
        diagnostics.record_error("read", RuntimeError("offline"))

        diagnostics.record_success("write")

        snapshot = diagnostics.as_dict()
        self.assertEqual(snapshot["last_operation"], "write")
        self.assertIsNone(snapshot["last_error"])
        self.assertIsNone(snapshot["last_error_time"])


if __name__ == "__main__":
    unittest.main()
