# Shadow Mode

Evaluate a candidate agent alongside an existing decision process. Join delayed human reviews to predictions, check each cohort, and produce a release gate with reasons. The candidate receives a JSON snapshot and returns a recommendation. The library has no action dispatcher.

**Python 3.11+ · Local SQLite · Standard library · MIT**

[Example dashboard](examples/report.html) · [Paired inputs](examples/pairs.jsonl) · [Asynchronous integration](examples/async_review.py)

## Run from the checkout

```sh
python -m shadow_mode check examples/pairs.jsonl --html report.html --json report.json
```

**Expect exit code 1.** Three of four decisions agree. A web request changed from review to allow, and there is too little evidence for a release. Open the local HTML file to filter the records and inspect the new approval. The CLI and JSON also include per-group results and the exact reasons for the hold.

To evaluate a real candidate policy on historical requests, use a fresh experiment ID.

```sh
python -m shadow_mode run returns-v2 examples/requests.jsonl examples/policy.json
python -m shadow_mode report returns-v2 --require-group web --require-group phone --max-p95 100 --html returns.html
```

Install in a virtual environment with `python -m pip install .` to use the SDK, `shadow-mode` console command and `python examples/async_review.py`. The distribution name is `km-shadow-mode`.

## Bring decisions from your own system

A JSONL observation requires a unique string ID and at least one of reference, candidate or error. Use allow, review or deny for decisions. Give each experiment a distinct name and use the same ID on either side. Use a stable, pseudonymous ID instead of including customer names.

```json
{"id":"a7","group":"mobile","candidate":"allow","latency_ms":58.4}
{"id":"a7","reference":"review","weight":5}
```

Save both lines as `events.jsonl` and ingest the batch to join the observations.

```sh
python -m shadow_mode --db trial.sqlite3 ingest v3 events.jsonl
python -m shadow_mode --db trial.sqlite3 report v3 --json trial.json
```

Repeated fields must agree. A conflict rolls back the whole batch. References can arrive before predictions. An error is terminal for that observation, so use a new experiment for another evaluation. `check` accepts a single row per ID, with no SQLite writes. Agent Time Machine’s `--pairs` export works with it directly.

The separate `run` command consumes `id`, `facts`, optional `decision` and optional `group`. It evaluates an ordered Policy Studio JSON snapshot using the included interpreter. Missing inputs can cause a review. Add references later with `ingest`. Measured latency may differ on a rerun, so never mix independent measurements under the same experiment and ID.

## Mirror an existing Python service

```python
from contextlib import closing
from shadow_mode import Mirror, Store, assess


def candidate(facts):
    return "allow" if facts["amount"] <= 100 else "review"


db = Store(":memory:")
with closing(db.db):
    with Mirror(db, "trial", candidate, workers=2, capacity=32) as mirror:
        future = mirror.submit("case-7", {"amount": 140}, group="web")
        db.put("trial", {"id": "case-7", "reference": "review"})
        if future is not None:
            future.result(timeout=5)
    outcome = assess(db.rows("trial"))
    print(outcome["gate"], outcome["reasons"])
```

Call `submit` with minimal facts and keep the incumbent decision in charge. Store the eventual reference independently. Observe returned futures for persistence errors outside the request path. Capacity includes running and queued calls. On overload the mirror records an error and returns None. Ordinary candidate exceptions are represented by class name. A process crash can lose in-flight work. Record reference events independently to surface missing predictions. Use durable upstream delivery when complete capture matters.

The adapter accepts a label or a mapping with a decision. Use a read-only identity, isolated test tools and strict request timeouts. The library cannot prevent arbitrary Python callbacks from performing I/O. Waiting for a future with a timeout does not terminate that callback. Avoid blocking the primary workflow on its result. Use a separate process for potentially hanging calls.

## Gate semantics

| Check | Default | Reason to hold |
| --- | --- | --- |
| Minimum paired cases | 30 overall, 1 per group | Insufficient count |
| 95% Wilson lower bound | 0.85 overall and per group | Even apparent agreement is too uncertain |
| New allows | 0 | Candidate allows a deny or review |
| Missing or failed prediction or missing reference | 0 | Outcome cannot be compared |
| Latency | Disabled | If enabled, missing measurements or nearest-rank p95 over budget |

`--min-pairs`, `--min-group`, `--min-lower`, `--max-new-allows`, `--max-p95` (milliseconds) and repeatable `--require-group` configure these checks. Every observed group is checked. Require expected cohorts so an absent group cannot silently pass. Pending and failed records stay in the denominator for completeness. Agreement uses complete pairs. Positive weights affect the descriptive weighted metric only. Transitions expose asymmetric errors.

The Wilson interval uses z = 1.96 on an unweighted binomial proportion. It assumes representative, independent observations. Repeated requests from a single customer or changing populations can invalidate that interpretation. Agreement is not evidence that the incumbent was right. Review discrepancies with people, keep separate holdout cases and select thresholds before measuring a rollout.

Exit statuses are 0 for pass or successful ingestion, 1 for hold and 2 for invalid input. No command deploys anything. Reports may include private identifiers, and output paths can replace prior reports. Keep databases, reports and customer data outside source control. Use separate experiments and snapshots for reproducibility. The CLI materializes the experiment in memory.

Run `python -m unittest discover -s tests -v` for delayed joins, gate behavior, error handling and CLI coverage. Extend `core.py` for domain-specific loss functions. Keep missing evidence and error counts visible when adding new metrics.
