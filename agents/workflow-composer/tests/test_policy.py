"""Optional contract test. Put the Policy Studio package on PYTHONPATH to enable."""
from importlib.util import find_spec
import runpy
import unittest
from pathlib import Path

from workflow_composer import Engine


@unittest.skipUnless(find_spec("policy_studio"), "Policy Studio is optional")
class PolicyIntegration(unittest.TestCase):
    def test_real_policy_tool(self):
        module = runpy.run_path(str(Path(__file__).resolve().parents[1] / "examples" / "policy_gate.py"))
        runner = Engine().register("policy", module["evaluate"])
        small = runner.run(module["FLOW"], {"amount": 200})
        self.assertEqual(small["status"], "completed")
        self.assertEqual(small["outputs"]["decision"]["rule_id"], "small")
        self.assertEqual(small["outputs"]["decision"]["reason"], "Below limit")
        self.assertTrue(small["outputs"]["decision"]["trace"])
        large = runner.run(module["FLOW"], {"amount": 201})
        self.assertEqual(large["status"], "waiting")
        self.assertEqual(large["outputs"]["decision"]["decision"], "review")
        self.assertNotIn("queue", large["outputs"])
        self.assertIn("queue", runner.resume(large, approve="review")["outputs"])
