"""Offline checks for the lab-only Export slots replacement."""

import hashlib
import json
import random
from pathlib import Path
from tempfile import TemporaryDirectory

import manifest
from build import BODY, DOCS, assemble_source, transform
from checks import starts
from disasm import targets
from test_versions import memory, read, run
from lab import build_xram, write_xram


def test_probe_emulated():
    rom = memory(transform(build_xram()[:BODY]))
    # First run with real firmware UART and LCD routines, replacing only
    # the physical key input. Use a stopped timer with distinct reload bytes.
    harness = """
.area SIM (ABS,CODE)
.org 0xfa00
    lcall 0x3920
    nop
.org 0x3950
    lcall 0xfa10
.org 0xfa10
    mov a,0x6a
    mov 0x6a,#0x5f
    ret
"""
    for address, value in assemble_source(harness).items():
        rom[address] = value
    log = run(
        rom, 0xFA00, 0xFA03,
        "set mem iram 0x6a 0x7f\nset mem sfr 0xc8 0 0 42 17 0 0\nfill xram 0 0x7ff 85",
        "dx 0 0x7ff\nds 0xc8 0xcd", 30000000,
    )
    assert read(log, 0, 2048) == bytes([85]) * 2048
    assert "0xc8 00 00 2a 11 " in log
    # Observe stock transmit and LCD writes. UART and LCD traces
    # are beyond the probe range. Simulate key release followed by ESC.
    for address, value in assemble_source("""
.area SIM (ABS,CODE)
.org 0xee54
    ljmp tx
.org 0xfa40
tx:
    mov 0x6b,0xc8
    mov 0x6c,0xca
    mov 0x6d,0xcb
    push dpl
    push dph
    push acc
    mov dph,#8
    mov dpl,0x68
    mov a,r7
    movx @dptr,a
    inc 0x68
    pop acc
    pop dph
    pop dpl
    ret
.org 0xee36
    ljmp lcd
.org 0xfa20
lcd:
    jnb 0x06,command
    mov dph,#9
    mov dpl,0x69
    mov a,r7
    movx @dptr,a
    inc 0x69
command:
    ret
""").items():
        rom[address] = value
    for aliases, expected, message in [
        ([], [], "XRAM OK"),
        (
            [(0x400, 0), (0x63F, 0x23F), (0x7FF, 0x123)],
            [0, 8, 15],
            "XRAM FAIL 0400",
        ),
        ([(0x6AD, 0x2AD), (0x580, 0x7A1)], [6, 10, 14], "XRAM FAIL 0580"),
        ([(0x6AD, 0x2AD)], [10], "XRAM FAIL 06AD"),
    ]:
        original = bytearray(random.Random(509).randbytes(2048))
        original[0] = 4 ^ 0x5A  # the first write alone would miss this alias
        init = ["set mem iram 0x6a 0x7f"]
        for hi, lo in aliases:
            init.append(f"memory create addressdecoder xram {hi} {hi} xram_chip {lo}")
            original[hi] = original[lo]
        for offset in range(0, len(original), 32):
            values = " ".join(map(str, original[offset : offset + 32]))
            init.append(f"set mem xram {offset} {values}")
        log = run(
            rom, 0xFA00, 0xFA03, "\n".join(init),
            "dx 0 0x9ff\ndi 0x68 0x6d", 30000000,
        )
        # Ignore the simulator's echoes of initial memory writes.
        dump = log.split("Stop at")[-1]
        assert read(dump, 0, 2048) == original
        flags = bytes(i in expected for i in range(16))
        assert read(dump, 0x800, 16) == flags
        # 16 bytes, 2 rows x 21 glyphs x 6 columns, ESC, Timer 2 registers.
        assert "0x68 10 fc 5f 34 f3 ff " in dump
        rows = message.encode().ljust(21) + bytes(48 + flag for flag in flags).ljust(21)
        glyphs = [0x343E + 6 * (char - 32) for char in rows]
        assert read(dump, 0x900, 252) == b"".join(rom[g:g + 6] for g in glyphs)


def test_lab_image(tmp_path):
    image = write_xram(tmp_path)
    assert image.name == "xram-probe.bin"
    data = image.read_bytes()
    assert json.loads((tmp_path / "LAB.json").read_text()) == {
        image.name: hashlib.sha256(data).hexdigest()
    }
    app = transform(data[:BODY])
    assert app[0x2CE6] == 0xAE
    # TI must be clear before the first SBUF write, or the next byte races it.
    assert bytes.fromhex("75 98 40 d2 ca") in app[0x1e0a:0x1fd9]
    base = (DOCS / manifest.image("1.9.0")["file"]).read_bytes()
    assert data[BODY:] == base[BODY:]
    original = transform(base[:BODY])
    # Match the stock 57600 Timer 2 configuration without writing its scratch.
    assert "0xc8 34 00 f3 ff " in run(
        memory(original), 0x3920, 0x3929, dump="ds 0xc8 0xcd"
    )
    # Include the computed menu dispatch. The v1.9 print helpers in the
    # glyph area are only entered from the borrowed print routine itself.
    slots = set(range(0x1E0A, 0x1FD9)) | set(range(0x3920, 0x39D2))
    inbound = {
        (pc, dest)
        for pc in (starts(original) | {0xE093}) - slots
        for dest in targets(original, pc)
        if dest in slots
    }
    assert inbound == {(0xE944, 0x1E0A), (0xE093, 0x3920)}
    assert app[0x1E0A] == 0x22
    assert app[0x970C:0x9908] == original[0x970C:0x9908]


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        test_lab_image(Path(tmp))
    test_probe_emulated()
