# Workstream Rebuilder · Source and tests

[Open the simulator](https://workstream-rebuilder-kashif.vercel.app/) · [Browse the release source](https://github.com/kashifsmerchant/kashifsmerchant/tree/5dbbc4767a656016caf4f016b4babfeffae47b38/projects/workstream-rebuilder) · [Simulation engine](https://github.com/kashifsmerchant/kashifsmerchant/blob/5dbbc4767a656016caf4f016b4babfeffae47b38/projects/workstream-rebuilder/dist/engine.mjs) · [Nine executable tests](https://github.com/kashifsmerchant/kashifsmerchant/blob/5dbbc4767a656016caf4f016b4babfeffae47b38/projects/workstream-rebuilder/tests/engine.test.mjs)

## Where does the wait go?

Faster classification pushes a bigger queue into specialist review. Prioritizing routine work improves the average for completed cases, but the longest waits grow. The simulator makes both effects visible by holding the same 150 synthetic arrivals constant across five working days.

| Scenario | Completed | Still open | Peak review queue | Mean minutes for completed cases | Cohort p90 lower bound in minutes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 106 | 44 | 33 | 1,268 | 1,628 |
| Classification alone | 105 | 45 | 39 | 1,197 | 1,608 |
| Remove redundant approval | 106 | 44 | 33 | 1,179 | 1,602 |
| Routine work first | 113 | 37 | 33 | 867 | 2,576 |
| Balanced proposal | 146 | 4 | 2 | 206 | 1,030 |

The mean excludes unfinished cases. The cohort measure includes each open case at its age when the simulation stops. Its final duration can only be longer. These figures describe the sample workload under the model’s assumptions.

## Reproduce the comparison

From the [release snapshot](https://github.com/kashifsmerchant/kashifsmerchant/tree/5dbbc4767a656016caf4f016b4babfeffae47b38), run the following with Node.js 22 or newer.

```sh
node --test projects/workstream-rebuilder/tests/engine.test.mjs
```

The tests cover hand-calculated events, overnight processing, queue capacity, rework, stable replay and cases where an appealing average hides a worse outcome.
