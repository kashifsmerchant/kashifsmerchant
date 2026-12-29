# AgentOps

**Who owns the next edit?** Two scripted agents share a fictional storefront. Atlas has saved a payment label when Nova asks to edit the same file. Decide when to transfer the draft and whether an undo can safely proceed.

[Open the interactive demo](https://kashifsmerchant.github.io/kashifsmerchant/projects/agentops/) or open `index.html` offline in a modern browser. The simulation runs in one page without a server, account or API key.

## Try it

1. **Collision.** Choose **Try the same file**. Atlas holds `checkout/`, so Nova's request for `checkout/pay.js` fails. Choose **Update the banner** to see an independent edit succeed. Select **Payment** or **Banner** to inspect each change.
2. **Recovery.** Interrupt Atlas and try a takeover. Recover the saved draft, offer it to Nova and try writing before Nova accepts. After the transfer, test a stale edit and a vague payment label. Restore the label and commit after all three checks pass.
3. **Rollback.** Add a later edit and try to undo v5. The newer label stays in place. Replay without the later edit to see the original label restored at v6. The banner survives both outcomes.

**Play walkthrough** follows the main sequence automatically. The chapter controls recreate earlier states. Expand an activity entry to see why the workspace accepted or refused that operation.

## What the model enforces

| Decision | Rule |
| --- | --- |
| Reserve | A folder covers every file under its path. Checking for overlap and recording a hold happen in the same synchronous operation. |
| Recover | A simulated interruption freezes writes and preserves the draft. Recovery rotates the session number and clears prior verification. |
| Transfer | Both agents wait while a transfer is pending. Only the named recipient can accept. The old session can no longer write. |
| Commit | Check for nonempty text, length and action wording. Recheck the session, exact draft and base version before saving. Release the hold on success. |
| Undo | Require an unreserved path and a match on both file version and value. Record the reversal as a new revision. |

[engine.js](engine.js) owns the files, holds, checks and event history. [demo.js](demo.js) drives the scenarios using the same operations exercised by [the tests](engine.test.cjs). [app.js](app.js) renders snapshots and handles the controls.

## Verification and limits

Run the deterministic checks with Node.js 20 or newer. No package installation is required.

```sh
node --test engine.test.cjs
```

The contention test queues overlapping requests in both orders on a single JavaScript event loop. Exactly one succeeds in each run. Separate browsers, threads and processes do not share this state. Real concurrent workers would need a shared authority that atomically grants reservations and checks ownership on every write.

All paths, agents and file contents are fictional. The model illustrates coordination and version checks in memory. It has no filesystem access, authenticated identities, durable crash recovery or live AI model. Reloading the page resets the workspace.
