"""Command line entry points."""
import argparse
import json
import sys

from .engine import review
from .exports import export
from .search import ask, resolve_selector


def parser():
    root = argparse.ArgumentParser(prog="contract-navigator",
                                   description="Review contracts locally using source-linked rules.")
    cmds = root.add_subparsers(dest="action", required=True)
    for name, description in (
        ("review", "Review one contract and export an evidence pack."),
        ("compare", "Compare complete drafts under one playbook and review the new draft."),
        ("ask", "Find exact supporting passages. No model is required."),
    ):
        cmd = cmds.add_parser(name, help=description, description=description)
        if name == "compare":
            cmd.add_argument("baseline", help="Earlier complete contract")
        cmd.add_argument("document", help="Contract (.txt, .md, .docx or text PDF)")
        if name == "ask":
            cmd.add_argument("question")
            cmd.add_argument("--selector", help="Explicitly trusted Python module:function for quote selection")
        else:
            cmd.add_argument("--out", required=True, help="New output directory")
            cmd.add_argument("--playbook", help="Local JSON rule file")
    return root


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.action == "ask":
            selector = resolve_selector(args.selector) if args.selector else None
            result = ask(review(args.document), args.question, selector)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        baseline = review(args.baseline, args.playbook) if args.action == "compare" else None
        result = review(args.document, args.playbook)
        dest = export(result, args.out, baseline)
        print(f"{len(result['issues'])} review items · {len(result['dates'])} dates · "
              f"{len(result['warnings'])} extraction warnings")
        print(dest / "report.html")
        return 0
    except (ValueError, OSError) as exc:
        print(f"contract-navigator: {exc}", file=sys.stderr)
        return 2
