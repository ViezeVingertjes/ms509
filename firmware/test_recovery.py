"""Offline reset and recovery traces. Never open a serial port."""

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import BODY, DOCS, NAME, ROOT, assemble_source, transform
from disasm import LENGTH
from checks import COPY_CASES, code_references, starts
from recovery import RECOVERY_CRITICAL, STUB_RANGES
from versions import REGIONS, images

sys.path.insert(0, str(ROOT.parent))
from simulator import simulate


def decode(name):
    return transform((DOCS / name).read_bytes()[:BODY])


STOCK = decode("Autel-MS509-M45PE16-Stock.bin")
BASE = decode(NAME.replace("1.7.0", "1.9.0"))
UPDATER = 0x970C
STEPS = 200_000


def trace(rom: bytes, steps: int, left_held: bool) -> list[int]:
    """Drain uCsim's 10,000-entry history before it wraps."""
    commands = [f"set mem xram 0xbf00 {0x7B if left_held else 0x7F}"]
    if left_held:
        # Bound the subsequent trace at entry rather than stepping through
        # the update protocol after a breakpoint in the middle of a batch.
        commands.append(f"break {UPDATER}")
        count = simulate(rom, "\n".join(commands + [f"step {steps}", "state"]))
        if f"Stop at 0x{UPDATER:06x}" in count:
            steps = int(re.search(r"^Inst= (\d+)", count, re.M)[1])
    for pos in range(0, steps, 9000):
        commands += ["history clear", f"step {min(9000, steps - pos)}", "history list 9000"]
    log = simulate(rom, "\n".join(commands))
    pcs = []
    for chunk in log.split("history list 9000\n")[1:]:
        history = chunk.split("history clear", 1)[0]
        for line in history.splitlines():
            if line.startswith("0x"):
                repeat = re.search(r"\((\d+) times\)", line)
                pcs.extend([int(line[:6], 16)] * (int(repeat[1]) if repeat else 1))
                if left_held and pcs[-1] == UPDATER:
                    return pcs
    if len(pcs) != steps:
        raise AssertionError(f"Trace length {len(pcs)}, expected {steps}\n{log[-500:]}")
    return pcs


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Isolate the early LEFT route so the rest of the boot trace can be
        # compared directly with v1.9.0. No installable test image is needed.
        source = (ROOT / "revisions/200.asm").read_text().split("; End of recovery stub")[0]
        stub = bytearray(BASE)
        for pc, value in assemble_source(source).items():
            if not any(lo <= pc < hi for lo, hi in STUB_RANGES):
                raise ValueError(f"Recovery stub exceeds allocation at {pc:#x}")
            stub[pc] = value
        cls.stub = bytes(stub)
        cls.roms = {"stub": cls.stub}
        for version, data in images():
            if version in ("2.0.0", "2.0.1"):
                cls.roms[version] = transform(data[:BODY])

    def test_copy_dispatch(self):
        # The Keil generic copy dispatch at 1D3F selects one of 16 SJMPs.
        # All three callers fix R5 and R3 to 1 (XDATA) via the same two
        # helpers. ((1+2)*4 + (1+2))*2 = 30, so only 1CC3+30 is reached.
        for name, rom in {"stock": STOCK, "base": BASE, **self.roms}.items():
            with self.subTest(name=name):
                decoded = starts(rom)
                callers = code_references(rom, 0x1D3F, 0x1D5C, decoded)
                self.assertEqual(callers, [0x4FD0, 0x5E82, 0x5F6D])
                for pc in callers:
                    self.assertEqual(rom[pc-6:pc+3], bytes.fromhex("1243eb12407e121d3f"))
                self.assertEqual(rom[0x43EB:0x43F2], bytes.fromhex("780c7c037d0122"))
                self.assertEqual(rom[0x407E:0x4085], bytes.fromhex("7b017a02797622"))
                self.assertEqual(rom[0x1D3F:0x1D5C], STOCK[0x1D3F:0x1D5C])
                self.assertEqual(rom[0x1CE1:0x1CE3], b"\x80\x31")
                self.assertEqual(rom[0x1D0D:0x1D32], STOCK[0x1D0D:0x1D32])
                for lo, hi in COPY_CASES:
                    for pc in code_references(rom, lo, hi, decoded):
                        if pc == 0x0C10 and rom[pc:pc+3] == b"\x02\x1d\x06":
                            continue  # stock Mode 06 row, not an LJMP
                        self.assertTrue(any(a <= pc < b for a, b in STUB_RANGES), hex(pc))
                # Exercise the actual computed jump and return with the
                # normal setup at each call site.
                for pc in callers:
                    log = simulate(rom, f"""set mem xram 0x276 65 66 0
pc {pc-6}
break {pc+3}
step 500
dx 0x30c 0x30e""")
                    self.assertIn(f"Stop at 0x{pc+3:06x}", log)
                    self.assertIn("0x030c 41 42 00", log)

    def test_released_trace_equivalent(self):
        ref = trace(BASE, STEPS, False)
        boot = trace(self.stub, STEPS + 100, False)
        normal = [pc for pc in boot if not any(a <= pc < b for a, b in COPY_CASES)]
        self.assertEqual(normal[:STEPS], ref)

    def test_held_reaches_updater(self):
        for name, rom in self.roms.items():
            with self.subTest(name=name):
                held = trace(rom, STEPS, True)
                self.assertEqual(held[-1], UPDATER)
                self.assertLessEqual(len(held), STEPS)
                self.assertEqual(held.count(0xEE36), 15)
                for pc in (0x1FF1, 0xCFF2, 0xDC00):
                    self.assertIn(pc, held)
                for pc in set(held):
                    if any(lo <= pc < hi for lo, hi in STUB_RANGES):
                        continue
                    end = pc + LENGTH[rom[pc]]
                    self.assertEqual(rom[pc:end], STOCK[pc:end], hex(pc))
                for lo, hi, _ in RECOVERY_CRITICAL:
                    expected = self.stub if (lo, hi) in STUB_RANGES else BASE
                    self.assertEqual(rom[lo:hi], expected[lo:hi], hex(lo))

    def test_stub_independent(self):
        poison = set()
        for ranges in REGIONS.values():
            for lo, hi in ranges:
                poison.update(range(lo, hi))
        for path in (ROOT / "src").glob("*.asm"):
            poison.update(assemble_source(path.read_text()))
        for lo, hi, _ in RECOVERY_CRITICAL:
            poison.difference_update(range(lo, hi))
        for name, rom in self.roms.items():
            with self.subTest(name=name):
                corrupt = bytearray(rom)
                for i in poison:
                    corrupt[i] = 0xA5
                self.assertEqual(trace(corrupt, STEPS, True)[-1], UPDATER)
                # The updater resolves its labels via the protected 1.x
                # hooks, calls E297 and reaches its receive loop at 9736.
                log = simulate(corrupt, """set mem xram 0xbf00 0xfb
break 0xe297
break 0x9736
step 200000
step 5000""")
                self.assertIn("Stop at 0x00e297", log)
                self.assertIn("Stop at 0x009736", log)


if __name__ == "__main__":
    unittest.main()
