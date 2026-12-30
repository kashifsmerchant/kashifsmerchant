"""Run a policy queue with Policy Studio installed. No transactions are executed."""

from mission_control import Queue, Worker, Step
from policy_studio import evaluate


def decide(job, heartbeat):
    if job["approval"]:
        return Step.done({"human_decision": job["approval"]})
    out = evaluate(job["payload"]["policy"], job["payload"]["facts"])
    if out["decision"] == "review":
        return Step.approval(
            {}, {"facts": job["payload"]["facts"], "reason": out["reason"]}
        )
    return Step.done(out)


if __name__ == "__main__":
    q = Queue("review.sqlite3")
    policy = {
        "version": "limit1",
        "default": "review",
        "rules": [
            {
                "id": "limit",
                "when": {"field": "amount", "op": "gt", "value": 1000},
                "decision": "deny",
                "reason": "Above limit",
            }
        ],
    }
    q.submit("policy", {"facts": {"amount": 120}, "policy": policy})
    print(Worker(q, {"policy": decide}).once())
