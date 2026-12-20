"""Offline release checks. No serial port or hardware is opened."""

import re
import subprocess
import sys

import manifest
from versions import (
    BODY,
    DOCS,
    NAME,
    assemble_source,
    images,
    transform,
)

if not __debug__:
    raise SystemExit("Assertions must be enabled")
sys.path.insert(0, str(DOCS.parent))
from simulator import simulate
from stack import measure_stack


def patch(mem, address, hexbytes):
    data = bytes.fromhex(hexbytes)
    mem[address : address + len(data)] = data


def memory(rom):
    return bytearray(rom.ljust(65536, b"\xff"))


def run(mem, start, stop, init="", dump="", steps=100000):
    output = simulate(
        mem,
        f"""set mem sfr 0x81 125
fill xram 0 0xfff 0
fill iram 0 0x7c 0
{init}
pc {start:#x}
break {stop:#x}
step {steps}
{dump}""",
    )
    assert f"Stop at 0x00{stop:04x}" in output, output[-1500:]
    return output


def read(log, addr, size):
    data = b""
    while len(data) < size:
        match = re.search(
            rf"^0x{addr + len(data):04x} ((?:[0-9a-f]{{2}} ){{1,8}})", log, re.MULTILINE
        )
        assert match, log[-600:]
        data += bytes.fromhex(match[1])
    return data[:size]


def menu(rom, number):
    targets = [0x9ACF, 0xE83C, 0xB173, 0x9E18, 0x9FB5, 0xE244, 0xC369, 0x3920][:number]
    for i, target in enumerate(targets, 1):
        m = memory(rom)
        patch(m, 0x78DC, f"7f{i:02x}22")
        run(m, 0xE043, target)
    patch(m, 0x78DC, "7fff22")
    patch(m, 0xFA00, "12e043")
    run(m, 0xFA00, 0xFA03)


def usb_fixture(rom, batch=True):
    m = memory(rom)
    for addr in [0xEBDB, 0xE2E7, 0xE297]:
        m[addr] = 0x22
    # UART trace at 0800. Replace library lookup and SPI reads only.
    for a, v in assemble_source("""
.area SIM (ABS,CODE)
.org 0xee54
    ljmp tx
.org 0xcff2
    ljmp flash
.org 0xd584
    ljmp label
.org 0xf200
tx:
    push dpl
    push dph
    push acc
    mov dpl,0x60
    mov dph,0x61
    mov a,r7
    movx @dptr,a
    inc dptr
    mov 0x60,dpl
    mov 0x61,dph
    pop acc
    pop dph
    pop dpl
    ret
label:
    mov dptr,#rpm
    cjne r7,#6,other
    mov dptr,#title
    sjmp value
other:
    cjne r7,#0xf3,value
    mov dptr,#empty
value:
    mov r1,#0x76
    mov r2,#2
    mov r3,#1
    mov r7,#0
copy:
    mov a,r7
    movc a,@a+dptr
    push dph
    push dpl
    mov dph,#2
    mov r4,a
    mov a,r7
    add a,#0x76
    mov dpl,a
    mov a,r4
    movx @dptr,a
    pop dpl
    pop dph
    inc r7
    jnz copy
    dec r7
    ret
title:
    .ascii "Readings"
    .db 0
empty:
    .ascii "No data"
    .db 0
rpm:
    .ascii "RPM(/min)"
    .db 0
flash:
    mov dptr,#0x04d5
    movx a,@dptr
    cjne a,#0xb8,list
    mov dptr,#0x03b6
    movx a,@dptr
    cjne a,#2,filled
    clr a
    sjmp store
filled:
    mov a,#1
store:
    mov dptr,#0x03b8
    movx @dptr,a
    ret
list:
    cjne a,#0xdf,frames
    mov dptr,#0x01df
    mov a,#19
    movx @dptr,a
    ret
frames:
    cjne a,#0xa5,width
    mov dptr,#0x03a5
    clr a
    movx @dptr,a
    inc dptr
    mov a,#2
    movx @dptr,a
    ret
width:
    cjne a,#0xdd,reading
    mov dptr,#0x01de
    mov a,#5
    movx @dptr,a
    ret
reading:
    cjne a,#0x93,done
    mov dptr,#0x0293
    mov a,#4
    movx @dptr,a
    inc dptr
    mov a,#49
    movx @dptr,a
    inc dptr
    mov a,#50
    movx @dptr,a
    inc dptr
    mov a,#51
    movx @dptr,a
    inc dptr
    mov a,#52
    movx @dptr,a
    inc dptr
    clr a
    movx @dptr,a
done:
    ret
""").items():
        m[a] = v
    code = "123920" if batch else "7f01121e0a12edcb"
    patch(m, 0xFA00, code)
    return (
        m,
        0xFA00,
        0xFA00 + len(code) // 2,
        f"set mem iram 0x60 0 8\nset mem xram 0x03af {8 if batch else 4}",
    )


def usb(rom, batch=True):
    log = run(*usb_fixture(rom, batch), "dx 0x800 0x9ff", 300000)
    return read(log, 0x800, 512).rstrip(b"\0")


def playback(rom):
    m = memory(rom)
    # First SPI read returns the input count. Stop at the next SPI read
    # or the stock no-recording message before entering a display loop.
    m[0xCFF2] = 0x22
    for n in (0, 1, 60, 61, 150, 151, 255):
        ok = 1 <= n <= 150
        log = run(
            m,
            0x4D39,
            0x4DA2 if ok else 0x4DDB,
            f"set mem iram 7 1\nset mem xram 0x3dc {n}",
            "dx 0x4d3 0x4d5\ndi 3 3",
        )
        if ok:
            assert read(log, 0x4D3, 3) == bytes.fromhex("01 04 dd")
            assert f"0x03 {n:02x} " in log
    # Capture the actual character bytes at the LCD boundary.
    patch(m, 0xECF5, "75 83 07 8f 82 eb f0 22")
    for count, expected in [(0, "00"), (9, "09"), (60, "60"), (61, "??"), (256, "??")]:
        log = run(
            m,
            0x7B5F,
            0x7B6E,
            f"set mem iram 4 1 0 {count >> 8} {count & 255}\nset mem xram 0x3e2 1",
            "dx 0x75a 0x760",
        )
        assert read(log, 0x75A, 7)[::6] == expected.encode()


def font(rom):
    m = memory(rom)
    patch(m, 0xEB52, "22")
    # Log LCD writes using R0 as the cursor.
    patch(m, 0xEE36, "75 83 07 88 82 ef f0 08 22")
    patch(m, 0xFA00, "12 dc 61")
    for glyph, c in enumerate(b"0123456789ABCDEFPU- "):
        log = run(m, 0xFA00, 0xFA03, f"set mem iram 3 {glyph}", "dx 0x700 0x717")
        offset = 0x343E + (c - 32) * 6
        expected = bytearray()
        for shift in (0, 4):
            for col in rom[offset : offset + 6]:
                doubled = sum(
                    3 << (2 * b) for b in range(4) if (col >> shift) & (1 << b)
                )
                expected.extend([doubled] * 2)
        assert read(log, 0x700, 24) == expected, (glyph, c)


def conflicting(rom):
    m = memory(rom)
    patch(m, 0xFA00, "127ee2")
    log = run(
        m,
        0xFA00,
        0xFA03,
        """set mem iram 0x31 2
set mem xram 1 11 11
set mem xram 0x28 0 7 232 4 65 12 3 4 0 0 0 0 7 232 4 65 12 3 5 0 0 0""",
        "dx 0x39a 0x39a",
    )
    assert read(log, 0x39A, 1) == b"\0"


def extra_limits(rom):
    m = memory(rom)
    # A duplicate in the final raw slot spans 00ff/0100.
    packet = [0, 7, 232, 7, 65, 12, 1, 2, 3, 4, 5]
    for mismatch in (0, 1):
        frames = packet * 20
        frames[-1] += mismatch
        init = f"""set mem iram 0x31 20
fill xram 1 20 11
set mem xram 0x28 {" ".join(map(str, frames))}"""
        patch(m, 0xFA00, "127ee2")
        log = run(m, 0xFA00, 0xFA03, init, "dx 0x39a 0x39a")
        assert read(log, 0x39A, 1) == bytes([1 - mismatch])

    # The secondary directory marker alone must not bypass validation.
    patch(m, 0xFA00, "123fa3")
    patch(m, 0xCFF2, "9007007401f022")
    entries = (
        [5]
        + [x for i in range(1, 6) for x in (i, 1, 20, 3, 130, 7, 0, 1, 1)]
        + [109, 93]
    )
    for offset, value in [(None, None), (0, 0), (1, 0), (2, 31), (42, 255), (47, 94)]:
        header = entries.copy()
        if offset is not None:
            header[offset] = value
        log = run(
            m,
            0xFA00,
            0xFA03,
            "set mem xram 0x28 " + " ".join(map(str, header)),
            "dx 0x700 0x700",
        )
        assert read(log, 0x700, 1) == bytes([int(offset is not None)]), offset
    for target in (0xEC50, 0xB2AD, 0xE2E7):
        m[target] = 0x22
    run(m, 0x2979, 0x8EA3, "set mem xram 0x3bb 150")
    run(m, 0x2979, 0x8CCB, "set mem xram 0x3bb 149")


def slot_guards(rom):
    for n in (0, 151, 255):
        run(memory(rom), 0x1E4A, 0x1E7F, f"set mem xram 0x3b8 {n}")
    for count, descriptor in [
        (0, 1),
        (61, 2),
        (65535, 0),
        (60, 192),
        (10, 255),
        (60, 191),
    ]:
        target = 0x1E85 if count == 60 and descriptor == 191 else 0x1E7F
        run(
            memory(rom),
            0x1E79,
            target,
            f"""set mem xram 0x3b8 1
set mem xram 0x1df {descriptor}
set mem xram 0x3a5 {count >> 8} {count & 255}""",
        )


def stack_peak(rom: bytes, scenario: str) -> int:
    if scenario == "export":
        return measure_stack(*usb_fixture(rom))

    m = memory(rom)
    if scenario == "discovery":
        # One CAN PID support page, as in test_discovery.discover.
        patch(m, 0xFA00, "7f 01 7d 00 12 be 25")
        m[0xAD95] = m[0x8800] = 0x22
        return measure_stack(m, 0xFA00, 0xFA07, """set mem xram 0x17a 3
set mem iram 0x31 1
set mem xram 1 9
set mem xram 0x2b 65 0 128 0 2 0""")
    if scenario == "System Status":
        # Three CAN modules with the same PID 01 reply except for source R7.
        m[0xAD95] = 0x22
        patch(m, 0x8800, "90 00 29 ef f0 75 31 01 22")
        return measure_stack(m, 0x9319, 0x9414, """set mem xram 0x17a 3
set mem xram 0x17d 232 233 234
set mem xram 0x1a6 3
set mem xram 1 9
set mem xram 0x28 7 232 6 65 1 2 7 1 0""")
    if scenario == "permanent codes":
        patch(m, 0xFA00, "7f 0a 12 c4 2f")
        return measure_stack(m, 0xFA00, 0xFA05, f"""set mem xram 0x17a 3
set mem xram 0x39a 1
set mem iram 0x31 1
set mem xram 1 65
set mem xram 0x28 7 232 62 74 30 {"3 1 " * 30}""")
    if scenario == "Home USB entry":
        # Deliver the final newline after the parser accepted RMC-PC.
        patch(m, 0xD2E0, "7f 7f 22")
        m[0xEE54] = 0x22
        m[m.index(b"\xe5\x99", 0x2DF0, 0x2E40) + 1] = 0x60
        if rom[0x2CE6] >= 0xA0:
            patch(m, 0xebfa, "af 62 75 62 6f 22")
            m[0xe2e7] = 0x22
        return measure_stack(m, 0xC92A, 0x970C, """set mem xram 0x276 6
set mem xram 0x61b 6
set mem iram 0x62 127
set mem iram 0x60 10
set mem sfr 0x98 0x51""")
    if scenario == "playback":
        m[0xCFF2] = 0x22
        return measure_stack(m, 0x4D39, 0x4DA2, """set mem iram 7 1
set mem xram 0x3dc 150""")
    raise ValueError(f"Unknown stack scenario {scenario!r}")


def test_stack_counter():
    # Let the pending ISR run after NOP, then exceed the limit and restore
    # SP between observations. Sampling only the final SP would miss this.
    m = memory(transform((DOCS / NAME).read_bytes()[:BODY]))
    patch(m, 0xFA00, "00 75 81 f2 75 81 7d")
    assert measure_stack(m, 0xFA00, 0xFA07, "") == 0xF2


def test_stack_headroom():
    for entry in manifest.load()["images"]:
        version = entry["version"]
        if version is None:
            continue
        rom = transform((DOCS / entry["file"]).read_bytes()[:BODY])
        scenarios = ["discovery", "permanent codes", "System Status", "Home USB entry"]
        if version not in ("1.7.0", "1.7.1"):
            scenarios.append("playback")
        if entry["batch"]:
            scenarios.append("export")
        for scenario in scenarios:
            peak = stack_peak(rom, scenario)
            print(f"{version} {scenario} peak SP {peak:#04x}")
            assert peak <= 0xEF, (version, scenario, hex(peak))


if __name__ == "__main__":
    test_stack_counter()
    test_stack_headroom()
    base = (DOCS / NAME).read_bytes()
    for version, data in images():
        entry = manifest.image(version)
        name = entry["file"]
        assert (DOCS / name).read_bytes() == data
        assert data[BODY:] == base[BODY:] and len(data) == 61056
        rom = transform(data[:BODY])
        assert rom[0x2CE6] == entry["build"]
        font(rom)
        conflicting(rom)
        extra_limits(rom)
        if version != "1.7.1":
            menu(rom, 7 + int(entry["batch"]))
            playback(rom)
        if entry["batch"]:
            slot_guards(rom)
            packet = usb(rom)
            if version == "2.0.0":
                fixture = DOCS.parent / "test" / "fixtures" / "export-populated.bin"
                fixture.parent.mkdir(parents=True, exist_ok=True)
                fixture.write_bytes(packet)
            legacy = usb(rom, False)
            assert packet.count(b"\x07\x07") == 3
            assert packet.count(b"\x1fBD") == 4
            assert b"\x1f" not in legacy and legacy.count(b"1234") == 2
            assert (
                packet.split(b"\x07\x07")[0][3:].replace(b"\x1fBD", b"") == legacy[:-2]
            )
            subprocess.run(
                [
                    "node",
                    "--input-type=module",
                    "-e",
                    """
import {parse,csv} from './docs/report-format.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs'
const bytes=fs.readFileSync(0)
const data=parse(bytes)
assert.equal(data.complete,true)
assert.equal(data.count,3)
assert.equal(data.groups.length,4)
assert.equal(data.rows.length,5)
assert.equal(data.rows[2].slot,2)
assert.equal(data.rows[2].value,'No data')
assert.equal(data.rows[4].descriptor,19)
assert.equal(data.rows[4].frame,2)
assert.equal(data.rows[4].value,'1234')
assert.equal(data.rows[4].unit,'/min')
assert.ok(csv(data.rows).includes('"3","2","19"'))
assert.equal(parse(bytes.subarray(0,bytes.indexOf(7)+2)).complete,false)
""",
                ],
                cwd=DOCS.parent,
                input=packet,
                check=True,
            )
        print(version, "passed")
