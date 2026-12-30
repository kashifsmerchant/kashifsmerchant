<a href="https://kashifsmerchant.github.io/kashifsmerchant/"><img src="assets/banner.svg" width="100%" alt="Kashif Merchant · AI Product Leader"></a>

<p align="center"><strong>Reimagining business workflows with AI agents, assistants and reusable enterprise platforms.</strong></p>

[**Interactive portfolio**](https://kashifsmerchant.github.io/kashifsmerchant/) &nbsp; · &nbsp; [Career & case studies](https://kashifmerchant.com/portfolio) &nbsp; · &nbsp; [Résumé](https://kashifmerchant.com/resume.pdf) &nbsp; · &nbsp; [LinkedIn](https://www.linkedin.com/in/kashifsmerchant/) &nbsp; · &nbsp; Dallas, TX

I lead product teams building **AI agents and assistants** that help people make decisions and carry them out. In **12+ years in product**, I’ve helped ship **15+ AI and machine learning products** across **five industries**.

I focus on **AI and agent platforms** that let teams reuse capabilities across products. A **registry** helps teams find agents and tools. A **context plane** supplies information each agent can access. **Governance** defines when an agent can act and when it needs approval.

[**Open-source tools**](#open-source-tools) · [Try AssistIQ](#assistiq) · [Agent demos](#agent-demos) · [Featured projects](#featured-projects) · [Browse by capability](#browse-by-capability)

## Open-source tools

Fork any of these seven MIT-licensed Python projects, or run them together. Each repository includes source, tests and examples you can adapt to your own data.

[**Fork the collection**](https://github.com/kashifsmerchant/kashifsmerchant/fork) · [Setup guide](agents/) · [One workflow using all seven](agents/integration.md)

| Project | What it does | Get started |
| --- | --- | --- |
| [**Mission Control**](https://github.com/kashifsmerchant/mission-control) | Queue real jobs, pause workers and approve a specific proposal before execution. | [Fork](https://github.com/kashifsmerchant/mission-control/fork) · [ZIP](https://github.com/kashifsmerchant/mission-control/archive/refs/heads/main.zip) |
| [**Workflow Composer**](https://github.com/kashifsmerchant/workflow-composer) | Connect tools visually, branch on results and resume from saved checkpoints. | [Fork](https://github.com/kashifsmerchant/workflow-composer/fork) · [ZIP](https://github.com/kashifsmerchant/workflow-composer/archive/refs/heads/main.zip) |
| [**Policy Studio**](https://github.com/kashifsmerchant/policy-studio) | Tune decision thresholds, test labeled cases and roll back a policy release. | [Fork](https://github.com/kashifsmerchant/policy-studio/fork) · [ZIP](https://github.com/kashifsmerchant/policy-studio/archive/refs/heads/main.zip) |
| [**Agent Time Machine**](https://github.com/kashifsmerchant/agent-time-machine) | Replay decisions against new rules and detect changed or duplicate actions. | [Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/agent-time-machine/examples/report.html) · [Fork](https://github.com/kashifsmerchant/agent-time-machine/fork) · [ZIP](https://github.com/kashifsmerchant/agent-time-machine/archive/refs/heads/main.zip) |
| [**Shadow Mode**](https://github.com/kashifsmerchant/shadow-mode) | Compare candidate decisions with human reviews and flag unsafe approvals. | [Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/shadow-mode/examples/report.html) · [Fork](https://github.com/kashifsmerchant/shadow-mode/fork) · [ZIP](https://github.com/kashifsmerchant/shadow-mode/archive/refs/heads/main.zip) |
| [**Contract Navigator**](https://github.com/kashifsmerchant/contract-navigator) | Compare contract revisions, cite clauses and export renewal deadlines. | [Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/contract-navigator/examples/report.html) · [Fork](https://github.com/kashifsmerchant/contract-navigator/fork) · [ZIP](https://github.com/kashifsmerchant/contract-navigator/archive/refs/heads/main.zip) |
| [**Context Detective**](https://github.com/kashifsmerchant/context-detective) | Trace unsupported claims to stale, missing or restricted sources and rerun retrieval. | [Report](https://kashifsmerchant.github.io/kashifsmerchant/agents/context-detective/examples/report.html) · [Fork](https://github.com/kashifsmerchant/context-detective/fork) · [ZIP](https://github.com/kashifsmerchant/context-detective/archive/refs/heads/main.zip) |

## AssistIQ

**Flagship project · Booking assistant**

A customer approves a move to 10 a.m. The request changes to 4 p.m. before the assistant submits it. Should the move go through?

[![AssistIQ booking preview with the proposed time, approval step and decision trace](assets/assistiq.jpg)](https://kashifsmerchant.github.io/assistiq-portfolio/)

<details>
<summary><strong>Submit the approved time of 10 a.m.</strong> · Reveal the outcome</summary>

The approved request matches the proposed move. The assistant makes one call and records the change in the audit log. Try **Move a booking** in the [simulator](https://kashifsmerchant.github.io/assistiq-portfolio/).

</details>

<details>
<summary><strong>Submit the new time of 4 p.m.</strong> · Reveal the outcome</summary>

The booking stays put. Asking again adds a step, but keeps the customer in control of the exact time. Try **Changed request** in the [simulator](https://kashifsmerchant.github.io/assistiq-portfolio/).

</details>

<details>
<summary><strong>Submit the approved move twice</strong> · Reveal the test result</summary>

The final time looks right. The extra call still fails one of 73 checks and puts the simulated release on hold. Open **Evaluations** and choose **Inject duplicate call** to see why the action history matters.

</details>

[**Launch AssistIQ**](https://kashifsmerchant.github.io/assistiq-portfolio/) · [Decision engine](https://github.com/kashifsmerchant/assistiq-portfolio/blob/main/engine.js) · [73 evaluation cases](https://github.com/kashifsmerchant/assistiq-portfolio/blob/main/evaluations.js) · [Architecture](https://github.com/kashifsmerchant/assistiq-portfolio)

## Agent demos

Explore three reusable capabilities in the [interactive platform diagram](https://kashifsmerchant.github.io/kashifsmerchant/). Each demo uses fictional data and runs locally in your browser.

| Live demo | Decision to test | Product trade-off |
| --- | --- | --- |
| [**Relay**](https://kashifsmerchant.github.io/kashifsmerchant/projects/relay/)<br>[Source](projects/relay/) | Choose speed or cost when the registry routes a $200 US credit. | Saving five cents adds 2.6 seconds. Neither setting changes an agent’s spending limit. |
| [**Briefcase**](https://kashifsmerchant.github.io/kashifsmerchant/projects/briefcase/)<br>[Source](projects/briefcase/) | Give a payment partner consent to investigate a refund, then revoke ledger access. | The transfer ID disappears. Withholding the packet protects the customer but delays the investigation. |
| [**Counteroffer**](https://kashifsmerchant.github.io/kashifsmerchant/projects/counteroffer/)<br>[Source](projects/counteroffer/) | Buy 240 scanner cases. Try a split shipment and then select manager sign-off. | Two deliveries save $370. A shorter deadline pushes the order above the agent’s $4,000 limit. |

## Featured projects

<table>
  <tr>
    <td width="33%" valign="top">
      <a href="https://kashifsmerchant.github.io/kashifsmerchant/projects/groundtruth/"><img width="100%" src="assets/groundtruth.jpg" alt="GroundTruth policy review"></a>
      <br><a href="https://kashifsmerchant.github.io/kashifsmerchant/projects/groundtruth/"><b>GroundTruth</b></a><br>
      Which policy can the assistant cite?
      <br><br><a href="https://github.com/kashifsmerchant/kashifsmerchant/tree/main/projects/groundtruth/">Source</a>
    </td>
    <td width="33%" valign="top">
      <a href="https://kashifsmerchant.github.io/kashifsmerchant/projects/agentops/"><img width="100%" src="assets/agentops.jpg" alt="AgentOps shared workspace"></a>
      <br><a href="https://kashifsmerchant.github.io/kashifsmerchant/projects/agentops/"><b>AgentOps</b></a><br>
      Who can edit a file after a handoff?
      <br><br><a href="https://github.com/kashifsmerchant/kashifsmerchant/tree/main/projects/agentops/">Source</a>
    </td>
    <td width="33%" valign="top">
      <a href="https://kashifsmerchant.github.io/kashifsmerchant/projects/morrow/"><img width="100%" src="assets/morrow.jpg" alt="Morrow trip planner"></a>
      <br><a href="https://kashifsmerchant.github.io/kashifsmerchant/projects/morrow/"><b>Morrow</b></a><br>
      What happens when a traveler withdraws approval?
      <br><br><a href="https://github.com/kashifsmerchant/kashifsmerchant/tree/main/projects/morrow/">Source</a>
    </td>
  </tr>
</table>

[**Run all three checks**](https://kashifsmerchant.github.io/kashifsmerchant/#guardrails) in your browser. The [checks](portfolio-checks.js) use each demo’s own rules and fictional data.

<details>
<summary><strong>GroundTruth</strong> · Two policies give guests 14 and 30 days. Pick one or wait?</summary>

The assistant withholds the answer and citation until a reviewer resolves the conflict. That delay prevents a confident answer based on an arbitrary choice. Undo the review to reopen the conflict.

</details>

<details>
<summary><strong>AgentOps</strong> · Atlas sends a late edit after Nova takes over. Accept it?</summary>

The workspace blocks the edit. Atlas must coordinate further changes with Nova. That extra step protects the recovered draft from a late overwrite.

</details>

<details>
<summary><strong>Morrow</strong> · A traveler withdraws approval for a $48 canoe rental. Cancel the trip?</summary>

Only the rental stops. The walk and picnic stay on the itinerary. Tracking approval for each activity takes more work, but travelers can change one decision without rebuilding the trip.

</details>

## Browse by capability

### Context and governance

| Live demo | Try this | Product trade-off |
| --- | --- | --- |
| [**Context Stack**](https://kashifsmerchant.github.io/kashifsmerchant/projects/context-stack/)<br>[Source](projects/context-stack/) | Revoke ledger access. Watch the measured 72% disappear from the brief. | A shorter brief respects current permissions and keeps forecasts separate from facts. |
| [**Policy Wind Tunnel**](https://kashifsmerchant.github.io/kashifsmerchant/projects/policy-wind-tunnel/dist/)<br>[Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/main/projects/policy-wind-tunnel) | Apply a new return policy to older orders. | Testing past orders slows rollout but exposes changes to earlier commitments. |
| [**Promise-to-Proof**](https://kashifsmerchant.github.io/kashifsmerchant/projects/promise-to-proof/dist/)<br>[Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/main/projects/promise-to-proof) | Trace a corrected invoice to its intended recipient. | Checking delivery takes longer than marking the task complete when the invoice changes. |

### Workflow design and recovery

| Live demo | Try this | Product trade-off |
| --- | --- | --- |
| [**Workflow Compiler**](https://workflow-compiler-kashif.vercel.app/)<br>[Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/release/workflow-compiler-20261229/projects/workflow-compiler) | Build a workflow from one example. Find a rule the example leaves open. | Asking for clarification slows setup but avoids turning a guess into a rule. |
| [**Workstream Rebuilder**](https://workstream-rebuilder-kashif.vercel.app/)<br>[Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/portfolio/workstream-rebuilder-release-4/projects/workstream-rebuilder) | Speed up intake and inspect the next queue. | Faster intake can increase wait times downstream. |
| [**Undo Plan**](https://undo-plan-kashif.vercel.app/)<br>[Source](https://github.com/kashifsmerchant/kashifsmerchant/tree/release/undo-plan-2026-12-29/projects/undo-plan) | Reverse an update after someone edits the same record. | Selective undo can leave cleanup work, but it protects later edits. |
| [**Sage**](https://kashifsmerchant.github.io/kashifsmerchant/projects/sage/)<br>[Source](projects/sage/) | Shift the start of spring and review reminders before calendar export. | Review adds a step and gives people a chance to catch unwanted changes. |

### Data privacy and measurement

| Live demo | Try this | Product trade-off |
| --- | --- | --- |
| [**Nightfall**](https://kashifsmerchant.github.io/kashifsmerchant/projects/nightfall/)<br>[Source](projects/nightfall/) | Compare 30 sample nights or open an Oura export locally. | Local analysis keeps personal data on the device and requires a manual import. |
| [**Surface Replay**](https://kashifsmerchant.github.io/kashifsmerchant/projects/surface-replay/)<br>[Source](projects/surface-replay/) | Undo a camera turn, then try a smile or a partial view. | Withholding a comparison leaves gaps when the visible geometry cannot support a reliable match. |

These independent demos start with fictional data. [Explore the full portfolio](https://kashifsmerchant.github.io/kashifsmerchant/) · [Connect on LinkedIn](https://www.linkedin.com/in/kashifsmerchant/)
