"""Build the offline, lab-only XRAM probe against the pinned 1.9.0 image."""

import argparse
from hashlib import sha256
import json

from build import BODY, DOCS, ROOT, assemble_source, require, transform
import manifest

OUT = ROOT / "out" / "lab"


def build_xram():
    entry = manifest.image("1.9.0")
    base = (DOCS / entry["file"]).read_bytes()
    require(sha256(base).hexdigest() == entry["sha256"], "Unexpected lab base")
    app = bytearray(transform(base[:BODY]))
    require(app[0x2CE6] == 0x9F, "Unexpected build ID")
    require(app[0xE093:0xE096] == bytes.fromhex("023920"), "Export dispatch")
    app[0x2CE6] = 0xAE
    patch = assemble_source((ROOT / "lab" / "xram_probe.asm").read_text())
    for address, value in patch.items():
        require(0x3920 <= address < 0x395B or 0x1E0A <= address < 0x1FD9,
                f"Outside slot export at {address:#x}")
        app[address] = value
    return transform(app, True) + base[BODY:]


def build_stub():
    from recovery import STUB_RANGES
    entry = manifest.image("1.9.0")
    base = (DOCS / entry["file"]).read_bytes()
    require(sha256(base).hexdigest() == entry["sha256"], "Unexpected lab base")
    app = bytearray(transform(base[:BODY]))
    source = (ROOT / "revisions/200.asm").read_text().split("; End of recovery stub")[0]
    patch = assemble_source(source)
    for i, value in patch.items():
        require(any(lo <= i < hi for lo, hi in STUB_RANGES), "Stub exceeds allocation")
        app[i] = value
    app[0x2CE6] = 0xAF
    return transform(app, True) + base[BODY:]


def write_xram(directory=OUT):
    return write_lab(directory, "xram-probe.bin", build_xram())


def write_lab(directory, filename, data):
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / filename
    target.write_bytes(data)
    checksums = {
        file.name: sha256(file.read_bytes()).hexdigest()
        for file in (directory / "xram-probe.bin", directory / "stub.bin")
        if file.is_file() and not file.is_symlink() and file.read_bytes() == (
            build_xram() if file.name == "xram-probe.bin" else build_stub()
        )
    }
    (directory / "LAB.json").write_text(json.dumps(checksums, indent=2) + "\n")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", choices=["xram", "stub"])
    args = parser.parse_args()
    print(write_xram() if args.image == "xram" else write_lab(OUT, "stub.bin", build_stub()))
