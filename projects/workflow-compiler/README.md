# Workflow Compiler

An independent, browser-based reference environment by Kashif Merchant. Release 05 of the agentic product series.

**What did the demonstration leave out?** Record a successful fictional refund in a constrained task console. Compile the actual six recorded interactions into an executable specification, clarify four eligibility decisions, then test the resulting workflow. The reference interpreter is deterministic and uses no language model, external service, business or customer records, payment system, account, API key, or backend.

## Try it
1. Record each action from a synthetic standard merchandise return (18 elapsed days, $64, receipt present). The captured events include the actual action order, source and result. The last action records only a fictional simulation reference.
2. Compile the demonstration. The return cutoff, automatic approval limit, receipt branch and late branch remain unresolved: observing one successful case cannot establish those boundaries.
3. Compare the proposed conditions with policy R-17 v1. Confirm them. Eight acceptance cases pass for a valid specification; the boundary, absent/missing receipt, over-limit and unsupported gift-card scenarios are not inferred from the single demonstration.
4. Intentionally change the receipt condition to “optional” and confirm. The policy validation stops execution. A human guess cannot silently override the active policy.
5. Select R-17 v2 (20 days/$75). Prior confirmation and dependent tests become stale. Fill from the active policy, explicitly reconfirm and replay the revised boundaries.
6. Select any test to inspect its case inputs, expected and actual decision, reason and action trace. Export review JSON to save events, specification, policy, blockers and test evidence.

## Supported action vocabulary
Open a return request; check receipt; check elapsed days; check amount; approve; record a simulated refund. The compiler rejects incomplete, out-of-order or altered supported events. The interpreter does not support arbitrary workflows or gift-card returns. Missing inputs stop with an unknown result; a known absent required receipt is denied. Stale or contradictory rules block execution. A refund flag in exported JSON denotes simulated approval only.

All fixtures are fictional. Policy R-17 is an example designed to show differences between policy-backed, observed, human-confirmed and unsupported behavior. A real deployment would need approved policies, tested adapters, actual evidence sources, external action gating, access controls and lifecycle management. This demo does not estimate operational performance or claim production execution.

## Run locally
```sh
python3 -m http.server 8000 --directory dist
```
Open http://localhost:8000. Reload resets the in-memory workspace. Use the built-in Node test runner with Node 22+:
```sh
node --test tests/engine.test.mjs
```

- `dist/index.html`: accessible responsive slate/coral interface.
- `dist/app.mjs`: interaction recorder, rule editor, replay evidence and JSON export.
- `dist/engine.mjs`: supported event vocabulary, compiler, validation, policy-driven replay and acceptance cases.
- `tests/engine.test.mjs`: consequential behavior tests.

MIT. Independent fictional project; copyright 2026 Kashif Merchant. See series license.
