"""Offline release checksum and publication checks."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ChecksumTests(unittest.TestCase):
    def test_sums(self):
        images = json.loads((ROOT / "docs" / "versions.json").read_text())["images"]
        expected = "".join(f"{i['sha256']}  {i['file']}\n" for i in images)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs = root / "docs"
            docs.mkdir()
            (root / "firmware").mkdir()
            for script in ("manifest.py", "sums.py"):
                shutil.copy(ROOT / "firmware" / script, root / "firmware")
            for name in ["versions.json", *(i["file"] for i in images)]:
                shutil.copy(ROOT / "docs" / name, docs)

            def generate():
                return subprocess.run([sys.executable, "firmware/sums.py"], cwd=root,
                                      text=True, capture_output=True)

            result = generate()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, expected)
            last = docs / images[-1]["file"]
            last.write_bytes(last.read_bytes() + b"!")
            result = generate()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(last.name, result.stderr)
            self.assertEqual(result.stdout, "", "Never emit a partial release list")


if __name__ == "__main__":
    unittest.main()
