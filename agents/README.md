# Open-source tools for AI agents

Seven independent Python projects for building and operating agent workflows. Each directory includes a Python API, CLI, test suite, examples, an MIT license and a standalone build. Run the core tools locally with Python 3.11 or later. No API key is required.

[**Fork the collection**](https://github.com/kashifsmerchant/kashifsmerchant/fork) · [Run a workflow using all seven](integration.md) · [See the portfolio](https://kashifsmerchant.github.io/kashifsmerchant/#open-source)

| Project | What you can build | Standalone release |
| --- | --- | --- |
| [**Mission Control**](mission-control/) | Queue real jobs, pause workers and approve a specific proposal before execution. | [Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/agents/mission-control) · [ZIP](https://github.com/kashifsmerchant/kashifsmerchant/archive/refs/heads/agents/mission-control.zip) |
| [**Workflow Composer**](workflow-composer/) | Connect tools visually, branch on results and resume from saved checkpoints. | [Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/agents/workflow-composer) · [ZIP](https://github.com/kashifsmerchant/kashifsmerchant/archive/refs/heads/agents/workflow-composer.zip) |
| [**Policy Studio**](policy-studio/) | Tune decision thresholds, test labeled cases and roll back a policy release. | [Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/agents/policy-studio) · [ZIP](https://github.com/kashifsmerchant/kashifsmerchant/archive/refs/heads/agents/policy-studio.zip) |
| [**Agent Time Machine**](agent-time-machine/) | Replay decisions against new rules and detect changed or duplicate actions. | [Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/agent-time-machine/examples/report.html) · [Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/agents/agent-time-machine) · [ZIP](https://github.com/kashifsmerchant/kashifsmerchant/archive/refs/heads/agents/agent-time-machine.zip) |
| [**Shadow Mode**](shadow-mode/) | Compare candidate decisions with human reviews and flag unsafe approvals. | [Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/shadow-mode/examples/report.html) · [Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/agents/shadow-mode) · [ZIP](https://github.com/kashifsmerchant/kashifsmerchant/archive/refs/heads/agents/shadow-mode.zip) |
| [**Contract Navigator**](contract-navigator/) | Compare contract revisions, cite clauses and export renewal deadlines. | [Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/contract-navigator/examples/report.html) · [Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/agents/contract-navigator) · [ZIP](https://github.com/kashifsmerchant/kashifsmerchant/archive/refs/heads/agents/contract-navigator.zip) |
| [**Context Detective**](context-detective/) | Trace unsupported claims to stale, missing or restricted sources and rerun retrieval. | [Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/context-detective/examples/report.html) · [Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/agents/context-detective) · [ZIP](https://github.com/kashifsmerchant/kashifsmerchant/archive/refs/heads/agents/context-detective.zip) |

## Start with one project

Clone the release branch for just the tool you want. Replace `workflow-composer` with any project directory name. Each release branch contains its own source, tests and GitHub Actions workflow at the root.

```sh
git clone --single-branch --branch agents/workflow-composer https://github.com/kashifsmerchant/kashifsmerchant.git workflow-composer
cd workflow-composer
python -m workflow_composer serve
```

Open the printed loopback address. Load a JSON file, edit the graph and run your first workflow. To reuse this project in an application, activate a virtual environment and run `python -m pip install .`. For direct library use see the examples in each README. The optional local model adapters require a separately configured model service. PDF ingestion uses an optional dependency.

## Develop on a fork

A default-branch fork includes all seven directories under `agents/`. From the root of your fork run the following.

```sh
python agents/check.py
```

This tests each project in an isolated process, checks the portable rule engines for drift and runs a [renewal review](integration.md) across all seven tools. The example should hold a proposed policy change and keep an outdated citation under review. A hold is the expected result. To print every decision use the commands in the guide.

## Choose a starting point

- **Building an assistant** — Design a graph in Workflow Composer. Route uncertain actions through Policy Studio and Mission Control.
- **Changing a decision rule** — Reproduce historical decisions in Agent Time Machine. Compare paired results in Shadow Mode before widening autonomy.
- **Reviewing evidence** — Extract passages with Contract Navigator. Supply structured claims, citations and access rules to Context Detective to audit evidence quality.

## Contributing

Change the source in the project directory on your fork. Include a regression test and synthetic inputs. Keep private documents, model responses, operator records, tokens, reports and databases out of version control. Run the suite before opening a pull request. When changing policy semantics, synchronize the three copies of `rules.py` in Policy Studio, Agent Time Machine and Shadow Mode.

The main tree is the development copy. Individual release branches are self-contained snapshots. Nested workflows run when the project is checked out as a standalone repository. The collection has a separate integration workflow. The [MIT license](LICENSE) covers this directory and the original code in each project. External services, optional dependencies and models have their own terms.
