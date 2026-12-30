# Workflow Composer

Build a workflow in a browser, run it on your own JSON, and pause for a decision before a consequential step. The same Python engine powers the visual editor, the command line and the importable library.

**Python 3.11+ · Local execution · No runtime dependencies · No API key**

The included invoice workflow removes paid invoices, adds the outstanding amounts, and asks for approval if the total exceeds a limit. A second example routes support tickets to teams and shows the words behind each decision.

```mermaid
flowchart LR
    A[Open invoices] --> B[Sum outstanding USD]
    B -->|Above limit| C{Human review}
    C -->|Approve| E[Build export]
    C -->|Reject| X[Stop]
    B -->|Within limit| D[Automatic]
    D --> E
```

## Start in the browser

From the repository checkout, run the following command.

```bash
python -m workflow_composer serve
```

Open [127.0.0.1:8765](http://127.0.0.1:8765/). Use the printed address if you chose another port. Press Ctrl+C in the terminal to stop the server.

1. Select **Run workflow**. Two open invoices total $1,260, above the $1,000 limit. Inspect the batch in **Run log**.
2. Choose **Approve**. Open **Export batch** to view the output. The automatic branch is skipped. No payment is sent.
3. Under **Input**, set `limit` to `1500` and run again. The automatic branch now handles the batch. Download **Outputs** or select a finished node and choose **Save JSON**.
4. Select **Open invoices**, then **Add node**. Call it `totals_by_status`, select **Count by**, and set its arguments to `{"rows":{"$ref":"nodes.open_invoices"},"field":"status"}`. Click **Apply edits**. The new branch counts open invoices.
5. Edit connections using the **Run after** checkboxes. A named reference must also have a connection. Remove references before deleting the node they use. Open **Conditions, joins and retries** for advanced settings.

**Export JSON** saves the workflow definition. **Import** replaces it and keeps the current input. Load data under **Input → Load input file**. **Reset** restores the launch files. A new run or a change to the workflow or input clears the displayed run. Save a checkpoint before changing anything you may want to resume.

To start with your own JSON or the ticket example, pass both files.

```bash
python -m workflow_composer serve examples/triage.json --input examples/ticket.json --port 8766
```

Try the text `Invoice error`. Billing and support each match one word. The router sends the tie to human review and exposes the evidence. This deterministic routing tool runs locally.

## Run in a terminal

Run these commands from the repository root. Use a fresh state path for every new run. The first invoice run ends with exit code 3 while it waits for approval.

```bash
python -m workflow_composer --help
python -m workflow_composer validate workflow_composer/sample.json
python -m workflow_composer run workflow_composer/sample.json --input workflow_composer/input.json --state invoices.json
python -m workflow_composer show invoices.json
python -m workflow_composer resume invoices.json --approve review
python -m workflow_composer run examples/triage.json --input examples/ticket.json --state ticket-run.json
```

Use `resume invoices.json --reject review` to stop a waiting run instead of approving it. Approval and rejection both require the current node ID. A completed or rejected run is terminal. A browser download from **Save checkpoint** can also be passed to the CLI.

| Exit | Outcome |
| --- | --- |
| 0 | Completed or command succeeded |
| 2 | Invalid arguments, invalid workflow, bad state or file error |
| 3 | Waiting for approval |
| 4 | Execution failed, checkpoint available |
| 5 | Rejected by the operator |

To install a console command in your current Python environment, run `python -m pip install .`. The `km-workflow-composer` distribution installs a `workflow-composer` command that accepts the same arguments. The build uses setuptools. Running directly from a checkout requires only Python.

## Workflow format

A workflow has an optional `name` and a list of `nodes`. Each node names a registered tool and can depend on other nodes. The following workflow produces one summary for an input like `{"rows":[{"team":"Support"},{"team":"Billing"},{"team":"Support"}]}`.

```json
{
  "name": "Queue summary",
  "nodes": [
    {
      "id": "counts",
      "tool": "count_by",
      "args": {"rows": {"$ref": "input.rows"}, "field": "team"}
    },
    {
      "id": "summary",
      "tool": "record",
      "needs": ["counts"],
      "args": {"by_team": {"$ref": "nodes.counts"}}
    }
  ]
}
```

| Node field | Meaning |
| --- | --- |
| `id` | Unique name starting with a letter, followed by letters, digits, underscores or hyphens. Up to 64 ASCII characters. |
| `tool` | Registered callable name. Required. |
| `args` | Map of named arguments. Defaults to an empty object. References can appear inside arrays or objects. |
| `needs` | Direct dependencies as an array of node IDs. Defaults to an empty array. |
| `when` | Optional comparison, for example `{"left":{"$ref":"input.amount"},"op":"gt","right":200}`. False skips this node. |
| `join` | `all` propagates a skipped dependency. `settled` allows the join to run after skipped branches and resolves their references to null. |
| `retries` | Number of immediate retries, 0–5, for a tool raising `TransientError`. Defaults to zero. |

A reference is an object containing only `$ref`. Use `input` for the whole input, `input.rows.0.team` for a path through an array, or `nodes.counts` for another node's output. List the referenced node in `needs`. Keys containing dots cannot be addressed individually. Dynamic input stays data and never becomes a second expression. Missing paths fail the step. Comparisons use `eq`, `ne`, `lt`, `lte`, `gt`, `gte` or `in` with an array on the right.

Use `settled` when joining mutually exclusive branches. It also runs if **every** dependency was skipped. If a gated operation must require explicit approval, use a direct dependency on the approval with the default join. Waiting, failure and rejection stop the entire scheduler.

### Built-in tools

| Tool | Arguments | Output |
| --- | --- | --- |
| `filter` | `rows`, `field`, `op`, `value` | Matching objects |
| `project` | `rows`, `fields` | Objects restricted to those fields |
| `sum` | `rows`, `field` | Numeric sum. Use integer minor units for currency calculations. |
| `count_by` | `rows`, `field` | Counts by text label |
| `route_text` | `text`, `routes`, optional `fallback` | Route, match flag and matched words per team |
| `record` | Any named fields | An object containing the resolved fields |
| `approval` | `message`, optional `preview` | A pause, then `{"approved":true}` on approval |

The router scores distinct case-insensitive word matches. Each team has a list of single-word keywords. A tie or no match returns the fallback, which defaults to `review`. [Ticket triage](examples/triage.json) shows how to gate that fallback.

## Extend the runner

Register trusted Python functions on an engine instance. The function receives named arguments and must return a JSON value. Resume custom workflows with the same registrations and tool implementations.

```python
from workflow_composer import Engine

def discount(subtotal_cents, percent):
    return subtotal_cents * (100 - percent) // 100

engine = Engine().register("discount", discount)
flow = {"nodes": [
    {"id": "quote", "tool": "discount", "args": {
        "subtotal_cents": {"$ref": "input.cents"}, "percent": 10
    }},
    {"id": "signoff", "tool": "approval", "needs": ["quote"], "args": {
        "message": "Approve this price in cents?", "preview": {"$ref": "nodes.quote"}
    }}
]}
state = engine.run(flow, {"cents": 5000})
assert state["status"] == "waiting"
assert state["outputs"]["quote"] == 4500
state = engine.resume(state, approve="signoff")
assert state["status"] == "completed"
```

Pass `checkpoint=callback` to `run` and `resume` to save each transition. The callback receives the live state, so serialize or copy it immediately. The CLI uses [atomic checkpoint writes](workflow_composer/storage.py). Use a separate engine instance or process for each set of trusted integrations. The stock editor and CLI expose only the built-in tools.

### Add a local model tool

[Local classification](examples/local_classifier.py) connects the Python SDK to an optional Ollama instance. Start Ollama yourself with an installed **local** model that supports structured JSON. Review the input before explicitly opting in. Choose your own installed model name in the following command.

```bash
python -m examples.local_classifier --send-local --model llama3.2 --input examples/ticket.json
```

The example sends only the ticket text from your data to the loopback service at `127.0.0.1:11434`. Verify the service's own data handling and disable remote models before using private text. The model cannot call tools or change the graph. A strict parser accepts one label from `billing`, `support` or `review`. Invalid or ambiguous model output goes to review. An unavailable service stops the step. Every assignment needs human approval and produces a local JSON object.

To integrate the classifier into your own Python workflow, bind the model name in trusted code. The supplied flow shows an explicit approval dependency and the final assignment step.

```python
from examples.local_classifier import FLOW, classify_with
from workflow_composer import Engine

engine = Engine().register("classify", classify_with("llama3.2"))
# Run only after consenting to send this ticket to your local service.
state = engine.run(FLOW, {"ticket": "Why was I billed twice?"})
```

The standard editor, CLI and tests never contact Ollama. The classifier tests use a fake connection. The example modules run from the source checkout.

### Connect Policy Studio

[The optional integration](examples/policy_gate.py) registers `policy_studio.evaluate(policy, facts)` as a tool. It sends a $100 refund straight to the queue and pauses a $400 refund for review. Both decisions include a reason, rule ID and trace. With the [Policy Studio](https://github.com/kashifsmerchant/policy-studio) checkout beside this checkout, run the following commands.

```bash
python -m pip install ../policy-studio
python -m examples.policy_gate
```

To run this example without installation on macOS or Linux, use `PYTHONPATH=.:../policy-studio python examples/policy_gate.py`.

## Architecture and recovery

- [Engine](workflow_composer/engine.py) validates graph structure, tool signatures and explicit references. It computes a stable topological order and executes one step at a time, including on independent branches.
- [Tools](workflow_composer/tools.py) receive copies of referenced values. Validation checks argument names up front. Actual values, types and dynamic paths are checked during execution.
- [CLI](workflow_composer/__main__.py) records input, workflow, attempts, history, approvals and outputs. Each state transition replaces the checkpoint file atomically. An exclusive sibling `.lock` guards a run. After a crash, verify the recorded process is gone before removing a stale lock.
- [Local server](workflow_composer/server.py) binds to IPv4 loopback. The [editor](workflow_composer/web/) draws the graph locally and uses same-origin requests with a per-process token. It retains up to five runs in memory and rejects stale approvals. Restarting the server clears those runs.
- For an interrupted or failed workflow, inspect `show`, fix the underlying tool or environment, then use `resume path.json --retry`. Completed nodes are kept. If the graph or input itself is wrong, correct it and start a new run. Saved inputs remain fixed.
- A crash during a tool call can leave its external outcome unknown. Check that outcome before retrying. Give side-effecting tools stable idempotency keys, their own timeouts and appropriate rate limits. Raise `TransientError` only when replay is safe. Copying a checkpoint can create another independent execution.

## Boundaries

Use on a trusted workstation with trusted workflows. The server has no accounts, remote storage, credential handling or identity checks. A local operator controls approvals. Workflow files cannot load Python code, access arbitrary host paths or invoke a shell through the built-in tools. Registered Python functions run with the host process's permissions.

Checkpoints contain plaintext inputs, decisions, outputs and error details. Keep sensitive data out of source control. The checksum catches accidental changes. It provides no authentication. Browser number handling follows JavaScript precision, so use strings for large identifiers.

The runner supports 1–100 nodes, 1 MiB of compact JSON per workflow, input or output, a separate 1 MiB reference budget per expression, and roughly 11 MiB of combined run data. Keep JSON within 60 nested levels. Large datasets, long-running jobs and distributed execution require a different storage and worker model.

## Tests

```bash
python -m unittest discover -s tests -v
```

The suite covers graph validation, data transforms, routing, conditional joins, checkpoint recovery, approvals, retries, command exit codes, HTTP boundaries and stale requests. The Policy Studio test runs when the package is importable. The optional browser test exercises the live editor using Playwright and Chromium.

```bash
python -m pip install playwright
python -m playwright install chromium
PYTHONPATH=. python tests/browser_smoke.py
```
