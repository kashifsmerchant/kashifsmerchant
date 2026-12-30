from .rules import Policy, canonical, need, DECISIONS
from .recorder import copy
from datetime import datetime
from collections import Counter
import json, sqlite3


def instant(x):
    need(isinstance(x, str), "Time must be an ISO timestamp")
    d = datetime.fromisoformat(x)
    need(d.tzinfo is not None, "Time zone required")
    return d.timestamp()


class Journal:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=10)
        self.db.executescript("""
  CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, recorded REAL, payload TEXT NOT NULL);
  CREATE INDEX IF NOT EXISTS by_time ON cases(recorded);
  CREATE TABLE IF NOT EXISTS runs(name TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, report TEXT);
  """)

    def ingest(self, events):
        n = 0
        with self.db:
            for e in events:
                need(
                    isinstance(e, dict)
                    and isinstance(e.get("id"), str)
                    and e["id"].strip(),
                    "Invalid case id",
                )
                need(
                    isinstance(e.get("facts"), dict)
                    and isinstance(e.get("decision"), str)
                    and e["decision"] in DECISIONS,
                    "Need facts and historical decision",
                )
                need(
                    isinstance(e.get("group", "all"), str)
                    and e.get("group", "all").strip(),
                    "Group must be text",
                )
                self.db.execute(
                    "insert into cases values (?,?,?)",
                    (e["id"], instant(e["at"]), canonical(e)),
                )
                n += 1
            need(n > 0, "Empty batch")
        return n

    def run(
        self,
        name,
        policy,
        *,
        baseline=None,
        since=None,
        until=None,
        changes=None,
        allow_drift=False,
    ):
        need(isinstance(name, str) and name.strip(), "Branch name required")
        after = Policy(policy)
        before = Policy(baseline) if baseline is not None else None
        lo = instant(since) if since else float("-inf")
        hi = instant(until) if until else float("inf")
        need(hi > lo, "Invalid time range")
        changes = {} if changes is None else changes
        need(
            type(changes) is dict
            and all(isinstance(v, dict) for v in changes.values()),
            "Provide a map from case IDs to fact overrides",
        )
        results = []
        with self.db:
            self.db.execute("begin immediate")
            for (raw,) in self.db.execute(
                "select payload from cases where recorded>=? and recorded<? order by recorded,id",
                (lo, hi),
            ):
                e = json.loads(raw)
                original = e["decision"]
                prior = before(e["facts"]) if before else None
                drift = prior is not None and prior["decision"] != original
                facts = {**e["facts"], **changes.get(e["id"], {})}
                out = after(facts)
                changed = out["decision"] != original
                status = (
                    "drift"
                    if drift
                    else "new allow"
                    if changed and out["decision"] == "allow"
                    else "changed"
                    if changed
                    else "stable"
                )
                results.append(
                    dict(
                        id=e["id"],
                        at=e["at"],
                        group=e.get("group", "all"),
                        before=original,
                        after=out["decision"],
                        status=status,
                        drift=drift,
                        changed=changed,
                        recorded=e,
                        inputs=facts,
                        baseline=prior,
                        candidate=out,
                    )
                )
            need(results, "No matching cases")
            need(
                not set(changes).difference(r["id"] for r in results),
                "Override outside selection",
            )
            drift = sum(r["drift"] for r in results)
            need(
                allow_drift or not drift,
                f"{drift} baseline mismatches. Inspect the source or explicitly allow drift.",
            )
            metrics = {
                "cases": len(results),
                "changed": sum(r["changed"] for r in results),
                "drift": drift,
                "new allows": sum(
                    r["before"] != "allow" and r["after"] == "allow" for r in results
                ),
            }
            report = dict(
                branch=name,
                metrics=metrics,
                transitions=dict(
                    Counter(r["before"] + " -> " + r["after"] for r in results)
                ),
                policy=policy,
                baseline=baseline,
                changes=changes,
                rows=results,
            )
            self.db.execute(
                "insert into runs(name,report) values (?,?)", (name, canonical(report))
            )
        return copy(report)

    def show(self, name):
        row = self.db.execute(
            "select report from runs where name=?", (name,)
        ).fetchone()
        need(row, "Unknown branch")
        return json.loads(row[0])

    def branches(self):
        return [
            dict(name=n, created=d)
            for n, d in self.db.execute("select name, created from runs order by rowid")
        ]

    def compare(self, left, right):
        def index(n):
            return {r["id"]: r for r in self.show(n)["rows"]}

        a, b = index(left), index(right)
        return [
            dict(id=k, left=a.get(k, {}).get("after"), right=b.get(k, {}).get("after"))
            for k in sorted(a.keys() | b.keys())
            if a.get(k, {}).get("after") != b.get(k, {}).get("after")
        ]


def pairs(report):
    need(
        not any(r["drift"] for r in report["rows"]),
        "Resolve drift before exporting pairs",
    )
    for r in report["rows"]:
        yield {
            "id": r["id"],
            "group": r["group"],
            "reference": r["before"],
            "candidate": r["after"],
        }
