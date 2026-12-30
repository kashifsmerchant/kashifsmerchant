"""Portable policy interpreter. No user expression is executed as code."""

import json, math

MISSING = object()
OPS = {"eq", "ne", "lt", "lte", "gt", "gte", "in", "contains", "exists"}
DECISIONS = {"allow", "deny", "review"}


def need(test, message):
    if not test:
        raise ValueError(message)


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        ensure_ascii=False,
    )


def number(x):
    return type(x) is int or type(x) is float and math.isfinite(x)


def same(x, y):
    return (type(x) is type(y) or (number(x) and number(y))) and x == y


def check(expr, depth=0):
    need(depth < 14 and type(expr) is dict, "Invalid or deeply nested condition")
    for op in ("all", "any", "not"):
        if op in expr:
            need(len(expr) == 1, "Compound expression must have one key")
            items = [expr[op]] if op == "not" else expr[op]
            need(isinstance(items, list) and items, "Empty expression")
            for sub in items:
                check(sub, depth + 1)
            return
    need(set(expr) == {"field", "op", "value"}, "Use exactly field, op and value")
    field, op, y = (expr[k] for k in ("field", "op", "value"))
    need(
        isinstance(field, str) and all(part.strip() for part in field.split(".")),
        "Invalid field",
    )
    need(isinstance(op, str) and op in OPS, "Unknown operator")
    if op == "exists":
        need(type(y) is bool, "exists expects a boolean")
    elif op == "in":
        need(
            type(y) is list
            and y
            and all(type(z) in (int, float, bool, str, type(None)) for z in y),
            "in expects a list of scalars",
        )
    elif op in ("lt", "lte", "gt", "gte"):
        need(number(y), "Expected number")
    else:
        need(type(y) in (int, float, bool, str, type(None)), "Expected scalar")


def validate(policy):
    canonical(policy)
    need(
        isinstance(policy, dict) and set(policy) == {"version", "default", "rules"},
        "Expected version, default and rules",
    )
    need(
        isinstance(policy["version"], str) and policy["version"].strip(),
        "Supply a version",
    )
    need(policy["default"] in ("review", "deny"), "Default must be review or deny")
    rules = policy["rules"]
    need(type(rules) is list and 1 <= len(rules) <= 500, "Provide 1–500 ordered rules")
    ids = set()
    for r in rules:
        need(
            type(r) is dict and set(r) == {"id", "when", "decision", "reason"},
            "Invalid rule keys",
        )
        need(
            all(
                isinstance(r[k], str) and r[k].strip()
                for k in ("id", "reason", "decision")
            ),
            "Missing id, reason or decision",
        )
        need(
            r["id"] not in ids and r["decision"] in DECISIONS,
            "Duplicate id or invalid decision",
        )
        ids.add(r["id"])
        check(r["when"])
    return policy


def match(e, facts, observations):
    for group in ("all", "any", "not"):
        if group not in e:
            continue
        if group == "not":
            v = match(e[group], facts, observations)
            return None if v is None else not v
        vs = [match(i, facts, observations) for i in e[group]]
        decisive = group == "any"
        if decisive in vs:
            return decisive
        return None if None in vs else not decisive
    field, op, y = e["field"], e["op"], e["value"]
    x = facts
    for k in field.split("."):
        x = x.get(k, MISSING) if isinstance(x, dict) else MISSING
    result = None
    if op == "exists":
        result = (x is not MISSING) == y
    elif x is not MISSING:
        if op in ("eq", "ne") and (
            type(x) is type(y) or number(x) and number(y) or y is None
        ):
            result = same(x, y) == (op == "eq")
        elif op == "in" and any(
            type(x) is type(z) or number(x) and number(z) for z in y
        ):
            result = any(same(x, z) for z in y)
        elif op == "contains":
            if isinstance(x, list):
                result = any(same(z, y) for z in x)
            elif isinstance(x, str) and isinstance(y, str):
                result = y in x
        elif number(x) and number(y):
            result = {"lt": x < y, "lte": x <= y, "gt": x > y, "gte": x >= y}.get(op)
    observations.append({"field": field, "op": op, "result": result})
    return result


class Policy:
    def __init__(self, policy):
        self.spec = json.loads(canonical(validate(policy)))

    def __call__(self, facts):
        need(isinstance(facts, dict), "Facts must be an object")
        canonical(facts)
        trace = []
        out = dict(
            version=self.spec["version"],
            trace=trace,
            rule_id=None,
            decision=self.spec["default"],
            reason="No matching rule",
        )
        for rule in self.spec["rules"]:
            checks = []
            value = match(rule["when"], facts, checks)
            trace.append(dict(id=rule["id"], result=value, checks=checks))
            if value is False:
                continue
            out.update(
                rule_id=rule["id"], decision=rule["decision"], reason=rule["reason"]
            )
            if value is None:
                out.update(
                    decision="review", reason="Cannot resolve rule with supplied facts"
                )
            break
        return out


def evaluate(policy, facts):
    return Policy(policy)(facts)
