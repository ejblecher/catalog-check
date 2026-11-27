# Catalog Check

A small Python tool for reviewing dataset metadata before a catalog handoff. It checks for missing ownership, incomplete descriptions and invalid classifications, then optionally uses an LLM to suggest a remediation plan for a data steward.

The idea is to keep the actual checks deterministic. An LLM can help explain the findings and prioritize follow-up, but it shouldn't decide who owns a dataset or whether it contains sensitive information.

## Run locally

Requires Python 3.10 or newer. The basic audit uses only the standard library.

```bash
python3 audit.py sample_catalog.csv
python3 -m unittest -v
```

Example output:

```
5 datasets checked; 3 need review.
Row 3 (employee_directory): Missing or short description
Row 4 (inventory_snapshot): Missing owner
Row 5 (customer_feedback): Missing or unrecognized classification
```

For optional AI recommendations:

```bash
python3 -m pip install -r requirements.txt
export OPENAI_API_KEY="your-key"
python3 audit.py sample_catalog.csv --ai
```

The model defaults to `gpt-4.1-mini`; set `OPENAI_MODEL` to override it. API usage may incur charges. Only use fictional or explicitly approved data with the AI option. The API receives the findings, including dataset names, rather than the original CSV.

## Scope and limitations

The sample data is fictional. The classification vocabulary and minimum description length are illustrative rules, not a real organization's policy. The tool does not inspect underlying data, infer sensitivity, or modify catalog records. AI recommendations are advisory and require review. It is a prototype, not a deployed system or an autonomous agent. The local audit tests pass; live API output has not been verified. No time savings or adoption metrics have been measured.

Initial implementation developed with ChatGPT assistance.
