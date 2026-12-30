from mission_control import Queue, Worker, Step, BUILTINS
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import unittest, subprocess, sys, json


class Tests(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = str(Path(d.name) / "q.db")
        self.t = 100
        self.q = self.connect()
        self.id = self.q.submit(
            "reconcile",
            {"invoices": [{"id": "x", "due_cents": 20, "paid_cents": 10}]},
            id="one",
        )
        self.worker = Worker(self.q, BUILTINS)

    def connect(self):
        q = Queue(self.path, clock=lambda: self.t)
        self.addCleanup(q.db.close)
        return q

    def change(self, c):
        return self.q.control(self.id, c, "reviewer", self.q.get(self.id)["version"])

    def test_persist(self):
        self.assertEqual(
            self.connect().get(self.id)["payload"]["invoices"][0]["id"], "x"
        )

    def test_approval(self):
        first = self.worker.once()
        self.assertEqual(first["proposal"]["exceptions"][0]["balance_cents"], 10)
        self.assertNotIn("lease", first)
        self.assertIsNone(self.worker.once())
        self.change("approve")
        last = self.worker.once()
        self.assertEqual(last["status"], "done")
        self.assertEqual(last["result"]["approved_by"], "reviewer")
        self.assertEqual(
            [e["event"] for e in last["events"]],
            ["queued", "running", "waiting", "queued", "running", "done"],
        )
        with self.assertRaises(ValueError):
            self.change("approve")

    def test_stale(self):
        old = self.worker.once()
        self.change("pause")
        self.change("resume")
        with self.assertRaises(ValueError):
            self.q.control(self.id, "approve", "a", old["version"])
        self.assertEqual(self.change("reject")["status"], "rejected")
        self.assertIsNone(self.worker.once())

    def test_idempotency(self):
        self.assertEqual(
            self.q.submit("reconcile", self.q.get("one")["payload"], id="one"), "one"
        )
        with self.assertRaises(ValueError):
            self.q.submit("reconcile", {}, id="one")

    def test_worker_race(self):
        other = self.connect()
        with ThreadPoolExecutor(2) as ex:
            results = list(
                ex.map(lambda q: q.claim("worker", BUILTINS), [self.q, other])
            )
        self.assertEqual(sum(bool(r) for r in results), 1)

    def test_pause(self):
        old = self.q.claim("w", BUILTINS)
        self.change("pause")
        self.assertIsNone(self.worker.once())
        with self.assertRaises(ValueError):
            self.q.finish("one", old["lease"], Step.done(1))
        self.change("resume")
        self.assertEqual(self.worker.once()["status"], "waiting")

    def test_cancel(self):
        running = self.q.claim("w", BUILTINS)
        self.change("cancel")
        with self.assertRaises(ValueError):
            self.q.renew("one", running["lease"])
        self.assertIsNone(self.worker.once())

    def test_dead_worker(self):
        old = self.q.claim("w", BUILTINS, 2)
        self.t += 3
        self.assertIsNone(self.worker.once())
        self.t += 1
        new = self.q.claim("x", BUILTINS)
        self.assertNotEqual(new["lease"], old["lease"])
        with self.assertRaises(ValueError):
            self.q.finish("one", old["lease"], Step.done(1))

    def test_renew(self):
        job = self.q.claim("a", BUILTINS, 4)
        self.t += 3
        self.q.renew("one", job["lease"], 30)
        self.t += 3
        self.assertIsNone(self.worker.once())
        self.q.finish("one", job["lease"], Step.done(1))

    def test_failures(self):
        def fail(*a):
            raise RuntimeError("SENSITIVE")

        w = Worker(self.q, {"reconcile": fail})
        for expected in ["queued", "queued", "failed"]:
            row = w.once()
            self.assertEqual(row["status"], expected)
            self.t += 60
            self.assertNotIn("SENSITIVE", str(row))
        self.change("retry")
        self.assertEqual(self.worker.once()["status"], "waiting")

    def test_budget(self):
        self.q.submit("spin", {}, max_steps=1)
        w = Worker(self.q, {"spin": lambda *_: Step.advance({}, "again")})
        self.assertEqual(w.once()["status"], "failed")

    def test_batch(self):
        self.change("cancel")
        self.q.submit(
            "reconcile",
            {
                "invoices": [
                    dict(id=str(i), due_cents=i, paid_cents=i) for i in range(101)
                ]
            },
        )
        self.assertEqual(self.worker.once()["state"]["index"], 100)
        self.assertEqual(self.worker.once()["result"], {"exceptions": []})

    def test_tie(self):
        self.change("cancel")
        self.q.submit(
            "route",
            dict(message="urgent update", routes={"a": ["urgent"], "b": ["update"]}),
        )
        self.assertTrue(self.worker.once()["result"]["manual_review"])

    def test_unregistered(self):
        self.assertIsNone(Worker(self.q, {"other": lambda *_: None}).once())

    def test_cli(self):
        raw = subprocess.check_output(
            [
                sys.executable,
                "-m",
                "mission_control",
                "--db",
                self.path,
                "worker",
                "--once",
            ]
        )
        self.assertEqual(json.loads(raw)["status"], "waiting")
