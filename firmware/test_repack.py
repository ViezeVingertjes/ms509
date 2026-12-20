"""Cross-check Mode 06 live and recorded readers against all stock rows."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks
import repack
from build import BODY, DOCS, NAME, assemble_source, transform
from test_versions import memory, run, read


class RepackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = transform((DOCS / NAME.replace("1.7.0", "1.9.0")).read_bytes()[:BODY])
        cls.app = bytearray(cls.base)
        cls.patch = repack.mode06(cls.app)
        for i, b in cls.patch.items():
            cls.app[i] = b

    def test_roundtrip(self):
        for n in range(70):
            pos = 0xABC + 3*n
            test, label, off = self.app[pos:pos+3]
            value = bytes(self.app[0xC00+off:0xC05+off])
            zero = 0x63C if off < 10 else 0x624
            row = bytes([test, label >> 7, 2 if label else 0, label & 127])
            row += value + self.app[zero:zero+4]
            self.assertEqual(row, self.base[0xABC+13*n:0xABC+13*(n+1)])
        self.assertFalse(set(self.patch) & set(range(0xCD0, 0xE4A)))

    def test_readers(self):
        # The two scans load their table pointer via split immediates.
        pair = bytes.fromhex("74 0a f0 a3 74 bc f0")
        self.assertEqual(self.base.count(pair), 2)
        for i in (0x25ED, 0x3D82):
            self.assertEqual(self.base[i:i+7], pair)
        refs = checks.code_references(self.base, 0xABC, 0xE4A, checks.starts(self.base))
        # 'Permanent DTCs', the table itself and the stock label table.
        self.assertEqual(refs, [0x975, 0xB0C, 0xF05])
        self.assertFalse(checks.boundary_errors(self.base, self.app, set(self.patch),
                                                checks.ALLOWED_TAILS))

    def trace(self, rom, saved):
        """Exercise actual call sites and both stride helpers in one uCsim run."""
        ptr, stride = (0x3C6, 0x731C) if saved else (0x3D6, 0x3266)

        def call(live, playback):
            i = playback if saved else live
            self.assertEqual(rom[i], 0x12)
            return "lcall 0x" + rom[i+1:i+3].hex()

        # Exercise the two distinct label consumers as well as the raw ID.
        save_label = """
    mov dptr,#0x03cb
    mov r7,#2
    lcall copy
""" if saved else """
    mov a,r2
    lcall put
    mov a,r3
    lcall put
"""
        # Stop the offset conversion site at its original continuation.
        m = memory(rom)
        end = 0x3F12 if saved else 0x2767
        m[end] = 0x22
        harness = f"""
.area TEST (ABS,CODE)
.org 0xf000
    mov 0x60,#0
    mov 0x61,#8
    mov 0x62,#70
    mov dptr,#{ptr}
    mov a,#0xff
    movx @dptr,a
    inc dptr
    mov a,#0x0a
    movx @dptr,a
    inc dptr
    mov a,#0xbc
    movx @dptr,a
row:
    lcall load
    lcall 0x17b0
    lcall put
    mov dptr,#1
    {call(0x2633, 0x3dbf)}
    lcall put
    {call(0x2641, 0x3dcc)}
    {save_label}
    lcall load
    mov dptr,#2
    {call(0x26e9, 0x3e88)}
    mov 0x63,a
    mov a,b
    lcall put
    mov a,0x63
    lcall put
    mov dptr,#{ptr}
    {call(0x2714, 0x3eb0)}
    mov dptr,#0x04a5
    mov r7,#3
    lcall copy
    lcall load
    {call(0x271d, 0x3eb9)}
    mov a,r4
    lcall put
    mov a,r5
    lcall put
    mov a,r6
    lcall put
    mov a,r7
    lcall put
    lcall load
    mov r4,#0
    mov r5,#0
    mov r6,#0
    mov r7,#0
    lcall {0x3f03 if saved else 0x2764}
    mov dptr,#0x04a8
    mov r7,#4
    lcall copy
    lcall {stride}
    djnz 0x62,row
    ljmp 0xf800
load:
    mov dptr,#{ptr}
    ljmp 0x2eca
copy:
    movx a,@dptr
    lcall put
    inc dptr
    djnz r7,copy
    ret
put:
    push dph
    push dpl
    mov dpl,0x60
    mov dph,0x61
    movx @dptr,a
    inc dptr
    mov 0x60,dpl
    mov 0x61,dph
    pop dpl
    pop dph
    ret
"""
        for i, b in assemble_source(harness).items():
            m[i] = b
        log = run(m, 0xF000, 0xF800, dump="dx 0x800 0xca5", steps=200000)
        return read(log, 0x800, 70*17)

    def test_emulated_readers(self):
        for saved in (False, True):
            with self.subTest(saved=saved):
                legacy = self.trace(self.base, saved)
                packed = self.trace(self.app, saved)
                for n in range(70):
                    row = packed[n*17:n*17+17]
                    self.assertEqual(legacy[n*17:n*17+17], row, n)
                    self.assertEqual(row[:4], self.base[0xABC+13*n:0xAC0+13*n])
