# MS509 firmware reference

[Install or recover](https://viezevingertjes.github.io/ms509/) | [Compatibility](README.md#check-your-scanner)

These observations apply to the M45PE16 build in this repository. Addresses below use the decoded 8051 application at origin zero. Other revisions can use different layouts.

## Hardware identification

| Board location | Observed part or function |
| --- | --- |
| U9 | STC 90LE516AD, 8051 family, LQFP44 |
| CRY2 | 12 MHz marking |
| U12 | ST M45PE16 serial flash, 2 MiB, 8,192 pages of 256 bytes |
| U16 | FTDI FT232RL USB to serial, VID 0403 PID 6001 |
| Display | 128 × 64 monochrome, eight vertical pixels per byte |

The test scanner originally reported hardware V1.50, software V3.00 and library V2.60. Check U12 even if the versions match. See the [M45PE16 data sheet](https://media.digikey.com/pdf/Data%20Sheets/Micron%20Technology%20Inc%20PDFs/M45PE16.pdf).

## Application file

Each included file is 61,056 bytes. The first 61,032 bytes contain the encoded application. The last 24 bytes are preserved from the original update. Both parts travel over USB unchanged.

| Image | SHA-256 |
| --- | --- |
| [Read My Car v1.7.0](docs/Read-My-Car-MS509-M45PE16-v1.7.0.bin) | `6b4892e211421971874bd4cc65d663a81bb111f2bc94e70e7545212641c9a6ea` |
| [v1.7.1](docs/Read-My-Car-MS509-M45PE16-v1.7.1.bin) | `ba3d94d9fe34d32d57bc885d6931191c0bc996205756dddd3004091560f9c049` |
| [v1.8.0](docs/Read-My-Car-MS509-M45PE16-v1.8.0.bin) | `b712c57f125fbcc07008d820d588d03386e862eef241844ed86069c55c5e5ab0` |
| [v1.9.0](docs/Read-My-Car-MS509-M45PE16-v1.9.0.bin) | `2514fae1316ec5ccd2d6737a84b70010e347ca6b995effd96215412aa1b5e2e9` |
| [v2.0.1](docs/Read-My-Car-MS509-M45PE16-v2.0.1.bin) | `64897e76d97a79f3e41f4672ed81133e7710fd20a50c757305e7e92468df8ef7` |
| [v2.0.0](docs/Read-My-Car-MS509-M45PE16-v2.0.0.bin) | `4aa809f4fce7160407ac50cda9e8231eacb6105072f538bb31ff3741ebedc900` |
| [Original](docs/Autel-MS509-M45PE16-Stock.bin) | `d5500e5f38edada53e519207fd0f48ca65faf002bd9e912ddaac57fb322cf5df` |

For offline inspection, XOR each eight-byte block with `99 41 76 57 E8 7F BF 7E`. Split each resulting byte into low then high nibbles. For each slot in `[0,11,4,15,1,10,5,14]`, take the low nibble from that slot and the high nibble from the slot XOR 8. This describes the file encoding, not an integrity check.

## USB program update

Use 57,600 baud, 8 data bits, no parity, one stop bit and no flow control. The MS509 program handshake can initiate erasure. Never use it to identify an unknown device.

| Phase | Host sends | Expected response |
| --- | --- | --- |
| Check version at Home | `00 52 4D 43 2D 50 43 3F` at 80 ms intervals | `91` for v1.1.1, `92` for v1.2.0, `93` for v1.3.0, `94` for v1.3.1, `95` for v1.4.0, `96` for v1.4.1, `97` for v1.5.0, `98` for v1.5.1, `99` for v1.6.0, `9A` for v1.6.1, `9B` for v1.6.2, `9C` for v1.7.0, `9D` for v1.7.1, `9E` for v1.8.0, `9F` for v1.9.0, `A0` for v2.0.0, `A1` for v2.0.1 |
| Home (v1.1.0 through v1.9.0) | `00 52 4D 43 2D 50 43 0A` at 80 ms intervals | `7B` before entering the normal LEFT path |
| Request update from v2.0.0 Home | `00 52 4D 43 2D 50 43 0A` | `7A` after the prompt appears, then `7B` on ENTER or `7C` on ESC or timeout |
| Check v2 application | `00 52 4D 43 2D 50 43 23` | `A0`, sum high, sum low, `A0` |
| Start | `55 AA 41 75 74 65 6C` | Read up to 10 bytes. Require the complete six-byte prefix `55 AA Down` or `STDown` |
| Data | `55 AA`, 16-bit big-endian byte offset, 64 file bytes, checksum | `55 AA 44 4F 4E` for each block |
| Finish | `55 AA 45 4E 44` three times | Observe reboot |

The version request leaves the scanner at Home. It identifies the application build only. It cannot identify U12. Stock firmware and v1.1.0 do not support this query.

The installers pace each query byte by 80 ms. A silent identification requires explicit confirmation of U12 and manual PC mode. The confirmation prompt runs for 250 calls of 120 stock delay units (about 120 ms per call based on the bench measurement). The flasher allows 35 seconds after the prompt. Any other input is ignored while waiting for the decision. Only an explicit acceptance proceeds. LEFT at power-up remains a physical recovery path.

Fletcher-16 covers decoded code bytes 0x0000 through 0xEE67 inclusive. Both sums start at zero. Add each byte to the low sum, then the low sum to the high sum, reducing both modulo 255. The checksum excludes the 24 file padding bytes. After a silent checksum query both installers retry once before falling back to a build check. A mismatched checksum requires recovery. The checksum detects corruption and provides no authentication.

The Home request alone does not erase the application. Older versions require manual PC mode. On Linux, close the serial connection and reset the adapter between entry and the program handshake. The reference scanner sent a sixth byte after every five-byte block confirmation. Discard buffered trailing bytes before sending another block. Retry the same address on a timeout or malformed confirmation, up to five attempts total. After a successful retry both installers wait 550 ms for late duplicates before continuing. Replies do not carry a block number, so this cannot rule out every delayed reply.

The checksum is the low byte of the sum of the preceding 68 frame bytes. There are 954 frames, starting at offset zero and advancing by 64. Acknowledgements confirm transfer only. Check the display after restart. The browser does not issue a library update or read device memory.

## Application map

| Offset | Function |
| --- | --- |
| 0x1015 | Diagnostic menu label IDs |
| 0x7B89 | Protocol selection |
| 0x970C | PC-mode entry |
| 0x9BA8 | Diagnostic action jump table |
| 0xCFF2 | External flash read |
| 0xDBF2 | Language directory selection |
| 0xE19E | Startup display |
| 0xEB75 | Home screen |

The original cold search tries J1850 VPW, J1850 PWM, CAN, KWP fast initialization, then slow initialization for ISO 9141-2 or KWP. Read My Car tries CAN first. A cached family can start the first pass. A second full pass remains available. This was simulated with no replies and a simulated VPW reply. Search time and false positives on vehicles remain unmeasured.

## Reading the display

The scanner shows only the readings supported by the vehicle. A pair of dashes means the scanner has no valid reading for that field. Zero is a measured value.

| Label | Meaning |
| --- | --- |
| Boost kPa / B.req kPa | Measured boost pressure / boost pressure requested by the controller |
| EGT1/2 °C | Exhaust gas temperature, bank 1, sensor 2. The first number is the bank. |
| DPF1in / DPF1out | Particulate filter inlet / outlet temperature on bank 1 |
| dP1 / dP2 | Pressure difference across the filter on bank 1 / bank 2 |
| MAP A | Intake manifold absolute pressure from sensor A |
| DEF lvl / DEF T / DEF conc | Diesel exhaust fluid level, temperature and concentration |
| Fuel L/h | Fuel rate in litres per hour |

Extended readings retain the units printed beside them when you change the main unit preference. The application stores these labels in nine-byte slots at 0x2CEB. The lookup routine at 0x2B59 terminates a full slot in the tenth byte of its output buffer.

## Live Data calibration

During Live Data discovery the scanner checks which configuration PIDs the vehicle supports. It requests service 01 PID 4F for equivalence ratio, oxygen sensor voltage and current, and manifold absolute pressure. PID 50 supplies the airflow range. A zero range keeps the original conversion for that field. See [SAE J1979, May 2007, tables B60 and B61](https://yabb.autonerdz.com/yabbfiles/Attachments/1979v3.pdf#page=142).

The scanner checks the reply length, service, PID, protocol and source byte. A missing or mismatched advertised range produces `--` on affected readings. Leave Live Data and reopen it to repeat discovery after a reconnect. Freeze Frame requests its own advertised ranges using service 02 and frame zero. Replies for other frames are ignored. If the snapshot advertises no ranges, the scanner uses standard conversions.

The 168 original live sensor rows start at 0x0227. Each six-byte row stores the sensor ID, flags, label ID, formatting byte and an offset into the conversion table at code address 0x0600. The 28 pairs of constants begin at 0x0620. The 24 additional rows at 0x2BA6 keep their original 13-byte layout. The calibration cache uses ten bytes of external RAM at 0x0600, separate from code memory.

## CAN reply handling

The grouping routine at 0x7EE2 uses the source byte of each received record. In a directed read, the selected module contributes at most one assembled message. Missing or incomplete selected replies take the retry path. In a broadcast read, the first appearance of each source determines the output order. An incomplete message can invalidate the whole broadcast batch.

The source table at 0x0386 has nine entries. A tenth distinct source invalidates the batch. The output count at 0x039A and the loop count in internal RAM at 0x31 both count assembled messages. The emulator tests start after hardware reception. They cannot establish bus timing or real vehicle compatibility.

## Sensor discovery

The routine at 0xBE25 clears a 32-byte support map at 0x01BD. For services 01 and 02 it checks the response service, requested page and space for all four bitmap bytes. Minimum internal lengths are 9 and 10 respectively for CAN, one byte more for legacy protocols. These are scanner buffer lengths, not CAN DLC values.

Service 02 requests frame zero. Both discovery and individual readings reject other frame numbers. An invalid support reply leaves the map untouched. After five failed attempts on a page, discovery stops and keeps earlier valid pages. The low bit of each valid page requests the next 32 PIDs, up to page E0.

## External resources

Page zero begins with the language count. Each nine-byte record stores a language ID followed by four big-endian 16-bit fields for label index page, label count, fault index page and fault count. Label entries hold a page and offset. Strings are null terminated. The reference unit had five languages and 898 labels per language.

Read My Car can read an optional alternate directory at page 0x167F and an additional code index at 0x1700 when their markers match. The public flasher leaves U12 alone. Never assume unused pages on another unit are erased. Recordings, settings and identifiers can be device-specific. Do not share full memory dumps.

## Validation coverage

| Check | Evidence for v1.7.0 | Remaining validation |
| --- | --- | --- |
| M45PE16 hardware | The Linux updater entered PC mode from Home, received 954 acknowledgements and read back version ID `9C` after restart. | This verifies startup and the Home response. It does not read back the flash contents. |
| Recovery | The emulator checked LEFT, USB entry, version queries and malformed commands. The user previously tested browser restore and reinstall on Linux. | A physical LEFT test and browser restore on this specific version remain unverified. Windows browser operation is unverified. |
| Vehicle connection | Simulated search order, directed and broadcast CAN replies, segmented packets and missing sources. | Test actual CAN, ISO 9141-2, KWP fast and slow initialization and J1850 PWM and VPW separately. No vehicle family has been verified on this version. |
| Diagnostics | Simulated multi-module status, sensor discovery, calibration, snapshot selection, stale data and retry behavior. | Compare actual code lists, readiness, sensor readings and freeze frames against an independent tool. |

### Comparing a scan

1. Use a parked vehicle and the scanner alone. Record the firmware version, engine state, connection time, confirmed protocol and module count when available.
2. Check System Status and Read Codes. Keep stored, pending and permanent codes separate. If multiple modules respond, record which module supplied each result.
3. For Live Data, record the displayed units and a few stable readings. For Freeze Frame, compare the same module and snapshot on both tools. A missing snapshot is a valid observation.
4. Repeat with an independent reader under comparable conditions. Report discrepancies with both readings. A changing value or different unit alone is inconclusive.

Use read-only functions. Do not clear codes, trigger component tests or interrupt the vehicle link to reproduce a fault. [Report results](https://github.com/ViezeVingertjes/ms509/issues/new?template=vehicle.yml) without identifiers.

## Test sensor discovery

With Python 3, GNU objcopy and ucsim_51 on PATH, run `python3 test_discovery.py`. This runs the application image in an 8051 emulator with simulated replies. It checks wrong pages, short replies, frame numbers, retry limits and the full eight-page map without opening USB. It verifies the image checksum, startup version, Home response, LEFT and USB entry. It also checks directed and broadcast CAN replies, source order, the nine-entry limit and Live Data formatting with custom or missing calibration.

## Verify the flasher

Run `node test.mjs` with Node.js 22 or newer. It checks both images, frame order, checksums, split replies, completion messages and corruption rejection using simulated USB streams. See [serial.mjs](docs/serial.mjs) for the transfer implementation.

## Linux desktop

If Chrome opens the port but the scanner stays on the PC screen, use the [project ZIP](https://github.com/ViezeVingertjes/ms509/archive/refs/heads/main.zip). Extract it and open a terminal in the extracted folder. Chrome on Linux completed a full browser transfer on the test scanner. Windows hardware testing is still pending. The Linux tool uses the USB reset and serial transfer sequence used on the test scanner.

1. Close the browser flasher and other serial apps. Disconnect other FTDI adapters. Confirm U12 is M45PE16 and connect USB only. Use Home for v1.1.1 or later. For stock or older versions, hold LEFT at power-up.
2. Install Python 3 and pyserial. On Debian or Ubuntu the package is `python3-serial`. Your account needs access to both the USB device and the serial port.
3. Run `python3 flash_linux.py --check` to verify the image without opening USB.
4. Run `python3 flash_linux.py --browser`. A private page opens on your computer. Choose the image and confirm the model. Clicking Install starts identification. Follow the prompts on both screens. There is no browser port picker. Leave the terminal open through the restart. The link accepts one installation and expires after ten minutes of inactivity.

For terminal-only installation, run `python3 flash_linux.py` to install Read My Car or `python3 flash_linux.py --stock` to restore the original application. Check the image name and port before typing `FLASH`. If identification is silent, type `YES` only after checking U12 and confirming the PC screen. From v2.0.0 Home, press ENTER on the scanner to approve the transfer. Leave USB connected until the scanner restarts.

## System Status

After connection, the scanner requests service 01 PID 01 from each discovered module. The check-engine indicator is on if any module reports it. Stored codes are the sum of reported counts, so the same trouble code in two modules can count twice. Use Read Codes to see the individual entries.

The summary counts each of the 11 readiness positions once. A position is unsupported if no module supports it. If any supporting module reports it incomplete, it counts as incomplete. Complete means every supporting module reports completion. Completion alone does not establish that the vehicle will pass inspection.

The scanner tries each module up to three times. It checks the source, service, PID and packet length. The summary shows N/A when replies are missing or invalid, source addresses repeat, ignition formats differ, or the total exceeds 255. Check individual modules before drawing conclusions. The summary sends no erase or actuator requests.

## Code list limits

Read Codes checks stored and pending replies separately. An English screen showing **Codes unconfirmed** means the scanner could not establish a complete result. Other languages show **N/A**. Check the connection and repeat the read. Do not interpret that message as a count of zero.

A valid legacy status report can establish zero stored codes. Some older vehicles may remain silent when no codes are present, so silence alone is inconclusive. The scanner checks service, source on directed requests, record lengths and the CAN code count. It rejects lists above 30 entries and skips saving an unconfirmed result. See [SAE J1979, response rules and services 03 and 07](https://yabb.autonerdz.com/yabbfiles/Attachments/1979v3.pdf#page=24).

## LCD contrast

The display uses level 31 for 50%. Startup accepts levels 15 through 31 and defaults to 31 for values outside this range. Previously accepted levels, including the old 29% default, are indistinguishable from user selections and remain unchanged. ENTER saves a selection and ESC cancels it. Values outside the startup range last only until restart.

## Permanent codes

On a CAN connection, open **Read Codes > Permanent DTCs**. The scanner requests service 0A from the selected module. A valid response starts with 4A and gives the number of two-byte codes. The scanner checks the record length and accepts up to 30 entries. **No perm. DTCs** means the module returned a valid empty list. **Codes unconfirmed** includes modules that do not support the request.

Permanent emissions codes can remain after a repair until the vehicle has verified the result. The scanner cannot erase them. See [SAE J1979 section 7.10](https://yabb.autonerdz.com/yabbfiles/Attachments/1979v3.pdf#page=108).

This view uses no saved-report slot. The two existing slots remain dedicated to stored and pending codes. The extra menu entry and empty result use English on all language settings. Legacy connections retain the original two choices.

## Tool Information

The Built field displays the firmware build date in YYYY-MM-DD format. It replaces the factory burn date on screen only. The scanner still reads its original serial number. S/W Ver comes from the same version string as the application. H/W Ver retains the original application’s V1.50 label, which does not identify the memory chip. LIB Ver comes from the installed language and fault library. The reference scanner reports V2.60.

## USB reports

Static observations from the decoded M45PE16 v1.7.0 application. Addresses are hexadecimal. MaxiLink 2.1 opens the MS509 print port at 57600 8N1. The receiver opens only Web Serial and sends no application bytes.

- Playback calls 4D39 from 487F and E86F. It reads flash via CFF2 and draws on the LCD via B2AD. No report transmission was identified in that path.
- Print Data sets up the UART at 9E18. The third dispatch entry at 9F4C calls E919, which selects a slot and calls 1E0A. This loops over frames (1EFB) and readings (1F1D). It formats each reading using AC45 and emits it through E623. The Print All sequence at 9F8A skips the interactive slot picker, so select Live Data explicitly.
- EAB7 sends CR LF 08 08 and an ASCII level digit. Level 2 begins each live frame at 1F13. E623 prefixes text with CR LF or space and tab. EDCB sends 07 07 after the slot at E947 or other print jobs at 9FAE. This marker indicates the sender finished, without validating completeness. The browser assumes Windows-1252 with 82 hex for the scanner degree glyph. Level 2 can also introduce a monitor, followed by level 3 test details. It does not reconstruct missing timestamps, frame numbers or raw sensor values.
- Other direct calls to the EE54 byte sender include formatted report output around 6C1B and A992, the Home build and PC entry replies at 2CE7 and 2E30, and transfer traffic around 9871 and DF5C. E4D9 is shared by communication paths including 978F and 7D39. UART writes also occur at C266, CC7D and EB03. CC7D participates in a vehicle initialization exchange. EB03 supports flow-controlled character output. A UART write alone does not establish a USB feature.
- This inventory covers recognizable direct writes and direct calls in the application. Indirect control flow, physical routing and bootloader behavior remain unverified. Run `node test_reports.mjs` for synthetic format checks.

## Firmware versions

All images target the M45PE16 MS509. The changes are cumulative. The flasher selects v2.0.0 by default. A physical MS509 installed and booted v1.9.0. Its first 169-byte Export slots capture included one leading NUL, three slot headers, three no-data messages and three terminators.

### v1.7.1

- Support discovery checks the echoed page and minimum bitmap length on services 05, 06 and 08 as well as 01 and 02. If discovery runs out of retries through page 40 hex, the two calibration profiles stay required but invalid. Affected readings show `--` until discovery succeeds. A normal end of the support chain still permits default scaling.
- Identical repeated CAN single frames are ignored after comparing the identifier, length and payload. A conflicting repetition still invalidates the batch. Multi-frame sequence checks remain in place.
- The scanner briefly displays **150 sensor limit** at capacity. The optional alternate directory check also checks the five-entry header, nonzero language IDs and upper page bounds. This is a structural check only.
- DC61 doubles the regular ASCII glyphs at runtime. The previous 480-byte large glyph table at 37F2–39D1 now holds application code and data. Translation resources on U12 occupy a separate address space. The application preserves the installed library.

### v1.8.0

Playback is accessible from the main menu without opening Diagnostics. The slot picker displays frame counts from the word at offset F9 on the third page of each slot. Valid counts range from 00 to 60. The recording format and overwrite confirmation are unchanged. During playback the selected descriptor list uses the idle CAN assembly buffer at 04DD. The old 03E9 list reached the formatter workspace at 0425 after 60 bytes. The new path checks for 1–150 fields before copying.

### v1.9.0

Use **Export slots** with the Reports page listening at 57600 8N1. Each of three slots starts with hex `1D 52` and ASCII 1, 2 or 3. Level 2 begins a frame. Each reading starts with hex `1F` and the two nibbles of the stored descriptor byte encoded as A through P, most significant first. For example, BD denotes descriptor 19 decimal. A descriptor identifies a table entry, including unit variants. It is distinct from the OBD PID. The normal printer supplies its 18-character formatted reading. Two bytes `07 07` finish each slot. The browser adds Slot, Frame and Descriptor columns to CSV for tagged captures. Frame numbers are relative to export order. Older recordings contain no new wall-clock timestamps.

The batch skips invalid field counts, invalid descriptor indices and counts outside 1–60 using the existing no-data path. It reads recorded Live Data only. Permanent codes have no stored slot. The existing Print Data command keeps its legacy format. No new external-memory writes, vehicle requests or host commands are required for export.

### M45PE16 bench results

The scanner reported build A0 and checksum F485. Startup, Home, Tool Information, menu spacing and empty playback were confirmed. Export slots sent three empty records. The emulator exercises erased playback and populated exports, including frame values and units.

Both installers returned to Home after ESC and after the unattended prompt. Linux measured 30.017 seconds and the browser measured 30.021 seconds. The browser reinstall, Linux reinstall, LEFT stock restore and PC-mode reinstall each acknowledged 954 blocks. Stock booted normally. The automatic checksum retry verified F485 after each v2 reinstall.

Every observed reset used a replacement port and returned `Down` (6 bytes). The installers now stop before the download handshake if the original port persists. Offline tests cover a delayed replacement, an unchanged port and both `Down` and `STDown` signatures.

### v2.0.1 battery indicator

The menu uses the original two battery states. The outline replaces glyph 8A and the solid battery replaces 8B. Both have a centered terminal. The external-power state still clears the icon. The input reports one bit, so the filled symbol does not measure a percentage.

Only the glyphs at 0x36BA–0x36C5 and version identifiers change. The emulator captures the six LCD columns in each state. Backlight, power management and battery detection are unchanged.

## v2.0.0 development findings

- The lab probe clears TI before the first UART write. A preset transmit flag could let the second result overwrite the first. The lab tests check this setup and exercise the real UART and LCD routines.
- The updater also passes through the stock dialog routine after ESC and completion. The USB prompt calls its line renderer directly, leaving the full dialog path unchanged. Emulator tests compare that path with stock and capture all three rendered LCD lines.
- Tool version reporting tolerates unavailable commands, including a directory named sdcc on PATH. The assembler, linker and emulator must still execute successfully.
- Both flashers require a second U12 confirmation after a silent identification. Noise, malformed checksums and late or duplicate prompts cannot authorize a transfer. ESC and timeout send no program handshake.
- The browser confirms adapter identity on every reset and requires a newly connected port after the original disconnects. A stale reset retry requires the same build. Reads wake on input. Stalled writes abort after two seconds.
- Linux drains late acknowledgements before each write and checks the physical USB path and adapter identity across opens, reset and restart. The helper rejects duplicate confirmations and suppresses driver details in logs.
- The page supports ChromeOS reset, explains the Android limitation, warns about background tabs, bounds helper polling and guides recovery on checksum mismatch. Both pages refuse framing and enforce a same-origin content security policy.
- Reports recover slot headers after leading noise, strip undefined Windows-1252 bytes and preserve signed decimal numbers in CSV. Large previews cap at 2,000 rows while dated downloads keep the full capture. A populated emulator fixture checks field 19 and its unit.

## v2.0.0 offline validation

The v1.7.0 tag predates the published sources. Reproduce that image with the current base builder. The v1.7.1, v1.8.0 and v1.9.0 images build cumulatively. All four must match their published files byte for byte.

A simulated reset with LEFT released matches the first 200,000 v1.9.0 instructions after excluding the lab stub. With LEFT held, both the stub and candidate reach 0x970C even with noncritical overlays poisoned. The updater still uses the protected display and language paths listed below. No STC programmer recovery is assumed.

The checksum test injects UART input without altering the measured ROM. It checks all four output bytes and a limit of 2,000,000 machine cycles. A scan found no direct watchdog writes to SFR 0xE1 or 0xC1. The emulator checks stack headroom under Timer 1, all 256 descriptor indices, damaged slots, prompt decisions, LCD glyphs, cached protocol, tagged export, legacy printing and both Mode 06 readers. These simulations do not establish vehicle compatibility.

- Home moves the token index out of the text buffer, resynchronizes after a repeated R and suspends the cached protocol family to suppress K-line traffic.
- Playback substitutes missing readings for invalid descriptors and bounds label copies. Export rejects damaged slot metadata. Tagged export uses its own flag so a menu cursor cannot change legacy print framing.
- The Mode 06 readers share conversion constants to make room for the new code. Emulator tests compare all 70 rows with the original readers, including the sentinel.

## Recovery-critical code

End addresses are exclusive. The reset hook redirects to the early check. LEFT selects stock initialization and the unchanged updater. The normal route resumes the stock initializer.

| Code range | Purpose |
| --- | --- |
| `0xD376–0xD379` | early LEFT recovery |
| `0x1C73–0x1CC3` | early LEFT recovery |
| `0x1CE3–0x1D0D` | early LEFT recovery |
| `0x1D32–0x1D3F` | early LEFT recovery |
| `0x970C–0x9908` | stock updater |
| `0xD584–0xD587` | updater label lookup |
| `0x0940–0x0945` | label family check |
| `0x0949–0x094F` | stock label check |
| `0x096E–0x0971` | stock label dispatch |
| `0x2B59–0x2B5C` | label namespace |
| `0x2B75–0x2B7B` | stock label namespace |
| `0x2B7F–0x2B88` | stock unit check |
| `0x2B8D–0x2B94` | stock lookup tail |
| `0xDBFD–0xDC00` | updater directory reload at 980C |
| `0x32BC–0x32C6` | alternate directory read |
| `0x3FA3–0x3FAD` | alternate directory marker |
| `0x2A70–0x2A79` | second marker dispatch |
| `0x3F5B–0x3F61` | stock directory fallback |
| `0x386C–0x38A1` | 1.7.1 directory validation |
| `0x3915–0x3920` | 1.9.0 label family dispatch |

## External RAM map

On 2026-12-20 the owner reported XRAM OK on the M45PE16 bench scanner. The 0xAE probe returned 16 zero bytes for 0x0400–0x07FF. Block 9 covers all addresses below. This result applies to the tested scanner. The first ten bytes hold calibration data. The next 16 hold monitor and code state. The service byte ends the 1.x map. The last three bytes isolate Home and export state.

| Symbol | Address |
| --- | --- |
| `x_range_0` | `0x0600` |
| `x_range_1` | `0x0601` |
| `x_range_2` | `0x0602` |
| `x_range_3` | `0x0603` |
| `x_range_default` | `0x0604` |
| `x_airflow` | `0x0605` |
| `x_required` | `0x0606` |
| `x_valid` | `0x0607` |
| `x_family` | `0x0608` |
| `x_snapshot` | `0x0609` |
| `x_monitor_0` | `0x060a` |
| `x_monitor_1` | `0x060b` |
| `x_monitor_2` | `0x060c` |
| `x_monitor_3` | `0x060d` |
| `x_monitor_4` | `0x060e` |
| `x_monitor_5` | `0x060f` |
| `x_monitor_6` | `0x0610` |
| `x_monitor_7` | `0x0611` |
| `x_monitor_8` | `0x0612` |
| `x_monitor_9` | `0x0613` |
| `x_monitor_10` | `0x0614` |
| `x_monitor_11` | `0x0615` |
| `x_code_total` | `0x0616` |
| `x_status_error` | `0x0617` |
| `x_ignition` | `0x0618` |
| `x_code_count` | `0x0619` |
| `x_service` | `0x061a` |
| `x_home_state` | `0x061b` |
| `x_export_flag` | `0x061c` |
| `x_saved_family` | `0x061d` |
- Git classes firmware and raw captures as binary so checkout cannot convert the CRLF bytes sent by Export.
- ESC is consumed through key release after declining. A real-key emulator test holds ESC through the redraw and verifies Home resumes with UART listening, without opening Setup.
- Both installers ignore a stray 7B before 7A when the running build requires confirmation. Installing from v1.9.0 still accepts the original direct reply.
- Build A0 / F485 keeps the timer fix and centers the startup version under Read My Car by skipping three spaces. The menu divider leaves one blank character before the counter. Emulator tests check both text centers and the LCD columns for three to five character counters.
- On the bench, the F5A3 candidate declined after 15.02 seconds with no key pressed. ESC worked and returned to Home. The original calculation assumed the same timer rate as the 12T emulator. Candidate 7DDF doubles the delay operand at 0x0D4C from 60 to 120. The regression test compares emulated delay costs against the physical measurement. The estimated timeout is 30.03 seconds. Both hardware checks still require an actual decline in 28–32 seconds.
- Reports now retain imported bytes when a subsequent serial capture appends to them. Offline page tests exercise the 2,000-row cap, full CSV and raw downloads, helper confirmation, cancellation and mismatch recovery.

- A Linux browser install from v1.9.0 acknowledged all 954 blocks after two retries of block 1. The adapter returned as a replacement port and reported Down (6 bytes). The first checksum query was silent, then the version query reported v2.0.0. Both installers now retry a silent checksum and distinguish a version-only result from a verified install. With the scanner at Home, `python3 flash_linux.py --verify-installed 2.0.0` checks the installed build and checksum without issuing an update request.
- A subsequent read-only check at Home returned build A0 and checksum F5A3, matching the earlier test image. This verifies that image independently of the first restart query. The startup contrast test covers all 17 accepted levels, including the old default, and the invalid values on either side of both validation ranges.
- The flasher separates file verification from the scanner’s install result. File details now show the selected image’s full SHA-256, with a copy button and release link when available. Both pages group setup by action. Reports shows the one-slot and all-slot instructions once connected.
- The [owner bench runner](firmware/README.md#one-command-owner-bench) checks both prompt paths, requires matching build and checksum after candidate installs, and leaves uncertain tests pending. It records reconnect branches and signature names. It cannot certify display behavior, create erased slots or approve a release.
