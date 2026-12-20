"""MS509 M45PE16 desktop updater for Linux. Requires pyserial."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import time
from typing import Callable

from firmware.manifest import load

ROOT = Path(__file__).resolve().parent
LAB = ROOT / "firmware" / "out" / "lab"
MANIFEST = load()
IMAGES = {entry["id"]: entry for entry in MANIFEST["images"]}
DEFAULT = next(entry["id"] for entry in IMAGES.values() if entry["default"])


class FlashError(RuntimeError):
    """Only these messages are safe to display in the helper and terminal."""


def require(ok, message):
    if not ok:
        raise FlashError(message)


def lab_image(path: Path) -> dict:
    require(path.resolve().parent == LAB and not path.is_symlink(), "Use a local lab build")
    checksums = json.loads((LAB / "LAB.json").read_text())
    require(path.name in checksums, "Unknown lab image")
    return {"file": path.name, "sha256": checksums[path.name], "lab": True}


def prepare(image: dict) -> list[bytes]:
    filename, digest = image["file"], image["sha256"]
    directory = LAB if image.get("lab") else ROOT / "docs"
    data = (directory / filename).read_bytes()
    require(len(data) == 61056 and hashlib.sha256(data).hexdigest() == digest,
            "Firmware verification failed")
    blocks = []
    for address in range(0, len(data), 64):
        body = b"\x55\xaa" + address.to_bytes(2, "big") + data[address:address+64]
        blocks.append(body + bytes([sum(body) & 255]))
    return blocks


VERSIONS = {int(build): version for build, version in MANIFEST["legacyBuilds"].items()}
VERSIONS.update({i["build"]: i["version"] for i in IMAGES.values() if i["build"] is not None})


class Declined(FlashError):
    pass


class HandshakeError(FlashError):
    pass


def open_link(port):
    import serial
    return serial.Serial(str(port), 57600, timeout=.5, write_timeout=2, exclusive=True)


def send(link, data):
    require(link.write(data) == len(data), "Short serial write")
    link.flush()


def command(link, last):
    # Home polls between keypad scans. Pace each byte, including the leading NUL.
    for byte in b"\x00RMC-PC":
        require(not link.in_waiting, "Unexpected input before request completed.")
        send(link, bytes([byte]))
        time.sleep(.08)
    require(not link.in_waiting, "Unexpected input before request completed.")
    send(link, last)


def identify(link, *, strict=False) -> int | None:
    command(link, b"?")
    link.timeout = .44
    reply = link.read(2)
    if len(reply) == 1 and reply[0] >= 0x91 and (reply[0] in VERSIONS or reply[0] >= 0xA0):
        return reply[0]
    if strict and reply:
        raise FlashError("Unexpected identification reply. Nothing was erased.")
    return None


def enter_pc_mode(link, on_prompt: Callable[[], None], *, require_prompt=False) -> str:
    command(link, b"\n")
    prompted = False
    deadline = time.monotonic() + 35
    while (remaining := deadline - time.monotonic()) > 0:
        link.timeout = remaining
        reply = link.read(1)
        if not reply or time.monotonic() > deadline:
            break
        if reply == b"\x7b" and (prompted or not require_prompt):
            time.sleep(.75)
            require(not link.in_waiting, "Unexpected input before update. Nothing was erased.")
            return "entered"
        if reply == b"\x7c":
            return "declined"
        if reply == b"\x7a" and not prompted:
            prompted = True
            deadline = time.monotonic() + 35
            on_prompt()
        elif reply:
            print("Ignoring unexpected PC mode reply", flush=True)
    raise FlashError("No answer from the scanner. Nothing was erased.")


def verify_restart(port_path: Path, image: dict, *, check=None) -> dict:
    unknown = dict(build=None, sum=None, verified=None)
    if image.get("build") is None:
        return unknown
    if check is None:
        check = bind_adapter(adapter()[0], port_path)
    time.sleep(3.5)
    check()
    with open_link(port_path) as link:
        check()
        if image["checksum"]:
            for attempt in range(2):
                if attempt:
                    print("Scanner still silent. Retrying checksum.")
                    time.sleep(1.2)
                    check()
                command(link, b"#")
                link.timeout = 2.5
                reply = link.read(5)
                if reply:
                    require(len(reply) == 4 and reply[0] == reply[3], "Invalid checksum reply.")
                    checksum = int.from_bytes(reply[1:3], "big")
                    return dict(build=reply[0], sum=checksum,
                                verified=reply[0] == image["build"] and checksum == image["sum"])
            print("No checksum reply. Checking the build instead.")
        for attempt in range(3):
            if attempt:
                time.sleep(1.2)
            check()
            build = identify(link)
            if build is not None:
                # A matching build alone does not verify the installed bytes.
                return dict(build=build, sum=None, verified=None if build == image["build"] else False)
    return unknown


def transfer(port, blocks, progress=lambda count: None, *, on_start=lambda: None):
    port.reset_input_buffer()
    for attempt in range(5):
        for _ in range(10):
            send(port, b'\x55\xaaAutel')
            time.sleep(.06)
            if port.in_waiting:
                break
        time.sleep(.1)
        reply=port.read(10)
        if reply.startswith((b'\x55\xaaDown',b'STDown')):
            signature = "STDown" if reply.startswith(b"ST") else "Down"
            print(f"Download signature confirmed ({signature}, {len(reply)} bytes)", flush=True)
            on_start()
            break
        if reply:
            raise HandshakeError("Unexpected download response")
    else:
        raise HandshakeError("No download response, no data frames sent")
    time.sleep(.5)
    port.reset_input_buffer()
    for i,block in enumerate(blocks):
        for retry in range(5):
            port.reset_input_buffer()
            send(port, block)
            time.sleep(.04)
            ack=port.read(5)
            if ack==b'\x55\xaaDON':
                break
            print("Retry block",i+1,flush=True)
            time.sleep(.15)
        else:
            raise FlashError(f"Stopped at block {i+1}")
        # A retry can leave two indistinguishable acknowledgments in flight.
        if retry:
            time.sleep(.55)
        elif not port.in_waiting:
            # Some adapters deliver a sixth byte just after DON.
            time.sleep(.02)
        progress(i+1)
        if (i+1)%100==0 or i+1==len(blocks):
            print(i+1,"acknowledged",flush=True)
    for _ in range(3):
        send(port, b'\x55\xaaEND')
        time.sleep(.2)
    print("END sent three times")


def adapter():
    matches = []
    for tty in Path("/sys/class/tty").glob("ttyUSB*"):
        root = (tty / "device").resolve().parent.parent
        if not (root / "idVendor").is_file():
            continue
        if [(root / k).read_text().strip() for k in ("idVendor", "idProduct")] == ["0403", "6001"]:
            matches.append((root, Path("/dev") / tty.name))
    require(len(matches) == 1, "Connect only the MS509. Expected one FTDI 0403:6001 adapter.")
    return matches[0]


def identity(root):
    # A reset can replace the tty node. Keep the hardware identity local,
    # falling back to the USB connection number for an unnumbered adapter.
    serial_file = root / "serial"
    serial_id = serial_file.read_text().strip() if serial_file.is_file() else ""
    if serial_id:
        return ("adapter", serial_id)
    return ("connection", (root / "devnum").read_text())


def bind_adapter(root, port):
    selected = identity(root)

    def check():
        require(adapter() == (root, port) and identity(root) == selected, "USB connection changed.")

    check()
    return check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    versions = parser.add_mutually_exclusive_group()
    versions.add_argument("--version", choices=list(IMAGES), help=f"select firmware (default {DEFAULT})")
    versions.add_argument("--verify-installed", choices=[k for k,i in IMAGES.items() if i["checksum"]],
                          help="read the checksum at Home without entering PC mode")
    versions.add_argument("--lab-image", type=Path, help="local lab build listed in LAB.json")
    versions.add_argument("--stock", action="store_true", help="restore the original application")
    parser.add_argument("--check", action="store_true", help="verify files without opening USB")
    parser.add_argument("--browser", action="store_true", help="open a local browser window")
    args = parser.parse_args()
    if args.verify_installed:
        if args.browser or args.check:
            parser.error("Use --verify-installed by itself")
        image = IMAGES[args.verify_installed]
        prepare(image)
        root, port = adapter()
        result = verify_restart(port, image, check=bind_adapter(root, port))
        require(result["sum"] is not None, "No checksum reply. Leave the scanner at Home and retry.")
        print(f"Build {result['build']:02X}, checksum {result['sum']:04X}")
        require(result["verified"], f"Expected build {image['build']:02X}, checksum {image['sum']:04X}.")
        print(f"Verified: v{image['version']} installed")
        return
    if args.browser:
        require(not args.check and not args.lab_image and not args.stock and not args.version, "Use --browser by itself")
        from local_ui import launch
        launch()
        return
    if args.lab_image:
        print("LAB IMAGE, not for distribution")
        image = lab_image(args.lab_image)
    else:
        image = IMAGES["stock" if args.stock else args.version or DEFAULT]
    blocks = prepare(image)
    print(image["file"], "verified", len(blocks), "blocks")
    if args.check:
        return
    root, port = adapter()
    check = bind_adapter(root, port)
    print("Selected", port, "FTDI USB adapter. USB cannot verify the scanner model.")
    print("MS509 M45PE16 only. Disconnect from the car. Use Home or hold LEFT on USB power-up.")
    print("The update can erase the scanner. Keep USB connected until restart.")
    word = "LAB" if args.lab_image else "FLASH"
    if input(f"If the scanner is on USB only, type {word} to install: ") != word:
        return
    result = install(root, port, blocks, image, check=check)
    require(result["verified"] is not False, "Installation verification failed.")


def reset_adapter(root, port, check):
    check()
    original = port.stat().st_ino
    bus, dev = [int((root / k).read_text()) for k in ("busnum", "devnum")]
    with open(f"/dev/bus/usb/{bus:03d}/{dev:03d}", "rb+", buffering=0) as usb:
        check()
        fcntl.ioctl(usb, 0x5514, 0)
    for _ in range(200):
        try:
            if os.access(port, os.R_OK | os.W_OK) and port.stat().st_ino != original:
                check()
                require(port.stat().st_ino != original, "Expected a replacement port after USB reset.")
                print("Reconnect: replacement port")
                return
        except FileNotFoundError:
            pass  # The device node may disappear between access and stat.
        time.sleep(.005)
    raise FlashError("No replacement port after USB reset. Reconnect the scanner and retry.")


def confirm_manual():
    return input("No reply. The scanner may already be in PC mode (LEFT held), run stock firmware "
                 "or v1.0/v1.1, or not be an MS509. Type YES to continue only if you confirmed "
                 "the U12 chip. ") == "YES"


def install(root, port, blocks, image, progress=lambda count: None, *,
            status=lambda **event: None, confirm=confirm_manual, check=None):
    def prompt():
        print("Press ENTER on the scanner to start the update", flush=True)
        status(phase="prompt")

    if check is None:
        check = bind_adapter(root, port)
    check()
    status(phase="identify")
    with open_link(port) as link:
        check()
        build = identify(link, strict=True)
        if build is None:
            require(confirm(), "Confirmation cancelled or expired. Nothing was erased.")
            require(not link.in_waiting, "Unexpected input before update. Nothing was erased.")
        else:
            status(build=build)
            if build in VERSIONS:
                print(f"Read My Car v{VERSIONS[build]} running", flush=True)
            else:
                print("Scanner replied with an unknown build.", flush=True)
            require_prompt = any(i["build"] == build and i["confirm"] for i in IMAGES.values())
            if enter_pc_mode(link, prompt, require_prompt=require_prompt) == "declined":
                raise Declined("Declined on the scanner. Nothing was erased.")
    status(phase="transfer")
    check()
    reset_adapter(root, port, check)
    check()
    with open_link(port) as link:
        check()
        transfer(link, blocks, progress, on_start=lambda: status(programming=True))
    status(phase="verify", build=None)
    result = verify_restart(port, image, check=check)
    if result["verified"] is True:
        print(f"Verified: v{image['version']} installed")
    elif result["verified"] is False:
        print("Firmware mismatch. Reinstall or restore the original firmware.")
    elif image.get("checksum"):
        print("Checksum unavailable. Leave the scanner at Home and run")
        print(f"python3 flash_linux.py --verify-installed {image['version']}")
    elif result["build"] in VERSIONS:
        print(f"Read My Car v{VERSIONS[result['build']]} is running.")
    else:
        print("Wait for the scanner to restart and check its menu.")
    return result


if __name__ == "__main__":
    try:
        main()
    except FlashError as error:
        raise SystemExit(str(error))
    except ImportError:
        raise SystemExit("Install pyserial to use the Linux updater.")
    except (OSError, RuntimeError):
        raise SystemExit("Transfer stopped. Check the USB connection and firmware files.")
