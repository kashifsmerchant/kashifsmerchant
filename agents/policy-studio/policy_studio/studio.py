import sqlite3, json, time
from .rules import Policy, canonical, need, DECISIONS


def impact(policy, cases, baseline=None):
    run = Policy(policy)
    before = Policy(baseline) if baseline is not None else None
    need(type(cases) is list and cases, "Supply a nonempty case array")
    seen = set()
    rows = []
    for case in cases:
        need(
            isinstance(case, dict)
            and isinstance(case.get("id"), str)
            and case["id"]
            and case["id"] not in seen,
            "Each case needs a unique string id",
        )
        seen.add(case["id"])
        facts = case.get("facts")
        new = run(facts)
        expected = case.get("expected")
        need(
            expected is None or isinstance(expected, str) and expected in DECISIONS,
            "Invalid expectation",
        )
        old = before(facts)["decision"] if before else None
        rows.append(
            dict(
                id=case["id"],
                before=old,
                expected=expected,
                passed=None if expected is None else expected == new["decision"],
                **new,
            )
        )
    return {
        "cases": len(rows),
        "failures": sum(r["passed"] is False for r in rows),
        "unlabeled": sum(r["passed"] is None for r in rows),
        "changed": sum(
            r["before"] is not None and r["decision"] != r["before"] for r in rows
        ),
        "uncovered": [
            r["id"]
            for r in policy["rules"]
            if not any(
                x["rule_id"] == r["id"] and x["trace"][-1]["result"] is True
                for x in rows
            )
        ],
        "rows": rows,
    }


class Registry:
    """Single-writer transactions with compare-and-swap releases."""

    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=10)
        self.db.executescript("""
   CREATE TABLE IF NOT EXISTS versions(version TEXT PRIMARY KEY, spec TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS releases(seq INTEGER PRIMARY KEY, version TEXT, actor TEXT, at REAL, kind TEXT, checks TEXT);
  """)

    def history(self):
        return [
            dict(seq=s, version=v, actor=a, at=t, kind=k, checks=json.loads(c))
            for s, v, a, t, k, c in self.db.execute(
                "select * from releases order by seq desc"
            )
        ]

    def get(self, version=None):
        row = self.db.execute(
            "select spec from versions where version=coalesce(?,(select version from releases order by seq desc limit 1))",
            (version,),
        ).fetchone()
        need(row, "Version not found")
        return json.loads(row[0])

    def release(self, policy, cases, actor, expected_seq, rollback=False):
        need(isinstance(actor, str) and actor.strip(), "Actor required")
        with self.db:
            self.db.execute("begin immediate")
            seq = self.db.execute(
                "select coalesce(max(seq),0) from releases"
            ).fetchone()[0]
            need(
                type(expected_seq) is int and seq == expected_seq,
                "Release history changed. Refresh and retry.",
            )
            if rollback:
                policy = self.get(policy)
            result = impact(policy, cases, self.get() if seq else None)
            need(
                not result["failures"]
                and not result["unlabeled"]
                and not result["uncovered"],
                "Release blocked. Label and pass all cases and exercise every rule.",
            )
            v = policy["version"]
            if not rollback:
                self.db.execute(
                    "insert into versions values (?,?)", (v, canonical(policy))
                )
            summary = {k: v for k, v in result.items() if k != "rows"}
            self.db.execute(
                "insert into releases values (?,?,?,?,?,?)",
                (
                    seq + 1,
                    v,
                    actor,
                    time.time(),
                    "rollback" if rollback else "publish",
                    canonical(summary),
                ),
            )
            return {"seq": seq + 1, "version": v, **summary}
