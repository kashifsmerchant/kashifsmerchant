# GroundTruth

[Open the review desk](https://kashifsmerchant.github.io/kashifsmerchant/projects/groundtruth/)

Two approved policies give different answers to the same question. One says guests get 14 days of access. The newer guide says 30. Which one should an AI assistant cite?

GroundTruth checks the evidence behind an answer after retrieval. It compares structured policy records, explains which sources it excluded and withholds an answer when the evidence conflicts or runs out. A simulated reviewer can resolve one request without rewriting the sources.

## Try a decision

1. In **Guest access**, expand the excerpts for A-14 and P-07. Inspect the prior edition and stale handbook under **Excluded sources**.
2. Choose **Resolve conflict**, select A-14 and **Owner confirmation**, then apply the 14-day limit. Inspect the citation and the decision trail. **Undo decision** reopens the conflict. Choose P-07 to see a different outcome.
3. Select **Export links**. An expired handbook, an overdue review and a future replacement leave the agent without a usable source.
4. Select **Version history**. The two applicable records agree on 90 days. Inspect both citations.
5. In **Benchmark**, change the freshness window and open each error. **Reset demo** clears the review history and restores the defaults.

## How a source earns a citation

The snapshot date is 30 June 2026. The rule in [engine.js](engine.js) accepts a set of sources for one question. Each record has a source ID, plan, approval status, effective date, last check date, excerpt and duration. A record can also name the edition it replaces or an expiration date.

- Consider only approved Standard-plan records that are complete and in force. Start dates are inclusive and expiration dates are exclusive.
- A valid replacement retires the prior edition once it takes effect. Expiration or an overdue review cannot revive that earlier edition. A future or draft edition cannot retire today’s rule.
- Exclude records checked more than 90 days ago on the review desk. The benchmark also offers 30 and 180 days.
- One distinct duration supports an answer with every agreeing citation. Multiple durations require review. Zero eligible sources produce no answer.
- A reviewer can choose one eligible citation and record a reason for an open conflict. The automated finding stays visible in the trail. Undo appends an event.

The interface in [desk.js](desk.js) holds the session in memory. Refreshing clears it. These are fictional documents and simulated reviews. The demo uses structured durations and does no language extraction, retrieval, user authentication or live policy updates.

## What the benchmark measures

[benchmark.js](benchmark.js) contains 16 synthetic cases separate from the three interactive examples. Each has an explicit answer-or-review label and an explanation from a fictional policy owner. The decision rule sees only the source records. The scorer compares the resulting decision with the label. Eight cases require review, including cases where no answer is supported.

| Maximum age | Correct holds | False alarms | Misses | Correct passes | Precision | Recall | Coverage |
| ----------- | ------------: | -----------: | -----: | -------------: | --------: | -----: | -------: |
| 30 days     |             7 |            2 |      1 |              6 |     77.8% |  87.5% |     8/16 |
| 90 days     |             6 |            1 |      2 |              7 |     85.7% |    75% |    10/16 |
| 180 days    |             6 |            0 |      2 |              8 |      100% |    75% |    12/16 |

Precision is the share of flags that required review. Recall is the share of required reviews caught. Coverage counts questions with at least one eligible source, including disagreements. A false alarm delays a supported answer. A miss lets a risky answer through.

At 90 days, the rule misses a still-valid conflicting memo (Q03) and a suspension absent from the feed (Q07). It also delays an annual policy (Q08). A longer window recovers Q03 and Q08 but admits overdue records in Q15. The missing suspension requires information the age threshold cannot supply.

The examples exercise routing behavior. They provide no estimate of production accuracy or language model performance.

## Run locally

Open [index.html](index.html) directly in a modern browser. The demo needs no build, credentials, network connection or package installation. To check the engine and reproduce all three evaluation runs with Node.js 20 or later, run

```sh
node --test engine.test.cjs
node benchmark.js
```
