# Workstream Rebuilder

**What does the whole workflow improve?** This portfolio demo lets an operations lead compare a current fictional service process with a proposed redesign, including specialist capacity, exception demand, rework and the full elapsed-time tail.

[Open the production demo](https://workstream-rebuilder-kashif.vercel.app/) · [Project series](https://github.com/kashifsmerchant#the-series)

## Try the four release counterexamples

- **Classification alone:** faster intake lowers intake utilization but increases the maximum specialist review queue (33 to 39 cases with default assumptions), without increasing five-day completions.
- **Remove redundant approval:** eliminates its modeled staffing requirement and decreases average elapsed time, with no drop in completed cases at the default fixture.
- **Routine work first:** improves average elapsed time while worsening the 90th-percentile cohort lower-bound duration; inspect complex cases.
- **Exception-rate stress test:** change the uncertain exception parameter from 30% to 70% for the same proposal. Completed cases decrease and the exception desk becomes saturated.

The balanced proposal combines reduced intake, a second reviewer, removal of the fictional redundant approval, improved review depth and shorter handoffs. It completes 146 of 150 arrivals at default settings, versus 106 for the model baseline. Neither result represents real production performance or claimed savings.

## Reproducible model

Five synthetic weekdays (09:00-17:00) have fixed algorithmically generated case cohorts, with shared demand assumptions for baseline and proposed comparisons. Calendar-minute event arrivals, finite non-preemptive workers, FIFO or routine-priority queue, working-minute service, overnight pausing, explicit wall-clock handoffs, exception score and review depth, and at most one rework return through triage are modeled. No arrivals or working time occur after the fifth close. At 17:00 Friday, incomplete cases stay open.

The baseline and proposals use the same case fixture; sensitivity recomputes the fixture with the chosen exception-rate assumption. All fixture values and processing assumptions are synthetic. The classification reduction cuts intake service but can lower exception detection above 65%. Approval removal is valid only in this fictional redundant control; a real workflow would require control-owner approval. Scheduled staff hours are capacity assumptions, not payroll costs. Waiting minutes are elapsed time, including overnight pauses. The average and completed-only percentiles exclude pending cases; cohort percentile lower bounds include each open case's observed age, not its unknown future completion time. Escape proportion uses the fulfilled-case denominator.

The app has adjustable assumptions, paired station load and queue metrics, daily backlog, exception-rate sensitivity, per-case trace comparison and a measurable pilot plan with reversal gates. Export produces full JSON results and event trails for both scenarios. The app operates entirely in the browser with no real systems, accounts or network requests.

### Reference events (exact, zero-minute tolerance)

One routine reference case arrives Monday at 09:00, review depth 85%. With standard 18-minute handoffs, the expected stage starts/ends in elapsed minutes since Monday midnight are: Intake 540–555; Triage 573–582; Review 600–617; Approval 635–643; Fulfillment 661–668. With zero handoffs the finish is 596; arriving 16:45 Monday with zero handoffs completes Tuesday 09:41 (2021), with work paused overnight. These references are independently hand-calculated and checked by the test suite.

## Run locally

```sh
python3 -m http.server 8000 --directory dist
```

Open http://localhost:8000. Test with Node.js 22+:

```sh
node --test tests/engine.test.mjs
```

No external dependencies or API keys. MIT license. Independent portfolio project by Kashif Merchant; fictional data only.
