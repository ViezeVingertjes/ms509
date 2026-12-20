"""Private, temporary loopback pages for the owner bench. No hardware commands."""
import json
import re
import secrets
import threading
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from flash_linux import ROOT, IMAGES, require
from local_ui import CSP

V2 = IMAGES["2.0.0"]
DOCS = ROOT / "docs"


def pages(report=None):
    if report is None:
        files = {name: (DOCS / name).read_bytes() for name in
                 ("site.css", "serial.mjs", "manifest.mjs", "versions.json", V2["file"])}
        files[""] = (ROOT / "bench/index.html").read_bytes()
        files["web.mjs"] = (ROOT / "bench/web.mjs").read_bytes()
    else:
        files = {name: (DOCS / name).read_bytes() for name in
                 ("site.css", "report-format.mjs", "report-view.mjs", "reports.mjs")}
        files[""] = (DOCS / "reports.html").read_bytes().replace(b'src="reports.mjs?', b'src="preview.mjs?')
        files["preview.mjs"] = (ROOT / "bench/preview.mjs").read_bytes()
        files["capture.bin"] = bytes(report)
    return files


def browser_result(data):
    require(data.get("build") == V2["build"] and data.get("sum") == V2["sum"]
            and data.get("blocks") == 954 and data.get("prompt") is True,
            "Browser did not verify the full install.")
    esc, timeout = data.get("esc"), data.get("timeout")
    require(isinstance(esc, (int,float)) and isinstance(timeout, (int,float))
            and 0 <= esc < 28 and 28 <= timeout <= 32, "Browser timing check failed.")
    log = data.get("events")
    require(isinstance(log, list) and all(isinstance(s, str) and s.isprintable() for s in log),
            "Browser log missing.")
    text = "\n".join(log)
    branch = re.search(r"Reconnect: (original|replacement) port", text)
    signature = re.search(r"Download signature confirmed \((STDown|Down), (\d+) bytes\)", text)
    require(branch and signature and "Confirmed 954 blocks" in text
            and "Sent all three completion messages" in text, "Incomplete browser transfer log.")
    return dict(esc=esc, timeout=timeout, reconnect=branch[1], signature=signature[1],
                length=int(signature[2]), blocks=954, checksum=f"{data['sum']:04X}")


def serve(files, record=None):
    prefix = "/" + secrets.token_hex(24) + "/"
    done = threading.Event()
    lock = threading.Lock()
    state = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # The private URL must stay out of request logs.

        def reply(self, status, body=b"", mime="text/plain"):
            self.send_response(status)
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if body:
                self.wfile.write(body)

        def do_GET(self):
            if self.headers.get("Host") != host or not self.path.startswith(prefix):
                return self.reply(404)
            key = self.path[len(prefix):].split("?")[0]
            if key not in files:
                return self.reply(404)
            mime = {"mjs":"text/javascript", "css":"text/css", "json":"application/json",
                    "":"text/html; charset=utf-8"}.get(key.split(".")[-1], "application/octet-stream")
            self.reply(200, files[key], mime)

        def do_POST(self):
            if (self.headers.get("Host") != host or self.headers.get("Origin") != origin
                    or self.headers.get("Content-Type") != "application/json"
                    or not self.path.startswith(prefix)):
                return self.reply(403)
            try:
                size = int(self.headers.get("Content-Length", "-1"))
                if not 0 < size <= 262144:
                    return self.reply(400)
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    return self.reply(400)
            except ValueError:
                return self.reply(400)
            action = self.path[len(prefix):]
            with lock:
                if done.is_set():
                    return self.reply(409)
                if record and action == "arm" and not state:
                    record.programming()
                    state["armed"] = True
                    return self.reply(200)
                if not (action == "failed" or (record and action == "done" and state.get("armed"))
                        or (record is None and action == "preview")):
                    return self.reply(409)
                state.update(action=action, data=data)
                done.set()
                self.reply(200)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = .5
        host = f"127.0.0.1:{server.server_port}"
        origin = "http://" + host
        url = origin + prefix
        print("Use desktop Chrome or Edge. Keep this terminal open.", flush=True)
        # Keep the random URL out of the captured log.
        print("Private link:", url, file=sys.__stdout__, flush=True)
        threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        while not done.is_set():
            server.handle_request()
    data = state["data"]
    if record:
        events = data.get("events", [])
        if isinstance(events, list):
            for line in events:
                if isinstance(line, str) and line.isprintable():
                    print("Browser", line)
    require(state["action"] != "failed", "Page test failed. Review the browser and scanner.")
    return browser_result(data) if record else data.get("review")


def browser_test(record):
    answer = input("Browser ESC, timeout and v2 reinstall. Return to open Chrome/Edge, s to leave pending: ").strip()
    if answer == "s":
        return None
    require(not answer, "Cancelled.")
    return serve(pages(), record)


def preview(data):
    result = serve(pages(data))
    require(result in ("pass", "skip"), "Unexpected report review result.")
    return result == "pass"
