from . import suggest, Registry, impact, evaluate, validate
from .web import serve
import argparse, json, sqlite3, sys
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def main():
    p = argparse.ArgumentParser(description="Author and release ordered policy rules")
    p.add_argument("--db", default="studio.sqlite3")
    subs = p.add_subparsers(dest="cmd", required=True)
    s = subs.add_parser(
        "suggest", help="Rank proposed numeric limits against labeled cases"
    )
    s.add_argument("--operator", choices=["lt", "lte", "gt", "gte"], default="lte")
    s.add_argument("policy")
    s.add_argument("cases")
    s.add_argument("rule")
    s.add_argument("field")
    s.add_argument("values", nargs="+", type=json.loads)
    for cmd in (
        "validate",
        "evaluate",
        "test",
        "publish",
        "rollback",
        "history",
        "export",
        "serve",
    ):
        s = subs.add_parser(cmd)
        if cmd in ("validate", "evaluate", "test", "publish", "serve"):
            s.add_argument("policy")
        if cmd in ("test", "publish", "rollback", "serve"):
            s.add_argument("cases")
        if cmd in ("test", "serve"):
            s.add_argument("--baseline")
        if cmd == "serve":
            s.add_argument("--port", type=int, default=8491)
        if cmd == "evaluate":
            s.add_argument("facts")
        if cmd == "export":
            s.add_argument("--version")
        if cmd == "rollback":
            s.add_argument("version")
        if cmd in ("publish", "rollback"):
            s.add_argument("--actor", required=True)
            s.add_argument("--seq", type=int, required=True)
    args = p.parse_args()
    try:
        cmd = args.cmd
        if hasattr(args, "policy"):
            policy = validate(load(args.policy))
        if hasattr(args, "cases"):
            cases = load(args.cases)
        baseline = load(args.baseline) if getattr(args, "baseline", None) else None
        if cmd == "validate":
            value = {"valid": True}
        elif cmd == "suggest":
            value = suggest(
                policy, cases, args.rule, args.field, args.values, args.operator
            )
        elif cmd == "evaluate":
            value = evaluate(policy, load(args.facts))
        elif cmd == "test":
            value = impact(policy, cases, baseline)
        else:
            reg = Registry(args.db)
            if cmd == "history":
                value = reg.history()
            elif cmd == "export":
                value = reg.get(args.version)
            elif cmd == "serve":

                def api(d):
                    action = d["action"]
                    if action == "open":
                        return dict(policy=policy, cases=cases, history=reg.history())
                    if action == "test":
                        return impact(
                            d["policy"],
                            d["cases"],
                            reg.get() if reg.history() else baseline,
                        )
                    if action == "load":
                        return reg.get(d["version"])
                    if action == "publish":
                        return reg.release(
                            d["policy"], d["cases"], d["actor"], d["seq"]
                        )
                    raise ValueError("Unknown action")

                return serve(api, args.port)
            else:
                value = reg.release(
                    policy if cmd == "publish" else args.version,
                    cases,
                    args.actor,
                    args.seq,
                    cmd == "rollback",
                )
        print(json.dumps(value, indent=2, allow_nan=False))
        return int(
            cmd == "test"
            and (value["failures"] or value["unlabeled"] or bool(value["uncovered"]))
        )
    except (
        ValueError,
        TypeError,
        OSError,
        sqlite3.Error,
        KeyError,
        OverflowError,
        RecursionError,
    ) as e:
        p.error(str(e))


if __name__ == "__main__":
    sys.exit(main())
