"""One local, explicitly confirmed Linux transfer. No Web Serial required."""
import json
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from flash_linux import adapter, install, prepare, Declined, HandshakeError, IMAGES

DOCS = Path(__file__).resolve().parent / "docs"
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'; "
       "frame-ancestors 'none'")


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
    confirmed = threading.Event()
    state = dict(phase="ready", count=0, needsConfirmation=False, programming=False,
                 build=None, sum=None, verified=None, declined=False, handshake=False)
    files = {"": "index.html", "app.mjs": "app.mjs", "serial.mjs": "serial.mjs"}
    files.update({key:key for key in ["versions.json","manifest.mjs","ui-state.mjs","site.css","reports.html","reports.mjs","report-format.mjs"]})
    files.update({entry["file"]: entry["file"] for entry in IMAGES.values()})

    def status(**event):
        if event.get("phase") == "transfer" and identity() != device:
            raise RuntimeError("USB connection changed. Restart the helper.")
        with lock:
            state.update(event)

    def confirm():
        status(needsConfirmation=True)
        accepted = confirmed.wait(120)
        status(needsConfirmation=False)
        return accepted

    def run(image):
        try:
            blocks = prepare(IMAGES[image])
            if identity() != device:
                raise RuntimeError("USB connection changed. Restart the helper.")
            result = install(root, port, blocks, IMAGES[image], lambda n: status(count=n),
                             status=status, confirm=confirm)
            status(phase="done", **result)
        except Exception as error:
            print("Transfer stopped:", error, flush=True)
            status(phase="failed", message=str(error), declined=isinstance(error, Declined),
                   handshake=isinstance(error, HandshakeError), needsConfirmation=False)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, data=b"", mime="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", CSP)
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
                with lock:
                    data = json.dumps(state).encode()
                return self.send(200, data)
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
                    or self.path not in [prefix + k for k in (*IMAGES, "confirm")]):
                return self.send(403)
            with lock:
                code = 409
                if self.path == prefix + "confirm":
                    if state["phase"] == "identify" and state["needsConfirmation"]:
                        state["needsConfirmation"] = False
                        confirmed.set()
                        code = 202
                elif state["phase"] == "ready":
                    state["phase"] = "identify"
                    threading.Thread(target=run, args=(self.path[len(prefix):],), daemon=False).start()
                    code = 202
            self.send(code)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    host = f"127.0.0.1:{server.server_port}"
    origin = "http://" + host
    prefix = "/" + token + "/"
    return server, origin + prefix, state


def launch():
    server, url, state = create_server()
    with server:
        server.timeout = 1
        print("Open this private link on this computer:", url, flush=True)
        print("Keep this terminal open until the scanner restarts.", flush=True)
        webbrowser.open(url)
        deadline = time.monotonic() + 600
        while state["phase"] not in ("ready", "done", "failed") or time.monotonic() < deadline:
            server.handle_request()
            if state["phase"] in ("failed", "done"):
                deadline = min(deadline, time.monotonic() + 30)
