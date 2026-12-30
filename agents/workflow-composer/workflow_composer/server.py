"""A loopback-only, in-memory editor. The browser cannot select files on the host."""
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
from threading import Lock

from .engine import Engine, MAX_JSON, WorkflowError
from .storage import loads, read

ROOT = Path(__file__).parent
PAGES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/app.css": ("app.css", "text/css"),
}


def make_server(port=8765, workflow=None, data=None):
    seed = {
        "flow": read(workflow or ROOT / "sample.json"),
        "data": read(data) if data else ({} if workflow else read(ROOT / "input.json")),
    }
    engine = Engine()
    engine.validate(seed["flow"])
    token = secrets.token_hex(24)
    runs = OrderedDict()
    lock = Lock()

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def reply(self, value, status=200, mime="application/json"):
            payload = (json.dumps(value, separators=(",", ":")) if mime == "application/json" else value).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; frame-ancestors 'none'; object-src 'none'; "
                             "base-uri 'none'; form-action 'none'; style-src 'self' 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(payload)

        def allowed(self):
            return (self.headers.get("Host") == host and
                    self.headers.get("Origin", origin) == origin and
                    self.headers.get("Sec-Fetch-Site", "none") in {"same-origin", "none"})

        def do_GET(self):
            if not self.allowed():
                return self.reply({"error": "Invalid host or origin"}, 403)
            if self.path == "/favicon.ico":
                return self.reply("", 204, "image/x-icon")
            if self.path in PAGES:
                name, content_type = PAGES[self.path]
                page = (ROOT / "web" / name).read_text(encoding="utf-8")
                return self.reply(page.replace("__TOKEN__", token), mime=content_type)
            if self.path == "/api/seed" and self.headers.get("X-Composer") == token:
                return self.reply(seed)
            self.reply({"error": "Not found"}, 404)

        def do_POST(self):
            if (not self.allowed() or self.headers.get("Origin") != origin or
                    self.headers.get("X-Composer") != token):
                return self.reply({"error": "Reload this editor and try again"}, 403)
            if self.headers.get_content_type() != "application/json":
                return self.reply({"error": "Expected application/json"}, 415)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 2 * MAX_JSON + 1024:
                    return self.reply({"error": "Request exceeds 2 MiB"}, 413)
                obj = loads(self.rfile.read(size), 2 * MAX_JSON + 1024)
                if not isinstance(obj, dict):
                    raise WorkflowError("Expected an object")
                with lock:
                    if self.path == "/api/validate":
                        result = {"order": engine.validate(obj["flow"])}
                    elif self.path == "/api/run":
                        result = engine.run(obj["flow"], obj["data"])
                    elif self.path == "/api/resume":
                        prior = runs.get(obj["id"])
                        if not prior or obj["checksum"] != prior["checksum"]:
                            raise WorkflowError("Run expired or changed. Start a new run.")
                        action = obj["action"]
                        if action not in ("approve", "reject", "retry"):
                            raise WorkflowError("Unknown action")
                        arg = True if action == "retry" else obj["node"]
                        result = engine.resume(prior, **{action: arg})
                    else:
                        return self.reply({"error": "Not found"}, 404)
                    if "id" in result:
                        runs[result["id"]] = result
                        runs.move_to_end(result["id"])
                        if len(runs) > 5:
                            runs.popitem(last=False)
                self.reply(result)
            except (ValueError, KeyError, TypeError, RecursionError) as exc:
                self.reply({"error": str(exc)}, 400)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    host = f"127.0.0.1:{server.server_port}"
    origin = "http://" + host
    return server


def serve(port=8765, workflow=None, data=None):
    with make_server(port, workflow, data) as server:
        print(f"Workflow Composer at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
