"""MS509 M45PE16 desktop updater for Linux. Requires pyserial."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import time

from firmware.manifest import load

ROOT = Path(__file__).resolve().parent
LAB = ROOT / "firmware" / "out" / "lab"
MANIFEST = load()
IMAGES = {entry["id"]: entry for entry in MANIFEST["images"]}
DEFAULT = next(entry["id"] for entry in IMAGES.values() if entry["default"])


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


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


def transfer(port, blocks, progress=lambda count: None):
    def send(data):
        require(port.write(data)==len(data), "short write")
        port.flush()
    port.reset_input_buffer()
    for attempt in range(5):
        for _ in range(10):
            send(b'\x55\xaaAutel')
            time.sleep(.06)
            if port.in_waiting:
                break
        time.sleep(.1)
        reply=port.read(10)
        if reply.startswith((b'\x55\xaaDown',b'STDown')):
            print("Download response confirmed",flush=True)
            break
        if reply:
            raise RuntimeError("Unexpected download response")
    else:
        raise RuntimeError("No download response, no data frames sent")
    time.sleep(.5)
    port.reset_input_buffer()
    for i,block in enumerate(blocks):
        for retry in range(5):
            port.reset_input_buffer()
            send(block)
            time.sleep(.04)
            ack=port.read(5)
            if ack==b'\x55\xaaDON':
                break
            print("Retry block",i+1,flush=True)
            time.sleep(.15)
        else:
            raise RuntimeError(f"Stopped at block {i+1}")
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
        send(b'\x55\xaaEND')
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    versions = parser.add_mutually_exclusive_group()
    versions.add_argument("--version", choices=list(IMAGES), help=f"select firmware (default {DEFAULT})")
    versions.add_argument("--lab-image", type=Path, help="local lab build listed in LAB.json")
    versions.add_argument("--stock", action="store_true", help="restore the original application")
    parser.add_argument("--check", action="store_true", help="verify files without opening USB")
    parser.add_argument("--browser", action="store_true", help="open a local browser window")
    args = parser.parse_args()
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
    print("Selected", port, "FTDI USB adapter. USB cannot verify the scanner model.")
    print("MS509 M45PE16 only. Disconnect from the car. Hold LEFT on USB power-up.")
    print("The update can erase the scanner. Keep USB connected until restart.")
    word = "LAB" if args.lab_image else "FLASH"
    if input(f"If the scanner is in PC mode on USB only, type {word} to install: ") != word:
        return
    install(root, port, blocks)


def install(root, port, blocks, progress=lambda count: None):
    import serial
    require(adapter() == (root, port), "USB connection changed")
    bus, dev = [int((root / k).read_text()) for k in ("busnum", "devnum")]
    with open(f"/dev/bus/usb/{bus:03d}/{dev:03d}", "rb+", buffering=0) as usb:
        fcntl.ioctl(usb, 0x5514, 0)
    for _ in range(200):
        if os.access(port, os.R_OK | os.W_OK):
            break
        time.sleep(.005)
    require(adapter() == (root, port), "USB port changed")
    with serial.Serial(str(port), 57600, timeout=.45, write_timeout=2, exclusive=True) as link:
        transfer(link, blocks, progress)
    print("Wait for the scanner to restart and check its menu.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ImportError) as error:
        raise SystemExit(str(error))
