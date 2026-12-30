"""Command line interface for Workflow Composer."""
import argparse
import json
from pathlib import Path
import sys

from .engine import Engine, MAX_STATE, WorkflowError
from .storage import locked, read, save


def parser():
    root = argparse.ArgumentParser(
        prog="workflow-composer",
        description="Compose, validate and run local JSON workflows.",
    )
    commands = root.add_subparsers(dest="command", required=True)
    check = commands.add_parser("validate", help="Check a workflow and print the execution order")
    check.add_argument("workflow", type=Path)
    run = commands.add_parser("run", help="Start a new checkpointed run")
    run.add_argument("workflow", type=Path)
    run.add_argument("--input", type=Path, help="Input JSON file (default: empty object)")
    run.add_argument("--state", type=Path, default=Path("run.json"), help="New checkpoint path")
    resume = commands.add_parser("resume", help="Act on a checkpoint")
    resume.add_argument("state", type=Path)
    action = resume.add_mutually_exclusive_group(required=True)
    action.add_argument("--approve", metavar="NODE", help="Approve the current request")
    action.add_argument("--reject", metavar="NODE", help="Reject the current request and stop")
    action.add_argument("--retry", action="store_true", help="Retry a failed or interrupted run")
    show = commands.add_parser("show", help="Inspect a saved checkpoint including history")
    show.add_argument("state", type=Path)
    web = commands.add_parser("serve", help="Launch the local visual editor")
    web.add_argument("workflow", nargs="?", type=Path, help="Optional workflow JSON file")
    web.add_argument("--input", type=Path, help="Initial request JSON file")
    web.add_argument("--port", type=int, default=8765, help="Loopback port (default: 8765)")
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    engine = Engine()
    try:
        if args.command == "serve":
            from .server import serve
            if not 0 <= args.port <= 65535:
                raise WorkflowError("Port must be between 0 and 65535")
            serve(args.port, args.workflow, args.input)
            return 0
        if args.command == "validate":
            print(json.dumps({"order": engine.validate(read(args.workflow))}))
            return 0
        if args.command == "show":
            print(json.dumps(read(args.state, MAX_STATE + 1024), indent=2))
            return 0
        new = args.command == "run"
        with locked(args.state, new=new):
            def checkpoint(state):
                save(args.state, state)

            if new:
                data = read(args.input) if args.input else {}
                result = engine.run(read(args.workflow), data, checkpoint=checkpoint)
            else:
                state = read(args.state, MAX_STATE + 1024)
                result = engine.resume(
                    state, approve=args.approve, reject=args.reject,
                    retry=args.retry, checkpoint=checkpoint,
                )
        summary = {k: result[k] for k in ("id", "status", "current", "outputs")}
        if result["current"]:
            summary["node"] = result["nodes"][result["current"]]
        summary["state"] = str(args.state)
        print(json.dumps(summary, indent=2))
        return {"waiting": 3, "failed": 4, "rejected": 5}.get(result["status"], 0)
    except (OSError, WorkflowError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
