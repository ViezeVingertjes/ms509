"""Simulated bench only. No USB, sockets, or scanner required."""
from contextlib import nullcontext, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from test_flash_linux import FakeSerial
import bench
import flash_linux as flash


class BenchTests(unittest.TestCase):
    def test_decisions_never_program(self):
        for timeout, reply, delay, success in [
            (False, "7c", 750, True), (True, "7c", 30000, True),
            (False, "7b", 500, False), (True, "7c", 15000, False),
            (False, "7c", 30000, False), (True, "", 0, False),
        ]:
            with self.subTest(reply=reply, delay=delay):
                link = FakeSerial([
                    dict(host="00524d432d50433f", device="a0", delay_ms=0),
                    dict(host="00524d432d50430a", device="7a", delay_ms=0),
                    dict(host="any", device=reply, delay_ms=delay),
                    dict(host="00524d432d50433f", device="a0", delay_ms=0)])
                with patch.object(flash, "time", link), patch.object(bench, "time", link):
                    if success:
                        self.assertAlmostEqual(bench.decline(link, timeout), delay/1000)
                    else:
                        with self.assertRaises(flash.FlashError):
                            bench.decline(link, timeout)
                self.assertTrue(all(w in (b"\0RMC-PC?", b"\0RMC-PC\n") for w in link.writes))

    def test_install_guards(self):
        for manual, reply, answer in [(False, "", "YES"), (False, "9f", "YES"),
                                      (True, "a0", "YES"), (True, "", "no")]:
            with self.subTest(manual=manual, reply=reply):
                link = FakeSerial([dict(host="00524d432d50433f", device=reply, delay_ms=0)])
                with patch.object(flash, "time", link), patch.object(flash, "open_link", return_value=nullcontext(link)), \
                     patch.object(flash, "reset_adapter") as reset, patch("builtins.input", return_value=answer):
                    with self.assertRaises(flash.FlashError):
                        bench.program(("root", "port", lambda: None), bench.V2, manual, lambda: None)
                    reset.assert_not_called()
                    self.assertEqual(link.writes, [b"\0RMC-PC?"])

    def test_resume_and_uncertain_programming(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            state = bench.Record(path)
            run = Mock(return_value="pass")
            state.step("first", run)
            resumed = bench.Record(path)
            resumed.step("first", run)
            run.assert_called_once()
            def interrupted():
                resumed.programming()
                raise KeyboardInterrupt
            with self.assertRaises(KeyboardInterrupt):
                resumed.step("second", interrupted)
            with self.assertRaises(flash.FlashError):
                bench.Record(path).step("second", run)
            run.assert_called_once()

    def test_wrong_checksum_does_not_pass(self):
        with patch.object(flash, "verify_restart", return_value=dict(verified=None,build=160,sum=None)):
            with self.assertRaises(flash.FlashError):
                bench.verify(("root","port",lambda: None))

    def test_stable_release_never_offers_candidate_upgrade(self):
        old = dict(build=160, sum=0x7DDF, verified=False)
        with patch.object(flash, "verify_restart", return_value=old), patch.object(bench, "program") as program:
            with self.assertRaises(flash.FlashError):
                bench.verify(("root","port",lambda:None), Mock(data={"passed":{}}))
            program.assert_not_called()

    @patch.dict(bench.V2, status="test")
    def test_candidate_upgrade(self):
        for checksum in (0xF5A3, 0x7DDF):
            with self.subTest(checksum=checksum):
                self.check_upgrade(checksum)

    def check_upgrade(self, checksum):
        old = dict(build=160, sum=checksum, verified=False)
        new = dict(build=160, sum=bench.V2["sum"], verified=True)
        connection = ("root", "port", lambda: None)
        with tempfile.TemporaryDirectory() as tmp, patch.object(flash, "verify_restart", side_effect=[old,new,old]), \
             patch("builtins.input", return_value="FLASH"), patch.object(bench, "program") as program:
            record = bench.Record(Path(tmp))
            def install(conn, target, manual, mark):
                self.assertEqual(conn, connection)
                self.assertIs(target, bench.V2)
                self.assertFalse(manual)
                mark()
                return "new checksum verified"
            program.side_effect = install
            bench.verify(connection, record)
            program.assert_called_once()
            self.assertNotIn("write_in_progress", record.data)
            bench.verify(connection, record)
            with self.assertRaises(flash.FlashError):
                bench.verify(connection, record)
            program.assert_called_once()

    @patch.dict(bench.V2, status="test")
    def test_timer_upgrade_refuses_other_images_silence_and_cancellation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bench,"program") as program:
            record = bench.Record(Path(tmp))
            for build, checksum, answer in ((159,0xF5A3,"FLASH"), (160,0x1111,"FLASH"),
                                            (160,None,"FLASH"), (160,0xF5A3,"")):
                reply = dict(build=build, sum=checksum, verified=False)
                with patch.object(flash,"verify_restart",return_value=reply), \
                     patch("builtins.input",return_value=answer), self.assertRaises(flash.FlashError):
                    bench.verify(("root","port",lambda:None),record)
            program.assert_not_called()
            self.assertFalse(record.data["passed"])

    def test_export(self):
        packet = (flash.ROOT / "test/fixtures/export-populated.bin").read_bytes()
        summary = bench.parse_export(packet)
        self.assertEqual(summary["populated"], [1,3])
        self.assertEqual(summary["empty"], [2])
        for bad in (packet[:-1], packet.replace(b"\x1dR2",b"\x1dR1"), b"\0"*16):
            with self.assertRaises(flash.FlashError):
                bench.parse_export(bad)


    def test_browser_evidence(self):
        import bench_browser as page
        result = dict(esc=1,timeout=30,prompt=True,blocks=954,build=160,sum=bench.V2["sum"],
                      events=["Reconnect: replacement port","Download signature confirmed (Down, 6 bytes)",
                              "Confirmed 954 blocks","Sent all three completion messages"])
        self.assertEqual(page.browser_result(result)["signature"],"Down")
        for key, value in (("sum",None),("prompt",False),("events",[]),("blocks",953),("timeout",15)):
            with self.assertRaises(flash.FlashError):
                page.browser_result(dict(result, **{key:value}))
        with self.assertRaises(flash.FlashError):
            page.browser_result(dict(result, events=["Reconnect: original port", *result["events"][1:]]))
        self.assertNotIn("capture.bin",page.pages())
        report = page.pages(b"test")
        self.assertIn(b'preview.mjs',report[""])
        self.assertNotIn("serial.mjs",report)
        self.assertNotIn(bench.V2["file"],report)

    def test_recovery_resume_starts_with_stock_in_pc_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            record=bench.Record(Path(tmp))
            record.data["passed"]={k:True for k in ("Linux ESC","Linux timeout","Linux ENTER","LEFT stock restore")}
            order=[]
            def installed(scanner, rec, image, manual):
                order.append(image["id"])
                self.assertTrue(manual)
                return "ok"
            with patch.object(bench,"Scanner"), patch.object(bench,"verify",side_effect=AssertionError), \
                 patch.object(bench,"install",side_effect=installed), patch.object(bench,"confirm"), \
                 patch.object(bench,"observe",return_value=None), patch.object(bench,"export",return_value=None), \
                 patch("bench_browser.browser_test",side_effect=lambda r: order.append("browser")):
                bench.run(record)
            self.assertEqual(order,["2.0.0","browser"])
            self.assertIn("Empty playback",record.data["pending"])

    def test_linux_full_transfer(self):
        link=FakeSerial([dict(host="00524d432d50433f",device="a0",delay_ms=0),
                         dict(host="00524d432d50430a",device="7a",delay_ms=0),
                         dict(host="any",device="7b",delay_ms=700)])
        writer=FakeSerial([dict(host="55aa417574656c",device="55aa446f776e",delay_ms=0)],complete=True)
        restart=FakeSerial([dict(host="00524d432d504323",device=f"a0{bench.V2['sum']:04x}a0",delay_ms=500)])
        mark=Mock()
        with patch.object(flash,"time",link), patch.object(flash,"reset_adapter") as reset, \
             patch.object(flash,"open_link",side_effect=map(nullcontext,(link,writer,restart))), \
             redirect_stdout(io.StringIO()) as output:
            result=bench.program(("root","port",lambda:None),bench.V2,False,mark)
        self.assertIn("954",result)
        mark.assert_called_once()
        reset.assert_called_once()
        self.assertEqual(writer.writes[1:-3],flash.prepare(bench.V2))
        self.assertIn("Down, 6 bytes",output.getvalue())

    def test_manual_stock_restore(self):
        link=FakeSerial([dict(host="00524d432d50433f",device="",delay_ms=0)])
        writer=FakeSerial([dict(host="55aa417574656c",device="5354446f776e",delay_ms=0)],complete=True)
        with patch.object(flash,"time",link), patch.object(flash,"reset_adapter"), \
             patch.object(flash,"open_link",side_effect=map(nullcontext,(link,writer))), \
             patch("builtins.input",side_effect=["YES","YES"]), redirect_stdout(io.StringIO()):
            result=bench.program(("root","port",lambda:None),bench.STOCK,True,lambda:None)
        self.assertIn("stock boot confirmed",result)
        self.assertEqual(link.writes,[b"\x00RMC-PC?"])
        self.assertEqual(writer.writes[1:-3],flash.prepare(bench.STOCK))

    def test_adapter_swap(self):
        with patch.object(flash,"adapter",return_value=("root","port")), \
             patch.object(flash,"bind_adapter"), patch.object(flash,"identity",side_effect=[("adapter","a"),("adapter","b")]):
            scanner=bench.Scanner()
            with self.assertRaisesRegex(flash.FlashError,"Different adapter"):
                scanner.connection()

    def test_writes_not_repeated_for_unavailable_observations(self):
        with tempfile.TemporaryDirectory() as tmp:
            writes=[]
            def program(scanner,rec,target,manual):
                rec.programming()
                writes.append(target["id"])
                return "mock complete"
            with patch.object(bench,"Scanner"), patch.object(bench,"verify",return_value="checksum ok"), \
                 patch.object(bench,"install",side_effect=program), patch.object(bench,"confirm"), \
                 patch.object(bench,"observe",return_value=None), patch.object(bench,"export",return_value=None), \
                 patch.object(bench,"prompt_test",return_value="declined"), \
                 patch("bench_browser.browser_test",return_value="done"), redirect_stdout(io.StringIO()):
                for _ in range(2):
                    bench.run(bench.Record(Path(tmp)))
            self.assertEqual(writes,["2.0.0","stock","2.0.0"])
            record=bench.Record(Path(tmp))
            self.assertIn("Export", record.data["pending"])
            self.assertNotIn("write_in_progress", record.data)


    def test_loopback_handoff(self):
        import bench_browser as page
        result = dict(esc=1,timeout=30,prompt=True,blocks=954,build=160,sum=bench.V2["sum"],
                      events=["Reconnect: replacement port","Download signature confirmed (STDown, 6 bytes)",
                              "Confirmed 954 blocks","Sent all three completion messages"])
        mark=Mock()
        host="127.0.0.1:23456"

        class Server:
            server_port=23456
            def __init__(self,address,handler):
                self.handler=handler
                self.address=address
            def __enter__(self):
                return self
            def __exit__(self,*args):
                pass
            def handle_request(server):
                def request(action, data=None, expected=200, origin="http://"+host):
                    handler=object.__new__(server.handler)
                    handler.headers={"Host":host,"Origin":origin,"Content-Type":"application/json"}
                    handler.path="/token/"+action
                    handler.wfile=io.BytesIO()
                    handler.send_response=Mock()
                    handler.send_header=handler.end_headers=Mock()
                    if data is None:
                        handler.do_GET()
                    else:
                        body=json.dumps(data).encode()
                        handler.rfile=io.BytesIO(body)
                        handler.headers["Content-Length"]=str(len(body))
                        handler.do_POST()
                    handler.send_response.assert_called_once_with(expected)
                    return handler.wfile.getvalue()
                self.assertEqual(server.address,("127.0.0.1",0))
                self.assertIn(b"Owner bench",request(""))
                self.assertIn(b"function transfer",request("serial.mjs?rev=24"))
                request("capture.bin", expected=404)
                request("arm",{},403,"http://example.org")
                request("done",result,409)
                mark.programming.assert_not_called()
                request("arm",{})
                request("arm",{},409)
                request("done",result)
                request("done",result,409)

        with patch.object(page,"ThreadingHTTPServer",Server), patch.object(page.secrets,"token_hex",return_value="token"), \
             patch.object(page.threading,"Thread"), patch.object(page.sys,"__stdout__",io.StringIO()), \
             redirect_stdout(io.StringIO()) as log:
            self.assertEqual(page.serve(page.pages(),mark)["signature"],"STDown")
        mark.programming.assert_called_once()
        self.assertNotIn("/token/",log.getvalue())


if __name__ == "__main__":
    unittest.main()
