"""Empirical Intelite DK-ZD-04 packet signatures and mode decoding."""
from __future__ import annotations

MODE_PAYLOADS = {
    "Combinaison": "54507c852929dcdcdcdce5080000000000000000",
    "Vagues": "54506c95393adcdcdcdce5080000000000000000",
    "Séquentiel": "54502ad37f7ddcdcdcdce5080000000000000000",
    "SloGo": "54507c85292cdcdcdcdce5080000000000000000",
    "Clignotement séquentiel": "54507c85292ddcdcdcdce5080000000000000000",
    "Fondu": "54502ad37f78dcdcdcdce5080000000000000000",
    "Clignotement continu": "54502ad37f79dcdcdcdce5080000000000000000",
    "Fixe couleurs auto": "5450ff06a9aa37dcdcdce5080000000000000000",
}
MODES = tuple(MODE_PAYLOADS)
MODE_CODES = {
    0x50: "SloGo",
    0x51: "Clignotement séquentiel",
    0x52: "Fondu",
    0x53: "Clignotement continu",
    0x55: "Combinaison",
    0x56: "Vagues",
    0x57: "Séquentiel",
}


def decode_mode(value: bytes) -> str | None:
    """Decode a 1001 value, or return None for an unrecognized frame."""
    if len(value) != 20 or value[:2] != b"TP" or value[10:] != bytes.fromhex("e5080000000000000000"):
        return None
    if value[2] ^ value[3] != 0xF9:
        return None
    if (value[2] ^ value[4] == 0x56 and value[2] ^ value[5] == 0x55
            and value[2] ^ value[6] == 0xC8 and value[7:10] == bytes([0xDC]) * 3):
        return "Fixe couleurs auto"
    if value[2] ^ value[4] != 0x55 or value[6:10] != bytes([0xDC]) * 4:
        return None
    return MODE_CODES.get(value[2] ^ value[5])


def encode_mode(mode: str) -> bytes:
    """Return a captured write payload for a known mode."""
    return bytes.fromhex(MODE_PAYLOADS[mode])
