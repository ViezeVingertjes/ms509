"""Exercise the MS509 discovery loop in uCsim. No serial port or scanner needed."""

import hashlib
import sys
import re
from simulator import simulate
from pathlib import Path


version = sys.argv[1] if __name__ == "__main__" and len(sys.argv)>1 else '1.7.0'
binary=Path(__file__).parent / 'docs' / f'Read-My-Car-MS509-M45PE16-v{version}.bin'


def application():
    image = binary
    data = image.read_bytes()
    assert len(data) == 61056
    reference = (image.parent.parent / "FIRMWARE.md").read_text()
    row, = [line for line in reference.splitlines() if image.name in line]
    assert hashlib.sha256(data).hexdigest() in row, "Release image checksum mismatch"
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


def discover(rom, s, p, rows, calibration=False):
    # Stub transmit and receive only. Check guards on both sides of the map.
    mem = bytearray(rom.ljust(65536, b"\xff"))
    mem[0xAD95] = 0x22
    mem[0xFA00:0xFA0C] = bytes.fromhex(f"75817d7f{s:02x}7d0012be2580fe")
    if calibration:
        mem[0xfa07:0xfa0a] = bytes.fromhex("12083b")
    # Receive stub reads a different record on each call.
    stub = bytearray.fromhex("753101 900700 e0 f8 04 f0 e8 c4 f8")
    for addr in [1, *range(43, 50)]:
        stub += bytes.fromhex(f"90f500 e8 93 90{addr:04x} f0 08")
    mem[0x8800 : 0x8801 + len(stub)] = stub + b"\x22"
    for i in range(16):
        mem[0xF500 + 16 * i : 0xF510 + 16 * i] = bytes(
            rows[min(i, len(rows) - 1)]
        ).ljust(16, b"\0")
    log = simulate(
        mem,
        f"set mem xram 0x17a {p}\nset mem xram 0x700 0\nset mem xram 0x1bc 170\nset mem xram 0x1dd 85\npc 0xfa00\nbreak 0xfa0a\nstep 30000\ndx 0x600 0x609\ndx 0x1bd 0x1dc\ndx 0x700 0x700\ndx 0x1bc 0x1bc\ndx 0x1dd 0x1dd",
    )
    assert all(t in log for t in ["Stop at 0x00fa0a", "0x01bc aa", "0x01dd 55"]), log[
        -700:
    ]
    if calibration:
        return bytes.fromhex("".join(re.findall(r"^0x060[08] ((?:[0-9a-f]{2} )+)",log,re.M)))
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


def check_can(rom, sources, selected, expected, broadcast=False):
    """Run the grouping loop on single-frame responses with distinct RPM bytes."""
    mem = bytearray(rom.ljust(65536, b"\xff"))
    mem[0xFA00:0xFA05] = bytes.fromhex("127ee2 80fe")
    frames = bytes(
        b for source in sources for b in (0, 7, source, 4, 65, 12, source, 42, 0, 0, 0)
    )
    log = simulate(
        mem,
        f"""
set mem sfr 0x81 125
set mem iram 0x31 {len(sources)}
set mem iram 0x22 {8 if broadcast else 0}
set mem xram 0x3a3 {selected}
set mem xram 0x38f 165
set mem xram 0 0
fill xram 1 {len(sources)} 11
set mem xram 0x28 {" ".join(map(str, frames))}
pc 0xfa00
break 0xfa03
step 100000
di 0x31 0x31
dx 0x39a 0x39a
dx 0x38f 0x38f
dx 0x28 0x67""",
    )
    count = len(expected)
    assert "Stop at 0x00fa03" in log
    assert "0x038f a5 " in log
    assert f"0x31 {count:02x} " in log and f"0x039a {count:02x} " in log
    data = bytes.fromhex(
        "".join(re.findall(r"^0x00[2-6][08] ((?:[0-9a-f]{2} ){8})", log, re.M))
    )
    assert len(data) == 64
    if not expected:
        assert data[3] == 0
    for i, source in enumerate(expected):
        assert data[i * 7 : i * 7 + 7] == bytes([7, source, 4, 65, 12, source, 42])


sources = [232, 233, 234]
check_can(new, sources, 233, [233])
check_can(new, sources, 238, [])
check_can(new, sources, 233, sources, broadcast=True)
check_can(new, sources[::-1], 0, sources[::-1])
check_can(new, range(9), 0, range(9))
check_can(new, range(10), 0, [])
print("Directed CAN replies, broadcast order and source capacity passed")


def live_value(rom, row, data, calibration, service=1, cached=1):
    """Call the formatter with a synthetic sensor response and range cache."""
    mem = bytearray(rom.ljust(65536, b"\xff"))
    pid = mem[0x227 + 6 * row] & 127
    # Look up the row, pass the code pointer and call the native formatter.
    mem[0xFA00:0xFA0E] = bytes.fromhex(f"74{row:02x} 122a79 7bff 7f{service:02x} 126da8 80fe")
    log = simulate(
        mem,
        f"""
set mem sfr 0x81 125
set mem xram 0x600 {" ".join(map(str, calibration))}
set mem xram 0x609 {cached}
set mem xram 0x17a 3
set mem xram 1 {4 + service + len(data)}
set mem xram 0x29 232 0 {64 + service} {pid} {" ".join(map(str, [0]*(service-1) + data))}
pc 0xfa00
break 0xfa0c
step 100000
di 1 3
dx 0x294 0x2a3""",
    )
    assert "Stop at 0x00fa0c" in log
    if "0x01 4d 2b ff " in log:
        return "--"
    raw = bytes.fromhex(
        "".join(re.findall(r"^0x029[4c] ((?:[0-9a-f]{2} ){8})", log, re.M))
    )
    assert len(raw) == 16
    return raw.split(b"\0")[0].strip().decode()


profile = [4, 16, 64, 77, 100, 232, 3, 3, 3]
for row, data, normal, custom in [
    (17, [127], "127", "383"),
    (25, [226, 144], "580.00", "885.02"),
    (71, [125, 0, 0, 0], "0.977", "1.953"),
    (72, [0, 0, 125, 0], "3.906", "7.813"),
    (115, [0, 0, 92, 64], "-35.750", "-17.875"),
]:
    assert live_value(new, row, data, [0] * 9) == normal
    assert live_value(new, row, data, profile) == custom
    assert live_value(new, row, data, profile, 2, 2) == custom
    assert live_value(new, row, data, profile, 2, 1) == normal
    assert live_value(new, row, data, profile, 1, 2) == normal
    assert live_value(new, row, data, profile[:5] + [233, 3, 3, 3]) == "--"
    assert live_value(new, row, data, profile[:7] + [0, 3]) == "--"
print("Live sensor ranges and missing calibration passed")


def system_status(rom, modules, missing=None):
    """Feed individual PID 01 replies into the scanner's connection overview."""
    mem = bytearray(rom.ljust(65536, b"\xff"))
    mem[0xAD95] = 0x22
    mem[0x8800:0x8803] = bytes.fromhex("02 fa 00")
    stub = bytearray()
    for source, row in enumerate(modules, 232):
        if source == missing:
            continue
        # Compare R7 to the requested source and return a nine-byte CAN record.
        reply = bytearray.fromhex("90 00 01 74 09 f0 90 00 28")
        for value in [7, source, 6, 65, 1, *row]:
            reply.extend([0x74, value, 0xF0, 0xA3])
        reply.extend(bytes.fromhex("75 31 01 22"))
        stub.extend([0xBF, source, len(reply)])
        stub.extend(reply)
    stub.extend(bytes.fromhex("75 31 00 22"))
    mem[0xFA00:0xFA00 + len(stub)] = stub
    log = simulate(mem, f"""
set mem sfr 0x81 125
fill xram 0 0x7ff 0
set mem xram 0x17a 3
set mem xram 0x17d 232 233 234
set mem xram 0x1a6 {len(modules)}
pc 0x9319
break 0x9414
step 100000
dx 0x617 0x617
dx 0x1df 0x1df
dx 0x1ef 0x1f2""")
    assert "Stop at 0x009414" in log
    return log


modules = [(2, 7, 1, 0), (131, 17, 3, 2), (4, 7, 0, 0)]
for i in range(3):
    result = system_status(new, modules[i:] + modules[:i])
    assert "0x0617 00 " in result and "0x01df 01 " in result
    assert "0x01ef 09 06 03 02 " in result
    assert "0x0617 01 " in system_status(new, modules, missing=232+i)
assert "0x0617 01 " in system_status(new, [(127, 0, 0, 0)] * 3)
print("System Status module order, missing modules and code count overflow passed")


def refresh(rom, count, source):
    """Leave a plausible old MAP value in memory during the receive call."""
    mem = bytearray(rom.ljust(65536, b"\xff"))
    mem[0xAD95] = 0x22
    mem[0xD2E0:0xD2E3] = bytes.fromhex("7f 7f 22")
    mem[0x8800:0x8804] = bytes([0x75, 0x31, count, 0x22])
    # Look up the MAP descriptor, set the label width, run one refresh.
    mem[0xFA00:0xFA0C] = bytes.fromhex("74 11 12 2a 79 7d 08 12 60 d1 80 fe")
    log = simulate(mem, f"""
set mem sfr 0x81 125
fill xram 0 0x7ff 0
set mem xram 0x17a 3
set mem xram 0x3a3 232
set mem xram 0x3bd 1
set mem xram 1 6
set mem xram 0x28 7 {source} 3 65 11 127
pc 0xfa00
break 0xfa0a
step 100000
dx 0x280 0x287
dx 0x5bc 0x5bc""")
    assert "Stop at 0x00fa0a" in log
    return log


for count, source in [(0, 232), (1, 233), (1, 232)]:
    result = refresh(new, count, source)
    if count and source == 232:
        assert "31 32 37 " in result and "0x05bc 00 " in result
    else:
        assert "2d 2d " in result and "0x05bc 01 " in result
print("Missing and mismatched replies cannot reuse a buffered reading")


def home_input(rom, key=0x7F, packet=b""):
    """Drive the Home dispatcher. Stop at PC entry before any bootloader code."""
    mem = rom.copy()
    # Stub the keypad and UART transmit. Redirect the UART data register
    # read to an emulator byte, keeping the receive flag and parser intact.
    mem[0xD2E0:0xD2E3] = bytes([0x7F, key, 0x22])
    mem[0xEE54:0xEE57] = bytes.fromhex("8f 61 22")
    read = mem.index(bytes.fromhex("e5 99"), 0x2DF0, 0x2E40)
    mem[read + 1] = 0x60
    if mem[0x2CE6] >= 0xA0:
        mem[0xEBFA:0xEC00] = bytes.fromhex("af 62 75 62 6f 22")
        mem[0xE2E7] = 0x22
    script = """set mem sfr 0x81 125
set mem iram 0x62 127
set mem iram 0x61 0
set mem xram 0x276 0
set mem xram 0x61b 0
break 0xc90a
break 0x970c
"""
    for value in packet or [0]:
        script += f"""set mem iram 0x60 {value}
set mem sfr 0x98 {0x51 if packet else 0x50}
pc 0xc92a
step 150000
"""
    log = simulate(mem, script + "di 0x61 0x61")
    pc = log.count("Stop at 0x00970c")
    assert pc + log.count("Stop at 0x00c90a") == max(1, len(packet))
    return pc, int(re.search(r"^0x61 ([0-9a-f]{2}) ", log, re.M)[1], 16)


root = Path(__file__).parent
reference = (root / "FIRMWARE.md").read_text()
build_id = int(re.search(r"`([0-9A-F]{2})` for v" + re.escape(version) + r"\b", reference)[1], 16)
assert new[0x2DBA:0x2DC1] == ("v" + version + "\0").encode()
assert new[0xEBA7:0xEBB5].strip(b" \0") == ("v" + version).encode()
assert new[0xEBB5:0xEBBB].rstrip(b"\0") == version.encode()
assert home_input(new, key=0x7B)[0] == 1
assert home_input(new, packet=b"\0RMC-PC?") == (0, build_id)
assert home_input(new, packet=b"\0RMC-PC\n") == (1, 0x7B)
for packet in (b"\0RMC-PC", b"\0RMC-PX\n", b"\0RMC-PCX", b"\0RMC-PC?\n"):
    assert home_input(new, packet=packet)[0] == 0
print("Home version, LEFT, automatic PC entry and malformed requests passed")


def boot_contrast(rom, level):
    """Simulate a saved LCD level, capturing the command applied at startup."""
    mem = bytearray(rom.ljust(65536, b"\xff"))
    mem[0xCFF2:0xCFF9] = bytes.fromhex(f"90 03 b4 74 {level:02x} f0 22")
    mem[0xEDBA] = 0x22
    mem[0xEE36:0xEE39] = bytes.fromhex("8f 61 22")
    mem[0xFA00:0xFA03] = bytes.fromhex("12 e4 63")
    log = simulate(mem, """set mem sfr 0x81 125
pc 0xfa00
break 0xfa03
step 10000
di 0x61 0x61""")
    assert "Stop at 0x00fa03" in log
    return int(re.search(r"^0x61 (..) ", log, re.M)[1], 16)


for setting in (0, 1, 2, 3, 14, *range(15, 32), 32, 50, 51, 254, 255):
    assert boot_contrast(new, setting) == (setting if 15 <= setting <= 31 else 31)
print("LCD contrast defaults to 50% and preserves accepted settings")


def read_codes(rom, service, count, pairs):
    """Check the CAN code list decoder without entering the save path."""
    mem = bytearray(rom.ljust(65536, b"\xff"))
    mem[0xFA00:0xFA05] = bytes.fromhex(f"7f {service:02x} 12 c4 2f")
    size = 2 + len(pairs)
    log = simulate(mem, f"""set mem sfr 0x81 125
fill xram 0 0x400 0
set mem xram 0x17a 3
set mem xram 0x39a 1
set mem iram 0x31 1
set mem xram 1 {size+3}
set mem xram 0x28 7 232 {size} {service+64} {count} {' '.join(map(str,pairs))}
pc 0xfa00
break 0xfa05
step 50000
dx 0x3a9 0x3a9""")
    assert "Stop at 0x00fa05" in log
    return int(re.search(r"^0x03a9 (..) ", log, re.M)[1], 16)


for service in (3, 7, 10):
    for n in (0, 1, 3, 30):
        assert read_codes(new, service, n, [3, 1] * n) == n
    assert read_codes(new, service, 2, [3, 1]) == 255
    assert read_codes(new, service, 31, [3, 1] * 31) == 255
print("Stored, pending and permanent CAN list lengths and limits passed")


for choice, service in enumerate((3, 7, 10), 1):
    log = simulate(new, f"""set mem sfr 0x81 125
fill xram 0 0x7ff 0
set mem xram 0x17a 3
set mem xram 0x3b3 {choice}
pc 0x955c
break 0xae8d
step 10000
dx 0x14 0x1b""")
    assert "Stop at 0x00ae8d" in log
    assert f"0x0014 01 {service:02x} " in log

# Even with recording enabled, a permanent list must bypass the page writer.
log = simulate(new, """set mem sfr 0x81 125
set mem iram 0x22 16
set mem xram 0x3b3 3
pc 0x9654
break 0xcb71
break 0x96c1
step 500""")
assert "Stop at 0x0096c1" in log
print("CAN request bytes and permanent report isolation passed")

if version != '1.7.0':
    for protocol in range(1,7):
        for service in (5,6,8):
            extra = int(protocol!=3 or service==5)
            packet=[9+extra+int(protocol!=3),64+service,0]+[0]*extra+[128,32,1,0]
            assert discover(new,service,protocol,[packet])==(bytes(packet[-4:])+bytes(28),1)
            for index in (0,2):
                bad=packet.copy()
                bad[index]+=32 if index==2 else -1
                assert discover(new,service,protocol,[bad])==(bytes(32),5)
    check_can(new,[232,233,232],232,[232])
    check_can(new,[232,233,232],0,[232,233])
    for page in [0,32,64]:
        chain=[[9,65,p,0,32,0,1] for p in range(0,page,32)]
        cache=discover(new,1,3,chain+[[5,65,page,0,0,0,0]],True)
        assert cache[6:8]==bytes([3,0])
        assert live_value(new,17,[127],cache)=='--'
    cache=discover(new,1,3,[[9,65,0,0,32,0,0]],True)
    assert live_value(new,17,[127],cache)=='127'
    print('Extended support pages, duplicate CAN and interrupted calibration passed')
