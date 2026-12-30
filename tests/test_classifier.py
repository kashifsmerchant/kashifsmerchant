"""Verify the optional SDK example with a fake HTTP connection only."""
import json
from unittest import TestCase
from unittest.mock import patch

from examples.local_classifier import FLOW, classify_with
from workflow_composer import Engine


class ClassifierTests(TestCase):
    @patch("examples.local_classifier.HTTPConnection")
    def test_allowlist_and_human_gate(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({
            "done": True, "response": '{"label":"billing"}',
        }).encode()
        engine = Engine().register("classify", classify_with("local"))
        run = engine.run(FLOW, {"ticket": "An invoice", "secret": "keep-private"})
        self.assertEqual(run["status"], "waiting")
        self.assertNotIn("assignment", run["outputs"])
        self.assertEqual(run["outputs"]["suggestion"], "billing")
        connection.assert_called_once_with("127.0.0.1", 11434, timeout=30)
        self.assertNotIn("keep-private", connection.return_value.request.call_args.args[2])
        approved = engine.resume(run, approve="confirm")
        self.assertEqual(approved["outputs"]["assignment"]["queue"], "billing")

    @patch("examples.local_classifier.HTTPConnection")
    def test_invalid_model_replies_go_to_review(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        classify = classify_with("local")
        for invalid in [
            "billing", '{"label":"other"}', '{"label":"billing","extra":1}',
            '{"label":"support","label":"billing"}', '["support"]', "x" * 300,
        ]:
            response.read.return_value = json.dumps({"done": True, "response": invalid}).encode()
            self.assertEqual(classify("ticket"), "review")

    @patch("examples.local_classifier.HTTPConnection")
    def test_service_outage_stops_pipeline(self, connection):
        connection.return_value.request.side_effect = ConnectionRefusedError
        engine = Engine().register("classify", classify_with("local"))
        result = engine.run(FLOW, {"ticket": "Missing order"})
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("assignment", result["outputs"])
