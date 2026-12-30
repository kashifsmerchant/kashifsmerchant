from . import Queue, Worker, BUILTINS
from .web import serve
import argparse, json, sqlite3, sys, uuid
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description="Run durable local agent workers")
    p.add_argument("--db", default="mission.sqlite3")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("submit")
    s.add_argument("agent", choices=BUILTINS)
    s.add_argument("file")
    s.add_argument("--id")
    s = sub.add_parser("list")
    s.add_argument("--status")
    s.add_argument("--offset", type=int, default=0)
    sub.add_parser("get").add_argument("id")
    s = sub.add_parser("control")
    s.add_argument("id")
    s.add_argument(
        "action", choices=["pause", "resume", "cancel", "retry", "approve", "reject"]
    )
    s.add_argument("--actor", required=True)
    s.add_argument("--version", type=int, required=True)
    s = sub.add_parser("worker")
    s.add_argument("--once", action="store_true")
    s.add_argument("--name", default="worker-" + uuid.uuid4().hex[:6])
    sub.add_parser("serve").add_argument("--port", type=int, default=8492)
    a = p.parse_args()
    try:
        q = Queue(a.db)
        if a.cmd == "submit":
            value = {
                "id": q.submit(
                    a.agent,
                    json.loads(Path(a.file).read_text(encoding="utf8")),
                    id=a.id,
                )
            }
        elif a.cmd == "list":
            value = q.list(a.status, offset=a.offset)
        elif a.cmd == "get":
            value = q.get(a.id)
        elif a.cmd == "control":
            value = q.control(a.id, a.action, a.actor, a.version)
        elif a.cmd == "worker":
            worker = Worker(q, BUILTINS, name=a.name)
            if not a.once:
                return worker.run()
            value = worker.once()
        else:

            def api(d):
                action = d["action"]
                if action == "list":
                    return q.list(offset=d.get("offset", 0))
                if action == "get":
                    return q.get(d["id"])
                if action == "submit" and d["agent"] in BUILTINS:
                    return q.submit(d["agent"], d["payload"], id=d.get("id") or None)
                if action == "tick":
                    return Worker(q, BUILTINS, name="console").once()
                if action == "control":
                    return q.control(d["id"], d["command"], d["actor"], d["version"])
                raise ValueError("Unknown operation")

            return serve(api, a.port)
        print(json.dumps(value, indent=2))
    except (ValueError, KeyError, OSError, TypeError, sqlite3.Error) as exc:
        p.error(str(exc))
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
