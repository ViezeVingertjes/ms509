<div align="center">

<img src="docs/banner.svg" width="100%" alt="Read My Car for Autel MaxiScan MS509 firmware and USB flasher">

# Read My Car for Autel MaxiScan MS509

Community firmware for the **M45PE16** version of the MS509 OBD-II scanner. Diagnostics run entirely on the scanner. No phone, browser or internet connection is needed in the car.

**[Open the USB flasher](https://viezevingertjes.github.io/ms509/)** | [Downloads](https://github.com/ViezeVingertjes/ms509/releases/tag/v1.9.0) | [Check compatibility](#check-your-scanner) | [Firmware reference](FIRMWARE.md)

</div>

Install Read My Car v1.9.0 or restore the original application with a USB cable and desktop Chrome or Edge. No MaxiLink, programmer or command line is required.

> [!WARNING]
> **Experimental.** A failed transfer can leave the scanner unusable. Only proceed if you accept that risk.

## Firmware versions

**v2.0.0 is a local test candidate.** The owner must validate the RAM probe, early recovery and full install on the bench, in that order. Keep using the stable release until validation is complete.

These cumulative builds have passed offline tests. A physical scanner booted v1.9.0 and sent three no-data responses over USB. Populated recordings and vehicle diagnostics still need hardware testing. The flasher defaults to v1.9.0. Earlier versions remain selectable. See [firmware tests and limitations](FIRMWARE.md#firmware-versions) and [build instructions](firmware/README.md#cumulative-versions).

| Version | Changes |
| --- | --- |
| 1.7.0 | Base release with CAN-first discovery, calibration and USB entry. |
| 1.7.1 | Validates additional support replies, handles repeated CAN replies and shows a missing reading when sensor calibration is uncertain. |
| 1.8.0 | Adds **Main Menu → Playback Data** and shows recorded frame counts in **Select Memory**. A count of 00 means empty. A count of ?? means the stored count is out of range. |
| 1.9.0 | Adds **Main Menu → Export slots**. Connect the Reports page by USB first. This command sends all three slots in order. **Print Data** remains available for a single recording or diagnostic report. |
| 2.0.0 | Test only. Early LEFT recovery, confirmation on the scanner, install checksum and safer recording playback. |

For a local preview run `python3 -m http.server 8080 --bind 127.0.0.1 --directory docs` from the repository root and open [the local flasher](http://127.0.0.1:8080/) or [Reports](http://127.0.0.1:8080/reports.html). Selecting a version verifies the file. Installation requires separate confirmation.

## Read saved reports over USB

In the car, connect to OBD-II. On Read My Car v1.9.0, press **ENTER** from Home and choose **Diagnostics → Live Data → Record Data**. Select a data set, trigger and memory slot. Follow the prompts. At **Recording done! Playback data?**, choose **No** and disconnect from the vehicle.

At your computer, open the [experimental report receiver](https://viezevingertjes.github.io/ms509/reports.html) in desktop Chrome or Edge. Connect in normal mode, select the FTDI serial port, then press **ENTER** from Home and use **Print Data → Live Data** on the scanner and select a recorded slot. Playback on the scanner works separately. No firmware installation is required to try the receiver.

Use **Open saved report (.bin)** to review an earlier capture locally. The parser uses section levels, field spacing and test field order independently of menu labels. It assumes Windows-1252 with the scanner degree glyph. Consecutive level-2 blocks of readings are treated as frames. Supported layouts include fixed-width readings, trouble codes, tab-separated fields and monitor results. CSV includes the report number, module, section, group, field, value, unit, limits and status. Print or save a PDF from the formatted tables. Save raw bytes for an exact copy, especially for non-English text. Clear between captures. Reports may contain a VIN and stay local to your browser unless you share them.

Tested with simulated input only. See [USB protocol notes](FIRMWARE.md#usb-reports) for limitations.

## Check your scanner

| Device | Support |
| --- | --- |
| MaxiScan MS509 with **M45PE16** external flash and FT232R USB | Read My Car and original application |
| AT45DB161, another model, or unknown memory chip | **Stop. Do not flash.** |

Check the marking on the small eight-pin memory chip at **U12** with all cables disconnected. If you cannot confirm the part, skip the update. The front label and USB port name cannot distinguish hardware revisions. The flasher cannot read U12 over USB before the potentially destructive update handshake.

## Install in three steps

1. **Connect by USB only.** Disconnect from the car. On Read My Car v1.1.1 or later, leave the scanner at Home. On stock firmware or earlier builds, hold **LEFT** while plugging in USB. Release when the PC screen appears.
2. **Install Read My Car.** Close serial tools and disconnect other FTDI adapters. Confirm compatibility in the [web flasher](https://viezevingertjes.github.io/ms509/) and click **Install Read My Car**. Choose the same scanner in each browser prompt. Your browser may ask for both USB and serial access. If asked, click the same button again. If identification is silent, check U12 again and make sure the scanner is already in PC mode. When updating **from v2.0.0**, press ENTER on the scanner to continue, including when restoring stock. ESC or a 30-second timeout cancels before programming.
3. **Wait for restart.** Keep USB connected, the tab visible and the computer awake. A blank screen during transfer can be normal. On a checksum mismatch, follow the recovery instructions. A build number alone confirms only the reported version. Look for **Read My Car** and the selected version, then check ENTER for Menu and ESC for Setup.

## What changes

In v2.0.0, holding LEFT at power-up enters the original updater before the community menus run. The web and Linux installers can start from Home. Installing **from v1.9.0 to v2.0.0** needs no scanner prompt. After restart the installers compare the v2 application checksum and build with the selected image. Only a match shows **Verified**. Older images still use version checks. A stock restore needs a visual check.

- On CAN vehicles, **Read Codes > Permanent DTCs** checks for [permanent emissions codes](FIRMWARE.md#permanent-codes). This view leaves your saved reports intact.
- Tool Information shows the firmware build date and software version. The factory record and installed library stay intact.
- Contrast defaults to 50%. Previously accepted preferences are retained. To change one, open **Setup > Contrast** and press ENTER to save.
- Read Codes distinguishes a confirmed empty list from an incomplete read. See [code list limits](FIRMWARE.md#code-list-limits).

- [System Status](FIRMWARE.md#system-status) automatically combines check-engine warnings, stored code counts and readiness results across responding modules. An unavailable summary shows `N/A`.
- Live Data and Freeze Frame show `--` when a reading cannot be refreshed. The scanner checks for a new packet and verifies the source address on directed requests.
- Live Data and Freeze Frame use [vehicle-specific ranges](FIRMWARE.md#live-data-calibration) for manifold pressure, airflow and wideband oxygen readings when the module advertises them.
- When several CAN modules answer, selecting one module returns its reading once. If it stays silent, the scanner retries instead of counting another module’s reply.
- [Extended sensor labels](FIRMWARE.md#reading-the-display) distinguish measured and requested boost, identify exhaust sensors by bank and show temperature units.
- Live Data and Freeze Frame ignore incomplete sensor lists and replies for a different page. Freeze Frame also skips readings for a different snapshot.
- Live Data now shows supported engine speed, road speed, timing, intake temperature, airflow and throttle readings before the bank fuel trims. Freeze-frame order and saved sensor IDs stay the same.
- Protocol search falls back to CAN first if the saved protocol is invalid. The scanner rejects short CAN support replies before copying the four-byte sensor bitmap.
- Home keeps listening for USB after an unused key press. Partial requests expire, and the settings screen shows the same version as startup.
- The browser checks the running firmware version after installing Read My Car. If the check times out, confirm the version on the screen.
- Starting with v1.1.0, the web flasher can enter PC mode from Home. LEFT still works for manual entry.
- CAN runs first on a fresh diagnostic search. Legacy protocols remain available.
- Read Codes and Live Data are the first two diagnostic actions. Erase Codes moves to the second page.
- Unit choices show mph and °F or km/h and °C. Some extra sensors use fixed units shown beside each reading.
- Live data includes DEF temperature and concentration where the vehicle reports them.
- Updated startup and home screens identify the installed build.

This installer updates the application only. It retains the existing languages, fault library and saved data. The separate experimental Dutch text and expanded fault library are not included. Available readings depend on the vehicle.

## On the display

| Startup | Home | Diagnostics |
| :---: | :---: | :---: |
| ![Read My Car startup](docs/startup.png) | ![Menu and setup shortcuts](docs/home.png) | ![English diagnostic menu](docs/menu2-1.png) |

LCD previews rendered from the firmware at 128 × 64 pixels and enlarged for readability.

## Vehicle compatibility

The application has passed USB installation and simulated diagnostic tests on the M45PE16 build. Vehicle coverage is still unverified. A successful USB update confirms the installation only.

[See what was tested](FIRMWARE.md#validation-coverage) or [report a vehicle result](https://github.com/ViezeVingertjes/ms509/issues/new?template=vehicle.yml). Successful scans and connection failures are both useful.

## Connection diagnostics

The browser handles PC mode and adapter reconnection. The installer reuses a single previously authorized adapter and port. Disconnect other FTDI devices first.

Open **Connection log** and click **Download log** before closing the tab. The log includes elapsed times, port events, reply lengths, retry counts and acknowledged blocks. It excludes device serial numbers and raw traffic. Review the file before sharing it.

| Log entry | Meaning |
| --- | --- |
| Automatic PC mode confirmed | The scanner acknowledged the request to leave Home. |
| Reconnect: replacement port | Chrome replaced the old serial port during USB reset. The flasher found the new one. |
| Serial port open | The browser has access to the adapter. This does not establish a bootloader connection. |
| Handshake requests with reply length 0 | No reply reached the browser. No firmware blocks were sent. |
| Download signature confirmed | An update session has started. Keep USB connected. |

## Recovery

**No reply from scanner?** Save the log. If the scanner still shows PC mode, see the [desktop recovery guide](FIRMWARE.md#linux-desktop). If the screen is blank, follow the recovery instructions below.

**No port listed?** Try a data-capable USB cable, close other serial apps and check that the FTDI adapter appears in your operating system. Use a desktop browser with Web Serial support.

**Transfer stopped?** Keep USB connected until the scanner stops responding. Unplug USB. Hold LEFT while plugging USB back in. When PC mode appears, choose **Restore original firmware** and retry on a stable connection. If PC mode is unavailable, stop. The browser cannot repair a damaged bootloader.

**Reporting a problem?** [Open an issue](https://github.com/ViezeVingertjes/ms509/issues) with chip marking, firmware version, browser, operating system and the last confirmed block. Remove VINs, device serials and personal data.

## Firmware source

[Build the M45PE16 firmware](firmware/) from the included stock application and the Read My Car changes. The build runs offline. See the [firmware reference](FIRMWARE.md) for the memory layout, update protocol and test coverage.

Independent community project.
