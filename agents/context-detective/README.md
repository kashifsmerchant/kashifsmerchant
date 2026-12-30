# Context Detective

**Find out why an AI assistant cited the wrong evidence.** Audit retrieval traces against a versioned corpus, inspect the documents available to each user and replay the original search with access and date filters.

A support agent quotes the correct five-day refund window. Its citation points to an expired policy that says ten days. A second result belongs to another tenant. Context Detective flags both sources and shows whether a fresh search could recover the correct policy.

[Sample traces](examples/traces.jsonl) · [Versioned corpus](examples/corpus.json) · [Sample HTML report](examples/report.html)

## Run the first audit

Use Python 3.11 or newer from the repository root. The included ranker, report and tests use the standard library. No API keys or network calls are required.

```sh
python -m context_detective examples/traces.jsonl --corpus examples/corpus.json --html report.html --json diagnostics.json
```

Open `report.html` locally. Search for **refund-delay** to compare the original evidence with the permitted replay. Filter by **Eligible sources disagree** to see why the assistant should pause on **returns-conflict**. GitHub shows the HTML source in the repository view. Download the [sample report](examples/report.html) to open it directly.

The four sample traces contain five claims. One has full citation support. Three traces contain errors. Replay raises the number of claims with available evidence from one to two. The original answers and citations stay unchanged.

To install a console command in an active virtual environment, run `python -m pip install .` and then `context-detective --help`. Installation uses setuptools. Running from source avoids a build step.

## Audit your own data

Export a corpus snapshot containing every relevant historical version. Assign each version a unique ID and use the IDs the agent actually saw. Supply a second file with one record per retrieval event. Both inputs accept a UTF-8 JSON array or one object per line in a `.jsonl` or `.ndjson` file.

### Corpus document

```json
{
  "id": "terms-v3",
  "source": "Customer terms · revision 3 · section 6",
  "text": "Standard delivery takes two business days.",
  "tenant": "east",
  "permissions": ["shipping.read"],
  "valid_from": "2025-01-01",
  "expires_at": "2026-01-01",
  "facts": {"east.standard.delivery.business_days": 2}
}
```

| Field | Meaning |
| --- | --- |
| `id`, `source`, `text` | Required strings. Use a stable, opaque ID, a provenance label and the original passage. |
| `tenant` | Optional workspace ID. If supplied it must match the trace. Omit only for shared material. |
| `permissions` | Optional list of required grants. All must be present. Omitting it imposes no grant restriction. |
| `valid_from`, `expires_at` | Optional dates. The first day is included and the end day is excluded. Omitted bounds are open. |
| `facts` | Optional object mapping specific assertions to strings, numbers or booleans. |

### Retrieval event

```json
{
  "id": "shipping-01",
  "as_of": "2025-09-10",
  "query": "How long does standard delivery take?",
  "tenant": "east",
  "permissions": ["shipping.read"],
  "retrieved": ["terms-v3"],
  "required_sources": ["terms-v3"],
  "claims": [
    {
      "text": "Delivery takes two business days.",
      "citations": ["terms-v3"],
      "facts": {"east.standard.delivery.business_days": 2}
    }
  ]
}
```

| Field | Meaning |
| --- | --- |
| `id`, `query`, `as_of` | Required unique trace ID, original search query and event date in YYYY-MM-DD format. |
| `tenant`, `permissions` | Optional caller identity and grants at the time of retrieval. Both default to no tenant-specific access and no grants. |
| `retrieved` | Required ordered list of document IDs passed into context. Use an empty list for no results. |
| `required_sources` | Optional expected set of IDs for coverage checks. This list never boosts the ranking. |
| `claims` | Required list. Each claim needs `text` and a `citations` array of IDs. Use `[]` when there are no claims or citations. Claim numbers start at one. |
| `claims[].facts` | Optional structured annotation of what the answer actually asserts. Without it the claim is unverified. |

Unknown fields, duplicate IDs or keys, invalid dates, duplicate list entries and malformed records fail validation. This catches misspelled access fields. Convert timestamps to a consistent business date before exporting.

Use fact keys that describe the same subject, scope and units throughout the corpus. Two current documents that disagree on `east.standard.delivery.business_days` create a conflict. A separate region or expedited service needs a different key. Strings are compared exactly. Numeric values use Python numeric equality. Booleans remain distinct from numbers.

## Read the results

1. **Check policy first.** Unknown, inaccessible, expired and future documents cannot support a claim. The report records a policy finding once per affected document per trace. An inaccessible expected source can indicate an incorrect test fixture. Preserve access boundaries during remediation.
2. **Inspect provenance.** Each cited document must have been retrieved and eligible. A supported claim needs at least one annotated fact, matching citations for every fact and no conflicts among the eligible sources for those keys.
3. **Separate evidence gaps from generation errors.** An uncited answer can have evidence available in the original context. A correct assertion can still be unsupported by its own citations. The JSON separates matching citations, matching context and matching sources across the eligible corpus.
4. **Review competing sources.** Multiple eligible values for the same key trigger a conflict even when one version was never retrieved. A single different value contradicts the claim. Missing annotations yield no evidence for that key.
5. **Compare replay gains and losses.** A claim has available evidence when all annotated facts have matches in the selected set and no eligible source contradicts them. This measure ignores citation selection. A search that improves one claim may lose another. Review both counts and the before/after required-source lists.

The JSON result contains `version`, `ranker`, `top_k`, aggregate `summary`, a `rules` guide and individual `traces`. Each trace includes `issues`, its `evidence` ledger, per-claim diagnostics and `replay` results with ranked candidates, scores, added and removed documents. The HTML report supports filtering, search and expandable trace reviews without a server.

### CLI and automation

```sh
python -m context_detective --help
python -m context_detective examples/traces.jsonl --corpus examples/corpus.json --top-k 1 --json -
python -m context_detective examples/traces.jsonl --corpus examples/corpus.json --fail-on error
```

The last command intentionally exits with status 2 on the sample errors. The CLI writes reports before applying the gate.

| Option | Behavior |
| --- | --- |
| `--top-k N` | Return at most N eligible candidates per query. Default 3. |
| `--json PATH` | Write machine-readable diagnostics. Use `-` for JSON only on standard output. |
| `--html PATH` | Write a self-contained report. Output files are replaced individually. Use separate paths from inputs. |
| `--fail-on error` | Fail on evidence or access errors. |
| `--fail-on warning` | Also fail on missing citations, unannotated claims, empty eligible context or absent claims. |

Exit 0 means the audit completed within the chosen gate. Exit 1 indicates a file or data error. Exit 2 indicates a failed gate or invalid command syntax.

## Python integration

```python
from context_detective import diagnose, load_corpus, load_traces, render_html
from pathlib import Path

corpus = load_corpus("examples/corpus.json")
traces = load_traces("examples/traces.jsonl")
audit = diagnose(traces, corpus, top_k=3)

for trace in audit["traces"]:
    if trace["issues"]:
        print(trace["id"], [issue["code"] for issue in trace["issues"]])
Path("review.html").write_text(render_html(audit), encoding="utf-8")
```

To instrument an existing retrieval chain, map each returned chunk to a stable version ID. Capture the authorized caller grants, search input, ordered context IDs and claim citations before the run ends. Pass lists of these dictionaries directly to `diagnose`. The API validates lists using the same schema as the file loaders.

### Replace the ranking model

A ranker accepts the original query and a copy of the eligible documents. It returns a mapping of document IDs to finite numeric scores. Omit a candidate to exclude it. Higher scores rank first, with ties resolved by ascending ID. The engine validates the result against the permitted set before applying `top_k`.

```python
from context_detective import bm25, diagnose, load_corpus, load_traces

def phrase_boost(query, documents):
    scores = bm25(query, documents)
    for document in documents:
        if query.casefold() in document["text"].casefold():
            key = document["id"]
            scores[key] = scores.get(key, 0.0) + 1.0
    return scores

traces = load_traces("examples/traces.jsonl")
corpus = load_corpus("examples/corpus.json")
for ranker in (bm25, phrase_boost):
    result = diagnose(traces, corpus, ranker=ranker, top_k=2)
    print(ranker.__name__, result["summary"]["gained"], result["summary"]["lost"])
```

For a local embedding model, encode only the supplied query and candidate texts, compute similarity per candidate and return Python floats keyed by the supplied IDs. A ranker never receives the claims, required IDs or citations as separate arguments. Treat custom callbacks as trusted code.

## Architecture and limits

| Module | Responsibility |
| --- | --- |
| [data.py](context_detective/data.py) | JSON loading, validation and schema enforcement |
| [analysis.py](context_detective/analysis.py) | Policy evaluation, fact comparison, citation checks and aggregated diagnostics |
| [ranking.py](context_detective/ranking.py) | Local BM25 search and the custom ranker contract |
| [report.py](context_detective/report.py) | Escaped HTML, in-page filters and offline presentation |
| [__main__.py](context_detective/__main__.py) | CLI, atomic replacement of each report and quality gates |

The baseline tokenizes case-folded words, uses distinct query terms, BM25 parameters k1 = 1.5 and b = 0.75, and excludes zero-hit documents. It builds term statistics separately for each eligible corpus. Scores are relative to that search. The engine scans the in-memory corpus per trace and compares fact annotations across eligible records. Use bounded evaluation sets or split traces into batches with the same complete corpus snapshot.

This is an offline evaluator. It does not enforce production access controls, extract facts from prose or prove that annotations accurately represent the underlying text. Source labels and permissions come from the input. Distinct versions need distinct IDs. Replay estimates retrieval coverage and cannot predict how an LLM would answer.

### Privacy

The built-in workflow runs locally. Reports omit raw queries, document bodies, claim text, grants and fact values. Opaque IDs, trace dates, eligible source labels, fact keys and retrieval decisions remain visible. Keep these artifacts private if those fields are sensitive. Use synthetic or anonymized exports for sharing. A custom ranker can read its input, so check its logging and network behavior.

### Development

```sh
python -m unittest discover -s tests -v
```

The tests cover access isolation, validity boundaries, contradictory versions, uncited and multi-source answers, ranking hooks, malformed input, HTML escaping, replay losses and command-line status codes.
