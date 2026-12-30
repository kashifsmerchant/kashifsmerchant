"""Run separately from the console, after installing this project."""

import argparse
from mission_control import Queue, Worker
from mission_control.triage import local_classifier, triage


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--model", required=True, help="Name of a locally installed Ollama model"
    )
    parser.add_argument("--message", required=True)
    parser.add_argument("--db", default="mission.sqlite3")
    args = parser.parse_args()
    q = Queue(args.db)
    handler = triage(
        local_classifier(args.model), ["shipping", "billing", "support", "other"]
    )
    id = q.submit("ticket-review", {"message": args.message})
    print(
        "Review job",
        id,
        "in Mission Control. Stop this worker with Ctrl+C after review.",
        flush=True,
    )
    try:
        Worker(q, {"ticket-review": handler}, name="local-triage").run()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
