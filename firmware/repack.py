"""Lossless Mode 06 table packing for the v2 overlay only."""

from build import ROOT, assemble_source, require

FREE = (0x0CD0, 0x0E4A)
HOOKS = (
    0x2633, 0x2641, 0x26E9, 0x2714, 0x271D, 0x2730, 0x2739, 0x2764,
    0x326A, 0x3DBF, 0x3DCC, 0x3E88, 0x3EB0, 0x3EB9, 0x3ED2, 0x3EDB, 0x7320,
)
REGIONS = [(0xABC, FREE[0]), (0x3F03, 0x3F08)] + [(i, i+3) for i in HOOKS]


def mode06(rom: bytes) -> dict[int, int]:
    """Return a patch for the two readers and 69 rows plus their sentinel."""
    require(rom[0x624:0x628] == bytes(4) and rom[0x63C:0x640] == bytes.fromhex("c2200000"),
            "Missing shared Mode 06 offsets")
    rows = [bytes(rom[i:i+13]) for i in range(0xABC, FREE[1], 13)]
    require(rows[-1] == bytes(13), "Missing Mode 06 sentinel")
    # Keep both -40 entries first. The reader selects the offset by index.
    values = sorted({row[4:] for row in rows}, key=lambda v: (v[5:] == bytes(4), v))
    require(len(values) == 38, "Unexpected Mode 06 conversion count")
    for i, v in enumerate(values):
        pos = 0x63C if i < 2 else 0x624
        require(v[5:] == rom[pos:pos+4], "Unknown Mode 06 offset")
    packed = bytearray()
    for test, unit, high, label, *value in rows:
        require(unit < 2 and label < 128 and high == (2 if label else 0),
                "Unknown Mode 06 label")
        packed.extend((test, unit << 7 | label, 5 * values.index(bytes(value))))
    patch = dict(enumerate(packed, 0xABC))
    patch.update(enumerate(b"".join(v[:5] for v in values), 0xC00))
    code = assemble_source((ROOT / "repack.asm").read_text())
    require(not patch.keys() & code.keys(), "Mode 06 table overlap")
    patch.update(code)
    require(all(any(lo <= i < hi for lo, hi in REGIONS) for i in patch),
            "Mode 06 overlay exceeds allocation")
    return patch
