import unittest
from mission_control import Queue, Worker
from mission_control.triage import triage


class Triage(unittest.TestCase):
    def test_guarded(self):
        q = Queue(":memory:")
        self.addCleanup(q.db.close)
        calls = []

        def predict(txt, labels):
            calls.append(txt)
            return "support"

        id = q.submit("ticket", {"message": "question"})
        w = Worker(q, {"ticket": triage(predict, ["support", "other"])})
        waiting = w.once()
        self.assertEqual(waiting["status"], "waiting")
        q.control(id, "approve", "ops", waiting["version"])
        self.assertEqual(w.once()["result"], {"queue": "support", "approved_by": "ops"})
        self.assertEqual(calls, ["question"])

    def test_unknown_output(self):
        f = triage(lambda *args: "invalid", ["known"])
        with self.assertRaises(ValueError):
            f({"payload": {"message": "x"}, "approval": None}, lambda: None)
