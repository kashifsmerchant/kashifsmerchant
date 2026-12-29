# Morrow

[Try Morrow](https://kashifsmerchant.github.io/kashifsmerchant/projects/morrow/) · A household concierge simulation by Kashif Merchant

Three friends have planned a Saturday at Fern Lake. June and Theo approved a $48 canoe rental at 10:30 am. While the booking waits, one person changes their mind. What can the agent still do?

## Stop a booking, then retry

1. As Theo, choose **Withdraw approval**. The original request is still in the queue.
2. Choose **Run final check**. Morrow cancels that request with zero bookings. The free walk and picnic stay on the itinerary.
3. Choose **Approve rental**, then **Retry booking**. A fresh request produces one simulated receipt.
4. Open **Decision history** to compare both requests. Switch to Lee for the guest’s view of the trip.

For a second case, select **Reset**. Switch to June and change the rental to 11:00 am for $54. Run the final check on the old request. Both June and Theo must now approve the revised rental before either can retry.

## Who controls what?

| Member | Can see | Can do |
| --- | --- | --- |
| June, organizer | Itinerary, terms, approvals and decision history | Change the rental, grant or withdraw her own approval, run the check |
| Theo, co-planner | Same as June | Grant or withdraw his own approval, run the check |
| Lee, guest | Itinerary and booking status | Read only |

## How it works

The local decision engine in [engine.js](engine.js) keeps a plan revision and a distinct number for each approval. A queued request captures the exact terms, revision and approval numbers. The final check compares that snapshot to the current plan immediately before it creates a receipt.

- Withdrawing and approving again creates a new approval number. Even if both people now agree, the old request still fails.
- Editing the rental increments the revision and clears both approvals. Returning to the same price and time still requires fresh approval.
- A rejected request can only be replaced once both approvals are current. An earlier request ID cannot execute its replacement.
- A completed receipt closes the simulation. Later clicks cannot duplicate or reverse the booking.

The demo uses fictional data and deterministic rules. All three roles are playable in one browser tab. Role switching illustrates visibility and authority without authenticating anyone. A live service would need authenticated sessions, server-side enforcement and durable coordination with a booking provider. There is no model, payment, external booking, or saved household data.

## Run locally

Open [index.html](index.html) in a modern browser with the files in this folder together. No build, account or server is needed. Reloading or resetting starts a fresh session.

Run the engine checks with Node.js 20 or newer.

```sh
node --test engine.test.cjs
```
