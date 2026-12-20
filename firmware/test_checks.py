"""Offline checks for the decoded MS509 application and its overlays."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks
from build import BODY, DOCS, NAME, transform
from disasm import LENGTH, instruction_starts, targets


def decode(name):
    return transform((DOCS / name).read_bytes()[:BODY])


STOCK = decode("Autel-MS509-M45PE16-Stock.bin")
RELEASES = {
    v: decode(NAME.replace("1.7.0", v))
    for v in ("1.7.0", "1.7.1", "1.8.0", "1.9.0")
}


def changes(app):
    return {i for i, b in enumerate(app) if b != STOCK[i]}


class CheckTests(unittest.TestCase):
    def test_lengths(self):
        self.assertEqual(len(LENGTH), 256)
        ops = [0x02, 0x12, 0x80, 0x22, 0x90, 0x75, 0x85, 0xB4, 0x01, 0xA5]
        self.assertEqual([LENGTH[i] for i in ops], [3, 3, 2, 1, 3, 3, 3, 3, 2, 1])

    def test_reset_sequence(self):
        starts = instruction_starts(STOCK, [0xD36D])
        lengths = [LENGTH[STOCK[i]] for i in sorted(starts) if 0xD36D <= i < 0xD376]
        self.assertEqual(lengths, [2, 1, 1, 2, 3])

    def test_control_flow(self):
        rom = bytes.fromhex("12 00 07 80 fe 00 00 d8 fe 22 00")
        self.assertEqual(instruction_starts(rom, [0]), {0, 3, 7, 9})
        self.assertEqual(targets(bytes(2046) + b"\x31\x10", 2046), [0x910])
        self.assertEqual(instruction_starts(b"\x73\x00", [0]), {0})

    def test_detects_mid_instruction_patch(self):
        app = bytearray(STOCK)
        app[0xC908] ^= 1
        errors = checks.boundary_errors(STOCK, app, {0xC908}, {})
        self.assertEqual(len(errors), 1)
        self.assertIn("0xc908", errors[0])

    def test_detects_mid_instruction_target(self):
        rom = bytes.fromhex("12 00 06 90 12 34 22")
        app = bytes.fromhex("12 00 04 90 12 34 22")
        self.assertTrue(checks.boundary_errors(rom, app, set(range(6)), {}))

    def test_releases_clean(self):
        from build import build
        from versions import images
        base = build((DOCS / "Autel-MS509-M45PE16-Stock.bin").read_bytes())
        for version, image in [("1.7.0", base), *images()]:
            with self.subTest(version=version):
                self.assertEqual(transform(image[:BODY]), RELEASES[version])
