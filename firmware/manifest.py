"""Shared metadata for the image builder and desktop installer."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PATH = ROOT.parent / "docs" / "versions.json"


def load() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


def image(id: str) -> dict:
    return next(entry for entry in load()["images"] if entry["id"] == id)


def revisions() -> list[dict]:
    return [
        entry for entry in reversed(load()["images"])
        if (ROOT / "revisions" / (entry["id"].replace(".", "") + ".asm")).is_file()
    ]
