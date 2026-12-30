"""Local-only JSON console. Never expose this server to a network."""

import json, secrets, sqlite3
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path


def serve(handler, port):
    token = secrets.token_urlsafe(32)

    class Console(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, code, body, kind="application/json"):
            data = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                f"default-src 'none'; frame-ancestors 'none'; connect-src 'self'; script-src 'nonce-{token}'; style-src 'unsafe-inline'; base-uri 'none'",
            )
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.headers.get("Host") != host or self.path != "/":
                return self.send(404, "{}")
            self.send(
                200,
                Path(__file__)
                .with_name("console.html")
                .read_text(encoding="utf8")
                .replace("TOKEN_HERE", token),
                "text/html",
            )

        def do_POST(self):
            if (
                self.headers.get("Host") != host
                or self.headers.get("Origin") != "http://" + host
                or self.headers.get("X-Console") != token
                or self.path != "/api"
            ):
                return self.send(403, "{}")
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n <= 2_000_000:
                    raise ValueError("Expected 1 byte to 2 MB")
                body = json.loads(self.rfile.read(n))
                if type(body) != dict:
                    raise ValueError("Expected an object")
                self.send(200, json.dumps(handler(body), allow_nan=False))
            except (
                TypeError,
                ValueError,
                KeyError,
                sqlite3.Error,
                OverflowError,
                RecursionError,
            ) as exc:
                self.send(400, json.dumps({"error": str(exc)}))

    with HTTPServer(("127.0.0.1", port), Console) as server:
        host = f"127.0.0.1:{server.server_port}"
        print(f"http://{host}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
