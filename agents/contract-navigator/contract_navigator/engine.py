"""Independent, repeatable rules with source pointers and conservative date arithmetic."""
from __future__ import annotations

from datetime import date, timedelta
from hashlib import sha256
import json
import re

from .ingest import ingest
from .policy import METRICS, load_policy

MONTHS = "January February March April May June July August September October November December".split()
MONTH = {key.lower(): n for n, m in enumerate(MONTHS, 1) for key in (m, m[:3])}
MONTH["sept"] = 9
DATE = re.compile(
    r"\b(?:\d{4}-\d\d-\d\d|(?:" + "|".join(MONTH) +
    r")\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}|\d{1,2}/\d{1,2}/\d{2,4})\b", re.I
)
KIND = re.compile(
    r"\b(?P<start>effective(?: date| on| as of)?|takes effect|commences)\b"
    r"|\b(?P<end>expires?|expiration date|term ends|expiry date|end date)\b"
    r"|\b(?P<due>no later than|due(?: by| on)?|pay by|deliver by|must be received by)\b"
    r"|\b(?P<renew>renews on|renewal date)\b", re.I
)
LABELS = {"start": "Effective date", "end": "Term end",
          "due": "Explicit deadline", "renew": "Renewal date", "other": "Date mention"}
NUMBER = r"(?<![\d.,-])(\d{1,4})(?![\d.,]\d)"
MEASURE = {
    "payment_days": re.compile(
        r"\bnet[ -]?" + NUMBER + r"\b|\b(?:within|due in|payment terms\s*[:=-]?)\s*"
        + NUMBER + r"\s+(?:calendar\s+)?days?\b", re.I
    ),
    "notice_days": re.compile(
        NUMBER + r"\s+(?:calendar\s+)?days?['’]?\s+(?:prior\s+)?(?:written\s+)?notice\b"
        r"|\bnotice\b[^.;!?]{0,60}?" + NUMBER + r"\s+(?:calendar\s+)?days?\s+(?:before|prior to|in advance)", re.I
    ),
    "incident_hours": re.compile(
        r"\b(?:within|no later than|in|not later than)\s+" + NUMBER + r"\s+hours?\b", re.I
    ),
}
POLICY_LIMIT = 10_000


def _literal(phrases):
    return re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, phrases)) + r")(?!\w)", re.I)


def _date(token):
    if "/" in token:
        raise ValueError("Ambiguous numeric date")
    if "-" in token:
        return date.fromisoformat(token)
    month, day, year = token.lower().replace(".", "").replace(",", "").split()
    return date(int(year), MONTH[month], int(re.match(r"\d+", day).group()))


def _dates(block, warnings):
    text = block["text"]
    previous = 0
    for m in DATE.finditer(text):
        context = text[max(previous, m.start()-65):m.start()]
        previous = m.end()
        context = re.split(r"[.;?!]\s+", context)[-1]
        anchors = list(KIND.finditer(context))
        kind = anchors[-1].lastgroup if anchors else "other"
        try:
            value = _date(m.group())
        except ValueError:
            warnings.append(f"{block['id']} · Verify the unresolved date {m.group()}.")
            continue
        yield {"label": LABELS[kind], "kind": kind, "date": value.isoformat(),
               "evidence": [block["id"]], "basis": m.group()}


def _matches(rule, blocks):
    matcher = _literal(rule["match"])
    flagger = _literal(rule["flag"]) if rule.get("flag") else None
    metric = rule.get("metric")
    for b in blocks:
        text = b["text"]
        if not matcher.search(text):
            continue
        values, flags = [], []
        if flagger:
            flags = sorted({m.group() for m in flagger.finditer(text)})
        if metric:
            for statement in re.split(r"(?<=[.!?;])\s+", text):
                if not matcher.search(statement):
                    continue
                for hit in MEASURE[metric].finditer(statement):
                    value = int(next(g for g in hit.groups() if g is not None))
                    values.append({"value": value, "unit": METRICS[metric], "phrase": hit.group()})
        yield {"evidence": b["id"], "flags": flags, "measurements": values}


def _findings(rule, matches):
    if not matches and rule.get("required"):
        yield "missing", "Required topic not detected. Check terminology and attachments.", []
    if matches and rule.get("metric") and not any(m["measurements"] for m in matches):
        yield "unmeasured", "No supported time window found. Verify the obligation manually.", [
            m["evidence"] for m in matches]
    for m in matches:
        if m["flags"]:
            yield "language", "Review flagged language — " + ", ".join(m["flags"]), [m["evidence"]]
        for item in m["measurements"]:
            value, unit = item["value"], item["unit"]
            for k, label in (("min", "minimum"), ("max", "maximum")):
                if k in rule and (value < rule[k] if k == "min" else value > rule[k]):
                    relation = "below" if k == "min" else "above"
                    yield k, f"{value} {unit} is {relation} the {label} of {rule[k]} {unit}.", [m["evidence"]]


def _notice(dates, clauses, blocks, warnings):
    windows = [(m["evidence"], v["value"]) for c in clauses if c["metric"] == "notice_days"
               for m in c["matches"] for v in m["measurements"]]
    if not windows:
        return
    anchors = [d for d in dates if d["kind"] == "end"]
    if len(set(d["date"] for d in anchors)) != 1 or len(set(w[1] for w in windows)) != 1:
        warnings.append("Notice deadline omitted. Verify the term end and notice window.")
        return
    key, days = windows[0]
    if any(re.search(r"\b(?:business days?|after (?:the )?(?:expiry|expiration|term end))\b", blocks[k], re.I)
           for k, _ in windows):
        warnings.append("Notice deadline omitted. Verify business days and anchor wording.")
        return
    anchor = anchors[0]
    end = date.fromisoformat(anchor["date"])
    starts = {date.fromisoformat(d["date"]) for d in dates if d["kind"] == "start"}
    if (not days or end.toordinal() <= days or any(s >= end for s in starts)):
        warnings.append("Notice deadline omitted. Inconsistent dates or unsupported counting rule.")
        return
    due = end - timedelta(days=days)
    if any(due < s for s in starts):
        warnings.append("Notice deadline precedes the effective date. Verify the term and window.")
        return
    dates.append({"label": "Review non-renewal notice", "kind": "derived",
                  "date": due.isoformat(), "evidence": list(dict.fromkeys(anchor["evidence"] + [key])),
                  "basis": f"{end} minus {days} calendar days. Confirm notice and receipt terms."})


def review(path, playbook=None):
    """Return a serializable record. Missing topics carry no fabricated citations."""
    policy = load_policy(playbook)
    source = ingest(path)
    blocks = source.pop("blocks")
    warnings = source.pop("warnings")
    dates = [d for b in blocks for d in _dates(b, warnings)]
    clauses, issues = [], []
    total = 0
    for rule in policy["rules"]:
        matches = list(_matches(rule, blocks))
        total += len(matches)
        if total > POLICY_LIMIT:
            raise ValueError("Too many matching passages. Narrow the playbook or split the input.")
        common = {k: rule[k] for k in ("id", "title", "owner")}
        clauses.append({**common, "metric": rule.get("metric"), "matches": matches})
        for code, message, evidence in _findings(rule, matches):
            issues.append({**common, "reason": code, "message": message, "evidence": evidence,
                           "severity": rule.get("severity", "medium")})
    _notice(dates, clauses, {b["id"]: b["text"] for b in blocks}, warnings)
    dates.sort(key=lambda d: d["date"])
    issues.sort(key=lambda i: ("high", "medium", "low").index(i["severity"]))
    fingerprint = sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest()
    return {"schema": 1, "source": source, "policy": policy["name"], "policy_sha256": fingerprint,
            "issues": issues, "clauses": clauses, "dates": dates, "evidence": blocks,
            "warnings": list(dict.fromkeys(warnings))}


def _snapshot(reviewed):
    text = {b["id"]: b["text"] for b in reviewed["evidence"]}
    return {c["id"]: {"title": c["title"],
                      "passages": [text[m["evidence"]] for m in c["matches"]],
                      "issues": [i["message"] for i in reviewed["issues"] if i["id"] == c["id"]]}
            for c in reviewed["clauses"]}


def compare(before, after):
    """Compare two review() outputs, ignoring evidence renumbering."""
    if before["policy_sha256"] != after["policy_sha256"]:
        raise ValueError("Reviews must use the same playbook")
    left, right = _snapshot(before), _snapshot(after)
    changes = []
    for key, old in left.items():
        new = right[key]
        if old == new:
            continue
        kind = "added" if not old["passages"] else "removed" if not new["passages"] else "changed"
        changes.append({"id": key, "title": old["title"], "kind": kind, "before": old, "after": new})
    def timeline(reviewed):
        return {f"{d['date']} · {d['label']}" for d in reviewed["dates"]}
    a, b = timeline(before), timeline(after)
    return {"before": before["source"], "after": after["source"], "topics": changes,
            "dates_added": sorted(b - a), "dates_removed": sorted(a - b)}
