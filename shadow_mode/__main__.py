from . import Store, assess, predict, Policy
from .report import report
import json, sys, sqlite3, argparse
from pathlib import Path


def main():
    p = argparse.ArgumentParser(
        description="Compare shadow decisions against human labels or a baseline"
    )
    p.add_argument("--db", default="shadow.sqlite3")
    subs = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("ingest", "run", "report", "check"):
        s = subs.add_parser(cmd)
        if cmd != "check":
            s.add_argument("experiment")
        if cmd != "report":
            s.add_argument("file", help="Input JSONL")
        if cmd == "run":
            s.add_argument("policy", help="Policy Studio JSON")
        if cmd in ("report", "check"):
            s.add_argument("--min-pairs", type=int, default=30)
            s.add_argument("--min-group", type=int, default=1)
            s.add_argument("--min-lower", type=float, default=0.85)
            s.add_argument("--max-new-allows", type=int, default=0)
            s.add_argument("--max-p95", type=float)
            s.add_argument("--require-group", action="append", default=[])
            s.add_argument("--html")
            s.add_argument("--json")
    a = p.parse_args()
    try:
        protected = [
            Path(v).resolve()
            for k, v in vars(a).items()
            if k in ("db", "policy", "changes", "baseline", "jsonl", "file") and v
        ]
        for key in ("html", "json", "pairs"):
            v = getattr(a, key, None)
            if v:
                path = Path(v).resolve()
                if any(
                    path == x or path.exists() and x.exists() and path.samefile(x)
                    for x in protected
                ) or path.suffix.lower() in (".sqlite", ".sqlite3", ".db"):
                    raise ValueError("Choose a separate report path")
                protected.append(path)
        if a.cmd != "report":
            with open(a.file, encoding="utf8") as f:
                rows = [json.loads(x) for x in f if x.strip()]
        if a.cmd != "check":
            store = Store(a.db)
        if a.cmd == "run":
            policy = Policy(json.loads(Path(a.policy).read_text(encoding="utf8")))
            rows = [
                {
                    "id": r["id"],
                    "group": r.get("group", "all"),
                    "reference": r.get("decision"),
                    **predict(policy, r["facts"]),
                }
                for r in rows
            ]
        if a.cmd in ("ingest", "run"):
            if not rows:
                raise ValueError("No rows")
            store.put(a.experiment, *rows)
            print(json.dumps({"written": len(rows)}))
            return 0
        if a.cmd == "report":
            rows = store.rows(a.experiment)
        out = assess(
            rows,
            min_pairs=a.min_pairs,
            min_group=a.min_group,
            min_lower=a.min_lower,
            max_new_allows=a.max_new_allows,
            max_p95=a.max_p95,
            required_groups=a.require_group,
        )
        m = out["summary"]
        if a.html:
            report(
                a.html,
                "Shadow Mode",
                {
                    "Gate": out["gate"],
                    "Paired": m["paired"],
                    "New allows": m["new_allows"],
                    "Unpaired": m["missing"],
                    "95% lower bound": f"{m['lower95']:.1%}",
                },
                out["rows"],
                ["id", "group", "reference", "candidate", "latency_ms", "status"],
            )
        if a.json:
            Path(a.json).write_text(json.dumps(out, indent=2), encoding="utf8")
        del out["rows"]
        print(json.dumps(out, indent=2))
        return int(out["gate"] == "hold")
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        sqlite3.Error,
        OverflowError,
    ) as e:
        p.error(str(e))


if __name__ == "__main__":
    sys.exit(main())
