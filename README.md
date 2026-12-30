# Policy Studio

Decide which agent actions are permitted, which require review and which must stop. Draft typed rules in a browser, run labeled cases, compare a proposed release to the active policy and keep a local, versioned history.

**Python 3.11+ · Standard library · SQLite · MIT**

## Try a release

From this checkout, run the local editor.

```sh
python -m policy_studio serve examples/policy.json examples/cases.json --baseline examples/baseline.json
```

Open the printed loopback address. The proposed returns policy raises the verified refund limit from $100 to $200. **R1** changes from review to allow. **R4** is missing account status, so the agent must wait. Expand each case for its rule trace.

1. Change the upper limit to 125 and test again. R1 should fail. Change it back to 200.
2. Enter an author and select **Publish locally**. A version can be published only once. Later tests compare with the active version.
3. Download the JSON policy for your service or load a previous release as a draft. Editing a draft leaves the active version intact.

The editor writes to `studio.sqlite3` in the working directory. Use a different database for each environment. Ctrl+C stops the server.

## Use the library

In an activated virtual environment, run `python -m pip install .`. The distribution is `km-policy-studio`. The console command is `policy-studio`. From a checkout the module commands work without installing anything.

```python
import json
from pathlib import Path
from policy_studio import Policy, evaluate, impact

spec = json.loads(Path("examples/policy.json").read_text())
decide = Policy(spec)
answer = decide({"amount": 180, "verified": True, "blocked": False})
assert answer["decision"] == "allow"
assert evaluate(spec, {"amount": 180})["decision"] == "review"
print(answer["rule_id"], answer["reason"], answer["trace"])
```

Validate trusted facts at the system boundary. Enforce this decision immediately before executing a tool, and bind approval to the exact request. On evaluation errors stop the action. The library evaluates rules only. It has no authority to submit a transaction.

## Write your own policy

```json
{
  "version": "access-3",
  "default": "review",
  "rules": [
    {
      "id": "internal-read",
      "when": {"all": [
        {"field": "request.operation", "op": "eq", "value": "read"},
        {"field": "subject.roles", "op": "contains", "value": "analyst"}
      ]},
      "decision": "allow",
      "reason": "Analysts can read internal records"
    }
  ]
}
```

The example assumes the caller has already scoped the records to an internal dataset. Field names use dots for nested objects. Rules are ordered, with unique IDs and a nonempty reason. Put mandatory restrictions before grants. Version names are opaque strings. Defaults are restricted to `review` or `deny`.

| Operator | Value | Behavior |
| --- | --- | --- |
| eq, ne | Scalar | Compare like types. Booleans and numbers are distinct. A null operand can check for explicit null. |
| gt, gte, lt, lte | Number | Numeric order. Use integer minor units for money. |
| in | Nonempty scalar list | Compare the fact with suitable members. No compatible type means unknown. |
| contains | Scalar | List membership or substring for two strings. |
| exists | Boolean | Presence of the key, including a present null. |

Nest expressions under `all`, `any` or `not`. A missing field or incompatible comparison normally produces unknown. A false child settles an AND. A true child settles an OR. Negating unknown preserves it. The first true rule returns its decision. The first unresolved rule returns review without falling through. Only a false rule advances to the next rule. A trace includes field names, operators and three-valued outcomes, without copying fact values. Expressions have at most 14 levels and a policy has at most 500 rules.

## Regression tests, threshold search and rollback

Use a JSON array of objects with unique string `id`, object `facts` and `expected` in allow, deny or review. Include boundary values, missing and malformed data, overlap between restrictions and grants, and relevant negative cases. See [the suite](examples/cases.json).

```sh
python -m policy_studio validate examples/policy.json
python -m policy_studio test examples/policy.json examples/cases.json --baseline examples/baseline.json
python -m policy_studio suggest examples/baseline.json examples/cases.json routine amount 125 150 200 300
python -m policy_studio --db release.sqlite3 publish examples/policy.json examples/cases.json --actor reviewer --seq 0
python -m policy_studio --db release.sqlite3 history
python -m policy_studio --db release.sqlite3 export > active.json
```

The advisor sweeps up to 100 values for a single comparison, also checking the current value. Use `--operator` for lt, gt or gte instead of the default lte. It minimizes false allows first, then total errors, then distance from the existing value. On these four labels, 150 and 200 fit equally well. The advisor recommends 150. Treat the resulting draft as a hypothesis. Check holdout cases, assign a new version and review it before publication. It never self-publishes.

The test command returns 1 for failed, unlabeled or uncovered cases and 2 for invalid input. Coverage requires an actual true match, not a review caused by missing facts. Publication requires every case labeled, all passing and every rule exercised. Explicitly test the default separately. Release summaries store counts and the actor, not full cases.

Each release increments a sequence under an immediate SQLite transaction. An outdated sequence rejects the update. Once two versions have been released, restore the older one by testing it against a compatible regression suite and appending another release event. For example, if the target version is `returns-v2` and the current sequence is 2, run the following.

```sh
python -m policy_studio --db release.sqlite3 rollback returns-v2 examples/cases.json --actor reviewer --seq 2
```

## Operate and extend

- `rules.py` implements the data-only interpreter. `studio.py` owns comparisons and the release ledger. `advisor.py` scores threshold changes. `web.py` and `console.html` serve the loopback editor.
- Use `Registry(path).get()` to load the active snapshot. Cache a compiled Policy for a batch, then deliberately refresh. Exported files can be read directly by Agent Time Machine and Shadow Mode.
- Run `python -m unittest discover -s tests -v`. When adding an operator, update validation, matching, the portable copies in downstream tools and boundary tests together.
- Keep the editor on a trusted single-user machine. The author field is a label. There is no identity provider, signature service or external enforcement point. Restrict database access, preserve the SQLite journal when backing up, and review inputs before enabling a live adapter.
