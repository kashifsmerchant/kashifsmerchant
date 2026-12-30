"""Declarative, literal-match playbooks. No code execution or custom regex."""
import json
from pathlib import Path
import re

METRICS = {"payment_days": "days", "notice_days": "days", "incident_hours": "hours"}
ALLOWED = {"id", "title", "match", "required", "flag", "owner", "severity", "metric", "min", "max"}


def _string(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 128


def load_policy(path=None):
    path = Path(path) if path else Path(__file__).with_name("default.json")
    if path.stat().st_size > 100_000:
        raise ValueError("Playbook exceeds 100 KB")
    policy = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(policy, dict) or set(policy) != {"name", "rules"} or not _string(policy["name"]):
        raise ValueError("Provide a playbook name and rules")
    rules = policy["rules"]
    if not isinstance(rules, list) or not 1 <= len(rules) <= 50:
        raise ValueError("Provide between one and 50 rules")
    ids = set()
    for index, r in enumerate(rules, 1):
        error = ValueError(f"Invalid playbook rule {index}. Check field names, types, IDs and limits.")
        if not isinstance(r, dict) or set(r) - ALLOWED:
            raise error
        if not all(_string(r.get(k)) for k in ("id", "title", "owner")):
            raise error
        if not re.fullmatch("[a-z][a-z0-9_-]{0,39}", r["id"]) or r["id"] in ids:
            raise error
        ids.add(r["id"])
        for k in ("match", "flag"):
            if k == "flag" and k not in r:
                continue
            if not isinstance(r.get(k), list) or not 1 <= len(r[k]) <= 25 or not all(map(_string, r[k])):
                raise error
        if type(r.get("required", False)) is not bool:
            raise error
        if r.get("severity", "medium") not in ("high", "medium", "low"):
            raise error
        if "metric" in r and (not _string(r["metric"]) or r["metric"] not in METRICS):
            raise error
        for k in ("min", "max"):
            if k in r and ("metric" not in r or type(r[k]) is not int or not 0 <= r[k] <= 10000):
                raise error
        if r.get("min", 0) > r.get("max", 10000):
            raise error
    return policy
