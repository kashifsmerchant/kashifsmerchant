# Mission Control

Run a fleet of trusted Python agents on one machine. Submit real JSON work, inspect an append-only event history, pause or cancel a running job, and require an operator to approve a particular proposal. The queue is durable across restarts. A worker can only claim handlers it explicitly registers.

**Python 3.11+ · SQLite · Standard library · MIT**

## Open the operator console

```sh
python -m mission_control serve
```

Open the printed loopback address. Expand **Submit work** and add the sample reconciliation. Choose **Run one step**. Inspect the $3 discrepancy in cents. Enter a reviewer name, approve the proposal and run one more step. The final record contains the approved exceptions and reviewer. No payments are sent.

The console operates on `mission.sqlite3` in the working directory. Launch `python -m mission_control worker` in a second terminal in that directory for continuous processing of the built-in handlers. Refresh the queue to see changes. Stop the processes with Ctrl+C. Keep the database file if you need the history.

## Run entirely from a terminal

Start with a fresh file for the revision numbers below.

```sh
python -m mission_control --db audit.sqlite3 submit reconcile examples/invoices.json --id month-end
python -m mission_control --db audit.sqlite3 worker --once
python -m mission_control --db audit.sqlite3 get month-end
python -m mission_control --db audit.sqlite3 control month-end approve --actor procurement --version 3
python -m mission_control --db audit.sqlite3 worker --once
python -m mission_control --db audit.sqlite3 list --status done
```

Check the actual revision before approving. Another worker or operator can invalidate the command. Try `route examples/ticket.json` with the submit command for a second agent.

| Agent | Input and outcome |
| --- | --- |
| reconcile | Unique invoice IDs, nonnegative integer due and paid amounts in cents. The handler checks 100 rows per step and proposes exceptions for human review. |
| route | A message and a map of queues to keyword lists. The handler counts matching tokens and flags ties and zero matches for review. |
| ticket-review | Optional model-backed example. The model proposes one of four queues. An operator decides whether to accept it. |

## Register your own worker

Install in an activated virtual environment with `python -m pip install .`. The console command is `mission-control`, and the distribution is `km-mission-control`.

```python
from mission_control import Queue, Worker, Step


def review(job, heartbeat):
    if job["approval"]:
        return Step.done({"accepted": job["approval"]["proposal"]})
    items = job["payload"]["items"]
    position = job["state"].get("position", 0)
    subtotal = job["state"].get("subtotal", 0) + sum(items[position : position + 50])
    heartbeat()
    if position + 50 < len(items):
        return Step.advance(
            {"position": position + 50, "subtotal": subtotal}, "batch tallied"
        )
    return Step.approval({"subtotal": subtotal}, {"total_cents": subtotal})


queue = Queue("custom.sqlite3")
job_id = queue.submit("purchase-v1", {"items": [50, 125]}, id="order-7")
worker = Worker(queue, {"purchase-v1": review}, name="finance")
worker.once()
print(queue.get(job_id))
```

Open `python -m mission_control --db custom.sqlite3 serve` to inspect the proposal. After approval run the custom worker again to finalize. The console only executes its built-ins. Registered Python code remains in the worker process. The queue stores data, not code. See [the Policy Studio adapter](examples/policy_worker.py) for a separate optional package integration.

### Local language model

If you already run Ollama on port 11434 with a local model, start the [triage worker](examples/triage_worker.py) from this checkout after installation.

```sh
python examples/triage_worker.py --model YOUR_INSTALLED_MODEL --message "My shipment never arrived"
```

Use the regular console against the same database. The worker sends the message and allowed labels to the local model and validates its JSON response against the allowlist. Approval binds the label and message. Only the approved result is recorded. Invalid outputs and network errors consume attempts. Model selection belongs to the worker operator. Check the model service's own logging and network policy before submitting private text.

## Reliability model

- Submission is idempotent for a given ID, handler, payload and budgets. Changing those inputs under the same ID is rejected. Use a stable business key across retries.
- Claiming a step and creating its audit entry take one SQLite transaction. Only one worker holds the current lease. The default duration is 60 seconds. Long handlers must call the renewal callback before expiry.
- A handler returns `Step.advance`, `Step.approval` or `Step.done`. The first checkpoints JSON state and requeues. The second saves a proposal for an operator. The last saves a terminal result.
- Each control operation checks the revision. Approving requeues the exact proposal with the operator’s label. Rejection is terminal. A subsequent checkpoint consumes that approval. Revalidate volatile external conditions inside your handler before any action.
- Pause revokes the lease and preserves the last committed checkpoint. Resume restores either the queue or a pending approval. Cancel prevents subsequent commits. Neither operation forcibly kills Python that is already executing.
- On the next claim, expired leases become failed attempts. Automatic retries use exponential delays from one second to five minutes. After three failed attempts by default, use an explicit retry. Exhausting the default 100-step budget requires a new job. Override these budgets at submission.
- Execution is at least once. A process may die after calling an external service but before recording the result. Use a separate durable outbox or the downstream service’s idempotency key derived from job ID and step. Never rely on a lease for exactly-once side effects.

## Deployment boundaries

The console is for a trusted local operator. It checks the host, origin and a random session token and accepts JSON requests up to 2 MB. It is not a multi-user authentication service. Actor names are self-reported. Database owners can change audit records. Do not expose the server directly to the internet. Keep credentials outside payloads, minimize retained data, restrict file access, and use SQLite-aware backups. Use a single host and local disk with WAL support. For a distributed fleet, replace the queue storage and add identity, authorization and operational monitoring.

Run `python -m unittest discover -s tests -v`. Tests exercise simultaneous claims, stale writes, crash recovery, retries, cancellation, approval controls, checkpoints, CLI use and model output validation without a live model.
