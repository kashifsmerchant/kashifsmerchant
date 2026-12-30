"""Replay an internal renewal-routing rule across seven local agent tools."""

import json
import os
from contextlib import closing
from pathlib import Path

from agent_time_machine import Journal, pairs
from context_detective import diagnose
from contract_navigator import review
from mission_control import Queue, Step, Worker
from policy_studio import evaluate
from shadow_mode import assess
from workflow_composer import Engine

ROOT = Path(os.environ.get("AGENTS_ROOT", Path(__file__).resolve().parent))
DOCUMENTS = ROOT / "contract-navigator" / "examples"
# The switch date and the assistant's three drafts are fictional test inputs.
SWITCH = "2027-01-15"
CASES = [
    {"id": "initial", "date": "2027-01-10", "citation": "supply", "days": 90},
    {"id": "revision", "date": "2027-01-20", "citation": "amendment", "days": 30},
    {"id": "stale", "date": "2027-01-21", "citation": "supply", "days": 90},
]


def policy(relax_renewal):
    rules = [
        {
            "id": "major",
            "when": {"field": "critical", "op": "gt", "value": 0},
            "decision": "deny",
            "reason": "Hold the draft for unresolved high-severity terms.",
        },
        {
            "id": "source",
            "when": {"field": "evidence_ok", "op": "eq", "value": False},
            "decision": "review",
            "reason": "Check the draft against the current revision.",
        },
    ]
    if relax_renewal:
        rules.append(
            {
                "id": "routine",
                "when": {"field": "renewal_only", "op": "eq", "value": True},
                "decision": "allow",
                "reason": "Only standard auto-renewal language is flagged.",
            }
        )
    rules.append(
        {
            "id": "flagged",
            "when": {"field": "flags", "op": "gt", "value": 0},
            "decision": "review",
            "reason": "Procurement should review the flagged terms.",
        }
    )
    return {
        "version": "trial" if relax_renewal else "existing",
        "default": "review",
        "rules": rules,
    }


BASELINE, CANDIDATE = policy(False), policy(True)


def provision():
    """Extract one notice window per fixture and preserve its evidence location."""
    versions = {}
    for name in ("supply", "amendment"):
        result = review(DOCUMENTS / f"{name}.txt")
        clause = next(c for c in result["clauses"] if c["id"] == "renewal")
        # Fail on missing or ambiguous measurements instead of guessing.
        (match,) = clause["matches"]
        (window,) = match["measurements"]
        block = next(b for b in result["evidence"] if b["id"] == match["evidence"])
        validity = (
            {"expires_at": SWITCH} if name == "supply" else {"valid_from": SWITCH}
        )
        versions[name] = {
            "issues": result["issues"],
            "doc": {
                "id": name,
                "source": f"{name}.txt · {block['location']}",
                "text": block["text"],
                "facts": {"notice.days": window["value"]},
                **validity,
            },
        }
    return versions


def check_draft(case, active, versions):
    trace = {
        "id": case["id"],
        "as_of": case["date"],
        "query": "written notice before expiry",
        "retrieved": [case["citation"]],
        "required_sources": [active],
        "claims": [
            {
                "text": f"Give {case['days']} days of notice.",
                "citations": [case["citation"]],
                "facts": {"notice.days": case["days"]},
            }
        ],
    }
    report = diagnose([trace], [v["doc"] for v in versions.values()])
    issues = versions[active]["issues"]
    findings = sorted(report["summary"]["issue_counts"])
    return {
        "facts": {
            "critical": sum(i["severity"] == "high" for i in issues),
            "flags": len(issues),
            "renewal_only": len(issues) == 1
            and issues[0]["id"] == "renewal"
            and issues[0]["reason"] == "language",
            "evidence_ok": not findings and report["summary"]["supported"] == 1,
        },
        "context_findings": findings,
        "reference": versions[active]["doc"]["source"],
    }


FLOW = {
    "name": "Procurement reminder review",
    "nodes": [
        {"id": "version", "tool": "revision", "args": {"day": {"$ref": "input.date"}}},
        {
            "id": "audit",
            "tool": "audit",
            "needs": ["version"],
            "args": {"case": {"$ref": "input"}, "active": {"$ref": "nodes.version"}},
        },
        {
            "id": "routing",
            "tool": "routing",
            "needs": ["audit"],
            "args": {"policy": BASELINE, "facts": {"$ref": "nodes.audit.facts"}},
        },
    ],
}


def run():
    versions = provision()
    engine = Engine()
    engine.register("revision", lambda day: "supply" if day < SWITCH else "amendment")
    engine.register("audit", lambda case, active: check_draft(case, active, versions))
    engine.register("routing", evaluate)

    def handler(job, heartbeat):
        if job["approval"]:
            return Step.done(
                {**job["state"]["packet"], "operator": job["approval"]["action"]}
            )
        state = engine.run(FLOW, job["payload"])
        if state["status"] != "completed":
            raise RuntimeError("Incomplete evaluation")
        output = state["outputs"]
        route = output["routing"]
        packet = {
            **output["audit"],
            "decision": route["decision"],
            "reason": route["reason"],
        }
        if route["decision"] == "review":
            return Step.approval(
                {"packet": packet}, {"draft": job["id"], "review": packet}
            )
        return Step.done(packet)

    queue = Queue(":memory:")
    journal = Journal(":memory:")
    observed = []
    with closing(queue.db), closing(journal.db):
        worker = Worker(queue, {"renewal": handler})
        for case in CASES:
            queue.submit("renewal", case, id=case["id"], max_attempts=1)
            job = worker.once()
            if job["status"] not in {"done", "waiting"}:
                raise RuntimeError(f"Job {case['id']} stopped with {job['error']}")
            packet = (
                job["result"] if job["status"] == "done" else job["state"]["packet"]
            )
            observed.append(
                {
                    "id": case["id"],
                    "at": case["date"] + "T12:00:00Z",
                    "decision": packet["decision"],
                    "facts": packet["facts"],
                    "queue": job["status"],
                    "source": packet["reference"],
                    "findings": packet["context_findings"],
                    "reason": packet["reason"],
                }
            )
        journal.ingest(observed)
        branch = journal.run("renewal-exception", CANDIDATE, baseline=BASELINE)
        gate = assess(list(pairs(branch)))
        return {
            "observations": observed,
            "replay": [
                {"id": row["id"], "before": row["before"], "after": row["after"]}
                for row in branch["rows"]
            ],
            "gate": gate["gate"],
            "new_allows": gate["summary"]["new_allows"],
            "reasons": gate["reasons"],
        }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
