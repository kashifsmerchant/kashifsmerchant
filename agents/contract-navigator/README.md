# Contract Navigator

**Review a contract, trace each finding to its source, and see what a revision changes.**

A supplier offers net 15 payment, 72 hours to report incidents and 90 days’ notice to stop renewal. Procurement wants 30-day terms, security wants a 48-hour response and the business needs a calendar reminder. Contract Navigator gives each reviewer the passages, policy checks and proposed deadlines in one local report.

[Download the sample review](examples/report.html) · [Original draft](examples/supply.txt) · [Revision](examples/amendment.txt) · [Default playbook](contract_navigator/default.json)

The sample uses fictional companies and synthetic terms. Download the HTML file and open it in a browser. Its reports and data are embedded. No account, API key or server is needed.

## Quick start

Use Python 3.11 or later. The default workflow runs directly from this repository with the standard library.

```bash
python -m contract_navigator --help
python -m contract_navigator review examples/supply.txt --out review
python -m contract_navigator compare examples/supply.txt examples/amendment.txt --out comparison
python -m contract_navigator ask examples/supply.txt "What is the liability provision?"
```

Open `review/report.html` and `comparison/report.html` locally. Pick a new output directory for each run. An existing destination causes an error, protecting previous reviews and any related notes.

To install the command in a virtual environment, run `python -m pip install .`. The distribution is `km-contract-navigator` and the installed command is `contract-navigator`. For text-based PDFs, install the optional reader with `python -m pip install ".[pdf]"`.

## A review you can reproduce

1. Open **Findings**. The first draft generates six review items. Filter to **High** and inspect the incident obligation and unlimited liability. The source labels refer to the original line, Word paragraph or PDF page and extracted line.
2. Choose **Request revision**, **Escalate** or **Accept with rationale**. Record the business reason and export the notes CSV. Notes stay in page memory until you reload or close the page.
3. In **Clauses**, search for "Oregon" to inspect the governing law passage. A detected topic can have zero findings.
4. Under **Dates**, select the calculated non-renewal review. Its two sources show the term end and the notice window. Verify delivery mechanics, working days and any amendments before importing the calendar.
5. Open the comparison report. The **Changes** view pairs the previous and current passages. The revised draft has one remaining finding for automatic renewal.

| Decision | Original | Revised |
| --- | --- | --- |
| Payment window | 15 days | 45 days |
| Incident notice | 72 hours | 24 hours |
| Renewal notice | 90 days | 30 days |
| Calculated review date | October 2, 2027 | December 1, 2027 |
| Liability | Unlimited | Prior twelve months of fees |

Both inputs to `compare` should be complete drafts. The comparison checks matching passages and their findings by topic, plus additions and removals in the date timeline. It ignores evidence renumbering. Text outside tracked topics or dates may change without appearing in the comparison. Review the complete redline separately.

## Outputs

| File | Contents |
| --- | --- |
| `report.html` | Offline search, filters, source excerpts, disposition controls and a downloadable notes file |
| `review.json` | Schema version, file and policy fingerprints, normalized evidence, citations, observations, issues, dates and warnings. Comparisons also include the baseline and differences. |
| `risks.csv` | Priority, topic, owner, reason, finding and references |
| `clauses.csv` | Full matching passages with source locations and measured phrases |
| `dates.csv` | Explicit and calculated dates, supporting references and calculation basis |
| `calendar.ics` | Private all-day review entries for classified dates, with no source excerpts |
| `changes.csv` | Comparison-only topic changes and before/after findings |

Keep the output directory together for the download links in the report. The **Export notes** button writes a separate CSV through your browser. The source digest and finding index help reconcile it with the correct report. Importing a revision into an external calendar does not remove previous events. Review and remove obsolete reminders manually.

Run `python -m examples.build_report` to regenerate the portable sample from the two bundled drafts. That command rewrites `examples/report.html`. Use the standard review command for confidential files and keep them outside the repository.

## Adapt your playbook

```bash
python -m contract_navigator review examples/supply.txt --playbook examples/security.json --out security-review
```

Copy [the security example](examples/security.json) and adjust the rules. A custom file replaces the complete default policy. This small example checks both a time limit and a phrase.

```json
{
  "name": "Supplier incident response",
  "rules": [
    {
      "id": "incident",
      "title": "Security incident deadline",
      "owner": "Security",
      "match": ["security incident", "data breach"],
      "required": true,
      "metric": "incident_hours",
      "max": 24,
      "flag": ["commercially reasonable efforts"],
      "severity": "high"
    }
  ]
}
```

Each rule needs a unique lowercase `id`, `title`, `owner` and nonempty `match` list. Matching uses case-insensitive literal phrases at word boundaries. Optional `flag` phrases apply only to matching passages. Set `required` to surface topics with no matching evidence. A rule can assign `low`, `medium` or `high` severity. The default is medium.

Use integer `min` and `max` limits with one of these measurements. Limits are inclusive.

| Metric | Examples of supported wording | Unit |
| --- | --- | --- |
| `payment_days` | Net 15, invoices payable within 30 days | Calendar days |
| `notice_days` | 90 days’ written notice, renewal notice 30 days before expiry | Calendar days |
| `incident_hours` | Notify of a security incident within 48 hours | Hours |

The engine searches within statements containing a matching phrase. A matched metric rule with no supported window creates an unmeasured finding. A missing required topic carries no source citation. A topic may be present without satisfying the business purpose of the clause. Flags identify wording for review, including wording used in negated clauses.

## Ask a question

The default search ranks exact token overlaps by their rarity and returns up to three original passages. A response with `evidence_only` means the user still needs to judge relevance. No overlap yields `no_matching_evidence`. The CLI prints JSON and only an explicit selector can invoke a model.

For optional model-assisted selection, the [Ollama adapter](examples/ollama_selector.py) expects an already running, trusted service on loopback port 11434 and a locally installed model. It uses the local API directly with a 90-second timeout.

```bash
NAVIGATOR_MODEL=llama3.2 python -m contract_navigator ask examples/supply.txt \
  "When must the supplier report a security incident?" \
  --selector examples.ollama_selector:select
```

The selector receives your question and up to eight candidate blocks. The adapter requests a JSON list of verbatim quotes and their evidence IDs. Unsupported IDs, invented quotations and unexpected fields fail validation. A quote that appears in a document can still be misleading in isolation. Inspect the surrounding clause.

A selector runs as Python code with your permissions. Only load a trusted implementation. Check local model configuration, logging and network behavior before processing private text. The deterministic policy checks and calculated dates operate independently of the selector.

## Python API and architecture

```python
from contract_navigator import compare, review
from contract_navigator.exports import export
from contract_navigator.search import ask

original = review("examples/supply.txt")
current = review("examples/amendment.txt")
changes = compare(original, current)
print(changes["dates_added"])
print(ask(current, "Which party may assign this agreement?"))
export(current, "new-review", baseline=original)
```

| Module | Responsibility |
| --- | --- |
| `ingest.py` | Bound file sizes, read text, preserve location labels and hash source bytes |
| `policy.py` | Validate declarative JSON and supported measurements |
| `engine.py` | Extract dated events and clauses, evaluate policy, derive notice dates and compare versions |
| `search.py` | Retrieve passages, load opt-in selectors and validate returned evidence |
| `exports.py` and `report.html` | Build a private directory, serialize registers and render the interactive review |
| `cli.py` | Parse commands, print summaries and report input errors |

To add a rule using an existing measurement, edit only the JSON file. For a new unit, register the metric in `policy.METRICS`, add an anchored expression to `engine.MEASURE` with the integer as its only populated capture, then test boundaries and unsupported wording. For a new document reader, produce ordered location/text pairs in `ingest.py` and keep the existing limits and whitespace normalization. To add another model, implement `select(question, candidates)` in an importable Python module and pass `--selector module:select`. Return a list such as `[{"id": "E006", "quote": "within 72 hours"}]` or an empty list.

## Privacy and limitations

- Standard review, comparison and search run locally without network calls, telemetry, a server or subprocess tools. No input files are modified. Missing optional packages are reported without downloading anything.
- Reports and registers contain contract language and are **unencrypted**. Use a restricted, encrypted location. Generated HTML uses a script nonce, inert embedded JSON and text-only DOM rendering. CSV exports prefix common spreadsheet formula starters. Treat all input and output files as sensitive.
- Use trusted documents and patched parsers. The application is not a sandbox. A malformed compressed document can use substantial resources. Inputs are limited to 16 MiB, 10,000 nonempty blocks, 25,000 characters per block and one million normalized characters. PDF processing is limited to 250 pages.
- Supported input includes UTF-8 TXT and Markdown, main-body paragraphs and tables in DOCX, and text-based PDFs. Resolve tracked changes first. Header, footer, attachment and footnote content is outside the Word reader. Scans need separate OCR. PDF line wrapping, columns, tables and paragraph breaks can hide matches.
- The English-language rules handle ISO dates and English month-first dates. Numeric slash dates produce warnings. The calendar excludes unclassified mentions. The renewal calculation subtracts calendar days from one distinct term end when a consistent notice measurement is available. It does not establish contractual delivery deadlines, infer jurisdictional calendars, roll future renewals or choose between competing clauses.
- This tool supports screening and handoff. A qualified reviewer remains responsible for interpretation, negotiations, approvals and any action on dates.

## Verification

```bash
python -m unittest discover -s tests -v
```

The suite covers input boundaries, Word tables and tracked edits, optional PDF extraction, leap years, ambiguous deadlines, policy limits, grounded selections, revision comparisons, private exports and CLI workflows. Install the PDF extra to exercise the real PDF fixture. Other tests run with the standard library.
