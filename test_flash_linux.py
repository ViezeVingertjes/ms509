"""Offline desktop updater tests. Never open hardware."""
from contextlib import nullcontext, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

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
             patch.object(flash, "identity", return_value="fake"), \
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
        self.token = b""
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
        size = len(data)
        if len(data) == 1:
            self.token += data
            if len(self.token) < 8:
                return 1
            data, self.token = self.token, b""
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
        return size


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


    def test_scanner_queries(self):
        for case in CASES:
            if "phase" not in case:
                continue
            port = FakeSerial(case["steps"])
            with self.subTest(case=case["name"]), patch.object(flash, "time", port), \
                 patch.object(flash, "open_link", return_value=nullcontext(port)):
                if case["phase"] == "identify":
                    self.assertEqual(flash.identify(port), case["build"])
                    if not case["steps"][0]["device"]:
                        self.assertAlmostEqual(port.now, 1, delta=.1)
                elif case["phase"] == "entry":
                    prompt = Mock()
                    if case["expect"] == "error:No answer":
                        with self.assertRaisesRegex(RuntimeError, "No answer"):
                            flash.enter_pc_mode(port, prompt)
                        self.assertGreaterEqual(port.now, 35)
                        self.assertLess(port.now, 36)
                    else:
                        result = flash.enter_pc_mode(port, prompt)
                        self.assertEqual(result, "entered" if case["expect"] == "ok" else "declined")
                    self.assertEqual(prompt.call_count, case["prompts"])
                else:
                    self.assertEqual(case["phase"], "verify")
                    image = dict(flash.IMAGES[case["image"]], build=160, checksum=True, sum=4660)
                    result = flash.verify_restart(Path("fake"), image, check=lambda: None)
                    self.assertEqual(result["verified"], case["verified"])
                    self.assertEqual(result["build"], case["build"])
                    if result["verified"]:
                        self.assertEqual(result["sum"], 4660)
                self.assertFalse(port.steps)
                self.assertNotIn(b"\x55\xaaAutel", port.writes)

    def test_terminal_silent_preflight(self):
        for answer in ["NO", "YES"]:
            port = FakeSerial([])
            with self.subTest(answer=answer), patch.object(flash, "time", port), \
                 patch.object(flash, "open_link", return_value=nullcontext(port)), \
                 patch.object(flash, "identity", return_value="fake"), \
                 patch.object(flash, "adapter", return_value=("fake", "fake")), \
                 patch.object(flash, "reset_adapter") as reset, \
                 patch.object(flash, "transfer") as transfer, \
                 patch.object(flash, "verify_restart", return_value=dict(build=None, sum=None, verified=None)), \
                 patch("sys.argv", ["flash_linux.py"]), \
                 patch("builtins.input", side_effect=["FLASH", answer]) as ask:
                if answer == "YES":
                    flash.main()
                else:
                    with self.assertRaisesRegex(RuntimeError, "Nothing was erased"):
                        flash.main()
                self.assertIn("Type YES", ask.call_args.args[0])
                self.assertEqual(port.writes, [b"\x00RMC-PC?"])
                self.assertEqual(reset.called, answer == "YES")
                self.assertEqual(transfer.called, answer == "YES")

    def test_v2_requires_prompt_before_acceptance(self):
        port = FakeSerial([
            dict(host="00524d432d50433f", device="a0", delay_ms=0),
            dict(host="00524d432d50430a", device="7b", delay_ms=0)])
        with patch.object(flash, "time", port), \
             patch.object(flash, "open_link", return_value=nullcontext(port)), \
             patch.object(flash, "reset_adapter") as reset, \
             patch.object(flash, "transfer") as transfer:
            with self.assertRaisesRegex(RuntimeError, "No answer"):
                flash.install("fake", "fake", [], flash.IMAGES["stock"], check=lambda: None)
            reset.assert_not_called()
            transfer.assert_not_called()

    def test_declined_before_reset(self):
        port = FakeSerial([
            dict(host="00524d432d50433f", device="a0", delay_ms=0),
            dict(host="00524d432d50430a", device="7a7c", delay_ms=0)])
        phases = []
        with patch.object(flash, "time", port), \
             patch.object(flash, "open_link", return_value=nullcontext(port)), \
             patch.object(flash, "identity", return_value="fake"), \
             patch.object(flash, "adapter", return_value=("fake", "fake")), \
             patch.object(flash, "reset_adapter") as reset:
            with self.assertRaisesRegex(RuntimeError, "Declined on the scanner. Nothing was erased."):
                flash.install("fake", "fake", [], flash.IMAGES["1.9.0"],
                              status=lambda **event: phases.append(event.get("phase")))
            reset.assert_not_called()
            self.assertIn("prompt", phases)
            self.assertNotIn(b"\x55\xaaAutel", port.writes)


    def test_expired_prompt_or_duplicate_cannot_confirm(self):
        for duplicate in (True, False):
            steps = [dict(host="00524d432d50430a", device="7a", delay_ms=0)]
            if duplicate:
                steps.append(dict(host="any", device="7a", delay_ms=34900))
            steps.append(dict(host="any", device="7b", delay_ms=35100))
            link = FakeSerial(steps)
            if not duplicate:
                # A suspended process resumes late with ENTER already queued.
                read = link.read
                def delayed(n):
                    if not link.in_waiting:
                        link.sleep(35.2)
                    return read(n)
                link.read = delayed
            prompt = Mock()
            with patch.object(flash, "time", link), self.assertRaisesRegex(RuntimeError, "No answer"):
                flash.enter_pc_mode(link, prompt)
            prompt.assert_called_once()

    def test_noise_during_token(self):
        for last in (b"?", b"#", b"\n"):
            link = FakeSerial([])
            link.pending.append((.3, b"\x7b"))
            with patch.object(flash, "time", link), self.assertRaisesRegex(RuntimeError, "Unexpected input"):
                flash.command(link, last)
            self.assertFalse(link.writes)

    def test_reset_waits_for_a_replacement_port(self):
        for replace in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                port = root / "tty"
                for name in ("busnum", "devnum", "tty"):
                    (root / name).write_text("1")
                def reconnect(_):
                    if replace and not (root / "old").exists():
                        port.rename(root / "old")
                        port.touch()
                with patch("builtins.open", return_value=nullcontext(0)), \
                     patch.object(flash.fcntl, "ioctl"), patch.object(flash.time, "sleep", side_effect=reconnect):
                    if replace:
                        flash.reset_adapter(root, port, Mock())
                        self.assertTrue((root / "old").exists())
                    else:
                        with self.assertRaisesRegex(flash.FlashError, "replacement"):
                            flash.reset_adapter(root, port, Mock())

    def test_changed_identity_at_restart(self):
        for serial in (True, False):
            with tempfile.TemporaryDirectory() as tmp:
                root, port = Path(tmp), Path("fake")
                name = "serial" if serial else "devnum"
                (root / name).write_text("original")
                def replace(seconds):
                    (root / name).write_text("private-serial")
                with patch.object(flash, "adapter", return_value=(root, port)), \
                     patch.object(flash.time, "sleep", side_effect=replace), \
                     patch.object(flash, "open_link") as opened, \
                     self.assertRaisesRegex(RuntimeError, "USB connection changed") as error:
                    flash.verify_restart(port, flash.IMAGES["1.9.0"])
                opened.assert_not_called()
                self.assertNotIn("private-serial", str(error.exception))

    def test_changed_identity_during_install(self):
        for change in ("confirm", "reset", "open"):
            with tempfile.TemporaryDirectory() as tmp:
                root, port = Path(tmp), Path("fake")
                serial = root / "serial"
                serial.write_text("original")
                def swap(stage):
                    if change == stage:
                        serial.write_text("replacement")
                    return True
                link = FakeSerial([])
                def connect(path):
                    if link.writes:
                        swap("open")
                    return nullcontext(link)
                with patch.object(flash, "adapter", return_value=(root, port)), \
                     patch.object(flash, "open_link", side_effect=connect), \
                     patch.object(flash, "time", link), \
                     patch.object(flash, "reset_adapter", side_effect=lambda *a: swap("reset")) as reset, \
                     patch.object(flash, "transfer") as transfer, \
                     self.assertRaisesRegex(RuntimeError, "USB connection changed"):
                    flash.install(root, port, [], flash.IMAGES["1.9.0"], confirm=lambda: swap("confirm"))
                self.assertEqual(reset.called, change != "confirm")
                transfer.assert_not_called()

    def test_complete_install(self):
        image = dict(flash.IMAGES["1.9.0"], build=160, version="2.0.0", checksum=True, sum=4660)
        preflight = FakeSerial([
            dict(host="00524d432d50433f", device="9f", delay_ms=0),
            dict(host="00524d432d50430a", device="7a", delay_ms=0),
            dict(host="any", device="7b", delay_ms=1000)])
        program = FakeSerial([dict(host="55aa417574656c", device="5354446f776e", delay_ms=0)],
                             complete=True)
        restart = FakeSerial([dict(host="00524d432d504323", device="a01234a0", delay_ms=0)])
        events = []
        with patch.object(flash, "time", preflight), \
             patch.object(flash, "open_link", side_effect=map(nullcontext, (preflight, program, restart))), \
             patch.object(flash, "identity", return_value="fake"), \
             patch.object(flash, "adapter", return_value=("fake", "fake")), \
             patch.object(flash, "reset_adapter") as reset, redirect_stdout(io.StringIO()) as output:
            result = flash.install("fake", "fake", flash.prepare(image), image,
                                   status=lambda **event: events.append(event),
                                   confirm=Mock(side_effect=AssertionError))
        reset.assert_called_once()
        self.assertIn("Download signature confirmed (STDown", output.getvalue())
        self.assertEqual(result, dict(build=160, sum=4660, verified=True))
        self.assertEqual([e["phase"] for e in events if "phase" in e],
                         ["identify", "prompt", "transfer", "verify"])
        self.assertIn(dict(programming=True), events)
        self.assertEqual(program.writes[-3:], [b"\x55\xaaEND"] * 3)

    def test_invalid_input_never_gets_manual_override(self):
        for data in ("00", "9f9f"):
            link = FakeSerial([dict(host="00524d432d50433f", device=data, delay_ms=0)])
            with self.subTest(data=data), patch.object(flash, "time", link), \
                 patch.object(flash, "open_link", return_value=nullcontext(link)), \
                 patch.object(flash, "identity", return_value="fake"), \
                 patch.object(flash, "adapter", return_value=("fake", "fake")), \
                 patch.object(flash, "reset_adapter") as reset:
                with self.assertRaisesRegex(RuntimeError, "Unexpected identification"):
                    flash.install("fake", "fake", [], flash.IMAGES["1.9.0"],
                                  confirm=Mock(side_effect=AssertionError))
                reset.assert_not_called()

    def test_read_only_installed_check(self):
        image = flash.IMAGES["2.0.0"]
        reply = f"a0{image['sum']:04x}a0"
        link = FakeSerial([dict(host="00524d432d504323", device=reply, delay_ms=0)])
        with patch("sys.argv", ["flash_linux.py", "--verify-installed", "2.0.0"]), \
             patch.object(flash, "time", link), patch.object(flash, "identity", return_value="fake"), \
             patch.object(flash, "adapter", return_value=("fake", "fake")), \
             patch.object(flash, "open_link", return_value=nullcontext(link)), \
             patch.object(flash, "install", side_effect=AssertionError), redirect_stdout(io.StringIO()) as out:
            flash.main()
        self.assertIn("Verified: v2.0.0 installed", out.getvalue())
        self.assertEqual(link.writes, [b"\x00RMC-PC#"])

    def test_invalid_checksum_cannot_fall_back_to_version(self):
        for data in ("a01234", "a01234a1", "a01234a000"):
            link = FakeSerial([dict(host="00524d432d504323", device=data, delay_ms=0)])
            with self.subTest(data=data), patch.object(flash, "time", link), \
                 patch.object(flash, "open_link", return_value=nullcontext(link)):
                with self.assertRaisesRegex(RuntimeError, "Invalid checksum"):
                    flash.verify_restart(Path("fake"), dict(build=160, checksum=True, sum=4660), check=lambda: None)
                self.assertEqual(link.writes, [b"\x00RMC-PC#"])


class HelperTests(unittest.TestCase):
    def test_driver_details_are_private(self):
        import local_ui
        from urllib.parse import urlsplit

        with patch.object(local_ui, "adapter", return_value=("root", "port")), \
             patch.object(local_ui, "bind_adapter", return_value=lambda: None), \
             patch.object(local_ui, "ThreadingHTTPServer") as server, \
             patch.object(local_ui.threading, "Thread") as thread, \
             patch.object(local_ui, "install", side_effect=OSError("private-serial")), \
             redirect_stdout(io.StringIO()) as output:
            server.return_value.server_port = 12345
            _, url, state = local_ui.create_server()
            handler = server.call_args.args[1]
            request = Mock(headers={"Origin": "http://127.0.0.1:12345", "Host": "127.0.0.1:12345",
                                    "X-MS509-Confirm": "M45PE16-PC-USB"})
            request.path = urlsplit(url).path + flash.DEFAULT
            handler.do_POST(request)
            thread.call_args.kwargs["target"](flash.DEFAULT)
            self.assertEqual(state["phase"], "failed")
            self.assertNotIn("private-serial", json.dumps(state) + output.getvalue())

    def test_confirmation_is_scoped_to_pending_install(self):
        import local_ui
        from urllib.parse import urlsplit

        with tempfile.TemporaryDirectory() as tmp, \
             patch.object(local_ui, "adapter", return_value=(Path(tmp), "fake")), \
             patch.object(flash, "adapter", return_value=(Path(tmp), "fake")), \
             patch.object(local_ui, "ThreadingHTTPServer") as server, \
             patch.object(local_ui.threading, "Thread") as thread, \
             patch.object(local_ui, "install") as install:
            (Path(tmp) / "devnum").write_text("1")
            server.return_value.server_port = 12345
            _, url, state = local_ui.create_server()
            handler = server.call_args.args[1]
            request = Mock(headers={"Origin": "http://127.0.0.1:12345", "Host": "127.0.0.1:12345",
                                    "X-MS509-Confirm": "M45PE16-PC-USB"})

            def post(key, expected):
                request.path = urlsplit(url).path + key
                handler.do_POST(request)
                request.send.assert_called_with(expected)
                request.send.reset_mock()

            post("confirm", 409)
            post(flash.DEFAULT, 202)
            post(flash.DEFAULT, 409)
            self.assertEqual(state["phase"], "identify")
            self.assertIsNone(state["verified"])

            def simulate(*args, **kwargs):
                self.assertTrue(kwargs["confirm"]())
                post("confirm", 409)
                return dict(build=160, sum=4660, verified=True)

            def confirm(timeout):
                self.assertEqual(timeout, 120)
                self.assertTrue(state["needsConfirmation"])
                request.headers["Origin"] = "https://example.com"
                post("confirm", 403)
                request.headers["Origin"] = "http://127.0.0.1:12345"
                post("confirm", 202)
                return True

            install.side_effect = simulate
            with patch.object(local_ui.threading.Event, "wait", side_effect=confirm):
                thread.call_args.kwargs["target"](flash.DEFAULT)
            self.assertEqual(state["phase"], "done")
            self.assertTrue(state["verified"])
            self.assertFalse(state["needsConfirmation"])


if __name__ == "__main__":
    unittest.main()
