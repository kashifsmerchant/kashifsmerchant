# Open-source tools for AI agents

Seven independent Python projects for building and operating agent workflows. Each directory includes a Python API, CLI, test suite, examples, an MIT license and a standalone build. Run the core tools locally with Python 3.11 or later. No API key is required.

[**Fork the collection**](https://github.com/kashifsmerchant/kashifsmerchant/fork) · [Run a workflow using all seven](integration.md) · [See the portfolio](https://kashifsmerchant.github.io/kashifsmerchant/#open-source)

| Portfolio copy | What you can build | Standalone repository |
| --- | --- | --- |
| [**Mission Control**](mission-control/) | Queue real jobs, pause workers and approve a specific proposal before execution. | [Repo](https://github.com/kashifsmerchant/mission-control) · [Fork](https://github.com/kashifsmerchant/mission-control/fork) · [ZIP](https://github.com/kashifsmerchant/mission-control/archive/refs/heads/main.zip) |
| [**Workflow Composer**](workflow-composer/) | Connect tools visually, branch on results and resume from saved checkpoints. | [Repo](https://github.com/kashifsmerchant/workflow-composer) · [Fork](https://github.com/kashifsmerchant/workflow-composer/fork) · [ZIP](https://github.com/kashifsmerchant/workflow-composer/archive/refs/heads/main.zip) |
| [**Policy Studio**](policy-studio/) | Tune decision thresholds, test labeled cases and roll back a policy release. | [Repo](https://github.com/kashifsmerchant/policy-studio) · [Fork](https://github.com/kashifsmerchant/policy-studio/fork) · [ZIP](https://github.com/kashifsmerchant/policy-studio/archive/refs/heads/main.zip) |
| [**Agent Time Machine**](agent-time-machine/)<br>[Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/agent-time-machine/examples/report.html) | Replay decisions against new rules and detect changed or duplicate actions. | [Repo](https://github.com/kashifsmerchant/agent-time-machine) · [Fork](https://github.com/kashifsmerchant/agent-time-machine/fork) · [ZIP](https://github.com/kashifsmerchant/agent-time-machine/archive/refs/heads/main.zip) |
| [**Shadow Mode**](shadow-mode/)<br>[Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/shadow-mode/examples/report.html) | Compare candidate decisions with human reviews and flag unsafe approvals. | [Repo](https://github.com/kashifsmerchant/shadow-mode) · [Fork](https://github.com/kashifsmerchant/shadow-mode/fork) · [ZIP](https://github.com/kashifsmerchant/shadow-mode/archive/refs/heads/main.zip) |
| [**Contract Navigator**](contract-navigator/)<br>[Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/contract-navigator/examples/report.html) | Compare contract revisions, cite clauses and export renewal deadlines. | [Repo](https://github.com/kashifsmerchant/contract-navigator) · [Fork](https://github.com/kashifsmerchant/contract-navigator/fork) · [ZIP](https://github.com/kashifsmerchant/contract-navigator/archive/refs/heads/main.zip) |
| [**Context Detective**](context-detective/)<br>[Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/context-detective/examples/report.html) | Trace unsupported claims to stale, missing or restricted sources and rerun retrieval. | [Repo](https://github.com/kashifsmerchant/context-detective) · [Fork](https://github.com/kashifsmerchant/context-detective/fork) · [ZIP](https://github.com/kashifsmerchant/context-detective/archive/refs/heads/main.zip) |

## Start with one project

Clone a standalone repository or use its **Fork** link above. Each repository includes its own source, tests and GitHub Actions workflow. For example, start Workflow Composer locally with these commands.

```sh
git clone https://github.com/kashifsmerchant/workflow-composer.git
cd workflow-composer
python -m workflow_composer serve
```

Open the printed loopback address. Load a JSON file, edit the graph and run your first workflow. To reuse this project in an application, activate a virtual environment and run `python -m pip install .`. For direct library use see the examples in each README. The optional local model adapters require a separately configured model service. PDF ingestion uses an optional dependency.

## Test the collection

The [portfolio repository](https://github.com/kashifsmerchant/kashifsmerchant) includes copies of all seven tools under `agents/`. From the portfolio root, run the following.

```sh
python agents/check.py
```

This tests each project in an isolated process, checks the portable rule engines for drift and runs a [renewal review](integration.md) across all seven tools. The example should hold a proposed policy change and keep an outdated citation under review. A hold is the expected result. To print every decision use the commands in the guide.

## Choose a starting point

- **Building an assistant** — Design a graph in Workflow Composer. Route uncertain actions through Policy Studio and Mission Control.
- **Changing a decision rule** — Reproduce historical decisions in Agent Time Machine. Compare paired results in Shadow Mode before widening autonomy.
- **Reviewing evidence** — Extract passages with Contract Navigator. Supply structured claims, citations and access rules to Context Detective to audit evidence quality.

## Contributing

Use the standalone repository for changes to one tool. Use the portfolio repository for changes to the integrated workflow. Include a regression test and synthetic inputs. Keep private documents, model responses, operator records, tokens, reports and databases out of version control. Run the suite before opening a pull request. When changing policy semantics, synchronize the three copies of `rules.py` in Policy Studio, Agent Time Machine and Shadow Mode.

Each standalone repository runs its own tests on `main`. The portfolio runs a separate integration workflow against the copies in this directory. The [MIT license](LICENSE) covers this directory and the original code in each project. External services, optional dependencies and models have their own terms.
