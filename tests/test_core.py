"""Executable contracts for ingestion, release gates and offline policy runs."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

from shadow_mode import Mirror, Policy, Store, assess, predict


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def pair(key="A", ref="allow", candidate="allow", **details):
    return {"id": key, "reference": ref, "candidate": candidate, **details}


class StorageAndMirrorTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:")
        self.addCleanup(self.store.db.close)

    def test_delayed_labels_in_either_order_with_idempotent_retries(self):
        first = {"id": "a", "candidate": "deny", "group": "mobile"}
        second = {"id": "a", "reference": "review", "weight": 2}
        for run, order in [("forward", [first, second]), ("backward", [second, first])]:
            for row in order + order:
                self.store.put(run, row)
            self.assertEqual(self.store.rows(run), [{**first, **second}])
        self.assertEqual(self.store.rows("different"), [])

    def test_batch_rolls_back_if_a_prior_event_conflicts(self):
        self.store.put("v1", pair())
        with self.assertRaises(ValueError):
            self.store.put("v1", pair("B"), pair("A", candidate="review"))
        self.assertEqual(self.store.rows("v1"), [pair()])

    def test_late_candidate_cannot_erase_a_failure(self):
        self.store.put("v2", {"id": "A", "error": "TimeoutError"})
        with self.assertRaises(ValueError):
            self.store.put("v2", {"id": "A", "candidate": "allow"})
        self.assertEqual(self.store.rows("v2"), [{"id": "A", "error": "TimeoutError"}])

    def test_predict_isolates_nested_inputs_and_hides_exception_messages(self):
        facts = {"actor": {"roles": ["editor"]}}

        def inspect(snapshot):
            snapshot["actor"]["roles"].append("admin")
            return {"decision": "review", "private": "omit this"}

        def fails(_):
            raise RuntimeError("sensitive context")

        success = predict(inspect, facts)
        self.assertEqual(success["candidate"], "review")
        self.assertGreaterEqual(success["latency_ms"], 0)
        self.assertNotIn("private", success)
        self.assertEqual(facts["actor"]["roles"], ["editor"])
        failure = predict(fails, facts)
        self.assertEqual(failure["error"], "RuntimeError")
        self.assertNotIn("sensitive context", json.dumps(failure))
        self.assertIn("error", predict(lambda x: "maybe", {}))

    def test_mirror_records_overload_preserves_snapshot_and_releases_capacity(self):
        started, resume = threading.Event(), threading.Event()

        def evaluate(snapshot):
            started.set()
            if not resume.wait(5):
                raise TimeoutError
            return snapshot["decision"]

        facts = {"decision": "review"}
        with Mirror(self.store, "m", evaluate, workers=1, capacity=1) as mirror:
            first = mirror.submit("A", facts)
            complete = threading.Event()
            first.add_done_callback(lambda _: complete.set())
            try:
                self.assertTrue(started.wait(5))
                facts["decision"] = "deny"
                self.assertIsNone(mirror.submit("B", facts))
                self.store.put("m", {"id": "A", "reference": "review"})
            finally:
                resume.set()
            self.assertEqual(first.result(timeout=5)["candidate"], "review")
            self.assertTrue(complete.wait(5))
            self.assertEqual(
                mirror.submit("C", facts).result(timeout=5)["candidate"], "deny"
            )
        stored = self.store.rows("m")
        self.assertEqual(stored[0]["reference"], "review")
        self.assertEqual(stored[1]["error"], "overload")
        self.assertEqual(assess(stored)["summary"]["missing"], 2)

    def test_cancelled_queued_work_is_visible_and_releases_capacity(self):
        started, resume = threading.Event(), threading.Event()

        def wait_for_signal(facts):
            started.set()
            if not resume.wait(5):
                raise TimeoutError
            return "review"

        with Mirror(
            self.store, "trial", wait_for_signal, workers=1, capacity=2
        ) as mirror:
            running = mirror.submit("a", {})
            try:
                self.assertTrue(started.wait(5))
                queued = mirror.submit("b", {})
                self.assertTrue(queued.cancel())
                replacement = mirror.submit("c", {})
                self.assertIsNotNone(replacement)
            finally:
                resume.set()
            self.assertEqual(running.result(timeout=5)["candidate"], "review")
            self.assertEqual(replacement.result(timeout=5)["candidate"], "review")
        self.assertEqual(self.store.rows("trial")[1]["error"], "cancelled")


class GateTests(unittest.TestCase):
    def test_small_perfect_sample_can_miss_confidence_target(self):
        rows = [pair(str(i)) for i in range(10)]
        result = assess(rows, min_pairs=10, min_lower=0.8)
        self.assertEqual(result["summary"]["agreement"], 1)
        self.assertAlmostEqual(result["summary"]["lower95"], 0.72246, places=4)
        self.assertEqual(result["gate"], "hold")
        self.assertEqual(assess(rows, min_pairs=10, min_lower=0.7)["gate"], "pass")

    def test_weighted_agreement_transitions_and_new_allow_veto(self):
        rows = [pair(weight=9), pair("B", "review", "allow", weight=1)]
        report = assess(rows, min_pairs=2, min_lower=0)
        stats = report["summary"]
        self.assertEqual(stats["agreement"], 0.5)
        self.assertEqual(stats["weighted_agreement"], 0.9)
        self.assertEqual(
            stats["transitions"], {"allow -> allow": 1, "review -> allow": 1}
        )
        self.assertEqual(stats["new_allows"], 1)
        self.assertEqual(report["gate"], "hold")
        self.assertEqual(
            assess(rows, min_pairs=2, min_lower=0, max_new_allows=1)["gate"], "pass"
        )

    def test_observed_and_required_groups_cannot_hide_in_overall_pass(self):
        rows = [pair(str(i), group="a") for i in range(30)] + [pair("z", group="b")]
        out = assess(rows, min_group=3, required_groups=["c"])
        self.assertEqual(out["gate"], "hold")
        self.assertFalse(any(reason.startswith("overall") for reason in out["reasons"]))
        self.assertEqual(out["groups"]["c"]["paired"], 0)
        self.assertEqual(out["groups"]["b"]["paired"], 1)

    def test_pending_and_error_rows_hold_even_if_minimum_met(self):
        rows = [
            pair(),
            {"id": "waiting", "candidate": "deny"},
            {"id": "timeout", "error": "timeout"},
        ]
        result = assess(rows, min_pairs=1, min_lower=0)
        self.assertEqual(result["gate"], "hold")
        self.assertEqual(
            [r["status"] for r in result["rows"]], ["match", "pending", "error"]
        )
        self.assertEqual(result["summary"]["agreement"], 1)
        self.assertEqual(result["summary"]["errors"], 1)
        self.assertEqual(result["summary"]["missing"], 2)

    def test_p95_nearest_rank_and_missing_latency(self):
        rows = [pair(str(i), latency_ms=i) for i in range(1, 21)]
        opts = {"min_pairs": 20, "min_lower": 0}
        out = assess(rows, max_p95=19, **opts)
        self.assertEqual(out["summary"]["p95_ms"], 19)
        self.assertEqual(out["gate"], "pass")
        self.assertEqual(assess(rows, max_p95=18, **opts)["gate"], "hold")
        del rows[0]["latency_ms"]
        self.assertEqual(assess(rows, max_p95=100, **opts)["gate"], "hold")

    def test_invalid_samples_and_thresholds(self):
        cases = [
            [pair(), pair()],
            [pair(weight=0)],
            [pair(latency_ms=float("nan"))],
            [pair(error="failed")],
            [pair(candidate="unknown")],
            [pair(extra=True)],
            [{"id": "x"}],
        ]
        for rows in cases:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                assess(rows)
        for settings in [
            {"min_pairs": 0},
            {"min_group": -1},
            {"min_lower": 1.1},
            {"max_new_allows": -1},
            {"max_p95": float("inf")},
        ]:
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                assess([pair()], **settings)
        self.assertEqual(assess([])["gate"], "hold")

    def test_policy_adapter_fails_to_review_for_unresolved_facts(self):
        policy = Policy(
            json.loads((EXAMPLES / "policy.json").read_text(encoding="utf-8"))
        )
        facts = {"amount": 150, "verified": True}
        self.assertEqual(predict(policy, facts)["candidate"], "review")
        self.assertEqual(
            predict(policy, dict(facts, blocked=False))["candidate"], "allow"
        )
        self.assertEqual(
            predict(policy, dict(facts, blocked=True))["candidate"], "deny"
        )


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.db = self.root / "store.db"

    def cli(self, *args, expected=0):
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "shadow_mode",
                "--db",
                str(self.db),
                *map(str, args),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc.returncode, expected, proc.stderr + proc.stdout)
        if expected == 2:
            self.assertNotIn("Traceback", proc.stderr)
            return proc.stderr
        return json.loads(proc.stdout)

    def test_policy_run_persists_pairs_and_writes_review(self):
        out = self.cli(
            "run", "pilot", EXAMPLES / "requests.jsonl", EXAMPLES / "policy.json"
        )
        self.assertEqual(out["written"], 4)
        page, data = self.root / "report.html", self.root / "report.json"
        report = self.cli("report", "pilot", "--json", data, "--html", page, expected=1)
        export = json.loads(data.read_text(encoding="utf-8"))
        self.assertEqual(report["summary"]["new_allows"], 1)
        self.assertEqual(len(export["rows"]), 4)
        self.assertIn("Shadow Mode", page.read_text(encoding="utf-8"))
        self.assertNotIn("rows", report)

    def test_check_is_stateless_and_matches_ingest_report(self):
        options = ["--min-pairs", "4", "--min-lower", "0", "--max-new-allows", "1"]
        path = EXAMPLES / "pairs.jsonl"
        result = self.cli("check", path, *options)
        self.assertEqual(result["gate"], "pass")
        self.assertFalse(self.db.exists())
        self.cli("ingest", "review", path)
        self.assertEqual(result, self.cli("report", "review", *options))
        self.assertEqual(self.cli("check", path, expected=1)["gate"], "hold")

    def test_malformed_input_has_distinct_exit_status(self):
        broken = self.root / "invalid.jsonl"
        broken.write_text('{"id": "missing-decisions"}\n', encoding="utf-8")
        self.assertTrue(self.cli("check", broken, expected=2))

    def test_cli_protects_source_and_database_from_output_collisions(self):
        pairs = self.root / "pairs.jsonl"
        source = (EXAMPLES / "pairs.jsonl").read_bytes()
        pairs.write_bytes(source)
        self.cli("ingest", "trial", pairs)
        self.cli("report", "trial", "--html", self.db, expected=2)
        self.cli("check", pairs, "--json", pairs, expected=2)
        self.assertEqual(pairs.read_bytes(), source)
        self.assertEqual(
            self.cli("report", "trial", expected=1)["summary"]["paired"], 4
        )
