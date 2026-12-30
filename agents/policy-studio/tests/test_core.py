"""Regression coverage for the interpreter, release registry and installed module CLI."""

from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from policy_studio import Policy, Registry, evaluate, impact, validate

ROOT = Path(__file__).resolve().parents[1]


def example(name):
    return json.loads((ROOT / "examples" / f"{name}.json").read_text(encoding="utf-8"))


def check(op, value, field="request.total"):
    return {"field": field, "op": op, "value": value}


def single(expr):
    return {
        "version": "r1",
        "default": "deny",
        "rules": [
            {"id": "route", "when": expr, "decision": "allow", "reason": "In scope"}
        ],
    }


class RuleTests(unittest.TestCase):
    def test_order_and_private_trace(self):
        facts = {
            "blocked": True,
            "amount": 98,
            "verified": True,
            "memo": "Private details",
        }
        verdict = evaluate(example("policy"), facts)
        self.assertEqual(verdict["decision"], "deny")
        self.assertEqual([r["id"] for r in verdict["trace"]], ["restricted"])
        self.assertNotIn("Private details", json.dumps(verdict))
        self.assertEqual(verdict["trace"][0]["checks"][0]["field"], "blocked")

    def test_unresolved_earlier_rule_blocks_later_allow(self):
        for facts in (
            {"amount": 10, "verified": True},
            {"amount": 10, "verified": True, "blocked": "false"},
        ):
            result = evaluate(example("policy"), facts)
            self.assertEqual(result["decision"], "review")
            self.assertEqual(result["rule_id"], "restricted")
            self.assertIsNone(result["trace"][-1]["result"])

    def test_typed_operators(self):
        probes = [
            ("lt", 5, 5, "deny"),
            ("lte", 5, 5, "allow"),
            ("gt", 5, 5.1, "allow"),
            ("gte", 5, 4.9, "deny"),
            ("eq", 5.0, 5, "allow"),
            ("ne", 5, 5.0, "deny"),
            ("eq", True, 1, "review"),
            ("lte", 10, False, "review"),
            ("in", [True], 1, "review"),
            ("in", [1, 5], 5.0, "allow"),
            ("in", ["A", "B"], "C", "deny"),
            ("contains", "ops", ["ops", "sales"], "allow"),
            ("contains", "ops", "devops", "allow"),
            ("contains", 1, {}, "review"),
            ("exists", True, None, "allow"),
            ("eq", None, None, "allow"),
        ]
        for op, value, fact, expected in probes:
            with self.subTest(op=op, value=value, fact=fact):
                policy = single(check(op, value))
                self.assertEqual(
                    evaluate(policy, {"request": {"total": fact}})["decision"], expected
                )

    def test_missing_is_distinct_from_null(self):
        condition = single(check("exists", False))
        self.assertEqual(evaluate(condition, {})["decision"], "allow")
        self.assertEqual(
            evaluate(condition, {"request": {"total": None}})["decision"], "deny"
        )
        self.assertEqual(evaluate(single(check("eq", None)), {})["decision"], "review")

    def test_three_valued_logic(self):
        unknown = check("eq", 1, "missing")
        yes, no = check("eq", 1), check("eq", 2)
        for expression, expected in [
            ({"not": unknown}, "review"),
            ({"not": no}, "allow"),
            ({"all": [unknown, no]}, "deny"),
            ({"all": [unknown, yes]}, "review"),
            ({"any": [unknown, yes]}, "allow"),
            ({"any": [unknown, no]}, "review"),
            ({"all": [yes, {"any": [unknown, {"not": no}]}]}, "allow"),
        ]:
            result = evaluate(single(expression), {"request": {"total": 1}})
            self.assertEqual(result["decision"], expected, expression)

    def test_policy_snapshot_cannot_be_changed_through_source(self):
        policy = example("policy")
        compiled = Policy(policy)
        policy["rules"][0]["decision"] = "allow"
        self.assertEqual(compiled({"blocked": True})["decision"], "deny")

    def test_invalid_expressions(self):
        depth = check("eq", "x")
        for _ in range(20):
            depth = {"not": depth}
        for bad in (
            depth,
            {"any": []},
            {"all": [check("eq", 2)], "extra": 1},
            check("exists", 1),
            check("gte", True),
            check("in", []),
            check("in", [[3]]),
            check("eq", 1, "account..tier"),
            check("multiply", 2),
            check("lt", float("inf")),
        ):
            with self.subTest(expr=bad), self.assertRaises(ValueError):
                validate(single(bad))

    def test_invalid_policy_and_nonfinite_facts(self):
        bad = example("policy")
        bad["rules"].append(deepcopy(bad["rules"][0]))
        for p in [
            bad,
            {**example("policy"), "default": "allow"},
            {**example("policy"), "version": "  "},
            {**example("policy"), "rules": []},
        ]:
            with self.assertRaises(ValueError):
                validate(p)
        for facts in ([], {"amount": float("nan")}):
            with self.assertRaises(ValueError):
                evaluate(example("policy"), facts)


class ImpactTests(unittest.TestCase):
    def test_baseline_reports_delta_and_unlabeled(self):
        cases = example("cases")
        del cases[2]["expected"]
        cases[1]["expected"] = "review"
        result = impact(example("policy"), cases, example("baseline"))
        self.assertEqual(result["changed"], 1)
        self.assertEqual(result["failures"], 1)
        self.assertEqual(result["unlabeled"], 1)
        self.assertEqual(result["uncovered"], [])
        self.assertEqual(result["rows"][0]["before"], "review")
        self.assertEqual(result["rows"][0]["decision"], "allow")

    def test_unknown_result_is_not_rule_coverage(self):
        result = impact(example("policy"), [example("cases")[3]])
        self.assertEqual(result["failures"], 0)
        self.assertCountEqual(result["uncovered"], ["restricted", "routine"])

    def test_case_validation(self):
        one = example("cases")[0]
        for suite in (
            [],
            [one, one],
            [{**one, "expected": "maybe"}],
            [{"id": "empty"}],
        ):
            with self.assertRaises(ValueError):
                impact(example("policy"), suite)


class RegistryTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.db"
        self.a, self.b = Registry(self.path), Registry(self.path)
        self.addCleanup(self.a.db.close)
        self.addCleanup(self.b.db.close)
        self.rules = example("policy")
        self.cases = example("cases")

    def test_blocked_changes_never_become_visible(self):
        unlabeled = deepcopy(self.cases)
        del unlabeled[0]["expected"]
        failing = deepcopy(self.cases)
        failing[0]["expected"] = "deny"
        for suite in (unlabeled, failing, self.cases[:1]):
            with self.assertRaises(ValueError):
                self.a.release(self.rules, suite, "reviewer", 0)
            self.assertEqual(self.b.history(), [])
            with self.assertRaises(ValueError):
                self.b.get(self.rules["version"])
        self.assertEqual(
            self.a.release(self.rules, self.cases, "reviewer", 0)["seq"], 1
        )

    def test_immutable_versions_and_stale_writers(self):
        self.a.release(self.rules, self.cases, "reviewer A", 0)
        updated = {**self.rules, "version": "returns-v3"}
        with self.assertRaises(ValueError):
            self.b.release(updated, self.cases, "reviewer B", 0)
        with self.assertRaises((ValueError, sqlite3.IntegrityError)):
            self.b.release(self.rules, self.cases, "reviewer B", 1)
        self.assertEqual(len(self.a.history()), 1)
        self.assertEqual(self.b.release(updated, self.cases, "reviewer B", 1)["seq"], 2)
        self.assertEqual(self.a.get(), updated)
        self.assertEqual(self.a.get(self.rules["version"]), self.rules)

    def test_rollback_retests_and_appends_history(self):
        baseline = example("baseline")
        cases = deepcopy(self.cases)
        cases[0]["facts"]["amount"] = 80
        self.a.release(baseline, cases, "reviewer", 0)
        self.a.release(self.rules, self.cases, "reviewer", 1)
        with self.assertRaises(ValueError):
            self.a.release(
                baseline["version"], self.cases, "reviewer", 2, rollback=True
            )
        self.assertEqual(self.b.get(), self.rules)
        result = self.a.release(
            baseline["version"], cases, "reviewer", 2, rollback=True
        )
        self.assertEqual(result["seq"], 3)
        self.assertEqual(self.b.get(), baseline)
        self.assertEqual(
            [r["kind"] for r in self.b.history()], ["rollback", "publish", "publish"]
        )
        self.assertNotIn("rows", self.b.history()[0]["checks"])

    def test_actor_and_sequence_validation(self):
        for actor, seq in (("  ", 0), ("reviewer", False), ("reviewer", -1)):
            with self.assertRaises(ValueError):
                self.a.release(self.rules, self.cases, actor, seq)
        self.assertFalse(self.a.history())


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def invoke(self, *args, code=0):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "policy_studio",
                "--db",
                str(self.directory / "local.sqlite3"),
                *args,
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        if code == 2:
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        return json.loads(result.stdout)

    def test_validate_evaluate_and_impact(self):
        file = self.directory / "input.json"
        file.write_text(json.dumps(example("cases")[0]["facts"]), encoding="utf-8")
        self.assertTrue(self.invoke("validate", "examples/policy.json")["valid"])
        self.assertEqual(
            self.invoke("evaluate", "examples/policy.json", str(file))["decision"],
            "allow",
        )
        result = self.invoke(
            "test",
            "examples/policy.json",
            "examples/cases.json",
            "--baseline",
            "examples/baseline.json",
        )
        self.assertEqual(result["changed"], 1)
        failed = self.invoke(
            "test", "examples/baseline.json", "examples/cases.json", code=1
        )
        self.assertEqual(failed["failures"], 1)
        file.write_text("{bad input", encoding="utf-8")
        self.invoke("validate", str(file), code=2)

    def test_publish_history_export_and_rollback(self):
        release = [
            "publish",
            "examples/policy.json",
            "examples/cases.json",
            "--actor",
            "reviewer",
            "--seq",
            "0",
        ]
        self.assertEqual(self.invoke(*release)["seq"], 1)
        self.invoke(*release, code=2)
        self.assertEqual(self.invoke("export"), example("policy"))
        self.invoke(
            "rollback",
            "missing",
            "examples/cases.json",
            "--actor",
            "reviewer",
            "--seq",
            "1",
            code=2,
        )
        self.assertEqual(len(self.invoke("history")), 1)


if __name__ == "__main__":
    unittest.main()
