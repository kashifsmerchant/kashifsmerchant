# Context Stack · Synthetic edition

[Open the demo](https://kashifsmerchant.github.io/kashifsmerchant/projects/context-stack/)

A renewal team needs a reliable account brief. What can the assistant say when two workspaces have the same customer name, a forecast conflicts with actual usage, or a role loses permission to see the ledger?

## Reproduce a decision

1. Open **index.html** and inspect the citations for Orion Retail. Adoption is **72%** in the North workspace. Compare the seat ledger with the earlier forecast.
2. Choose **Add one active seat**. The result becomes **73%** and the reading has a new reference.
3. Choose **Revoke ledger access**. The reading and its citation disappear. The visible forecast never becomes the answer.
4. Switch to **North · Contractor**, then **South · Account lead**. Check which facts appear and which account ID they belong to. Changing role or account resets the scenario.

## Mechanics

Ten fictional sources each emit ten daily versions for 100 accounts in two workspaces. The browser generates all 20,000 records locally. The query selects the current workspace and permitted sources before matching an account by ID. It keeps the latest version of each source and attaches source references to the brief. The adoption calculation needs a usable seat count and a permitted metric definition.

This is a deterministic demonstration of retrieval and evidence selection. Everyone can inspect all fixtures in the source. Production authorization would run on a trusted service before any data reached the client. There are no live connectors or model calls.

Run `node --test engine.test.cjs` to check role changes, cross-workspace isolation, version selection, revocation, missing evidence and calculation boundaries.
