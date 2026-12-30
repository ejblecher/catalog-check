# Catalog Check

A small data governance workbench for checking catalog metadata and turning gaps into a reviewable remediation plan. Built with Python and Streamlit, inspired by common data stewardship workflows.

## Try it

Requires Python 3.10+.

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```

The application opens with a fictional five-dataset catalog. Upload a CSV with the columns `name,owner,description,classification` to audit another catalog.

| Demo metric | Value |
| --- | ---: |
| Datasets | 5 |
| Metadata checks passed | 85% |
| Datasets needing review | 3 |

![Catalog Check dashboard showing metadata coverage and dataset-level audit findings for the synthetic demo catalog](docs/screenshots/catalog-overview.png)

## Workflow

1. Audit the CSV and calculate coverage by field.
2. Review dataset-level findings, including duplicate names.
3. Generate a queue of deterministic follow-up tasks.
4. Optionally ask an LLM to rank the tasks.
5. Approve or reject tasks and export an approved remediation plan.

The AI option requires an OpenAI API key in the environment (`OPENAI_API_KEY`), and optionally `OPENAI_MODEL` (default: `gpt-4.1-mini`). API calls may incur charges. Explicit consent is required in the dashboard before sending anonymous issue IDs and issue types. The model never receives actual dataset names, owner names or descriptions through this dashboard.

## Design choices

Each of four checks is worth 25 points. The score reflects metadata coverage and basic validity, not actual accuracy of metadata or underlying data quality. Duplicate names are flagged separately. The classification vocabulary is illustrative.

The model is allowed to reorder known tasks, not create new tasks or edit metadata. A validator rejects missing, duplicate or invented IDs. If AI is unavailable, a local rule-based ordering remains available. Human approval authorizes a follow-up task, not an automatic catalog change.

This intentionally narrow AI boundary trades flexibility for predictability. Because the ranking input is limited to issue types, a model may add little value over the rule-based baseline; the AI evaluation tab now compares both methods against three synthetic reference rankings. These deliberately simple references favor the rule-based baseline, so this is a sanity check rather than evidence of AI superiority. The live benchmark requires an API key and makes three model calls. Its metric is pairwise ranking accuracy; ties are ignored. A more representative benchmark with independent steward labels is a next step.

## Tests

```bash
python3 -m unittest -v
```

Tests cover pairwise ranking accuracy, the rule-based baseline, scoring, malformed CSVs, duplicate names, empty catalogs, privacy payloads, model response validation and a mocked API call. A mocked response does not establish live model performance.

The original command-line audit is also available with `python3 audit.py sample_catalog.csv`. Its legacy optional AI mode sends dataset names; use only synthetic or explicitly approved data there. The dashboard uses the more restrictive AI interface described above.

## Limitations

This is a prototype using fictional data, not a deployed enterprise tool. Review decisions last only for the browser session. No measured business impact or live model evaluation is claimed. Initial implementation developed with ChatGPT assistance.

## SQL Audit Lab

Open **SQL Audit Lab** in the Streamlit sidebar to explore deterministic control tests against a larger fictional catalog. The original CSV audit and optional AI ranking are unchanged. The lab uses Python's built-in SQLite engine, not Snowflake or a live enterprise system.

- 5,000 fictional dataset metadata records, 100,000 column metadata records and 500 fictional stewards. No underlying business datasets are generated.
- 15 SQL checks for missing or unknown owners, incomplete metadata, duplicate names, stale reviews, orphaned columns, datasets without columns, missing/extra/changed records during ETL, and mismatched report counts.
- Source-to-warehouse-to-report reconciliation using joins, aggregates, CTEs, null-safe comparisons and exception queries.
- Inspect each query and its returned record IDs, compare against seeded reference results, and export exceptions for human review.

Run locally without an API key:

```bash
python3 sql_audit.py
python3 -m unittest test_sql_audit -v
python3 -m streamlit run app.py
```

The seeded scenario intentionally replaces one dataset with an unexpected record while preserving the total dataset count. This illustrates why counts alone are insufficient. Choose Seeded defects or Clean pipeline in the lab. Tests compare exact exception IDs against predefined reference results and independently remove the columns of a previously valid dataset to test the missing-column control. A record can appear in several checks; exception counts are not counts of unique defects.

![SQL Audit Lab showing seeded defects, stage reconciliation and control test results across 105,000 synthetic metadata records](docs/screenshots/sql-audit-lab.png)

The lab is an educational simulation, not independent assurance of a production pipeline. Its fixed review date and rules are illustrative; primary keys are enforced by the schema. Its SQL findings are separate from the original AI ranking queue; no SQL findings are sent to a model, and no source records are modified. This extension was implemented with ChatGPT assistance.
