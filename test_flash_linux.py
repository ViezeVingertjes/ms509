"""Offline desktop updater tests. Never open hardware."""
from contextlib import redirect_stdout
import hashlib
import io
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


CASES = json.loads((flash.ROOT / "test" / "protocol-cases.json").read_text())


class FakeSerial:
    """Virtual time in seconds. 'any' adds a chunk relative to the same write."""

    def __init__(self, steps, complete=False):
        self.steps = list(steps)
        self.complete = complete
        self.writes = []
        self.pending = []
        self.buffer = bytearray()
        self.now = 0
        self.timeout = .45

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        while self.pending and self.pending[0][0] <= self.now:
            self.buffer.extend(self.pending.pop(0)[1])

    @property
    def in_waiting(self):
        return len(self.buffer)

    def reset_input_buffer(self):
        self.buffer.clear()

    def flush(self):
        pass

    def read(self, n):
        end = self.now + self.timeout
        while len(self.buffer) < n and self.pending and self.pending[0][0] <= end:
            self.sleep(self.pending[0][0] - self.now)
        if len(self.buffer) < n:
            self.sleep(end - self.now)
        data = bytes(self.buffer[:n])
        del self.buffer[:n]
        return data

    def write(self, data):
        self.writes.append(data)
        host = "frame" if len(data) == 69 else data.hex()
        if self.steps:
            expected = self.steps[0]["host"]
            if host != expected:
                raise AssertionError(f"Expected {expected}, got {host}")
            while True:
                step = self.steps.pop(0)
                delay = step["delay_ms"] / 1000
                self.pending.append((self.now + delay, bytes.fromhex(step["device"])))
                if not self.steps or self.steps[0]["host"] != "any":
                    break
            self.pending.sort(key=lambda pair: pair[0])
            self.sleep(0)
        elif self.complete and host == "frame":
            self.buffer.extend(b"\x55\xaaDON")
        return len(data)


class ProtocolTests(unittest.TestCase):
    def test_transfer(self):
        for case in CASES:
            if "phase" in case:
                continue
            with self.subTest(case=case["name"]), redirect_stdout(io.StringIO()) as output:
                success = case["expect"] == "ok"
                port = FakeSerial(case["steps"], complete=success)
                blocks = flash.prepare(flash.IMAGES[case["image"]])
                with patch.object(flash, "time", port):
                    if success:
                        flash.transfer(port, blocks)
                    else:
                        with self.assertRaisesRegex(RuntimeError, case["expect"].removeprefix("error:")):
                            flash.transfer(port, blocks)
                self.assertFalse(port.steps)
                for line in case["log"]:
                    self.assertIn(line, output.getvalue())
                self.assertEqual(port.writes.count(b"\x55\xaaEND"), 3 if success else 0)
                frames = [data for data in port.writes if len(data) == 69]
                if success:
                    self.assertEqual(list(dict.fromkeys(frames)), blocks)
                    self.assertEqual(len(frames), len(blocks) + case.get("retries", 0))
                else:
                    self.assertEqual(frames, [blocks[0]] * sum(s["host"] == "frame" for s in case["steps"]))


if __name__ == "__main__":
    unittest.main()
