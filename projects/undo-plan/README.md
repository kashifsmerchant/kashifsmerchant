# Undo Plan

An independent project in Kashif Merchant's agentic product portfolio.

**User outcome:** Inspect recovery behavior before acting, then safely recover eligible changes without overwriting someone else's legitimate work.

This browser-only reference workspace uses a fictional support system with five case records, a simulated ledger, a staged notification, and one unsupported effect. It is a deterministic SDK demonstration, not a live agent or integration. Nothing is sent or changed outside the browser.

## Try the reference scenarios

- **Clean recovery:** All five original case updates are eligible. The notification is still staged. The ledger is offset rather than erased. The external export remains unsupported.
- **Mixed recovery:** A later edit on case C-104 is intentionally preserved; an injected write failure on C-105 remains unresolved until you clear the fixture fault and retry. Repeat a verified operation and the audit will record an idempotent no-op.
- **Deadline expired:** One later edit is preserved and the staged notification has crossed the simulated deadline. There is no modeled unsend operation.

Use Dry run to see eligibility without changing the workspace. Select any register row to inspect the snapshots, expected version, operation, preconditions, verification criteria and residual effects. Execute all actions or one selected recovery. Test the deadline using the simulation clock, or simulate a legitimate later edit. Export the state and audit as JSON.

## Implementation

```text
dist/
  index.html
  styles.css
  app.mjs
  engine.mjs
tests/
  engine.test.mjs
```

The exported engine functions provide a small reference SDK: createWorkspace, applyBulk, simulateEdit, setFault, stageMessage, advanceClock, dryRun, inspect, recover, recoverAll and evidence. Each action has a stable ID, resource identity, before/after snapshot, expected version when supported, category, eligibility, operation, residual effects, and postcondition. The recovery path rechecks current eligibility immediately before writes. Record versions increment exactly once upon recovery. Compensation retains the original ledger entry, and validates that there is exactly one inverse entry and the net delta is zero. A simulated message can be canceled only before its deadline; after that boundary the SDK refuses to recall it.

The current implementation keeps all state and audit entries in browser memory while the page is open. Refresh reloads a fixture. It demonstrates version-based conflict handling and recovery receipts, not distributed concurrency, real payment reversals, persistence, or externally verified evidence. An already verified receipt means the action's recovery was verified at execution time; later legitimate work is not automatically reverted.

## Run locally

No dependencies, account, or API key required.

```bash
python3 -m http.server 8000 --directory dist
```

Open http://localhost:8000.

To run the Node.js engine test suite with a recent Node release:

```bash
node --test tests/engine.test.mjs
```

The tests cover clean and mixed scenarios, failed recovery, retry, postconditions, duplicate retries, dry-run immutability, compensation and the delivery deadline. Browser UI and published deployment require separate verification.

## Safety

Every entity and effect is fictional. No employer code, customer records, credentials, or external APIs are included. No real message, payment or customer update is performed. The reference implementation is not a production recovery transaction system.

License: MIT (repository license).
