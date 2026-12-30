import json, argparse, sys, sqlite3
from pathlib import Path
from .history import Journal, pairs
from .report import report


def load(path):
    return json.loads(Path(path).read_text(encoding="utf8")) if path else None


def main():
    p = argparse.ArgumentParser(
        description="Replay local decision events with alternative policy rules"
    )
    p.add_argument("--db", default="replays.sqlite3")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ingest").add_argument("jsonl")
    sub.add_parser("list")
    s = sub.add_parser("compare")
    s.add_argument("left")
    s.add_argument("right")
    for cmd in ("show", "replay"):
        s = sub.add_parser(cmd)
        s.add_argument("branch")
        s.add_argument("--html")
        s.add_argument("--pairs")
        s.add_argument("--full", action="store_true")
        if cmd == "replay":
            s.add_argument("policy")
            for opt in ("baseline", "changes", "since", "until"):
                s.add_argument("--" + opt)
            s.add_argument("--allow-drift", action="store_true")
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
        j = Journal(a.db)
        if a.cmd == "ingest":
            with open(a.jsonl, encoding="utf8") as f:
                result = {
                    "ingested": j.ingest(json.loads(line) for line in f if line.strip())
                }
        elif a.cmd == "list":
            result = j.branches()
        elif a.cmd == "compare":
            result = j.compare(a.left, a.right)
        else:
            data = (
                j.show(a.branch)
                if a.cmd == "show"
                else j.run(
                    a.branch,
                    load(a.policy),
                    baseline=load(a.baseline),
                    since=a.since,
                    until=a.until,
                    changes=load(a.changes),
                    allow_drift=a.allow_drift,
                )
            )
            if a.html:
                report(
                    a.html,
                    "Agent Time Machine",
                    data["metrics"],
                    data["rows"],
                    ["id", "at", "group", "before", "after", "status"],
                )
            if a.pairs:
                Path(a.pairs).write_text(
                    "".join(json.dumps(pair) + "\n" for pair in pairs(data)),
                    encoding="utf8",
                )
            result = (
                data
                if a.full
                else {k: data[k] for k in ("branch", "metrics", "transitions")}
            )
        print(json.dumps(result, indent=2))
    except (
        OSError,
        sqlite3.Error,
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
    ) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
