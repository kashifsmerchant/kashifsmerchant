<a href="https://kashifsmerchant.github.io/kashifsmerchant/"><img src="assets/banner.svg" width="100%" alt="Kashif Merchant · AI Product Leader"></a>

[**Interactive portfolio**](https://kashifsmerchant.github.io/kashifsmerchant/) &nbsp; · &nbsp; [Career & case studies](https://kashifmerchant.com/portfolio) &nbsp; · &nbsp; [Résumé](https://kashifmerchant.com/resume.pdf) &nbsp; · &nbsp; [LinkedIn](https://www.linkedin.com/in/kashifsmerchant/) &nbsp; · &nbsp; Dallas, TX

I lead product teams reimagining business workflows with **AI agents and assistants**. In **12+ years in product**, I’ve helped ship **15+ AI and machine learning products** across **five industries**.

My work on **AI and agent platforms** focuses on capabilities teams can reuse across workflows. A shared **registry** helps teams discover agents and tools. A **context plane** supplies the information each agent is allowed to use. **Governance** sets the boundaries for when agents can act and when they need human approval.

I build independent demos so you can test those boundaries. Try revoking access to a data source, changing a booking after approval or handing a task from one agent to another.

## Test the guardrails

[**Run all three checks**](https://kashifsmerchant.github.io/kashifsmerchant/#guardrails) in your browser, then change a decision in any demo. The [checks](portfolio-checks.js) use each demo’s own decision rules and fictional data.

| Live demo | Decision to test | Explore the code |
| --- | --- | --- |
| [**GroundTruth**](https://kashifsmerchant.github.io/kashifsmerchant/projects/groundtruth/) | Two policies say 14 and 30 days. Can the assistant cite an answer before someone resolves the conflict? | [Source review and evaluation](projects/groundtruth/) |
| [**AgentOps**](https://kashifsmerchant.github.io/kashifsmerchant/projects/agentops/) | Two agents request the same file. Can a late write overwrite a recovered draft after a handoff? | [Coordination and recovery](projects/agentops/) |
| [**Morrow**](https://kashifsmerchant.github.io/kashifsmerchant/projects/morrow/) | Someone withdraws approval for a $48 canoe rental. Which parts of the trip can go ahead? | [Revocable approvals](projects/morrow/) |

## Inside AssistIQ

**You approved a booking for 10 am. The request changes to 4 pm. Should the approval still count?**

[**Try AssistIQ**](https://kashifsmerchant.github.io/assistiq-portfolio/) · [Architecture and source](https://github.com/kashifsmerchant/assistiq-portfolio) · [73 executable evaluations](https://github.com/kashifsmerchant/assistiq-portfolio/blob/main/evaluations.js)

[![AssistIQ studio booking, proposed time, approval step and decision trace](assets/assistiq.jpg)](https://kashifsmerchant.github.io/assistiq-portfolio/)

Choose **Changed request** and approve the move. The booking stays put. Then inject a duplicate call in **Evaluations**. The final booking still looks right, but one of 73 cases fails and the simulated release stops. These tests check policy behavior on fixed inputs.

## Product experiments

| Try it | What to change | Explore the code |
| --- | --- | --- |
| [**Context Stack**](https://kashifsmerchant.github.io/kashifsmerchant/projects/context-stack/) | Revoke ledger access in a brief drawn from 20,000 synthetic records. The measured 72% disappears. A forecast stays labeled as a forecast. | [Retrieval and permissions](projects/context-stack/) |
| [**Surface Replay**](https://kashifsmerchant.github.io/kashifsmerchant/projects/surface-replay/) | Undo a known camera turn on a 3D face, then try a smile. A partial view shows when to withhold a comparison. | [3D geometry](projects/surface-replay/) |
| [**Nightfall**](https://kashifsmerchant.github.io/kashifsmerchant/projects/nightfall/) | Explore 30 sample nights or open an Oura export locally. Compare sleep stages and overnight biometrics. | [Offline viewer](projects/nightfall/) |
| [**Sage**](https://kashifsmerchant.github.io/kashifsmerchant/projects/sage/) | Move the start of spring, inspect every shifted reminder and export the confirmed plan to a calendar. | [Scheduling engine](projects/sage/) |

## The series

Five interactive studies of what happens before and after an agent takes action.

| Live demo | Decision to test |
| --- | --- |
| [Policy Wind Tunnel](https://kashifsmerchant.github.io/kashifsmerchant/projects/policy-wind-tunnel/dist/) | Does a new return rule break older orders? |
| [Promise-to-Proof](https://kashifsmerchant.github.io/kashifsmerchant/projects/promise-to-proof/dist/) | Did a corrected invoice reach the right customer? |
| [Undo Plan](https://undo-plan-kashif.vercel.app/) | Which updates can we reverse without overwriting later edits? |
| [Workstream Rebuilder](https://workstream-rebuilder-kashif.vercel.app/) | Does faster intake overload the next team? |
| [Workflow Compiler](https://workflow-compiler-kashif.vercel.app/) | Which rules did a single demonstration leave ambiguous? |

All demos start with fictional data. [Explore the full collection and source](https://kashifsmerchant.github.io/kashifsmerchant/) or [connect with me](https://www.linkedin.com/in/kashifsmerchant/).
