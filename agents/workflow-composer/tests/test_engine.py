from copy import deepcopy
import json
from pathlib import Path
import unittest

from workflow_composer import Engine, TransientError, WorkflowError
from workflow_composer.storage import loads, read

ROOT = Path(__file__).resolve().parents[1]
FLOW = read(ROOT / "workflow_composer" / "sample.json")
DATA = read(ROOT / "workflow_composer" / "input.json")


def flow(*nodes):
    return {"nodes": list(nodes)}


def node(name="hello", tool="record", **extras):
    return dict(id=name, tool=tool, **extras)


class ValidateTests(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()

    def test_topological_order_is_stable(self):
        nodes = (node("end", needs=["a", "b"]), node("b"), node("a"))
        self.assertEqual(self.engine.validate(flow(*nodes)), ["b", "a", "end"])
        self.assertEqual(self.engine.run(flow(*nodes), {})["status"], "completed")

    def test_malformed_graphs(self):
        invalid = [
            {}, [], flow(), flow(node("a"), node("a")), flow(node("3")), flow(None),
            flow(node("a", needs=["a"])), flow(node("a", needs=["b"])),
            flow(node("a"), node("b", needs=["a", "a"])),
            flow(node("a", needs=["b"]), node("b", needs=["a"])),
            flow(node(tool="unknown")), flow(node(tool="sum")), flow(node(extra=True)),
            flow(node(when={})), flow(node(when={"left": 1, "op": "bad", "right": 0})),
            flow(node(args=[])), flow(node(join="anything")), flow(node(retries=6)),
            flow(node(args={"$ref": "input"})), flow(node(retries=True)),
            flow(node(args={"x": {"$ref": "input.foo", "bar": 10}})),
            flow(node(args={"x": {"$ref": "env.HOME"}})),
            flow(node(args={"x": [{"$ref": "nodes.end"}]}), node("end")),
            flow(*(node(f"n{i}") for i in range(101))),
        ]
        for item in invalid:
            with self.subTest(item=item), self.assertRaises(WorkflowError):
                self.engine.validate(item)

    def test_json_limits(self):
        for value in [float("inf"), {"data": "x" * 1048576}, {17: None}, ("a", "b")]:
            with self.assertRaises(WorkflowError):
                self.engine.run(flow(node()), value)
        with self.assertRaises(WorkflowError):
            loads('{"a":1, "a":2}')

    def test_registration(self):
        for name, fn in [("approval", print), ("bad id", print), ("external", 1)]:
            with self.assertRaises(WorkflowError):
                self.engine.register(name, fn)


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.engine = Engine()

    def test_manual_branch_with_serialized_checkpoint(self):
        result = self.engine.run(FLOW, DATA)
        self.assertEqual(result["status"], "waiting")
        self.assertEqual(result["current"], "review")
        self.assertEqual(result["outputs"]["balance"], 1260)
        self.assertNotIn("export_batch", result["outputs"])
        resumed = self.engine.resume(json.loads(json.dumps(result)), approve="review")
        self.assertEqual(resumed["status"], "completed")
        self.assertEqual(result["status"], "waiting")
        self.assertEqual(resumed["nodes"]["automatic"]["status"], "skipped")
        batch = resumed["outputs"]["export_batch"]
        self.assertTrue(batch["review"]["approved"])
        self.assertEqual(len(batch["invoices"]), 2)
        self.assertIsNone(batch["automatic"])
        self.assertEqual(resumed["nodes"]["balance"]["attempts"], 1)
        self.assertIn("Approved", [event["detail"] for event in resumed["history"]])
        with self.assertRaises(WorkflowError):
            self.engine.resume(resumed, approve="review")

    def test_rejection_and_invalid_resume(self):
        state = self.engine.run(FLOW, DATA)
        for kwargs in [{}, {"approve": "balance"}, {"retry": True}, {"approve": "review", "reject": "review"}]:
            with self.assertRaises(WorkflowError):
                self.engine.resume(state, **kwargs)
        stopped = self.engine.resume(state, reject="review")
        self.assertEqual(stopped["status"], "rejected")
        self.assertNotIn("export_batch", stopped["outputs"])
        with self.assertRaises(WorkflowError):
            self.engine.resume(stopped, retry=True)
        state["input"]["limit"] = 0
        with self.assertRaises(WorkflowError):
            self.engine.resume(state, approve="review")

    def test_automatic_branch_and_skip_propagation(self):
        flow_def = deepcopy(FLOW)
        flow_def["nodes"].append(node("notification", needs=["review"]))
        result = self.engine.run(flow_def, dict(DATA, limit=1260))
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["nodes"]["notification"]["status"], "skipped")
        self.assertEqual(result["outputs"]["export_batch"]["automatic"]["policy"], "Within limit")

    def test_transient_retries(self):
        seen = []

        def flaky():
            seen.append(True)
            if len(seen) <= 2:
                raise TransientError("Try later")
            return 3

        self.engine.register("flaky", flaky)
        result = self.engine.run(flow(node(tool="flaky", retries=2)), {})
        self.assertEqual(result["nodes"]["hello"]["attempts"], 3)
        self.assertEqual(result["outputs"]["hello"], 3)
        self.assertEqual(len(seen), 3)

    def test_failed_node_retries_without_replaying_work(self):
        counter = []

        def broken():
            counter.append(1)
            raise RuntimeError("offline")

        self.engine.register("client", broken)
        spec = flow(node("first"), node("call", tool="client", retries=2, needs=["first"]))
        failed = self.engine.run(spec, {})
        self.assertEqual(len(counter), 1)
        self.assertIn("offline", failed["nodes"]["call"]["error"])
        recovered = Engine().register("client", lambda: "ready").resume(failed, retry=True)
        self.assertEqual(recovered["status"], "completed")
        self.assertEqual(recovered["nodes"]["first"]["attempts"], 1)
        self.assertEqual(recovered["nodes"]["call"]["attempts"], 2)

    def test_interrupted_checkpoint_after_tool_completion(self):
        snapshots = []
        self.engine.run(flow(node()), {}, checkpoint=lambda s: snapshots.append(deepcopy(s)))
        resumed = self.engine.resume(snapshots[1], retry=True)
        self.assertEqual(resumed["nodes"]["hello"]["attempts"], 1)
        resumed = self.engine.resume(snapshots[0], retry=True)
        self.assertEqual(resumed["nodes"]["hello"]["attempts"], 2)

    def test_references_are_data_not_expressions(self):
        spec = flow(node(args={"x": {"$ref": "input.list.0"}}))
        payload = {"$ref": "input.secret"}
        result = self.engine.run(spec, {"list": [payload], "secret": "private"})
        self.assertEqual(result["outputs"]["hello"]["x"], payload)
        self.assertEqual(self.engine.run(spec, {})["status"], "failed")

    def test_mutating_tool_does_not_change_inputs(self):
        def mutate(value):
            value.pop()
            return value
        self.engine.register("mutate", mutate)
        result = self.engine.run(flow(node(tool="mutate", args={"value": {"$ref": "input"}})), [1])
        self.assertEqual(result["input"], [1])
        self.assertEqual(result["outputs"]["hello"], [])

    def test_projection_and_count(self):
        spec = flow(
            node("keep", "project", args={"rows": {"$ref": "input.invoices"}, "fields": ["status"]}),
            node("groups", "count_by", args={"rows": {"$ref": "nodes.keep"}, "field": "status"}, needs=["keep"])
        )
        result = self.engine.run(spec, DATA)
        self.assertEqual(result["outputs"]["groups"], {"paid": 1, "open": 2})
        self.assertEqual(result["outputs"]["keep"][0], {"status": "open"})

    def test_ticket_agent(self):
        spec = read(ROOT / "examples" / "triage.json")
        output = self.engine.run(spec, read(ROOT / "examples" / "ticket.json"))
        self.assertEqual(output["outputs"]["handoff"]["destination"], "billing")
        for text in ["Charge question", "Invoice error"]:
            fallback = self.engine.run(spec, {"ticket": text})
            self.assertEqual(fallback["status"], "waiting")
            self.assertEqual(fallback["outputs"]["router"]["route"], "review")
