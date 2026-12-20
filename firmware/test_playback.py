"""Offline v2 playback checks for damaged recording slots and labels."""

from build import DOCS, decode
import manifest

def candidate():
    return decode((DOCS / manifest.image("2.0.0")["file"]).read_bytes())

from test_versions import assemble_source, memory, patch, read, run, usb_fixture


def test_playback_bounds(rom=None):
    rom = memory(candidate() if rom is None else rom)
    # Collect every result from the actual descriptor lookup. It returns a
    # pointer, not a byte. The caller performs the first MOVC later.
    for address, value in assemble_source("""
.area ROWS (ABS,CODE)
.org 0xfa00
    mov dptr,#0x0800
    mov r6,#0
next:
    mov a,r6
    lcall 0x2a79
    mov a,r2
    movx @dptr,a
    inc dptr
    mov a,r1
    movx @dptr,a
    inc dptr
    inc r6
    mov a,r6
    jnz next
    ljmp 0xfb00
""").items():
        rom[address] = value
    data = read(run(rom, 0xFA00, 0xFB00, dump="dx 0x800 0x9ff"), 0x800, 512)
    pointers = [int.from_bytes(data[i:i + 2], "big") for i in range(0, 512, 2)]
    assert pointers[:168] == [0x227 + 6 * i for i in range(168)]
    assert pointers[168:192] == [0x2BA6 + 13 * i for i in range(24)]
    assert pointers[192:] == [0x2B4D] * 64
    assert rom[0x2B4D:0x2B50] == b"--\0"

    # Run every field through the real playback loop up to the LCD call.
    # AC45 also walks earlier descriptors to compute the frame offset.
    m, *_ = usb_fixture(rom)
    m[0xECF5] = 0x22  # skip cursor glyph
    for field in (0, 1, 2):
        init = f"""set mem xram 0x04dd 5 192 255
set mem xram 0x03da {field} 2 3 4
set mem xram 0x03e6 1 4 221
set mem xram 0x01dd 0 42
fill xram 0x276 0x288 0x55"""
        if field:
            init += "\nbreak 0xcff2\nbreak 0xd584"
        log = run(m, 0x4F05, 0xB2AD, init, "dx 0x276 0x288")
        text = read(log, 0x276, 19).split(b"\0")[0]
        assert text == (b"--" if field else b"RPM(/min)     1234")
    run(rom, 0x5125, 0x504D, "set mem xram 0x3df 255 43 77\nbreak 0x3ff4")
    # Invalid or erased slots take the existing no-data export path.
    for count, values in ((3, "5 192 255"), (3, "5 19 255"), (255, "255")):
        init = f"set mem xram 0x3b8 {count}\nset mem xram 0x1df {values}"
        run(rom, 0x1E4A if count == 255 else 0x1E79, 0x1E7F, init)
    rom[0xCFF2] = 0x22
    run(rom, 0x4D39, 0x4DDB, "set mem xram 0x3dc 255")

    # The stock playback line ends with a NUL at 0288. An unterminated
    # custom label must not read its 19th byte or write past that terminator.
    patch(rom, 0xFA00, "7ef1 7f71 120940")
    rom[0x971:0x991] = b"A" * 31 + b"\0"
    log = run(
        rom, 0xFA00, 0xFA07,
        "fill xram 0x276 0x293 0x55\nbreak rom r 0x983",
        "dx 0x276 0x293\ndi 7 7",
    )
    assert read(log, 0x276, 20) == b"A" * 18 + b"\0U"
    assert "0x07 12 " in log


if __name__ == "__main__":
    test_playback_bounds()
