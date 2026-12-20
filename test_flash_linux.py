"""Offline desktop updater tests. Never open hardware."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import flash_linux as flash


class ImageTests(unittest.TestCase):
    def test_published_images(self):
        for image in flash.IMAGES.values():
            with self.subTest(id=image["id"]):
                blocks = flash.prepare(image)
                self.assertEqual(len(blocks), 954)
                for index, block in enumerate(blocks):
                    self.assertEqual(block[:4], b"\x55\xaa" + (64 * index).to_bytes(2, "big"))
                    self.assertEqual(block[-1], sum(block[:-1]) & 255)

    def test_lab_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(flash, "LAB", Path(tmp)):
            image = Path(tmp) / "probe.bin"
            data = bytes(61056)
            image.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            (Path(tmp) / "LAB.json").write_text(json.dumps({image.name: digest}))
            with patch("sys.argv", ["flash_linux.py", "--lab-image", str(image), "--check"]), \
                 patch.object(flash, "adapter", side_effect=AssertionError):
                flash.main()
            other = image.with_name("unlisted.bin")
            other.write_bytes(data)
            with self.assertRaises(RuntimeError):
                flash.lab_image(other)
            image.write_bytes(data[:-1] + b"\x01")
            with self.assertRaises(RuntimeError):
                flash.prepare(flash.lab_image(image))

    def test_lab_requires_lab_confirmation(self):
        with patch("sys.argv", ["flash_linux.py", "--lab-image", "example.bin"]), \
             patch.object(flash, "lab_image", return_value={"file":"example.bin"}), \
             patch.object(flash, "prepare", return_value=[]), \
             patch.object(flash, "adapter", return_value=("fake", "fake")), \
             patch("builtins.input", return_value="FLASH"), \
             patch.object(flash, "install") as install:
            flash.main()
            install.assert_not_called()


if __name__ == "__main__":
    unittest.main()
