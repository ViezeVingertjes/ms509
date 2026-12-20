"""Offline MS509 image codec and fixed-address 8051 overlay builder."""

from checks import check_overlay

import hashlib
import os
import sys
import manifest
import struct
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

KEY = bytes.fromhex("99417657e87fbf7e")
# Low nibble slot of each clear byte, counting low then high in each file byte.
SLOTS = (0, 11, 4, 15, 1, 10, 5, 14)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def transform(data, encode=False):
    require(len(data) % 8 == 0, "partial cipher block")
    out = bytearray(len(data))
    for pos in range(0, len(data), 8):
        if encode:
            slots = [0] * 16
            for i, s in enumerate(SLOTS):
                x = data[pos + i]
                slots[s], slots[s ^ 8] = x & 15, x >> 4
            for i, k in enumerate(KEY):
                out[pos + i] = k ^ (slots[2 * i] | slots[2 * i + 1] << 4)
        else:
            slots = []
            for i, k in enumerate(KEY):
                x = data[pos + i] ^ k
                slots.extend((x & 15, x >> 4))
            for i, s in enumerate(SLOTS):
                out[pos + i] = slots[s] | slots[s ^ 8] << 4
    return bytes(out)


def decode(image: bytes) -> bytes:
    require(len(image) == 61056, "Unexpected firmware length")
    return transform(image[:BODY])


def fletcher16(app: bytes) -> int:
    low = high = 0
    for value in app:
        low = (low + value) % 255
        high = (high + low) % 255
    return high << 8 | low


def assemble_source(source):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "app.asm").write_text(source)
        subprocess.run(["sdas8051", "-los", "app.asm"], cwd=root, check=True)
        subprocess.run(["sdld", "-ni", "app.ihx", "app.rel"], cwd=root, check=True)
        lines = (root / "app.ihx").read_text().splitlines()
    require(lines.pop() == ":00000001FF", "missing Intel HEX end")
    patch = {}
    for line in lines:
        r = bytes.fromhex(line[1:])
        require(
            line.startswith(":")
            and len(r) == r[0] + 5
            and not sum(r) % 256
            and r[3] == 0,
            "bad record",
        )
        start = int.from_bytes(r[1:3], "big")
        for addr, value in enumerate(r[4:-1], start):
            require(addr not in patch, "overlap")
            patch[addr] = value
    return patch


START = 0x227
COUNT = 168


def pack_sensors(app):
    pairs = []
    rows = bytearray()
    for i in range(COUNT):
        pos = START + 13 * i
        row = app[pos : pos + 13]
        coeff = bytes(row[5:])
        if coeff not in pairs:
            pairs.append(coeff)
        rows.extend(row[:5])
        rows.append(32 + 8 * pairs.index(coeff))
    require(
        len(pairs) == 28 and START + len(rows) < 0x620, "unexpected descriptor table"
    )

    app[START:0xAAF] = bytes(0xAAF - START)
    app[START : START + len(rows)] = rows
    app[0x620 : 0x620 + 8 * len(pairs)] = b"".join(pairs)


# Keep the vehicle-link gate on actions 1..10 and units at 11.
# Move each menu label together with the corresponding LJMP.
ORDER = [1, 3, 5, 4, 9, 10, 7, 8, 6, 2, 11]


def organize(app):
    labels = bytes(app[0x1015:0x102B])
    jumps = bytes(app[0x9BA8:0x9BC9])
    require(
        labels == b"".join(i.to_bytes(2, "big") for i in range(4, 15)),
        "unexpected menu",
    )
    require(jumps[::3] == bytes([2]) * 11, "dispatch table")
    require(sorted(ORDER) == list(range(1, 12)) and ORDER[-1] == 11, "link guard")
    for slot, item in enumerate(ORDER):
        for start, width, source in [(0x1015, 2, labels), (0x9BA8, 3, jumps)]:
            pos = start + width * slot
            app[pos : pos + width] = source[(item - 1) * width : item * width]
    return app


LABELS = (
    [b"Boost kPa", b"B.req kPa"]
    + [f"EGT{i}/{j} ".encode() + b"\x82C" for i in (1, 2) for j in range(1, 5)]
    + [f"DPF{i}{side}".encode() + b"\x82C" for i in (1, 2) for side in ("in ", "out")]
    + [
        b"dP1 kPa",
        b"dP2 kPa",
        b"MAP A kPa",
        b"DEF lvl %",
        b"DEF T \x82C",
        b"DEF conc%",
        b"Fuel L/h",
    ]
)

ROOT = Path(__file__).resolve().parent
DOCS = ROOT.parent / "docs"
VERSION = "1.7.0"
NAME = f"Read-My-Car-MS509-M45PE16-v{VERSION}.bin"
STOCK = "d5500e5f38edada53e519207fd0f48ca65faf002bd9e912ddaac57fb322cf5df"
BODY = 61032


def descriptors():
    rows = bytearray()

    def add(pid, field, fmt, scale, offset=0, label=None):
        if label is None:
            label = 0xF000 + len(rows) // 13 - 4
        rows.extend(struct.pack(">BBHBff", pid, field, label, fmt, scale, offset))

    add(0x5A, 0, 1, 100 / 255, label=0x162)
    add(0x5C, 128, 0, 1, -40, 0x164)
    add(0xDC, 128, 0, 1.8, -40, 0x165)
    add(0x5E, 0, 0x82, 1 / 20, label=0xF014)
    add(0x70, 0x32, 0x81, 1 / 32)
    add(0x70, 0x11, 0x81, 1 / 32)
    for pid in (0x78, 0x79, 0x7C):
        for ch in range(4):
            add(pid, ((1 + 2 * ch) << 4) | (1 << ch), 0x81, 0.1, -40)
    for pid in (0x7A, 0x7B):
        add(pid, 0x11, 0x92, 0.01, -327.68)
    add(0x87, 0x11, 0x81, 1 / 32)
    add(0x9B, 0x38, 1, 100 / 255)
    add(0x9B, 0x24, 0, 1, -40)
    add(0x9B, 0x12, 2, 0.25)
    return rows


def build(stock, *, emitted=None):
    require(hashlib.sha256(stock).hexdigest() == STOCK, "Unknown stock image")
    decoded = transform(stock[:BODY])
    app = bytearray(decoded)
    organize(app)
    for pos in range(START, START + COUNT * 13, 13):
        pid = app[pos] & 127
        if 0x24 <= pid <= 0x2B or 0x34 <= pid <= 0x3B or pid == 0x44:
            if app[pos + 1] == 0:
                struct.pack_into(">f", app, pos + 5, 1 / 32768)
            elif pid <= 0x2B:
                struct.pack_into(">f", app, pos + 5, 1 / 8192)
    pack_sensors(app)
    app[0x2979:0x2E91] = bytes(0x518)
    tag = VERSION.encode()
    labels = LABELS + [b"mph, \x82F", b"km/h, \x82C"]
    require(len(tag) == 5 and max(map(len, labels)) <= 9, "Field overflow")
    app[0x2BA6:0x2CDE] = descriptors()
    app[0x2CEB:0x2DBA] = b"".join(s.ljust(9, b"\0") for s in labels)
    app[0x2DBA:0x2DC1] = b"v" + tag + b"\0"
    app[0xEBA7:0xEBB5] = (b"   v" + tag).ljust(14, b"\0")
    app[0xEBB5:0xEBBB] = tag + b"\0"
    # Reserve the stock PC updater and the tables generated above.
    used = set(range(0x970C, 0x9908))
    for lo, hi in [
        (START, 0x617),
        (0x620, 0x700),
        (0x2BA6, 0x2CDF),
        (0x2CEB, 0x2DC1),
        (0xEBA7, 0xEBBB),
    ]:
        used.update(range(lo, hi))
    sources = sorted((ROOT / "src").glob("*.asm"))
    require(len(sources) == 19, "Unexpected assembly module count")
    for path in sources:
        for addr, value in assemble_source(path.read_text()).items():
            require(addr not in used, f"{path.name} overlap at {addr:#x}")
            used.add(addr)
            app[addr] = value
    require(len(app) == BODY, "Image size changed")
    patched = used.difference(range(0x970C, 0x9908))
    for lo, hi in [(START, 0xAAF), (0x2979, 0x2E91), (0x1015, 0x102B), (0x9BA8, 0x9BC9)]:
        patched.update(range(lo, hi))
    check_overlay(VERSION, decoded, app, patched)
    if emitted is not None:
        emitted.update(patched)
    return transform(app, True) + stock[BODY:]


def tool_versions():
    expected = manifest.load()["tools"]
    for name in ("sdas8051", "sdld", "sdcc", "ucsim", "node"):
        tool = os.environ.get("MS509_UCSIM", "ucsim_51") if name == "ucsim" else name
        try:
            result = subprocess.run(
                [tool, "-v"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, timeout=5,
            )
            banner = next((line for line in result.stdout.splitlines() if line.strip()), "")
        except (OSError, subprocess.TimeoutExpired):
            banner = "unavailable"
        print(f"{tool}: {banner}", flush=True)
        version = expected[name]
        matches = banner.startswith(f"v{version}.") if name == "node" else version in banner.split()
        if not matches:
            print(f"Warning: tested with {name} {version}", file=sys.stderr)


if __name__ == "__main__":
    tool_versions()
    image = build((DOCS / "Autel-MS509-M45PE16-Stock.bin").read_bytes())
    target = ROOT / "out" / NAME
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(image)
    print(hashlib.sha256(image).hexdigest(), target)
