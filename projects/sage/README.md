# Sage · Seasonal lawn planner

[Open the interactive demo](https://kashifsmerchant.github.io/kashifsmerchant/projects/sage/) · [Open full Sage](https://lawn-maintenance.vercel.app/) · [Kashif Merchant’s project gallery](https://kashifsmerchant.github.io/kashifsmerchant/)

A later spring can move a dozen reminders. Sage shows exactly which dates change before you commit to a schedule. The planner runs locally with sample dates. Open `index.html` in a browser to try it offline.

## Try a later spring

1. Select **Later green-up** to move the start of the sample season by two weeks.
2. Check the proposed dates. Twelve reminders move and one drops out of the shorter season. Open a reminder for its rule, or filter by month.
3. **Discard** keeps the original schedule. **Confirm plan** makes the proposal current and preserves one undo step.
4. Select **Save calendar** for an all-day iCalendar file covering every confirmed month. Import it once into a calendar you control. Subsequent edits leave previously imported events unchanged.

## Why dates move

| Check | Warm season | Cool season |
| --- | --- | --- |
| Starting photo | At green-up | At green-up |
| New growth | 14 days after green-up | 7 days after green-up |
| High-traffic areas | 60 days after green-up | 75 days before frost |
| Compare photos | 42 days after green-up | 42 days before frost |
| Soil moisture | Every 2, 3 or 4 weeks from green-up | Same interval |
| Review | 7 days before frost | 7 days before frost |

Schedules can cross New Year and span 90 to 365 days. Moisture checks stop before the final week. These are illustrative observation reminders. Local conditions vary, and the demo does not access weather, location, photos or a calendar account.

## Inside the planner

`planner.js` computes dates, compares plans and creates calendar files. Plain calendar dates use UTC arithmetic to avoid daylight-saving shifts. Each reminder has a stable role or sequence number, so the preview distinguishes moves from additions and removals.

`app.js` keeps the form, proposal and confirmed plan separate. Editing a proposal invalidates it. Only confirmed dates can reach the exporter. Reloading resets the session. The full Sage app opens separately.

Run the dependency-free checks with Node.js.

```sh
node --test planner.test.cjs
```

Tests cover leap years, cross-year seasons, invalid dates, recurring checks, preview and approval, discard, undo, and calendar formatting.
