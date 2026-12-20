"""Emulate the actual status strip and capture its six LCD columns."""
import re
import manifest
from test_versions import memory, patch, run
from build import BODY, DOCS, transform


def capture(rom, battery, bit7):
    m = memory(rom)
    # Enter the status strip at the power test. Replace only the LCD bus write.
    patch(m, 0xfa00, "12 dd 7d")
    patch(m, 0xee36, "a8 60 a6 07 05 60 22")
    setup = f"""set mem iram 0x60 64
set mem sfr 0xa0 {255 if battery else 253}
set mem xram 0xbf00 {255 if bit7 else 127}"""
    out = run(m, 0xfa00, 0xfa03, setup, "di 0x40 0x4f\ndi 0x60 0x60")
    assert re.search(r'^0x60 49 ', out, re.M), out[-400:]
    data = bytes.fromhex("".join(re.findall(r"^0x(?:40|48) ((?:[0-9a-f]{2} ){8})", out, re.M)))
    assert data[:3] == bytes.fromhex('b6 17 0b')
    return data[3:9]


def test_battery(rom):
    for bit in (0, 1):
        assert capture(rom, False, bit) == bytes(6)
    for bit, interior in enumerate((0x82, 0xfe)):
        # Blank spacer after a five-column body with a centered terminal.
        columns = capture(rom, True, bit)
        assert columns == bytes([0xfe, interior, interior | 1, interior, 0xfe, 0]), columns.hex()


if __name__ == "__main__":
    def load(version):
        return transform((DOCS / manifest.image(version)["file"]).read_bytes()[:BODY])

    old, new = load("2.0.0"), load("2.0.1")
    test_battery(new)
    # Only the glyphs, three patch digits and the build identifier may change.
    allowed = {0x2ce6, 0x2dbf, 0xebaf, 0xebb9, *range(0x36ba, 0x36c6)}
    assert {i for i in range(BODY) if old[i] != new[i]} <= allowed
    print("Battery outline, filled icon, external blank and patch boundaries passed")
