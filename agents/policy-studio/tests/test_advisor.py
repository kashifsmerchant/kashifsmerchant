import unittest, json
from pathlib import Path
from policy_studio import suggest


class TestAdvice(unittest.TestCase):
    def setUp(self):
        p = Path(__file__).resolve().parents[1] / "examples"
        self.policy = json.loads((p / "baseline.json").read_text())
        self.cases = json.loads((p / "cases.json").read_text())

    def test_change(self):
        out = suggest(
            self.policy, self.cases, "routine", "amount", [110, 150, 200, 300]
        )
        self.assertEqual(out["scores"][0]["value"], 150)
        self.assertEqual(out["scores"][-1]["false_allows"], 1)
        self.assertEqual(out["draft"]["version"], "returns-v1-draft")
        self.assertEqual(self.policy["version"], "returns-v1")

    def test_bad_sweeps(self):
        for values in ([True], [], list(range(101))):
            with self.assertRaises(ValueError):
                suggest(self.policy, self.cases, "routine", "amount", values)
        self.cases[0].pop("expected")
        with self.assertRaises(ValueError):
            suggest(self.policy, self.cases, "routine", "amount", [150])
