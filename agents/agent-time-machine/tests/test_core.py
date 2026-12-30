"""Offline recording, policy replay, journal integrity and CLI acceptance tests."""

from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from agent_time_machine import Diverged, Journal, Session, pairs, record, replay


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def example(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def reserve(facts, session):
    account = session.read("balance", account=facts["account"])
    if account["balance"] >= facts["amount"]:
        session.propose("reserve", account=facts["account"], amount=facts["amount"])
        return {"decision": "allow"}
    return {"decision": "review"}


class RecorderTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.raw = {"balance": 130}
        self.facts = {"account": "fixture", "amount": 90}

        def balance(account):
            self.calls.append(account)
            return self.raw

        self.trace = record(
            "t", self.facts, reserve, readers={"balance": balance}, revision="v1"
        )

    def test_record_replay_roundtrip_no_live_calls_or_mutations(self):
        original = deepcopy(self.trace)
        self.raw["balance"] = 0
        self.facts["amount"] = 1000
        out = replay(json.loads(json.dumps(self.trace)), reserve)
        self.assertEqual(self.calls, ["fixture"])
        self.assertEqual(out["events"], original["events"])
        self.assertFalse(out["output_changed"])
        self.assertFalse(out["intents_changed"])
        self.assertEqual(self.trace["revision"], "v1")
        self.assertIsNotNone(datetime.fromisoformat(self.trace["at"]).tzinfo)
        out["events"][0]["value"]["balance"] = -1
        self.assertEqual(self.trace, original)

    def test_fact_change_can_preserve_output_but_change_the_intent(self):
        out = replay(self.trace, reserve, overrides={"amount": 80})
        self.assertEqual(out["output"], {"decision": "allow"})
        self.assertFalse(out["output_changed"])
        self.assertTrue(out["intents_changed"])
        self.assertEqual(out["events"][-1]["params"]["amount"], 80)
        self.assertEqual(out["previous_intents"][0]["params"]["amount"], 90)

    def test_observation_override_can_prevent_a_write(self):
        out = replay(self.trace, reserve, observations={0: {"balance": 10}})
        self.assertEqual(out["output"], {"decision": "review"})
        self.assertTrue(out["output_changed"])
        self.assertTrue(out["intents_changed"])
        self.assertEqual([e["kind"] for e in out["events"]], ["read"])
        self.assertEqual(self.trace["events"][0]["value"], {"balance": 130})

    def test_duplicate_action_detected_even_when_final_answer_matches(self):
        def twice(facts, session):
            result = reserve(facts, session)
            session.propose("reserve", **facts)
            return result

        out = replay(self.trace, twice)
        self.assertTrue(out["intents_changed"])
        self.assertFalse(out["output_changed"])

    def test_reordered_unused_new_or_modified_reads_diverge(self):
        with self.assertRaises(Diverged):
            replay(self.trace, reserve, overrides={"account": "other"})
        with self.assertRaises(Diverged):
            replay(self.trace, lambda facts, session: "skipped")
        with self.assertRaises(Diverged):
            replay(self.trace, lambda facts, session: session.read("missing"))

        def again(facts, session):
            reserve(facts, session)
            return reserve(facts, session)

        with self.assertRaises(Diverged):
            replay(self.trace, again)

        def sequence(facts, session):
            return [session.read(key) for key in facts["keys"]]

        trace = record(
            "two",
            {"keys": ["a", "b"]},
            sequence,
            readers={"a": lambda: 1, "b": lambda: 2},
        )
        with self.assertRaises(Diverged):
            replay(trace, sequence, overrides={"keys": ["b", "a"]})

    def test_invalid_observation_offsets_and_unregistered_live_reader(self):
        for key in [-1, 1, True, "0"]:
            with self.subTest(offset=key), self.assertRaises(ValueError):
                replay(self.trace, reserve, observations={key: {"balance": 5}})
        with self.assertRaises(ValueError):
            Session().read("not-configured")

    def test_agent_cannot_mutate_original_facts_or_tape_through_input(self):
        def mutate(facts, session):
            facts["amount"] = 0
            account = session.read("balance", account=facts["account"])
            account["balance"] = 0
            return account

        out = replay(self.trace, mutate)
        self.assertEqual(out["facts"], self.facts)
        self.assertEqual(out["events"][0]["value"], {"balance": 130})
        self.assertEqual(out["output"], {"balance": 0})


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.j = Journal(":memory:")
        self.addCleanup(self.j.db.close)
        self.events = [
            json.loads(line)
            for line in (EXAMPLES / "history.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        self.old = example("baseline.json")
        self.new = example("policy.json")
        self.j.ingest(reversed(self.events))

    def test_baseline_policy_reproduction_and_proposed_increase(self):
        report = self.j.run("pilot", self.new, baseline=self.old)
        self.assertEqual(
            report["metrics"], {"cases": 4, "changed": 1, "drift": 0, "new allows": 1}
        )
        self.assertEqual(report["transitions"]["review -> allow"], 1)
        self.assertEqual(
            [row["id"] for row in report["rows"]], ["R1", "R2", "R3", "R4"]
        )
        self.assertEqual(report["rows"][0]["status"], "new allow")
        self.assertEqual(report["rows"][-1]["after"], "review")
        self.assertEqual(
            list(pairs(report))[0],
            {"id": "R1", "group": "web", "reference": "review", "candidate": "allow"},
        )

    def test_fact_overrides_branch_isolation_and_comparison(self):
        changed = example("changes.json")
        pilot = self.j.run("pilot", self.new)
        amended = self.j.run("verification", self.new, changes=changed)
        self.assertEqual(
            self.j.compare("pilot", "verification"),
            [{"id": "R1", "left": "allow", "right": "review"}],
        )
        self.assertTrue(amended["rows"][0]["recorded"]["facts"]["verified"])
        self.assertFalse(amended["rows"][0]["inputs"]["verified"])
        pilot["rows"].clear()
        changed["R1"]["verified"] = True
        self.assertEqual(len(self.j.show("pilot")["rows"]), 4)
        self.assertEqual(self.j.show("verification"), amended)
        self.assertEqual(
            [row["name"] for row in self.j.branches()], ["pilot", "verification"]
        )

    def test_baseline_drift_requires_explicit_review_and_blocks_pair_export(self):
        with self.assertRaisesRegex(ValueError, "baseline"):
            self.j.run("drift", self.new, baseline=self.new)
        self.assertEqual(self.j.branches(), [])
        report = self.j.run("drift", self.new, baseline=self.new, allow_drift=True)
        self.assertEqual(report["metrics"]["drift"], 1)
        self.assertEqual(report["rows"][0]["status"], "drift")
        with self.assertRaises(ValueError):
            list(pairs(report))
        report["rows"].reverse()
        with self.assertRaises(ValueError):
            next(iter(pairs(report)))

    def test_half_open_timezone_aware_selection_and_missing_cases(self):
        report = self.j.run(
            "one",
            self.new,
            since="2026-01-05T03:10:00-05:00",
            until="2026-01-05T09:30:00Z",
        )
        self.assertEqual([r["id"] for r in report["rows"]], ["R1"])
        self.j.run("all", self.new)
        changes = self.j.compare("one", "all")
        self.assertEqual([row["id"] for row in changes], ["R2", "R3", "R4"])
        self.assertTrue(all(row["left"] is None for row in changes))
        for options in [
            {"since": "2026-01-05T03:10:00"},
            {"since": "2026-01-08T08:00:00Z"},
            {"until": "2026-01-05T09:30:00Z", "changes": {"R2": {"amount": 25}}},
            {"since": "2026-01-06T00:00:00Z", "until": "2026-01-06T00:00:00Z"},
            {"changes": {"R1": "invalid"}},
        ]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.j.run("bad", self.new, **options)
        self.assertEqual(len(self.j.branches()), 2)

    def test_duplicate_cases_and_branch_names_never_overwrite_originals(self):
        with self.assertRaises((sqlite3.IntegrityError, ValueError)):
            self.j.ingest([dict(self.events[0], id="R5"), self.events[1]])
        first = self.j.run("locked", self.old)
        self.assertEqual(first["metrics"]["cases"], 4)
        with self.assertRaises((sqlite3.IntegrityError, ValueError)):
            self.j.run("locked", self.new)
        self.assertEqual(self.j.show("locked"), first)
        with self.assertRaises(ValueError):
            self.j.show("unknown")

    def test_invalid_or_empty_batch_is_atomic(self):
        for bad in [
            {"at": "2025-03-01T10:00:00"},
            {"facts": []},
            {"decision": "no"},
            {"decision": []},
            {"group": "  "},
            {"id": ""},
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.j.ingest(
                    [
                        dict(self.events[0], id="extra"),
                        {**self.events[0], "id": "bad", **bad},
                    ]
                )
        with self.assertRaises(ValueError):
            self.j.ingest([])
        self.assertEqual(self.j.run("verify", self.new)["metrics"]["cases"], 4)


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.db = self.root / "journal.db"

    def cli(self, *args, expected=0):
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "agent_time_machine",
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
        if expected:
            self.assertNotIn("Traceback", proc.stderr)
            return proc.stderr
        return json.loads(proc.stdout)

    def test_ingest_replay_show_compare_and_exchange_format(self):
        self.assertEqual(
            self.cli("ingest", EXAMPLES / "history.jsonl"), {"ingested": 4}
        )
        page = self.root / "review.html"
        export = self.root / "pairs.jsonl"
        result = self.cli(
            "replay",
            "pilot",
            EXAMPLES / "policy.json",
            "--baseline",
            EXAMPLES / "baseline.json",
            "--html",
            page,
            "--pairs",
            export,
        )
        self.assertNotIn("rows", result)
        self.assertEqual(result["metrics"]["new allows"], 1)
        self.assertIn("Agent Time Machine", page.read_text(encoding="utf-8"))
        full = self.cli("show", "pilot", "--full")
        self.assertEqual(
            list(pairs(full)),
            [
                json.loads(line)
                for line in export.read_text(encoding="utf-8").splitlines()
            ],
        )
        self.cli(
            "replay",
            "guard",
            EXAMPLES / "policy.json",
            "--changes",
            EXAMPLES / "changes.json",
        )
        self.assertEqual(len(self.cli("list")), 2)
        self.assertEqual(
            self.cli("compare", "pilot", "guard"),
            [{"id": "R1", "left": "allow", "right": "review"}],
        )

    def test_replay_fails_cleanly_before_ingest_and_with_drift(self):
        self.cli("replay", "empty", EXAMPLES / "policy.json", expected=2)
        self.cli("ingest", EXAMPLES / "history.jsonl")
        self.cli(
            "replay",
            "bad",
            EXAMPLES / "policy.json",
            "--baseline",
            EXAMPLES / "policy.json",
            expected=2,
        )
        self.assertEqual(self.cli("list"), [])
        self.cli("show", "unknown", expected=2)

    def test_output_path_collision_prevents_branch_and_protects_database(self):
        self.cli("ingest", EXAMPLES / "history.jsonl")
        path = self.root / "result"
        policy = self.root / "source.json"
        source = (EXAMPLES / "policy.json").read_bytes()
        policy.write_bytes(source)
        for output in [
            ("--pairs", self.db),
            ("--html", policy),
            ("--html", path, "--pairs", path),
        ]:
            with self.subTest(output=output):
                self.cli("replay", "trial", policy, *output, expected=2)
                self.assertEqual(self.cli("list"), [])
                self.assertEqual(policy.read_bytes(), source)
