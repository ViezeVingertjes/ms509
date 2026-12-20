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
                self.assertEqual(transform(image[:BODY]), decode(NAME.replace("1.7.0", version)))

    def test_reserved_blocks_new_patch(self):
        errors = checks.reserved_errors("2.0.0", {0xC1C4})
        self.assertIn("timer-1 ISR", errors[0])
        self.assertTrue(checks.reserved_errors("2.0.0", {0xC92B}))
        self.assertTrue(checks.reserved_errors("1.7.0", {0xC92A}))

    def test_grandfathered_clean(self):
        from recovery import GRANDFATHERED, RESERVED
        reserved = {i for lo, hi, _ in RESERVED for i in range(lo, hi)}
        for version, app in RELEASES.items():
            patched = changes(app)
            self.assertEqual(patched & reserved, GRANDFATHERED[version])
            self.assertEqual(checks.reserved_errors(version, patched), [])

    def test_recovery_requires_explicit_range(self):
        from unittest.mock import patch
        import recovery
        with patch.object(recovery, "RECOVERY_CRITICAL", [(4, 7, "stub")]):
            self.assertTrue(checks.recovery_errors("2.0.0", {6}))
            self.assertFalse(checks.recovery_errors("2.0.0", {7}))
            with patch.dict(recovery.RECOVERY_ALLOW, {"2.0.0": {(4, 7)}}):
                self.assertFalse(checks.recovery_errors("2.0.0", {6}))

    def test_freed_regions_unreferenced(self):
        starts = checks.starts(STOCK)
        for lo, hi in [(0x2979, 0x2E91), (0x37F2, 0x39D2)]:
            refs = checks.code_references(STOCK, lo, hi, starts)
            self.assertTrue(all(0x2979 <= addr < 0x2E91 for addr in refs), refs)

    def test_stock_xram_ceiling(self):
        self.assertEqual(checks.xram_references(STOCK, 0x05BE, 0x1000, checks.starts(STOCK)), [])

    def test_reference_types(self):
        rom = bytes.fromhex("90 06 00 93 90 06 01 e0 75 a0 06 f3 c1 02 d1 03 22")
        starts = instruction_starts(rom, [0, 14])
        self.assertEqual(checks.code_references(rom, 0x600, 0x604, starts), [0, 4, 12, 14])
        self.assertEqual(checks.xram_references(rom, 0x600, 0x604, starts), [4, 11])
        self.assertEqual(checks.xram_references(rom, 0x500, 0x600, starts), [])

    def test_inventory_disjoint(self):
        import freespace
        import recovery
        from versions import REGIONS
        blocked = [(a, b) for a, b, _ in recovery.RESERVED]
        for regions in REGIONS.values():
            blocked.extend(regions)
        app = RELEASES["1.9.0"]
        gaps = freespace.inventory(STOCK, app)
        self.assertTrue(gaps)
        for lo, hi in gaps:
            self.assertFalse(any(app[lo:hi]))
            self.assertTrue(all(hi <= a or b <= lo for a, b in blocked))

    def test_xram_names(self):
        import re
        text = Path(__file__).with_name("xram.inc").read_text()
        rows = re.findall(r"^(x_\w+)\s*=\s*(0x[\da-f]+)", text, re.M)
        names = {name: int(address, 16) for name, address in rows}
        self.assertEqual(len(names), len(rows))
        self.assertEqual(len(names), len(set(names.values())))
        self.assertEqual(set(names.values()), set(range(0x600, 0x61E)))
        self.assertTrue({"x_home_state", "x_export_flag", "x_saved_family"} <= names.keys())
        self.assertFalse(checks.xram_references(STOCK, min(names.values()), max(names.values())+1, checks.starts(STOCK)))
