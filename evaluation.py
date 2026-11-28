"""Compare task rankings against a small, explicitly labeled reference set."""
from catalog import prioritize

PRIORITY = {"classification": 0, "owner": 1, "name": 2, "duplicate": 3, "description": 4}

def baseline(items):
    return sorted(items, key=lambda item: PRIORITY[item["field"]])

# Each case describes a set of synthetic findings, in deliberately mixed order.
# Reference scores express a hypothetical steward's policy, not measured outcomes.
CASES = [
    ("Missing governance information",
     ["description", "classification", "owner", "duplicate"],
     {"classification": 3, "owner": 2, "duplicate": 1, "description": 0}),
    ("Ownership and identification",
     ["duplicate", "description", "name", "owner"],
     {"owner": 3, "name": 2, "duplicate": 1, "description": 0}),
    ("Sensitive classification review",
     ["owner", "description", "classification", "name"],
     {"classification": 3, "owner": 2, "name": 1, "description": 0}),
]

def case_items(fields):
    return [{"id": str(i), "field": field} for i, field in enumerate(fields, 1)]

def pairwise_accuracy(ranked, relevance):
    """Ignore ties: either ordering is acceptable for equally urgent tasks."""
    correct = total = 0
    for i, first in enumerate(ranked):
        for second in ranked[i + 1:]:
            a, b = relevance[first["field"]], relevance[second["field"]]
            if a != b:
                total += 1
                correct += a > b
    return correct / total if total else None

def evaluate(client=None, model=None):
    results = []
    for name, fields, relevance in CASES:
        items = case_items(fields)
        result = {"Case": name, "Rules": pairwise_accuracy(baseline(items), relevance)}
        if client is not None:
            result["AI"] = pairwise_accuracy(prioritize(items, client, model), relevance)
        results.append(result)
    return results
