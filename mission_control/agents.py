"""Example workers consume submitted records. No remote tools or commands."""

from .queue import Step, check, text
from collections import Counter
import re


def reconcile(job, heartbeat):
    """Incrementally reconcile a ledger and emit an approved exception list."""
    items = job["payload"]["invoices"]
    check(type(items) is list and items, "Missing invoices")
    state = job["state"]
    if job["approval"]:
        return Step.done(
            {
                "approved_by": job["approval"]["actor"],
                "exceptions": job["approval"]["proposal"]["exceptions"],
            }
        )
    i = state.get("index", 0)
    changes = state.get("exceptions", [])
    seen = set(state.get("seen", []))
    for row in items[i : i + 100]:
        key = text(row["id"])
        check(key not in seen, "Duplicate invoice")
        seen.add(key)
        for k in ("due_cents", "paid_cents"):
            check(
                type(row[k]) is int and row[k] >= 0,
                "Expected nonnegative integer cents",
            )
        delta = row["due_cents"] - row["paid_cents"]
        if delta:
            changes.append({"id": key, "balance_cents": delta})
    if i + 100 < len(items):
        return Step.advance(
            {"index": i + 100, "exceptions": changes, "seen": sorted(seen)},
            f"Checked {i + 100} invoices",
        )
    return (
        Step.approval({"checked": len(items)}, {"exceptions": changes})
        if changes
        else Step.done({"exceptions": []})
    )


def route(job, heartbeat):
    """Route incoming text using transparent domain vocabularies, escalating ties."""
    data = job["payload"]
    mapping = data["routes"]
    check(type(mapping) is dict and mapping, "Supply routes")
    tokens = Counter(re.findall(r"\w+", data["message"].casefold()))
    scores = {}
    for label, terms in mapping.items():
        check(type(terms) is list and terms, "Routes need keywords")
        scores[text(label)] = sum(
            tokens[word] for word in set(text(t).casefold() for t in terms)
        )
    best = max(scores.values())
    winners = [k for k, v in scores.items() if v == best and v > 0]
    return Step.done(
        {
            "route": winners[0] if len(winners) == 1 else None,
            "manual_review": len(winners) != 1,
            "scores": scores,
        }
    )


BUILTINS = {"reconcile": reconcile, "route": route}
