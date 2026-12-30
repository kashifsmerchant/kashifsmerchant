"""CLI entry point."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

from . import diagnose, load_traces, load_corpus, render_html, InputError


def _write(path, text):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=path.parent, delete=False
        ) as stream:
            temp = Path(stream.name)
            stream.write(text)
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="context-detective", description="Audit JSON or JSONL retrieval traces and replay eligible search offline."
    )
    parser.add_argument("traces", type=Path, help="trace records (.json, .jsonl or .ndjson)")
    parser.add_argument("--corpus", type=Path, required=True, help="versioned document records")
    parser.add_argument("--top-k", type=int, default=3, help="maximum replay documents per trace (default 3)")
    parser.add_argument("--json", metavar="PATH", help="write diagnostics JSON, or - for stdout")
    parser.add_argument("--html", type=Path, help="write interactive local report")
    parser.add_argument("--fail-on", choices=("error", "warning"), help="exit 2 for findings at this severity or higher")
    args = parser.parse_args(argv)
    try:
        reserved = {args.corpus.resolve(), args.traces.resolve()}
        for path in (args.html, Path(args.json) if args.json and args.json != "-" else None):
            if path is not None:
                if path.resolve() in reserved:
                    raise InputError("output paths must differ from inputs and each other")
                reserved.add(path.resolve())
        report = diagnose(load_traces(args.traces), load_corpus(args.corpus), top_k=args.top_k)
        if args.html:
            _write(args.html, render_html(report))
        if args.json:
            payload = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)
            if args.json == "-":
                print(payload)
            else:
                _write(Path(args.json), payload + "\n")
        stats = report["summary"]
        if args.json != "-":
            print(f'{stats["traces"]} traces · {stats["traces_with_errors"]} with errors')
            print(f'Supported claims: {stats["supported"]}/{stats["claims"]}')
            print(f'Evidence availability: {stats["available_before"]} → {stats["available_after"]}')
            for code, count in stats["issue_counts"].items():
                print(f'{code} ({count}) · {report["rules"][code]["action"]}')
        if args.fail_on == "warning" and stats["issue_counts"]:
            return 2
        if args.fail_on == "error" and stats["traces_with_errors"]:
            return 2
        return 0
    except (OSError, ValueError) as exc:
        print(f"context-detective: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
