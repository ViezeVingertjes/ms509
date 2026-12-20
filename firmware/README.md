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

## Verify the candidate

Use SDCC 4.5.0, uCsim 0.8.15, GNU binutils, Python 3.10 or later and Node 22 or later. Set `MS509_UCSIM=s51` when the emulator uses that name. From a Git checkout with the tools on PATH run

```sh
python3 firmware/versions.py --verify
node test.mjs
node test_reports.mjs
python3 test_flash_linux.py
```

The verify command rebuilds every version, compares published bytes, runs the emulator suites and regenerates the populated report fixture. The remaining suites exercise fake transports and report parsing. These commands do not connect to a scanner. Use `python3 firmware/sums.py` to print the checked file hashes.

After an intentional change to the test candidate, `python3 firmware/versions.py --write-manifest` writes its image and refreshes its SHA-256 and Fletcher-16. Update the hash table in FIRMWARE.md and repeat verification. The builder refuses to update a stable candidate.

## Owner lab sequence

Use only a confirmed M45PE16 scanner disconnected from the vehicle. Neither lab image belongs in docs or a release. Stop on any failed or uncertain step. Keep the screen photos, raw capture, terminal output and browser logs private.

1. Build with `python3 firmware/lab.py xram`. The 0xAE lab image replaces Export slots with an external RAM probe. Single-slot printing is disabled while its code area is borrowed. The lab-only Linux option requires a matching entry in firmware/out/lab/LAB.json and the word LAB. Connect Reports at 57600 before choosing Export slots. Wait for the result, photograph the LCD and save all 16 raw bytes. Each byte covers a 64-byte block starting at 0x0400 in ascending order. Zero means pass. One means failure. The probe tests aliases and restores original memory. Reinstall v1.9.0. Confirm the RAM map before proceeding.
2. Only after the RAM check passes, build with `python3 firmware/lab.py stub`. The 0xAF image contains v1.9.0 with the early LEFT route. Check normal boot, LEFT at power-up, stock restore and v1.9.0 reinstall.
3. Only after the stub checks pass, test the full candidate locally. Keep 1.9.0 as default until the complete bench run passes. Record both download signatures and the original or replacement port branch for each transfer.

## One-command owner bench

After the probe and stub stages pass and the browser has installed the test candidate, leave v2.0.0 at Home and close other serial apps. Use a confirmed M45PE16 scanner on USB only. From the project root on Linux, run `python3 bench.py`. The runner needs pyserial, Node 22+ and desktop Chrome or Edge. It starts its own temporary loopback pages. There is no separate server command. The alternative `python3 bench.py --check` checks the local images and parser without opening USB or a server.

- Check the display and return to Home. Follow the ESC and hands-off prompts. The cancellation checks never issue a program handshake. A timeout counts only when the scanner declines in 28–32 seconds and returns to Home.
- In the private browser page select the same adapter twice, once for USB and once for serial. Follow the prompts on that page. If the default browser does not support Web Serial, open the printed private link in Chrome or Edge.
- If the scanner still runs A0 / F5A3, the runner first offers a separate upgrade to A0 / 7DDF. Type FLASH only when ready and press ENTER on the scanner within the old 15-second window. The runner must verify the corrected checksum before continuing. The previous results stay in their own folder.
- A full run after the timer update writes four images. It reinstalls v2 from Home in the browser and on Linux, restores stock through LEFT recovery, then reinstalls v2 from PC mode. Approve only the intended action. For LEFT tests, reconnect to the same USB socket. Confirm PC mode on the display before typing YES. Do not disconnect or close the tab during programming.
- For playback, report only what you see. Leave unavailable tests pending with `s`. Never erase a slot for this test. For Export, wait for the listening message before selecting Export slots. The runner parses the three slots using the Reports code. It needs both populated and empty slots for a complete review. Check the preview and CSV in the browser. Downloaded reports may include a VIN.
- The private results folder under `firmware/out/bench/` holds an image-specific results.json and a log per invocation. Rerunning the command skips completed stages. If a write may have started, the runner locks out further stages until manual review. Save the evidence before troubleshooting. The runner does not publish or promote firmware.
