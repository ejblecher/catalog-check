"""Catalog scoring and bounded remediation proposals."""
import csv
import io
import json
from collections import Counter

FIELDS = ("name", "owner", "description", "classification")
ACTIONS = {
    "name": "Confirm dataset name with its steward",
    "owner": "Ask the responsible team to confirm ownership",
    "description": "Request a description of purpose, grain and refresh cadence",
    "classification": "Request classification review under the applicable policy",
}

def parse_csv(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw))
    if not reader.fieldnames or set(FIELDS) - set(reader.fieldnames):
        raise ValueError("CSV must contain name, owner, description and classification.")
    if len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("Duplicate column names.")
    rows = []
    for row in reader:
        if None in row or any(row[k] is None for k in FIELDS):
            raise ValueError("Malformed CSV row.")
        rows.append({k: row[k].strip() for k in FIELDS})
        if len(rows) > 10000:
            raise ValueError("Maximum 10,000 datasets.")
    return rows

def analyze(rows):
    counts = Counter(r["name"].casefold() for r in rows if r["name"])
    results = []
    for i, row in enumerate(rows, 1):
        checks = {
            "name": bool(row["name"]),
            "owner": bool(row["owner"]),
            "description": len(row["description"]) >= 20,
            "classification": row["classification"].casefold() in {"public", "internal", "restricted"},
        }
        failed = [k for k in FIELDS if not checks[k]]
        duplicate = bool(row["name"] and counts[row["name"].casefold()] > 1)
        results.append({"id": i, "name": row["name"] or "(unnamed)", "checks": checks,
                        "failed": failed, "duplicate": duplicate,
                        "score": 100 * sum(checks.values()) / len(FIELDS)})
    return results

def summarize(results):
    n = len(results)
    return {"datasets": n, "score": sum(r["score"] for r in results) / n if n else None,
            "needs_review": sum(bool(r["failed"] or r["duplicate"]) for r in results),
            "fields": {k: 100 * sum(r["checks"][k] for r in results) / n if n else None for k in FIELDS}}

def proposals(results):
    return [{"id": f'{r["id"]}:{field}', "dataset_id": r["id"], "field": field,
             "action": ACTIONS[field]} for r in results for field in r["failed"]] + [
        {"id": f'{r["id"]}:duplicate', "dataset_id": r["id"], "field": "duplicate",
         "action": "Confirm whether duplicate catalog entries describe the same dataset"}
        for r in results if r["duplicate"]]

def ai_payload(items):
    # No names, descriptions, owner identities, or raw uploaded values leave the app.
    return [{"id": p["id"], "field": p["field"]} for p in items]

def validate_order(raw, items):
    """Accept only a permutation of known proposal IDs. No model-authored metadata."""
    obj = json.loads(raw)
    if not isinstance(obj, dict) or set(obj) != {"order"}:
        raise ValueError("Unexpected response structure.")
    order = obj["order"]
    expected = {p["id"]: p for p in items}
    if (not isinstance(order, list) or any(not isinstance(x, str) for x in order)
            or len(order) != len(expected) or set(order) != set(expected)):
        raise ValueError("AI returned missing, duplicate or unknown proposal IDs.")
    return [expected[x] for x in order]

def prioritize(items, client, model):
    if not items:
        return []
    if len(items) > 100:
        raise ValueError("AI prioritization is limited to 100 findings per batch.")
    response = client.responses.create(
        model=model,
        instructions="Prioritize metadata remediation tasks by likely governance impact. "
        "Return a JSON object with only an order array containing every supplied ID exactly once. "
        "Missing classification and ownership generally come first. Never add or change an ID.",
        input=json.dumps(ai_payload(items)),
        text={"format": {"type": "json_object"}},
        max_output_tokens=2000,
    )
    return validate_order(response.output_text, items)
