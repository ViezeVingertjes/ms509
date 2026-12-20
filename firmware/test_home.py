"""Offline Home UART, prompt and checksum regression tests."""
import re
from test_versions import memory, patch, run, read, simulate
from build import BODY, DOCS, ROOT, assemble_source, transform
import manifest


def candidate(version="2.0.0"):
    return transform((DOCS / manifest.image(version)["file"]).read_bytes()[:BODY])


def session(rom, packet, keys=(), *, dirty=False, stop=0xc90a, steps=150000):
    m = memory(rom)
    # Substitute UART input, capture all transmissions and supply physical keys.
    patch(m, 0xd2e0, "7f 7f 22")
    m[m.index(b"\xe5\x99", 0x2e06, 0x2e40)+1] = 0x60
    patch(m, 0xee54, "a8 61 a6 07 05 61 22")
    patch(m, 0xebfa, "a8 62 e6 ff 05 62 22")
    # Replace delays by a counter. Measure the actual delay separately.
    patch(m, 0xe2e7, "05 63 8f 64 8e 65 22")
    script = """set mem sfr 0x81 125
fill xram 0 0xfff 0
fill iram 0 0x7c 0
set mem iram 0x61 48 80
break 0xc90a
break 0x970c
"""
    if keys:
        script += "set mem iram 0x50 " + " ".join(map(str, [*keys,127])) + "\n"
    else:
        patch(m, 0xebfa, "7f 7f 22")
    for value in packet:
        if dirty:
            script += "set mem xram 0x276 255\n"
        script += f"""set mem iram 0x60 {value}
set mem sfr 0x98 0x51
pc 0xc92a
step {steps}
"""
    log = simulate(m, script + "di 0x30 0x37\ndi 0x61 0x65\ndx 0x276 0x29d\nstate")
    stops = re.findall(r"Stop at 0x([0-9a-f]+)", log)
    assert list(map(lambda x: int(x, 16), stops)) == [0xc90a]*(len(packet)-1)+[stop], log[-1300:]
    tail = log.split("Stop at")[-1]
    result = bytes.fromhex(re.search(r"^0x30 ((?:[\da-f]{2} ){8})", tail, re.M)[1])
    end = int(re.search(r"^0x61 ([\da-f]{2}) ", tail, re.M)[1],16)
    return result[:end-48], tail


def test_home(rom):
    assert session(rom,b"RMC-PC?")[0] == b"\xa0"
    for token in (b"RRMC-PC\n", b"RMC-PXRMC-PC\n"):
        assert session(rom, token, [127,111], dirty=True, stop=0x970c)[0] == b"\x7a\x7b"
    for bad in (b"RMC-PC\r", b"RMC-PCX", b"RMC-PC?\n"):
        assert 0x7a not in session(rom,bad)[0]




def test_cached_family(rom):
    m = memory(rom)
    # Enter the real Home hook with a K-line session ready to transmit.
    # Run an actual Timer 1 interrupt and trap any UART write.
    patch(m, 0xfa00, "12 2d f0 00 00 00 00 00")
    log = run(m, 0xfa03, 0xfa08, """set mem xram 0x17a 4
set mem xram 0x177 60
break sfr w 0x99
pc 0xfa00
break 0xfa03
step 100000
set mem sfr 0xa8 0x88
set mem bits 0x8f 1""", "dx 0x17a 0x17a\ndx 0x61d 0x61d\nstate")
    assert "0x017a 00 " in log and "0x061d 04 " in log
    assert re.search(r"Time in isr = .*\([1-9]\d* clks\)",log)
    # Press ENTER at Home. The menu stub transfers to the real cached probe.
    patch(m, 0xd2e0, "7f 6f 22")
    patch(m, 0xe043, "02 7b b4")
    log = run(m, 0xc92a, 0x7bce, "set mem xram 0x61d 4\nset mem xram 0x48f 1", "dx 0x48e 0x48e")
    assert "0x048e 04 " in log


def test_prompt(rom):
    token = b"RMC-PC\n"
    assert session(rom, token*2, [127,95,127,127,95])[0] == b"\x7a\x7c"*2
    assert session(rom, token, [111,95])[0] == b"\x7a\x7c"
    reply, tail = session(rom, token)
    assert reply == b"\x7a\x7c"
    # F5A3 took 15.02 s on the bench with 250 calls of 60 units.
    # Compare stock Timer 0 costs, without assuming the board uses uCsim's
    # oscillator divider. The independent physical gate remains 28–32 s.
    counter = re.search(r"^0x61 32 50 (..) (..) (..)", tail, re.M)
    calls, low, high = (int(value, 16) for value in counter.groups())

    def delay_ticks(units):
        timer = memory(rom)
        patch(timer, 0xfa00, f"7e {units >> 8:02x} 7f {units & 255:02x} 12 e2 e7")
        state = run(timer, 0xfa00, 0xfa07, dump="state", steps=250000)
        return int(re.search(r"Total time since last reset=.*\((\d+) clks\)", state)[1])

    seconds = 15.02 * (calls * delay_ticks(high * 256 + low)) / (250 * delay_ticks(60))
    assert 29.95 <= seconds <= 30.1, seconds
    print(f"Predicted prompt delay from F5A3 bench measurement: {seconds:.3f} s")
    original = transform((DOCS / manifest.image("stock")["file"]).read_bytes()[:BODY])
    assert rom[0x8ecf:0x90ef] == original[0x8ecf:0x90ef]
    # Capture LCD data from the mode 2 renderer before the prompt byte.
    m = memory(rom)
    m[0xec50] = 0x22  # ignore the preceding screen clear
    for i, value in assemble_source("""
.area LCD (ABS,CODE)
.org 0xee36
    ljmp capture
.org 0xfa20
capture:
    jnb 0x06,done
    push dpl
    push dph
    push acc
    mov dph,#9
    mov dpl,0x69
    mov a,r7
    movx @dptr,a
    inc 0x69
    pop acc
    pop dph
    pop dpl
done:
    ret
""").items():
        m[i] = value
    log = run(m, 0x2e2e, 0xee54, "set mem sfr 0x82 27 6", "dx 0x900 0x9ff")
    data = read(log, 0x900, 256)
    for line in (b"USB update?", b"ENTER = yes", b"ESC = no"):
        glyphs = [0x343e + 6*(char-32) for char in line]
        assert b"".join(rom[i:i+6] for i in glyphs) in data, (line, data.hex())


def test_checksum_reply(rom, build=160):
    from build import fletcher16
    expected = fletcher16(rom[:BODY])
    # Keep code memory intact for the checksum, including every UART byte.
    # Inject each received byte into ACC just after the stock SBUF read.
    script = """set mem sfr 0x81 125
fill xram 0 0xfff 0
fill iram 0 0x7c 0
set mem xram 0x5bb 127
set mem xram 0xbf00 127
break 0x2e0f
break 0xc90a
break 0xee54
"""
    for value in b"\x00RMC-PC#":
        script += f"""set mem sfr 0x98 0x51
pc 0xc92a
step 1000
set mem sfr 0xe0 {value}
step 1500000
"""
    script += "di 7 7\nset mem bits 0x99 1\nstep 100\n"*4 + "state"
    log = simulate(rom, script)
    reply = bytes(int(b,16) for b in re.findall(r"^0x07 ([a-f0-9]{2}) ", log, re.M))
    assert reply == bytes([build, expected >> 8, expected & 255, build]), (reply,expected,log[-600:])
    clocks = int(re.search(r"Total time since last reset=.*\((\d+) clks\)",log)[1])
    assert clocks < 2000000*12
    print("Checksum reply including token:", clocks//12, "machine cycles")

def test_held_escape(rom):
    # A real key can remain down through the entire redraw. If it leaks
    # through to the normal key handler, Home dispatches Setup at E244.
    m = memory(rom)
    patch(m, 0xee54, "8f 61 22")
    log = simulate(m, """set mem sfr 0x81 125
fill xram 0 0xfff 0
fill iram 0 0x7c 0
set mem xram 0xbf00 95
set mem xram 0x5bb 127
set mem xram 0x61b 6
set mem sfr 0x98 0x51
break 0xe244
break 0xc90a
break 0x970c
set mem iram 0x7e 45 201
set mem sfr 0x81 127
pc 0x2e0f
set mem sfr 0xe0 10
step 160000
di 0x61 0x61
set mem xram 0xbf00 127
step 10000
ds 0x98 0x98""")
    held, released = log.split("set mem xram 0xbf00 127")
    assert "0x61 7c " in held and "Stop at 0x00c90a" not in held, held[-600:]
    assert "Stop at 0x00c90a" in released and "0x98 50 " in released, released[-600:]
    assert "Stop at 0x00e244" not in log and "Stop at 0x00970c" not in log


def test_boot_center(rom):
    # Stop after the real alignment routine calculates the LCD column.
    def center(pc, expected):
        state = read(run(memory(rom), pc, 0xb32f, dump="dx 0x4c9 0x4d1"), 0x4c9, 9)
        start = int.from_bytes(state[3:5], "big")
        label = rom[start:start + state[7]]
        assert label.strip() == expected
        left = state[8] + 6 * (len(label) - len(label.lstrip()))
        return left + 3 * len(expected)

    assert center(0xe1c7, b"v2.0.0") == center(0xe1ba, b"Read My Car") == 65


def test_menu_gap(rom):
    # Log the LCD command bytes and divider columns in unused emulator RAM.
    for index, total in ((1, 8), (8, 8), (9, 10), (10, 10), (60, 60)):
        m = memory(rom)
        patch(m, 0xee36, "a8 60 a6 07 05 60 22")
        init = f"set mem iram 0x60 64\nset mem xram 0x3de {index}\nset mem xram 0x3e3 {total}"
        log = run(m, 0x7ab9, 0xb32f, init, "di 0x40 0x57\ndx 0x370 0x377\ndx 0x4c9 0x4d1")
        text = f"{index}/{total}".encode()
        assert read(log, 0x370, len(text)+1) == text + b"\0"
        state = read(log, 0x4c9, 9)
        assert state[:5] == bytes([0, 1, 1, 3, 0x70])
        assert state[8] == 128 - 6 * len(text)
        assert state[7] == len(text)
        bus = bytes.fromhex("".join(re.findall(r"^0x(?:40|48|50) ((?:[0-9a-f]{2} ){8})", log, re.M)))
        assert bus[:3] == bytes([0xb1, 0x15, 0x0d]), bus  # row 1, column 92 (+1)
        divider = state[8] - 6 - 92
        assert bus[3:21] == b"\x14" * divider + bytes(18 - divider), bus


if __name__ == "__main__":
    test_boot_center(candidate())
    test_menu_gap(candidate())
    test_held_escape(candidate())
    old = transform((DOCS / manifest.image("1.9.0")["file"]).read_bytes()[:BODY])
    assert session(old, b"RMC-PC#")[0] == b""
    test_checksum_reply(candidate())
    test_checksum_reply(candidate("2.0.1"), 161)
    test_prompt(candidate())
    test_home(candidate())
    test_cached_family(candidate())
