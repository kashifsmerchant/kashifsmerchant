from http.client import HTTPConnection
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from threading import Thread
import unittest

from workflow_composer.server import make_server
from workflow_composer.storage import locked, read

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "workflow_composer" / "sample.json"
DATA = ROOT / "workflow_composer" / "input.json"


class CommandTests(unittest.TestCase):
    def cli(self, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-m", "workflow_composer", *args],
            capture_output=True, text=True, cwd=ROOT,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        return result.stdout

    def test_cli(self):
        self.assertIn("validate", self.cli("--help"))
        self.assertIn("balance", self.cli("validate", SAMPLE))
        with tempfile.TemporaryDirectory() as folder:
            checkpoint = Path(folder) / "state.json"
            args = ("run", SAMPLE, "--input", DATA, "--state", checkpoint)
            self.cli(*args, code=3)
            self.assertEqual(read(checkpoint)["status"], "waiting")
            self.cli(*args, code=2)
            with locked(checkpoint):
                self.cli("resume", checkpoint, "--approve", "review", code=2)
            self.cli("resume", checkpoint, "--approve", "review")
            output = json.loads(self.cli("show", checkpoint))
            self.assertEqual(output["status"], "completed")
            self.assertIn("export_batch", output["outputs"])

    def test_cli_failed_and_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            failed, rejected = Path(folder) / "fail.json", Path(folder) / "reject.json"
            self.cli("run", SAMPLE, "--state", failed, code=4)
            self.cli("resume", failed, "--retry", code=4)
            self.cli("run", SAMPLE, "--input", DATA, "--state", rejected, code=3)
            self.cli("resume", rejected, "--reject", "review", code=5)
            self.assertEqual(read(rejected)["status"], "rejected")


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(0)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        page = self.request("/")
        token = re.search(r'name="composer" content="(.*?)"', page).group(1)
        self.headers = {"Origin": f"http://127.0.0.1:{self.server.server_port}",
                        "X-Composer": token, "Content-Type": "application/json"}

    def request(self, path, body=None, code=200, headers=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        conn.request("POST" if body else "GET", path, body, headers or {})
        resp = conn.getresponse()
        self.assertEqual(resp.status, code)
        self.assertIn("frame-ancestors 'none'", resp.getheader("Content-Security-Policy"))
        data = resp.read().decode()
        conn.close()
        return data

    def test_local_only_and_fixed_routes(self):
        self.request("/", headers={"Host": "attacker.example"}, code=403)
        self.request("/../workflow_composer/input.json", code=404)
        self.request("/api/seed", code=404)
        self.request("/api/run", "{}", code=403)
        self.request("/api/run", "{}", headers=dict(self.headers, Origin="https://other.example"), code=403)
        self.request("/api/run", "{}", headers=dict(self.headers, **{"Content-Type":"text/plain"}), code=415)
        self.request("/api/run", '{"flow": {}, "flow": {}}', headers=self.headers, code=400)
        self.assertIn("graph", self.request("/app.js"))
        self.assertIn(".node", self.request("/app.css"))

    def test_web_roundtrip_and_stale_approval(self):
        seed = self.request("/api/seed", headers=self.headers)
        self.request("/api/validate", seed, headers=self.headers)
        result = json.loads(self.request("/api/run", seed, headers=self.headers))
        self.assertEqual(result["status"], "waiting")
        body = json.dumps({"id": result["id"], "node": "review", "checksum": result["checksum"],
                           "action": "approve"})
        finished = self.request("/api/resume", body, headers=self.headers)
        self.assertEqual(json.loads(finished)["status"], "completed")
        self.request("/api/resume", body, code=400, headers=self.headers)
