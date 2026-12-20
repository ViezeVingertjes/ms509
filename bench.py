"""Owner-run Linux bench checks for an MS509 already running the v2 candidate."""
import argparse
from contextlib import redirect_stdout
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

import flash_linux as flash
from flash_linux import FlashError, require

V2 = flash.IMAGES["2.0.0"]
STOCK = flash.IMAGES["stock"]
OUT = flash.ROOT / "firmware/out/bench" / V2["sha256"][:12]
UNCERTAIN = ("An earlier install may have started. No automatic retry. "
             "Keep USB connected until the scanner stops responding. Review the log before recovery.")


def confirm(message, word="YES"):
    require(input(f"{message}\nType {word} to continue, or press Return to stop: ").strip() == word,
            "Stopped by owner.")


def observe(message):
    answer = input(message + " [y = pass, n = fail, s = unavailable] ").strip().lower()
    require(answer in ("y", "s"), "Observation failed or cancelled. Stop and review.")
    return "owner confirmed" if answer == "y" else None


class Record:
    """Only completed stages resume. A pending write always needs review."""
    def __init__(self, path):
        self.file = path / "results.json"
        self.data = {"candidate": V2["sha256"], "stock": STOCK["sha256"], "passed": {}, "pending": []}
        if self.file.exists():
            saved = json.loads(self.file.read_text())
            require(all(saved[k] == self.data[k] for k in ("candidate","stock")), "Image set changed.")
            self.data = saved

    def save(self):
        tmp = self.file.with_suffix(".tmp")
        with tmp.open("w") as stream:
            json.dump(self.data, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(self.file)

    def programming(self):
        require(not self.data.get("write_in_progress"), UNCERTAIN)
        self.data["write_in_progress"] = self.current
        self.save()

    def step(self, name, action):
        require(not self.data.get("write_in_progress"), UNCERTAIN)
        if name in self.data["passed"]:
            return
        self.current = name
        print(f"\n--- {name} ---", flush=True)
        if name not in self.data["pending"]:
            self.data["pending"].append(name)
        self.save()
        result = action()
        if result is None:
            print("Pending. This check will be offered again next time.")
            return
        self.data["passed"][name] = result
        self.data["pending"].remove(name)
        self.data.pop("write_in_progress", None)
        self.save()
        print("PASS", name, result, flush=True)


class Scanner:
    def __init__(self):
        self.root, _ = flash.adapter()
        self.id = flash.identity(self.root)

    def connection(self):
        root, port = flash.adapter()
        check = flash.bind_adapter(root, port)
        require(root == self.root and (self.id[0] == "connection" or flash.identity(root) == self.id),
                "Different adapter or USB socket. Stop and check the connection.")
        return root, port, check


def verify(connection, record=None):
    _, port, check = connection
    result = flash.verify_restart(port, V2, check=check)
    # Only the initial check may offer migration. Never treat a previous
    # candidate as a successful verification or reuse its bench passes.
    previous = result["sum"]
    stage = "Display update"
    if (record is not None and not record.data["passed"] and
            V2["status"] == "test" and V2["sum"] == 0xF485 and
            result["build"] == V2["build"] and previous in (0xF5A3, 0x7DDF)):
        def upgrade():
            print(f"Updating {previous:04X} to F485 for centered startup text and menu spacing.")
            confirm("Install the display fixes now? Press ENTER on the scanner within 15 seconds when prompted.", "FLASH")
            return program(connection, V2, False, record.programming)

        record.step(stage, upgrade)
        return "Display update verified. Starting checks on the corrected candidate."
    require(result["verified"] is True, "Could not verify the v2 checksum. Leave the scanner at Home.")
    return f"Build {result['build']:02X}, checksum {result['sum']:04X}"


def decline(link, timeout):
    """No call to install, USB reset or program handshake in this path."""
    require(flash.identify(link, strict=True) == V2["build"], "Expected v2 at Home.")
    start = None

    def prompt():
        nonlocal start
        start = time.monotonic()
        print("Do not press any key. Timing the prompt." if timeout else "Press ESC on the scanner now.", flush=True)

    result = flash.enter_pc_mode(link, prompt, require_prompt=True)
    require(result == "declined" and start is not None, "Missing prompt or unexpected PC entry. No handshake sent.")
    seconds = time.monotonic() - start
    print(f"Scanner declined after {seconds:.2f} s")
    require(28 <= seconds <= 32 if timeout else seconds < 28, "Unexpected decline time. Check the scanner timer.")
    time.sleep(1)
    require(flash.identify(link, strict=True) == V2["build"], "Scanner did not return to Home.")
    return round(seconds, 3)


def prompt_test(scanner, timeout):
    print("Next, do not touch the scanner for 30 seconds." if timeout else
          "Next, press ESC when USB update appears. Do not press ENTER.", flush=True)
    _, port, check = scanner.connection()
    with flash.open_link(port) as link:
        check()
        seconds = decline(link, timeout)
    return {"declined_seconds": seconds, "home": True}


def program(connection, target, manual, mark):
    root, port, check = connection

    def manual_only():
        require(manual, "No Home reply. Automatic entry cancelled.")
        return input("If U12 is M45PE16 and PC mode is on screen now, type YES: ").strip() == "YES"

    previous = None

    def status(**event):
        nonlocal previous
        if event.get("build") is not None:
            require(not manual and event["build"] == V2["build"], "Unexpected Home reply. No install started.")
        if event.get("phase") == "transfer":
            check()
            mark()
            # A terminal Ctrl+C must not interrupt the updater after erase.
            previous = signal.signal(signal.SIGINT, signal.SIG_IGN)

    try:
        result = flash.install(root, port, flash.prepare(target), target, check=check,
                               confirm=manual_only, status=status)
    finally:
        if previous is not None:
            signal.signal(signal.SIGINT, previous)
    if target is STOCK:
        confirm("Wait for restart. Did the original Autel firmware boot normally?")
        return "954 blocks, stock boot confirmed"
    require(result["verified"] is True, "Automatic verification failed. Check the log before continuing.")
    return f"954 blocks, build {result['build']:02X}, checksum {result['sum']:04X}"


def install(scanner, record, target, manual):
    if manual:
        print("Unplug USB, hold LEFT and reconnect to the SAME socket. Release LEFT at the PC screen.")
        confirm(f"Ready to write {target['label']} from PC mode?", "FLASH")
    else:
        connection = scanner.connection()
        print(verify(connection))
        confirm("Reinstall v2.0.0 from Home using the Linux flasher?", "FLASH")
        return program(connection, target, False, record.programming)
    return program(scanner.connection(), target, True, record.programming)


def parse_export(data):
    # Use the same parser and CSV conversion as the Reports page, in memory.
    script = """
import {parse,csv,findSlotStart} from './docs/report-format.mjs'
import {readFileSync} from 'node:fs'
const bytes=readFileSync(0), result=parse(bytes)
if(!result.complete || result.count!==3 || !csv(result.rows).startsWith('"Report"'))process.exit(1)
const populated=[],empty=[]
let from=0
for(const slot of [1,2,3]){
 const start=findSlotStart(bytes,from), end=bytes.indexOf(Buffer.from([7,7]),from)
 if(start<from||end<start||bytes[start+2]!==48+slot)process.exit(1)
 const rows=result.rows.filter(row=>row.slot===slot)
 if(!rows.length||rows.some(row=>row.report!==slot))process.exit(1)
 const fields=rows.filter(row=>Number.isInteger(row.descriptor))
 if(fields.length){
  if(fields.some(r=>r.descriptor>=192||!r.frame||!r.value))process.exit(1)
  populated.push(slot)
 }else if(rows.length===1 && rows[0].name==='Message') empty.push(slot)
 else process.exit(1)
 from=end+2
}
if(from!==bytes.length)process.exit(1)
console.log(JSON.stringify({populated,empty,rows:result.rows.length,frames:result.groups.length}))
"""
    result = subprocess.run(["node", "--input-type=module", "-e", script], cwd=flash.ROOT,
                            input=data, capture_output=True, timeout=10)
    require(result.returncode == 0, "Invalid or incomplete three-slot export.")
    return json.loads(result.stdout)


def export(scanner):
    answer = input("Ready to export all slots? Return to start listening, s to leave pending: ").strip()
    if answer == "s":
        return None
    require(not answer, "Cancelled.")
    _, port, check = scanner.connection()
    data = bytearray()
    with flash.open_link(port) as link:
        check()
        link.reset_input_buffer()
        print("Listening. On the scanner choose Main Menu → Export slots.", flush=True)
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            chunk = link.read(4096)
            if chunk:
                data.extend(chunk)
                require(len(data) <= 1048576, "Export exceeded 1 MiB.")
                if data.count(b"\x07\x07") >= 3:
                    break
        check()
    summary = parse_export(data)
    print("Recording summary", summary)
    if not summary["populated"] or not summary["empty"]:
        print("Need both a populated and an empty slot for the full check. No recordings were changed.")
        return None
    from bench_browser import preview
    return summary if preview(data) else None


class Log:
    def __init__(self, stream):
        self.stream = stream

    def write(self, text):
        sys.__stdout__.write(text)
        self.stream.write(text)
        self.flush()
        return len(text)

    def flush(self):
        self.stream.flush()
        sys.__stdout__.flush()


def run(record):
    from bench_browser import browser_test
    require(not record.data.get("write_in_progress"), UNCERTAIN)
    print("MS509 M45PE16 only. Disconnect the car. Close serial apps and other FTDI devices.")
    print("Full run: three v2 installs and one stock restore, plus a display update from F5A3 or 7DDF. Each write needs approval.")
    print("Keep USB connected during writes. Interrupting a write can disable the scanner.")
    confirm("Have you checked U12, completed the RAM and stub checks and connected only the scanner?", "M45PE16")
    scanner = Scanner()
    step = record.step
    if "LEFT stock restore" in record.data["passed"] and "PC reinstall" not in record.data["passed"]:
        print("Resuming with stock firmware. Restore the candidate before testing Home.")
        step("PC reinstall", lambda: install(scanner, record, V2, True))
    else:
        print("Checking v2 at Home…", flush=True)
        print(verify(scanner.connection(), record))
    step("Version screens", lambda: observe("Do startup, Home and Tool Information show 2.0.0? Is the startup version centered? Return to Home before answering."))
    step("Menu spacing", lambda: observe("Is there a clear gap before 8/8 in the menu? Return to Home before answering."))
    step("Linux ESC", lambda: prompt_test(scanner, False))
    step("Linux timeout", lambda: prompt_test(scanner, True))
    step("Browser", lambda: browser_test(record))
    step("Linux ENTER", lambda: install(scanner, record, V2, False))
    step("LEFT stock restore", lambda: install(scanner, record, STOCK, True))
    step("PC reinstall", lambda: install(scanner, record, V2, True))
    step("Empty playback", lambda: observe("Check Playback Data. Does an empty slot show no data or --?"))
    step("Erased playback", lambda: observe("If a known erased slot exists, does it show no data or --? Do not erase a slot."))
    step("Export", lambda: export(scanner))
    print("Pending:", ", ".join(record.data["pending"]) or "none in this run")
    print("Owner review still required, including reconnect results. No publication actions.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="offline checks only")
    args = parser.parse_args()
    for image in (V2, STOCK):
        flash.prepare(image)
    require(V2["confirm"] and V2["checksum"] and V2["build"] == 0xA0, "Unexpected candidate.")
    require(shutil.which("node"), "Node 22+ is required for Reports.")
    parse_export((flash.ROOT / "test/fixtures/export-populated.bin").read_bytes())
    print(f"Expected build A0, checksum {V2['sum']:04X}. Stock and candidate files verified.")
    if args.check:
        return
    import serial
    os.umask(0o077)
    OUT.mkdir(parents=True, exist_ok=True)
    print("Private results folder:", OUT)
    with (OUT / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        log = OUT / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".log")
        with log.open("x") as stream, redirect_stdout(Log(stream)):
            record = Record(OUT)
            try:
                run(record)
            except BaseException as exc:
                print("STOP", getattr(record, "current", "startup"),
                      str(exc) if isinstance(exc, FlashError) else type(exc).__name__)
                if record.data.get("write_in_progress"):
                    print(UNCERTAIN)
                raise


if __name__ == "__main__":
    try:
        main()
    except FlashError as exc:
        raise SystemExit(str(exc))
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("Stopped. Review the last stage before retrying.")
    except (OSError, ImportError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Bench stopped. Check pyserial, Node, USB access and the results folder.")
