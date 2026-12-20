"""Offline v2 export and legacy Print Data framing checks."""

import re

from test_playback import candidate
from build import ROOT
from test_versions import read, run, usb_fixture



def test_export_flag_isolated(rom=None):
    if rom is None:
        rom = candidate()
    symbols = (ROOT / "xram.inc").read_text()
    flag = int(re.search(r"^x_export_flag\s*=\s*(0x[0-9a-fA-F]+)", symbols, re.M)[1], 16)
    for batch in (False, True):
        m, start, stop, init = usb_fixture(rom, batch)
        init += f"\nset mem xram 0x03af {3 if batch else 8}"
        if not batch:
            # Even before the first batch, stale RAM must not select tags.
            init += f"\nset mem xram {flag} 1\nset mem iram 7 1"
            start, stop = 0xE944, 0xE94A
        log = run(m, start, stop, init, f"dx 0x800 0x9ff\ndx {flag} {flag}", 300000)
        data = read(log, 0x800, 512).rstrip(b"\0")
        assert b"1234" in data
        assert data.count(b"\x1fBD") == 4 * int(batch), data
        assert data.count(b"\x1f") == 4 * int(batch)
        assert read(log.split("Stop at")[-1], flag, 1) == b"\0"


if __name__ == "__main__":
    test_export_flag_isolated()
