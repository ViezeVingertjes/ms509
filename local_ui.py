"""One local, explicitly confirmed Linux transfer. No Web Serial required."""
import json
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from flash_linux import adapter, install, prepare, IMAGES

DOCS = Path(__file__).resolve().parent / "docs"


def create_server():
    root, port = adapter()
    # Linux assigns a new device number after a reset or power cycle.
    # Keep the physical path and FTDI identity local to this process.
    def identity():
        if adapter() != (root, port):
            raise RuntimeError("USB port changed. Restart the helper.")
        serial_file = root / "serial"
        serial_id = serial_file.read_text().strip() if serial_file.is_file() else ""
        if serial_id:
            return ("adapter", serial_id)
        return ("connection", (root / "devnum").read_text())

    device = identity()
    token = secrets.token_hex(24)
    lock = threading.Lock()
    state = dict(phase="ready", count=0)
    files = {"": "index.html", "app.mjs": "app.mjs", "serial.mjs": "serial.mjs"}
    files.update({key:key for key in ["versions.json","manifest.mjs","site.css","reports.html","reports.mjs","report-format.mjs"]})
    files.update({entry["file"]: entry["file"] for entry in IMAGES.values()})

    def progress(count):
        state["count"] = count

    def run(image):
        try:
            blocks = prepare(IMAGES[image])
            if identity() != device:
                raise RuntimeError("USB connection changed. Restart the helper.")
            install(root, port, blocks, progress)
            state["phase"] = "done"
        except Exception as error:
            print("Transfer stopped:", error, flush=True)
            state.update(phase="failed", message=str(error))

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, data=b"", mime="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
            try:
                self.end_headers()
                if data:
                    self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                self.close_connection = True

        def do_GET(self):
            if self.headers.get("Host") != host or not self.path.startswith(prefix):
                return self.send(404)
            key = self.path[len(prefix):].split("?")[0]
            if key == "progress":
                return self.send(200, json.dumps(state).encode())
            if key not in files:
                return self.send(404)
            data = (DOCS / files[key]).read_bytes()
            if key == "":
                data = data.replace(b'<html lang="en">', b'<html lang="en" data-native="linux">')
                data = data.replace(b"<title>", b"<title>Local Linux helper | ")
                data = data.replace(b"Update your MS509", b"Linux desktop flasher")
                return self.send(200, data, "text/html; charset=utf-8")
            mime = {".css":"text/css", ".mjs":"text/javascript", ".html":"text/html; charset=utf-8"}
            self.send(200, data, mime.get(Path(key).suffix, "application/octet-stream"))

        def do_POST(self):
            if (self.headers.get("Host") != host or self.headers.get("Origin") != origin
                    or self.headers.get("X-MS509-Confirm") != "M45PE16-PC-USB"
                    or self.path not in [prefix + k for k in IMAGES]):
                return self.send(403)
            with lock:
                if state["phase"] != "ready":
                    return self.send(409)
                state["phase"] = "writing"
                threading.Thread(target=run, args=(self.path[len(prefix):],), daemon=False).start()
            self.send(202)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    host = f"127.0.0.1:{server.server_port}"
    origin = "http://" + host
    prefix = "/" + token + "/"
    return server, origin + prefix, state


def launch():
    import serial
    server, url, state = create_server()
    with server:
        server.timeout = 1
        print("Open this private link on this computer:", url, flush=True)
        print("Keep this terminal open until the scanner restarts.", flush=True)
        webbrowser.open(url)
        deadline = time.monotonic() + 600
        while state["phase"] == "writing" or time.monotonic() < deadline:
            server.handle_request()
            if state["phase"] in ("failed", "done"):
                deadline = min(deadline, time.monotonic() + 30)
