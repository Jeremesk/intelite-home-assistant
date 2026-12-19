"""Run with python3 -m unittest discover -s tests."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/intelite/protocol.py"
spec = importlib.util.spec_from_file_location("intelite_protocol", path)
protocol = importlib.util.module_from_spec(spec)
spec.loader.exec_module(protocol)


class ProtocolTests(unittest.TestCase):
    def test_payloads_round_trip(self):
        for mode in protocol.MODES:
            with self.subTest(mode=mode):
                self.assertEqual(protocol.decode_mode(protocol.encode_mode(mode)), mode)

    def test_color_mask_does_not_change_mode(self):
        for mode in protocol.MODES:
            for mask in range(256):
                packet = bytearray(protocol.encode_mode(mode))
                end = 7 if mode == "Fixe couleurs auto" else 6
                for index in range(2, end):
                    packet[index] ^= mask
                with self.subTest(mode=mode, mask=mask):
                    self.assertEqual(protocol.decode_mode(bytes(packet)), mode)

    def test_external_captures(self):
        self.assertEqual(protocol.decode_mode(bytes.fromhex(
            "54502ad37f7cdcdcdcdce5080000000000000000")), "Vagues")
        self.assertEqual(protocol.decode_mode(bytes.fromhex(
            "54506c95393edcdcdcdce5080000000000000000")), "Fondu")

    def test_invalid_frames(self):
        self.assertIsNone(protocol.decode_mode(b""))
        self.assertIsNone(protocol.decode_mode(bytes(20)))
        packet = bytearray(protocol.encode_mode("Vagues"))
        packet[3] ^= 1
        self.assertIsNone(protocol.decode_mode(bytes(packet)))

    def test_unknown_mode(self):
        with self.assertRaises(KeyError):
            protocol.encode_mode("Inconnu")


if __name__ == "__main__":
    unittest.main()
