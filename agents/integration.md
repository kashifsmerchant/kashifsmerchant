# Should a renewal reminder skip procurement review?

An assistant drafts an internal reminder before a software subscription renews. An amendment cuts the notice period from **90 days to 30**. Procurement wants to know whether a routine reminder can skip manual review without letting an outdated citation through.

[Run the integrated example](integrated.py) against three fictional drafts and two versions of a subscription agreement. The script uses seven local Python packages and in-memory SQLite. It prints JSON, leaves pending approvals unanswered and sends no messages.

## Run locally

Use Python 3.11 or later from the directory containing `integrated.py` and the seven project directories. In an activated virtual environment, install the projects together.

```sh
python -m pip install ./mission-control ./workflow-composer ./contract-navigator ./context-detective ./policy-studio ./agent-time-machine ./shadow-mode
python integrated.py
```

To run directly from the source tree on macOS or Linux without installing packages, use the bundled plain-text fixtures.

```sh
PYTHONPATH="mission-control:workflow-composer:contract-navigator:context-detective:policy-studio:agent-time-machine:shadow-mode" python integrated.py
```

## Follow the decision

| Draft | Evidence | Current policy | Trial policy |
| --- | --- | --- | --- |
| `initial` | The original 90-day clause is current. There are two high-severity findings. | deny | deny |
| `revision` | The draft cites the new 30-day clause. Only the automatic renewal wording is flagged. | review | allow |
| `stale` | The draft still cites 90 days after the amendment takes effect. | review | review |

**The trial stays on hold.** One draft changes from review to allow. That exceeds the default limit of zero new allows. Three cases also fall short of the sample and agreement thresholds. The comparison measures policy changes against recorded decisions. A larger labeled evaluation would be needed to judge correctness.

## How the seven packages work together

1. **Contract Navigator** extracts the notice window, evidence location and review flags from [the original](contract-navigator/examples/supply.txt) and [the amendment](contract-navigator/examples/amendment.txt). The script requires exactly one notice measurement per version. January 15, 2027 is a simulated changeover date.
2. **Mission Control** queues one job per draft. A worker starts a **Workflow Composer** graph to select the current version, audit the draft and evaluate the routing rule. A completed queue job means the evaluation finished. Review proposals stay in the waiting state.
3. **Context Detective** compares each claim and citation with the eligible clause. Its findings become a policy input. The stale draft has both an expired citation and a conflicting value.
4. **Policy Studio** checks high-severity flags and evidence quality before the optional exception for automatic renewal language. The decision concerns internal reminder routing only.
5. **Agent Time Machine** records the original policy decisions, verifies baseline reproducibility and replays the trial rule on the same facts. **Shadow Mode** evaluates the resulting decision pairs without dispatching the proposed actions.

## Try a counterfactual

In `CASES`, change the final draft to `"citation": "amendment", "days": 30` and run the script again. The evidence findings for that draft disappear. The trial now creates two new allows, so the gate remains on hold. Changing just the citation leaves a 90-day claim that still contradicts the current clause.

The workflow uses deterministic rules on fictional text. It provides neither a legal interpretation nor permission to send a notice. Queue state and replay history last only for this process.
