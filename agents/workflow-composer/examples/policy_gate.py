"""Use a local installation of Policy Studio as an optional decision tool."""
from policy_studio import evaluate
from workflow_composer import Engine

POLICY = {
    "version": "v1",
    "default": "review",
    "rules": [{
        "id": "small",
        "when": {"field": "amount", "op": "lte", "value": 200},
        "decision": "allow", "reason": "Below limit",
    }],
}

FLOW = {
    "name": "Refund routing",
    "nodes": [
        {"id": "decision", "tool": "policy", "args": {"policy": POLICY, "facts": {"$ref": "input"}}},
        {
            "id": "review", "tool": "approval", "needs": ["decision"],
            "when": {"left": {"$ref": "nodes.decision.decision"}, "op": "eq", "right": "review"},
            "args": {"message": "Approve this refund for the queue?", "preview": {"$ref": "input"}},
        },
        {
            "id": "queue", "tool": "record", "join": "settled", "needs": ["decision", "review"],
            "when": {
                "left": {"$ref": "nodes.decision.decision"}, "op": "in", "right": ["allow", "review"],
            },
            "args": {"amount": {"$ref": "input.amount"}, "decision": {"$ref": "nodes.decision"}},
        },
    ],
}

if __name__ == "__main__":
    runner = Engine().register("policy", evaluate)
    for amount in (100, 400):
        state = runner.run(FLOW, {"amount": amount})
        print(amount, state["status"], state["outputs"]["decision"]["reason"])
