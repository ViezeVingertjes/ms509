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
| [Original](docs/Autel-MS509-M45PE16-Stock.bin) | `d5500e5f38edada53e519207fd0f48ca65faf002bd9e912ddaac57fb322cf5df` |

For offline inspection, XOR each eight-byte block with `99 41 76 57 E8 7F BF 7E`. Split each resulting byte into low then high nibbles. For each slot in `[0,11,4,15,1,10,5,14]`, take the low nibble from that slot and the high nibble from the slot XOR 8. This describes the file encoding, not an integrity check.

## USB program update

Use 57,600 baud, 8 data bits, no parity, one stop bit and no flow control. The MS509 program handshake can initiate erasure. Never use it to identify an unknown device.

| Phase | Host sends | Expected response |
| --- | --- | --- |
| Check version at Home | `00 52 4D 43 2D 50 43 3F` at 80 ms intervals | `91` for v1.1.1, `92` for v1.2.0, `93` for v1.3.0, `94` for v1.3.1, `95` for v1.4.0, `96` for v1.4.1, `97` for v1.5.0, `98` for v1.5.1, `99` for v1.6.0, `9A` for v1.6.1, `9B` for v1.6.2, `9C` for v1.7.0 |
| Home (v1.1.0 and later) | `00 52 4D 43 2D 50 43 0A` at 80 ms intervals | `7B` before entering the normal LEFT path |
| Start | `55 AA 41 75 74 65 6C` | Read up to 10 bytes. Require the complete six-byte prefix `55 AA Down` or `STDown` |
| Data | `55 AA`, 16-bit big-endian byte offset, 64 file bytes, checksum | `55 AA 44 4F 4E` for each block |
| Finish | `55 AA 45 4E 44` three times | Observe reboot |

The version request leaves the scanner at Home. It identifies the application build only. It cannot identify U12. Stock firmware and v1.1.0 do not support this query.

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

1. Close the browser flasher and other serial apps. Disconnect other FTDI adapters. Confirm the scanner is an MS509 M45PE16 in PC mode on USB only.
2. Install Python 3 and pyserial. On Debian or Ubuntu the package is `python3-serial`. Your account needs access to both the USB device and the serial port.
3. Run `python3 flash_linux.py --check` to verify the image without opening USB.
4. Run `python3 flash_linux.py --browser`. A private page opens on your computer. Choose the image and confirm PC mode. Clicking Install starts the transfer. There is no browser port picker. Leave the terminal open through the restart. The link accepts one installation and expires after ten minutes of inactivity.

For terminal-only installation, run `python3 flash_linux.py` to install Read My Car or `python3 flash_linux.py --stock` to restore the original application. Check the image name and port before typing `FLASH`. Leave USB connected until the scanner restarts.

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
