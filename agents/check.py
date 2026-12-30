"""Test each checkout in its own process, then verify the combined routing outcome."""

from pathlib import Path
import json
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
projects = [
    "policy-studio",
    "agent-time-machine",
    "shadow-mode",
    "mission-control",
    "workflow-composer",
    "context-detective",
    "contract-navigator",
]


def main():
    env = {
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "AGENTS_ROOT": str(HERE),
        "PYTHONPATH": os.pathsep.join(str(HERE / s) for s in projects),
    }
    for project in projects:
        print("Testing", project, flush=True)
        subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
            cwd=HERE / project,
            env={**env, "PYTHONPATH": str(HERE / "policy-studio")},
            check=True,
        )
    rules = [
        (HERE / p / p.replace("-", "_") / "rules.py").read_bytes() for p in projects[:3]
    ]
    if len(set(rules)) != 1:
        raise SystemExit("Portable interpreters differ")
    output = subprocess.check_output(
        [sys.executable, "integrated.py"], cwd=HERE, env=env, text=True
    )
    report = json.loads(output)
    actual = {x["id"]: (x["before"], x["after"]) for x in report["replay"]}
    if (
        actual
        != {
            "initial": ("deny", "deny"),
            "revision": ("review", "allow"),
            "stale": ("review", "review"),
        }
        or report["gate"] != "hold"
        or report["new_allows"] != 1
    ):
        raise SystemExit("Unexpected renewal decision: " + output)
    print("Verified renewal decisions, stale evidence and release hold.")


if __name__ == "__main__":
    main()
