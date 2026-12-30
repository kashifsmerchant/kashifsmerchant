# Agent Time Machine

Reconstruct a historical decision, change the rules or facts, and inspect both the decision and the actions an agent would request. The batch journal preserves dated evidence and alternative branches. The Python recorder captures ordered tool reads and proposed writes for replay without live readers.

**Python 3.11+ · SQLite · No model service required · MIT**

[Open the example report](examples/report.html) · [Input records](examples/history.jsonl) · [Recorder example](examples/tool_tape.py)

## Replay a week of returns

Start in this checkout with an empty local database. No install is required for the module CLI.

```sh
python -m agent_time_machine ingest examples/history.jsonl
python -m agent_time_machine replay higher-limit examples/policy.json --baseline examples/baseline.json --html report.html --pairs pairs.jsonl
python -m agent_time_machine replay unverified examples/policy.json --baseline examples/baseline.json --changes examples/changes.json
python -m agent_time_machine compare higher-limit unverified
python -m agent_time_machine list
```

The first branch reproduces all four historical decisions with the baseline. A $150 request moves from review to allow under the proposed policy. The second branch removes verification for that request, sending it back to review. Compare returns just the differing ID and decisions. Open `report.html` to filter outcomes, inspect original facts and traces, and export a selection. Use `show higher-limit --full` for a stored JSON snapshot.

Reusing a branch name or event ID is an error. To start another experiment, put `--db another.sqlite3` before the command. Install with `python -m pip install .` in a virtual environment for the `agent-time-machine` console command and SDK.

## Capture your own agent

```python
from agent_time_machine import record, replay


def assess(request, tools):
    available = tools.read("stock", sku=request["sku"])
    if available < request["count"]:
        return "review"
    tools.propose("reserve", sku=request["sku"], count=request["count"])
    return "allow"


trace = record(
    "T17",
    {"sku": "widget", "count": 3},
    assess,
    readers={"stock": lambda sku: 4},
    revision="inventory-1",
)
alternative = replay(trace, assess, observations={0: 2})
assert alternative["output_changed"] and alternative["intents_changed"]
assert alternative["events"][0]["value"] == 2
```

Bind only read-only functions in `readers`. Agent functions take facts and a session. Route every observation, including model calls, time, randomness and lookups, through `session.read(name, **params)`. Use `session.propose(action, **params)` to log intended effects without performing them. The trace is JSON-compatible. Store it privately with its revision and fixture provenance.

- Replay can run a different trusted function. Supply `overrides` to replace top-level facts, or `observations` with zero-based read indexes to change recorded responses. Tape entries are copied.
- Changed, reordered, extra or unused reads raise `Diverged`. Re-record a baseline if the new function needs more evidence. No automatic fallback calls are made.
- A duplicate or reordered write changes `intents_changed` even if the final answer is identical. A trace represents intentions, not confirmation that an external action succeeded.
- Python callbacks are trusted application code. They can bypass the session if they call a network or filesystem directly. Isolate those effects before recording. This is not a Python sandbox.

## Historical batch format

The batch journal is a separate policy-level interface. Provide newline-delimited JSON with a unique ID, ISO 8601 timestamp including offset, facts and observed decision. Optional group names let Shadow Mode compare cohorts.

```json
{"id":"R1","at":"2026-01-05T08:10:00Z","group":"web","facts":{"amount":150,"blocked":false,"verified":true},"decision":"review"}
```

Map an SDK record into a batch event with `id`, `at`, `facts` and a string `decision` from its output. Preserve the original events separately. The batch runner evaluates decision policies, while recorder replay tests tool sequences. Compare the same units and identifiers across releases.

The policy file follows the [example](examples/policy.json). Each rule has an ID, condition, decision and reason. The first true rule wins. Missing evidence at an unresolved rule returns review. A fallback must be deny or review. Supported predicates include typed equality, numeric bounds, membership, presence and all/any/not expressions. The interpreter is included locally, so installing Policy Studio is optional.

```sh
python -m agent_time_machine replay monday examples/policy.json --since 2026-01-05T00:00:00Z --until 2026-01-06T00:00:00Z
python -m agent_time_machine show monday --html monday.html
```

Time ranges are start-inclusive and end-exclusive. An override is a map from IDs to shallow fact replacements. Unselected IDs are rejected. A baseline mismatch aborts the branch unless you use `--allow-drift` for diagnosis. Branches with known drift cannot export paired observations. Without a baseline the runner trusts historical labels. The `--pairs` output contains IDs, groups, reference and candidate decisions for Shadow Mode. Pair export is intended for decision-only experiments.

## Storage, safety and development

`Journal.ingest` commits a whole batch or rolls it back. `Journal.run` stores a snapshot of inputs, policies, traces and transitions in a write transaction. `Journal.show` and `Journal.compare` read the snapshots. No in-place branch update API exists. SQLite is mutable by its owner. Protect the database and avoid writing secrets into facts, tool responses or reports.

Reports contain unredacted data. Export paths must differ from inputs and the database. Existing reports at the specified paths may be replaced. Report generation happens after the branch commits. Use `show` to retry export after an I/O error. Branches and reports are materialized in memory. Partition large event sets by date and retain exact rule and package revisions.

Run `python -m unittest discover -s tests -v`. Tests cover drift, tool divergence, duplicate actions, rollback on import failure, comparisons, reporting and CLI exit behavior. After installing, run `python examples/tool_tape.py` to experiment with the Python interface.
