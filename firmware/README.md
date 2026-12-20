# Build Read My Car for the MS509 M45PE16

The 8051 assembly in [src](src/) and the tables in [build.py](build.py) contain our changes to the Autel application. The unchanged vendor routines come from the [stock image](../docs/Autel-MS509-M45PE16-Stock.bin). Autel's original source and the scanner's separate language and fault libraries are outside this build.

## Reproduce the release

Use Python 3 and the SDCC tools `sdas8051` and `sdld` on your PATH. Tested on Linux with SDCC 4.5.0. On Debian, install `python3` and `sdcc`. No Python packages or scanner are needed.

From the repository root, run

```sh
python3 firmware/build.py
python3 firmware/test_build.py
```

The build writes to `firmware/out/` and prints the SHA-256 digest. It checks the stock hash before decoding, assembles each module at fixed addresses and preserves the 24 padding bytes. The tests compare the result byte for byte with the release in `docs/`, check the stock update routine and reject a truncated input.

For additional checks, run `python3 test_discovery.py` with `ucsim_51` installed. That suite exercises the **published image**. Run the comparison above first.

## Where to start

| Change | Files in src |
| --- | --- |
| Protocol search and ECU selection | probe.asm, can_select.asm |
| Sensor discovery, units and scaling | sensors.asm, packed.asm, ranges.asm, labels.asm |
| Reply checks and monitor status | validation.asm, fresh.asm, monitor.asm, summary.asm |
| Stored, pending and permanent codes | codes.asm, permanent.asm |
| Optional library lookup | shadow.asm, supplement.asm |
| Home, settings and USB entry | rmc.asm, about.asm, hooks.asm, pc_entry.asm, maintenance.asm |

Only the M45PE16 layout is supported. Keep the original LEFT recovery path intact. Matching a published image confirms reproducibility. A modified build needs its own [hardware and vehicle checks](../FIRMWARE.md) before distribution.

## Cumulative versions

Run from the repository root with SDCC, GNU objcopy, ucsim_51 and Node.js 22 or newer available.

```sh
python3 firmware/versions.py
python3 firmware/test_build.py
python3 firmware/test_versions.py
for v in 1.7.0 1.7.1 1.8.0 1.9.0; do python3 test_discovery.py "$v" || exit 1; done
node test.mjs
node test_reports.mjs
python3 flash_linux.py --version 1.9.0 --check
```

The version builder verifies a byte-identical v1.7.0 before applying the assembly in revisions/. The address allowlist and overlap checks protect the application boundaries and original PC updater. Each version receives its own display strings and USB build byte. Output goes to firmware/out/. The tests compare the rebuilt versions with docs/ and run the actual application code in the emulator. Nothing in these commands opens a serial port.

## Free code space

Run `python3 firmware/freespace.py` from the repository root with the assembler and linker on PATH. The stock and v1.9.0 scan found **33 candidate bytes** in the two areas deliberately cleared by the builder. The largest contiguous gap is five bytes. Ends are exclusive. These are code addresses, separate from XRAM.

| Bytes per gap | Candidate ranges |
| ---: | --- |
| 5 | 0x061B–0x0620, 0x0AAA–0x0AAF |
| 4 | 0x075C–0x0760, 0x0825–0x0829, 0x0A70–0x0A74 |
| 3 | 0x0A51–0x0A54, 0x0A61–0x0A64 |
| 1 | 0x08C3–0x08C4, 0x0A83–0x0A84, 0x2A0B–0x2A0C, 0x2E6F–0x2E70, 0x2E90–0x2E91 |

The scan excludes assembled bytes, generated tables, reserved code, revision allocations, decoded instructions and immediate references. It treats zeros elsewhere as possible indexed data. Computed jumps and indirect table accesses still require review before using a gap. Check the actual overlay with `python3 -m unittest firmware/test_checks.py`.

The stock XRAM scan checks direct DPTR loads and paged MOVX instructions immediately following a P2 load. The high addresses 0x0E6A and 0x0E7E feed MOVC table readers. No direct XRAM reference was found in 0x05BE–0x0FFF. The scan cannot establish physical RAM capacity or rule out computed accesses.

The original gaps total only 33 bytes. For the 2.0.0 candidate, the 70 Mode 06 rows (including the sentinel) share conversion constants. This frees 0x0CD0–0x0E4A for the Home and playback changes. The emulator compares both readers with the original on every row. The early LEFT stub uses three unused cases in the generic copy routine. The three callers select the unchanged XRAM-to-XRAM case. The recovery tests guard this assumption.
