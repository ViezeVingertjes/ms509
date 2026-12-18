"""Exercise the MS509 discovery loop in uCsim. No serial port or scanner needed."""

import re
import subprocess
import tempfile
from pathlib import Path


def application():
    (image,) = (Path(__file__).parent / "docs").glob("Read-My-Car-*.bin")
    data = image.read_bytes()
    assert len(data) == 61056
    key = bytes.fromhex("99417657e87fbf7e")
    slots = (0, 11, 4, 15, 1, 10, 5, 14)
    out = bytearray()
    for pos in range(0, 61032, 8):
        nibbles = []
        for i, mask in enumerate(key):
            byte = data[pos + i] ^ mask
            nibbles.extend((byte & 15, byte >> 4))
        out.extend(nibbles[s] | nibbles[s ^ 8] << 4 for s in slots)
    return out


def simulate(memory, commands):
    with tempfile.TemporaryDirectory() as tmp:
        binpath = Path(tmp) / "simulation.rom"
        hexpath = Path(tmp) / "simulation.ihx"
        binpath.write_bytes(memory)
        subprocess.run(
            ["objcopy", "-I", "binary", "-O", "ihex", binpath, hexpath], check=True
        )
        return subprocess.run(
            ["ucsim_51", "-c", "-", hexpath],
            input=commands + "\nquit\n",
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=15,
            check=True,
        ).stdout


def discover(rom, s, p, rows):
    # Stub transmit and receive only. Check guards on both sides of the map.
    mem = bytearray(rom.ljust(65536, b"\xff"))
    mem[0xAD95] = 0x22
    mem[0xFA00:0xFA0C] = bytes.fromhex(f"75817d7f{s:02x}7d0012be2580fe")
    # Receive stub reads a different record on each call.
    stub = bytearray.fromhex("900700 e0 f8 04 f0 e8 c4 f8")
    for addr in [1, *range(43, 50)]:
        stub += bytes.fromhex(f"90f500 e8 93 90{addr:04x} f0 08")
    mem[0x8800 : 0x8801 + len(stub)] = stub + b"\x22"
    for i in range(16):
        mem[0xF500 + 16 * i : 0xF510 + 16 * i] = bytes(
            rows[min(i, len(rows) - 1)]
        ).ljust(16, b"\0")
    log = simulate(
        mem,
        f"set mem xram 0x17a {p}\nset mem xram 0x700 0\nset mem xram 0x1bc 170\nset mem xram 0x1dd 85\npc 0xfa00\nbreak 0xfa0a\nstep 30000\ndx 0x1bd 0x1dc\ndx 0x700 0x700\ndx 0x1bc 0x1bc\ndx 0x1dd 0x1dd",
    )
    assert all(t in log for t in ["Stop at 0x00fa0a", "0x01bc aa", "0x01dd 55"]), log[
        -700:
    ]
    bitmap = bytes.fromhex(
        "".join(re.findall(r"^0x01(?:bd|c5|cd|d5) ((?:[0-9a-f]{2} ){8})", log, re.M))
    )
    return bitmap, int(re.search(r"^0x0700 ([a-f0-9]{2})", log, re.M)[1], 16)


if not __debug__:
    raise SystemExit("Run without -O so assertions are active.")
new = application()
for p in range(1, 7):
    for s in (1, 2):

        def row(page=0, frame=0, short=0, service=s, last=0):
            return (
                [8 + s + (p != 3) - short, 64 + service, page]
                + ([frame] if s == 2 else [])
                + [128, page, 2, last]
            )

        ok = bytes([128, 0, 2, 0]) + bytes(28)
        invalid = [row(page=32), row(short=1), row(service=3)]
        if s == 2:
            invalid.append(row(frame=1))
        for bad in invalid:
            got = discover(new, s, p, [bad])
            assert got == (bytes(32), 5), (p, s, bad, got)
        assert discover(new, s, p, invalid + [row()]) == (ok, len(invalid) + 1)
        chain = [row(page=i * 32, last=1) for i in range(8)]
        assert discover(new, s, p, chain) == (
            bytes(sum([r[-4:] for r in chain], [])),
            8,
        )
        assert discover(new, s, p, chain[:1]) == (bytes(chain[0][-4:]) + bytes(28), 6)
        assert discover(new, s, p, [row()[:-4] + [0] * 4]) == (bytes(32), 1)
    print("Discovery passed for protocol", p)
