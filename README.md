<div align="center">

<img src="docs/banner.svg" width="100%" alt="Read My Car for Autel MaxiScan MS509 firmware and USB flasher">

# Read My Car for Autel MaxiScan MS509

Community firmware for the **M45PE16** version of the MS509 OBD-II scanner.

**[Open the USB flasher](https://viezevingertjes.github.io/ms509/)** | [Downloads](https://github.com/ViezeVingertjes/ms509/releases/tag/v1.0.0) | [Check compatibility](#check-your-scanner) | [Firmware reference](FIRMWARE.md)

</div>

Install Read My Car v1.0.0 or restore the original application with a USB cable and desktop Chrome or Edge. Both images are included. No MaxiLink, programmer or command line is required.

> [!WARNING]
> **Experimental.** A failed transfer can leave the scanner unusable. Only proceed if you accept that risk.

## Check your scanner

| Device | Support |
| --- | --- |
| MaxiScan MS509 with **M45PE16** external flash and FT232R USB | Read My Car and original application |
| AT45DB161, another model, or unknown memory chip | **Stop. Do not flash.** |

Check the marking on the small eight-pin memory chip at **U12** with all cables disconnected. If you cannot confirm the part, skip the update. The front label and USB port name cannot distinguish hardware revisions. The flasher cannot read U12 over USB before the potentially destructive update handshake.

## Install in three steps

1. **Enter PC mode.** Disconnect from the car. Hold **LEFT** while plugging USB into the computer. Release when the PC connection screen appears. In Dutch it reads *Verbinden met pc...*
2. **Choose Read My Car** in the [web flasher](https://viezevingertjes.github.io/ms509/). Close serial tools, confirm compatibility and PC mode and choose the FTDI port for your scanner. The update begins immediately after port selection.
3. **Wait for restart.** Keep USB connected, the tab visible and the computer awake. A blank screen during transfer can be normal. Look for **Read My Car** and version **v1.0.0**, then check ENTER for Menu and ESC for Setup.

## What changes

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

## Linux desktop

If Chrome opens the port but the scanner stays on the PC screen, use the [project ZIP](https://github.com/ViezeVingertjes/ms509/archive/refs/heads/main.zip). Extract it and open a terminal in the extracted folder. On Linux we verified Chrome can reopen the serial port after USB reset. Direct browser flashing is still experimental. The Linux tool uses the USB reset and serial transfer sequence used on the test scanner.

1. Close the browser flasher and other serial apps. Disconnect other FTDI adapters. Confirm the scanner is an MS509 M45PE16 in PC mode on USB only.
2. Install Python 3 and pyserial. On Debian or Ubuntu the package is `python3-serial`. Your account needs access to both the USB device and the serial port.
3. Run `python3 flash_linux.py --check` to verify the image without opening USB.
4. Run `python3 flash_linux.py --browser`. A private page opens on your computer. Choose the image and confirm PC mode. Clicking Install starts the transfer. There is no browser port picker. Leave the terminal open through the restart. The link accepts one installation and expires after ten minutes of inactivity.

For terminal-only installation, run `python3 flash_linux.py` to install Read My Car or `python3 flash_linux.py --stock` to restore the original application. Check the image name and port before typing `FLASH`. Leave USB connected until the scanner restarts.

## Connection diagnostics

Use **Test serial connection** on the USB flasher to check the port without sending any data. This does not start an update. To test a USB reset, disconnect other FTDI adapters, click **Choose adapter for USB reset**, then run the test. The reset selection stays active for tests and installs in this tab until you reload or change it. Use the same scanner in both pickers.

Open **Connection log** and click **Download log** before closing the tab. The log includes elapsed times, port events, reply lengths, retry counts and acknowledged blocks. It excludes device serial numbers and raw traffic. Review the file before sharing it.

| Log entry | Meaning |
| --- | --- |
| Replacement port confirmed | Chrome replaced the old serial port during USB reset. The flasher found the new one. |
| Serial port open | The browser has access to the adapter. This does not establish a bootloader connection. |
| Handshake requests with reply length 0 | No reply reached the browser. No firmware blocks were sent. |
| Download signature confirmed | An update session has started. Keep USB connected. |

## Recovery

**No reply from scanner?** Save the log. If the scanner still shows PC mode, use the Linux desktop instructions above. If the screen is blank, follow the recovery instructions below.

**No port listed?** Try a data-capable USB cable, close other serial apps and check that the FTDI adapter appears in your operating system. Use a desktop browser with Web Serial support.

**Transfer stopped?** Wait until the flasher reports it has stopped. Re-enter PC mode with LEFT, choose **Restore original firmware** and retry on a stable connection. If PC mode is unavailable, stop. The browser cannot repair a damaged bootloader.

**Reporting a problem?** [Open an issue](https://github.com/ViezeVingertjes/ms509/issues) with chip marking, firmware version, browser, operating system and the last confirmed block. Remove VINs, device serials and personal data.

Independent community project. See also [Read My Car](https://github.com/ViezeVingertjes/read-my-car).
