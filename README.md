<div align="center">

<img src="docs/banner.svg" width="100%" alt="Read My Car for Autel MaxiScan MS509 firmware and USB flasher">

# Read My Car for Autel MaxiScan MS509

Community firmware for the **M45PE16** version of the MS509 OBD-II scanner. Diagnostics run entirely on the scanner. No phone, browser or internet connection is needed in the car.

**[Open the USB flasher](https://viezevingertjes.github.io/ms509/)** | [Downloads](https://github.com/ViezeVingertjes/ms509/releases/tag/v1.7.0) | [Check compatibility](#check-your-scanner) | [Firmware reference](FIRMWARE.md)

</div>

Install Read My Car v1.7.0 or restore the original application with a USB cable and desktop Chrome or Edge. Both images are included. No MaxiLink, programmer or command line is required.

> [!WARNING]
> **Experimental.** A failed transfer can leave the scanner unusable. Only proceed if you accept that risk.

## Check your scanner

| Device | Support |
| --- | --- |
| MaxiScan MS509 with **M45PE16** external flash and FT232R USB | Read My Car and original application |
| AT45DB161, another model, or unknown memory chip | **Stop. Do not flash.** |

Check the marking on the small eight-pin memory chip at **U12** with all cables disconnected. If you cannot confirm the part, skip the update. The front label and USB port name cannot distinguish hardware revisions. The flasher cannot read U12 over USB before the potentially destructive update handshake.

## Install in three steps

1. **Connect by USB only.** Disconnect from the car. On Read My Car v1.1.0 or later, leave the scanner at Home. On stock firmware or v1.0.0, hold **LEFT** while plugging in USB. Release when the PC screen appears.
2. **Install Read My Car.** Close serial tools and disconnect other FTDI adapters. Confirm compatibility in the [web flasher](https://viezevingertjes.github.io/ms509/) and click **Install Read My Car**. Choose the same scanner in each browser prompt. Your browser may ask for both USB and serial access. If asked, click the same button again.
3. **Wait for restart.** Keep USB connected, the tab visible and the computer awake. A blank screen during transfer can be normal. Look for **Read My Car** and version **v1.7.0**, then check ENTER for Menu and ESC for Setup.

## What changes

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
| Replacement port confirmed | Chrome replaced the old serial port during USB reset. The flasher found the new one. |
| Serial port open | The browser has access to the adapter. This does not establish a bootloader connection. |
| Handshake requests with reply length 0 | No reply reached the browser. No firmware blocks were sent. |
| Download signature confirmed | An update session has started. Keep USB connected. |

## Recovery

**No reply from scanner?** Save the log. If the scanner still shows PC mode, see the [desktop recovery guide](FIRMWARE.md#linux-desktop). If the screen is blank, follow the recovery instructions below.

**No port listed?** Try a data-capable USB cable, close other serial apps and check that the FTDI adapter appears in your operating system. Use a desktop browser with Web Serial support.

**Transfer stopped?** Wait until the flasher reports it has stopped. Re-enter PC mode with LEFT, choose **Restore original firmware** and retry on a stable connection. If PC mode is unavailable, stop. The browser cannot repair a damaged bootloader.

**Reporting a problem?** [Open an issue](https://github.com/ViezeVingertjes/ms509/issues) with chip marking, firmware version, browser, operating system and the last confirmed block. Remove VINs, device serials and personal data.

## Firmware source

[Build the M45PE16 firmware](firmware/) from the included stock application and the Read My Car changes. The build runs offline. See the [firmware reference](FIRMWARE.md) for the memory layout, update protocol and test coverage.

Independent community project. See also [Read My Car](https://github.com/ViezeVingertjes/read-my-car).
