"""Find a candidate numeric threshold without publishing it."""

from .rules import validate, need, number
from .studio import impact
from copy import deepcopy


def _leaves(expr):
    for op in ("any", "all"):
        if op in expr:
            for child in expr[op]:
                yield from _leaves(child)
            return
    if "not" in expr:
        yield from _leaves(expr["not"])
    else:
        yield expr


def suggest(policy, cases, rule_id, field, values, operator="lte"):
    """Minimize false allows, then other mismatches, then distance from current limit."""
    validate(policy)
    need(
        type(values) is list
        and 1 <= len(values) <= 100
        and all(number(x) for x in values),
        "Supply 1–100 numeric thresholds",
    )
    draft = deepcopy(policy)
    matches = [
        leaf
        for r in draft["rules"]
        if r["id"] == rule_id
        for leaf in _leaves(r["when"])
        if leaf["field"] == field
        and leaf["op"] == operator
        and operator in ("lte", "lt", "gte", "gt")
    ]
    need(
        len(matches) == 1,
        "Expected a single numeric comparison in the selected rule for this field",
    )
    leaf = matches[0]
    old = leaf["value"]
    scores = []
    for value in dict.fromkeys([old, *values]):
        leaf["value"] = value
        report = impact(draft, cases)
        need(not report["unlabeled"], "Label every tuning case")
        scores.append(
            dict(
                value=value,
                false_allows=sum(
                    r["decision"] == "allow" and not r["passed"] for r in report["rows"]
                ),
                errors=report["failures"],
                uncovered=report["uncovered"],
            )
        )
    scores.sort(key=lambda s: (s["false_allows"], s["errors"], abs(s["value"] - old)))
    leaf["value"] = scores[0]["value"]
    draft["version"] += "-draft"
    return {"prior": old, "scores": scores, "draft": draft}
