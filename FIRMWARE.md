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

The test scanner reported hardware V1.50, software V3.00 and library V2.60. Check U12 even if the versions match. See the [M45PE16 data sheet](https://media.digikey.com/pdf/Data%20Sheets/Micron%20Technology%20Inc%20PDFs/M45PE16.pdf).

## Application file

Each included file is 61,056 bytes. The first 61,032 bytes contain the encoded application. The last 24 bytes are preserved from the original update. Both parts travel over USB unchanged.

| Image | SHA-256 |
| --- | --- |
| [Read My Car v1.0.0](docs/Read-My-Car-MS509-M45PE16-v1.0.0.bin) | `26e22d913297a9505e8d88b1e63f16c90810284fdc93cc645c171e14c8c39cfc` |
| [Original](docs/Autel-MS509-M45PE16-Stock.bin) | `d5500e5f38edada53e519207fd0f48ca65faf002bd9e912ddaac57fb322cf5df` |

For offline inspection, XOR each eight-byte block with `99 41 76 57 E8 7F BF 7E`. Split each resulting byte into low then high nibbles. For each slot in `[0,11,4,15,1,10,5,14]`, take the low nibble from that slot and the high nibble from the slot XOR 8. This describes the file encoding, not an integrity check.

## USB program update

Use 57,600 baud, 8 data bits, no parity, one stop bit and no flow control. The MS509 program handshake can initiate erasure. Never use it to identify an unknown device.

| Phase | Host sends | Expected response |
| --- | --- | --- |
| Start | `55 AA 41 75 74 65 6C` | Read up to 10 bytes. Require the complete six-byte prefix `55 AA Down` or `STDown` |
| Data | `55 AA`, 16-bit big-endian byte offset, 64 file bytes, checksum | `55 AA 44 4F 4E` for each block |
| Finish | `55 AA 45 4E 44` three times | Observe reboot |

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

## External resources

Page zero begins with the language count. Each nine-byte record stores a language ID followed by four big-endian 16-bit fields for label index page, label count, fault index page and fault count. Label entries hold a page and offset. Strings are null terminated. The reference unit had five languages and 898 labels per language.

Read My Car can read an optional alternate directory at page 0x167F and an additional code index at 0x1700 when their markers match. The public flasher leaves U12 alone. Never assume unused pages on another unit are erased. Recordings, settings and identifiers can be device-specific. Do not share full memory dumps.

## Verify the flasher

Run `node test.mjs` with Node.js 22 or newer. It checks both images, frame order, checksums, split replies, completion messages and corruption rejection using simulated USB streams. See [serial.mjs](docs/serial.mjs) for the transfer implementation.
