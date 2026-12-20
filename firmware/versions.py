"""Build cumulative, application versions from the reproduced base."""

import argparse
import json
from build import decode, fletcher16
from hashlib import sha256
import subprocess
import sys
import manifest
import repack
from recovery import STUB_RANGES
from checks import check_overlay

from build import BODY, DOCS, NAME, ROOT, assemble_source, build, require, transform

REVISIONS = manifest.revisions()
VERSIONS = tuple(entry["id"] for entry in REVISIONS)
BASE_SHA = manifest.image("1.7.0")["sha256"]
OUT = ROOT / "out"


def images():
    stock = (DOCS / "Autel-MS509-M45PE16-Stock.bin").read_bytes()
    base_patch = set()
    base = build(stock, emitted=base_patch)
    decoded = transform(stock[:BODY])
    require(sha256(base).hexdigest() == BASE_SHA, "Unexpected base")
    original = transform(base[:BODY])
    for i, version in enumerate(VERSIONS):
        entry = REVISIONS[i]
        app = bytearray(original)
        used = set()
        for revision in VERSIONS[: i + 1]:
            path = ROOT / "revisions" / (revision.replace(".", "") + ".asm")
            source = f"batch={int(entry['batch'])}\n"
            if revision == "2.0.0":
                source += (ROOT / "xram.inc").read_text()
            patch = assemble_source(source + path.read_text())
            if revision == "2.0.0":
                packed = repack.mode06(app)
                require(not packed.keys() & patch.keys(), "Mode 06 collision")
                patch.update(packed)
            overlap = used.intersection(patch)
            if revision == "2.0.0":
                # These three spans deliberately replace the v1.9 tag logic.
                for lo, hi in EXPORT_REPLACEMENTS:
                    overlap.difference_update(range(lo, hi))
            require(not overlap, "Overlapping revision patches")
            allowed = REGIONS[revision]
            for address, value in patch.items():
                require(
                    any(lo <= address < hi for lo, hi in allowed),
                    f"{revision} exceeds allocation at {address:04x}",
                )
                app[address] = value
            used.update(patch)
        for addr in [0x2DBB, 0xEBAB, 0xEBB5]:
            require(app[addr : addr + 5] == b"1.7.0", "version")
            app[addr : addr + 5] = version.encode()
        require(app[0x2CE6] == 0x9C, "identification")
        app[0x2CE6] = entry["build"]
        date = app.index(b"2026-12-18", 0xC3BF, 0xC42F)
        app[date : date + 10] = entry["date"].encode("ascii")
        require(
            app[0x970C:0x9908] == original[0x970C:0x9908] and len(app) == BODY,
            "reserved area",
        )
        check_overlay(version, decoded, app, base_patch | used)
        yield version, transform(app, True) + base[BODY:]


# End-exclusive bounds. The former 20-glyph bitmap ends at 39d2.
EXPORT_REPLACEMENTS = [(0x3920, 0x395B), (0x3992, 0x3999), (0x39A7, 0x39D1)]
REGIONS = {
    "2.0.1": [(0x36BA, 0x36C6)],
    "2.0.0": [
        (0xE1C7, 0xE1C9), (0x7AD5, 0x7AF8),
        *STUB_RANGES, *repack.REGIONS, repack.FREE,
        *EXPORT_REPLACEMENTS, (0xE944, 0xE947),
        (0x298F, 0x2992), (0x2B12, 0x2B15), (0x2DF0, 0x2DF3), (0x2DFA, 0x2DFD),
        (0x2E10, 0x2E13), (0x2E22, 0x2E25), (0x2E2E, 0x2E31),
        (0x968, 0x96B), (0x2A79, 0x2A7C), (0x5128, 0x512B), (0xAC60, 0xAC63),
    ],
    "1.7.1": [
        (0x859, 0x85D),
        (0x2982, 0x2985),
        (0x2A70, 0x2A73),
        (0x2AAD, 0x2AB0),
        (0x37F2, 0x38D0),
        (0x7FC3, 0x7FC6),
        (0xBEF7, 0xBF0F),
        (0xDC61, 0xDCCE),
    ],
    "1.8.0": [
        (0x38D0, 0x3915),
        (0x4D4E, 0x4D54),
        (0x4D86, 0x4D8B),
        (0x7B5F, 0x7B6E),
        (0xE043, 0xE09B),
    ],
    "1.9.0": [
        (0x110F, 0x111D),
        (0x1E4A, 0x1E4D),
        (0x1E79, 0x1E7F),
        (0x1FB3, 0x1FB6),
        (0x3915, 0x39D2),
        (0xD584, 0xD587),
    ],
}


def write_images(update=False):
    OUT.mkdir(exist_ok=True)
    for version, data in images():
        path = OUT / manifest.image(version)["file"]
        path.write_bytes(data)
        digest = sha256(data).hexdigest()
        print(digest, path.name)
        if update and version == VERSIONS[-1]:
            document = manifest.load()
            entry = next(i for i in document["images"] if i["id"] == version)
            require(entry["status"] == "test", "Cannot overwrite a stable image")
            entry.update(sha256=digest, sum=fletcher16(decode(data)))
            (DOCS / entry["file"]).write_bytes(data)
            manifest.PATH.write_text(json.dumps(document, indent=2) + "\n")


def verify():
    require(__debug__, "Run verification with Python assertions enabled")

    def run(*args):
        print("+", *args, flush=True)
        subprocess.run([sys.executable, *args], cwd=ROOT.parent, check=True)

    run("firmware/build.py")
    run("firmware/test_build.py")
    write_images()
    run("firmware/test_versions.py")
    run("firmware/test_lab.py")
    run("firmware/test_home.py")
    run("firmware/test_battery.py")
    run("firmware/test_playback.py")
    run("firmware/test_export.py")
    run("-m", "unittest", "firmware/test_checks.py", "firmware/test_repo.py",
        "firmware/test_repack.py", "firmware/test_recovery.py",
        "firmware/test_csp.py", "firmware/test_sums.py")
    for entry in manifest.load()["images"]:
        if entry["version"] is not None:
            run("test_discovery.py", entry["version"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--write-manifest", action="store_true", help="refresh only the newest test image and its checksums")
    modes.add_argument("--verify", action="store_true", help="rebuild and run offline firmware tests")
    args = parser.parse_args()
    if args.verify:
        verify()
    else:
        write_images(args.write_manifest)
