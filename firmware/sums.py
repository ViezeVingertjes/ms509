"""Generate SHA256SUMS only after every manifest file has passed verification."""
from hashlib import sha256
from pathlib import Path

import manifest


def main():
    docs = manifest.PATH.parent
    lines = []
    for image in manifest.load()["images"]:
        name = image["file"]
        if Path(name).name != name or not name.endswith(".bin") or not name.isprintable():
            raise SystemExit(f"Invalid image filename {name!r}")
        digest = sha256((docs / name).read_bytes()).hexdigest()
        if digest != image["sha256"]:
            raise SystemExit(f"Checksum mismatch for {name}")
        lines.append(f"{digest}  {name}")
    if not lines:
        raise SystemExit("Empty image manifest")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
