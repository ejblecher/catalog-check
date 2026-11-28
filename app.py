import hashlib
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from catalog import parse_csv, analyze, summarize, proposals, prioritize
from evaluation import baseline, evaluate

def csv_safe(value):
    # Prevent dataset names from being interpreted as spreadsheet formulas.
    if value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


st.set_page_config(page_title="Catalog Check", page_icon="🔎", layout="wide")
st.title("Catalog Check")
st.caption("Metadata quality • remediation planning • human review")

with st.sidebar:
    st.header("Data source")
    upload = st.file_uploader("Upload catalog CSV", type="csv")
    st.caption("Required columns: name, owner, description, classification.")
    st.markdown("**Privacy:** Local checks never call an AI service. Optional AI ranking sends only issue types and anonymous IDs.")
    st.caption("Sample data is fictional. Rules are illustrative, not organizational policy.")

raw = upload.getvalue() if upload else Path(__file__).with_name("sample_catalog.csv").read_bytes()
if len(raw) > 5_000_000:
    st.error("File exceeds 5 MB.")
    st.stop()
try:
    rows = parse_csv(raw)
except (ValueError, UnicodeError) as exc:
    st.error(str(exc))
    st.stop()
if not rows:
    st.info("No datasets to audit.")
    st.stop()

fingerprint = hashlib.sha256(raw).hexdigest()
if st.session_state.get("catalog_hash") != fingerprint:
    st.session_state.catalog_hash = fingerprint
    st.session_state.decisions = {}
    st.session_state.order = None

results = analyze(rows)
summary = summarize(results)
items = proposals(results)
st.caption("Source: " + (upload.name if upload else "Synthetic demonstration catalog"))
a, b, c, d = st.columns(4)
a.metric("Metadata checks passed", f'{summary["score"]:.0f}%')
b.metric("Datasets", summary["datasets"])
c.metric("Need review", summary["needs_review"])
d.metric("Pending review", sum(st.session_state.get(f'{fingerprint}:{p["id"]}', "Pending") == "Pending" for p in items))

overview, review, benchmark, methodology = st.tabs(["Overview", "Remediation queue", "AI evaluation", "Methodology"])
with overview:
    st.subheader("Metadata coverage")
    for field, score in summary["fields"].items():
        st.progress(score / 100, text=f"{field.title()} · {score:.0f}%")
    st.subheader("Dataset audit")
    only_issues = st.toggle("Show only datasets needing review", value=True)
    table = [{"Dataset": r["name"], "Score (%)": r["score"],
              "Findings": ", ".join(r["failed"] + (["duplicate name"] if r["duplicate"] else [])) or "None"}
             for r in results if not only_issues or r["failed"] or r["duplicate"]]
    st.dataframe(pd.DataFrame(table, columns=["Dataset", "Score (%)", "Findings"]), hide_index=True, use_container_width=True)

with review:
    st.subheader("Review proposed next steps")
    st.write("Approve tasks for follow-up, not changes to catalog records.")
    if not items:
        st.success("No findings under the current rules.")
    else:
        consent = st.checkbox("I authorize sending anonymized issue types and IDs to OpenAI for ranking.")
        if st.button("Prioritize with AI", disabled=not consent):
            try:
                from openai import OpenAI
                if not os.getenv("OPENAI_API_KEY"):
                    raise ValueError("Set OPENAI_API_KEY in your environment first.")
                with st.spinner("Ranking findings..."):
                    ranked = prioritize(items, OpenAI(timeout=30, max_retries=1), os.getenv("OPENAI_MODEL", "gpt-4.1-mini"))
                    st.session_state.order = [p["id"] for p in ranked]
            except ValueError as exc:
                st.session_state.order = None
                st.error(str(exc))
            except Exception:
                st.session_state.order = None
                st.error("AI ranking unavailable. Local review remains available.")
        if st.session_state.order:
            by_id = {p["id"]: p for p in items}
            ordered = [by_id[k] for k in st.session_state.order]
            st.info("AI-ranked queue. Ranking is advisory.")
        else:
            ordered = baseline(items)
            st.caption("Rule-based priority order (no AI call).")
        names = {r["id"]: r["name"] for r in results}
        for p in ordered:
            with st.container(border=True):
                st.text(names[p["dataset_id"]])
                st.write(p["action"])
                decision = st.radio("Decision", ["Pending", "Approve", "Reject"], horizontal=True,
                                    key=f'{fingerprint}:{p["id"]}')
                if decision == "Pending":
                    st.session_state.decisions.pop(p["id"], None)
                else:
                    st.session_state.decisions[p["id"]] = decision
        approved = [{"dataset_id": p["dataset_id"], "dataset": csv_safe(names[p["dataset_id"]]), "field": p["field"], "action": p["action"]}
                    for p in ordered if st.session_state.decisions.get(p["id"]) == "Approve"]
        st.download_button("Export approved follow-up tasks", pd.DataFrame(approved, columns=["dataset_id", "dataset", "field", "action"]).to_csv(index=False),
                           file_name="remediation_plan.csv", mime="text/csv", disabled=not approved)
        st.caption("Decisions are session-only. Export them before closing the app.")

with benchmark:
    st.subheader("Does AI improve the ranking?")
    st.write("Compare the model with a simple rule-based ranking on three synthetic cases.")
    st.caption("The reference priorities are illustrative and favor the rules. This is a sanity check, not evidence of real-world effectiveness.")
    data = st.session_state.get("benchmark_results", evaluate())
    if st.button("Run live AI benchmark"):
        if not os.getenv("OPENAI_API_KEY"):
            st.warning("Set OPENAI_API_KEY first. This benchmark sends only synthetic issue types and IDs.")
        else:
            try:
                from openai import OpenAI
                with st.spinner("Evaluating three synthetic cases..."):
                    data = evaluate(OpenAI(timeout=30, max_retries=1), os.getenv("OPENAI_MODEL", "gpt-4.1-mini"))
                    st.session_state.benchmark_results = data
            except Exception:
                st.error("Benchmark failed; no new AI results were recorded.")
    st.dataframe(pd.DataFrame(data), hide_index=True, use_container_width=True,
                 column_config={"Rules": st.column_config.ProgressColumn("Rules", min_value=0, max_value=1, format="%.2f"),
                                "AI": st.column_config.ProgressColumn("AI", min_value=0, max_value=1, format="%.2f")})
    st.caption("Score = fraction of differently prioritized task pairs ordered correctly. 1.0 is perfect agreement with the reference.")

with methodology:
    st.markdown("""
**Scoring:** Each dataset receives 25 points for each passing check: nonblank name, nonblank owner, description of at least 20 characters, and recognized classification. The catalog score is the mean of dataset scores. Duplicate names are flagged separately, without affecting the score.

**AI boundary:** The model can reorder existing tasks, but cannot create tasks or invent metadata. Its response must contain every known task ID exactly once. Invalid responses are rejected.

**Human review:** A reviewer decides which tasks to export. No catalog records are modified.

**Limitations:** This measures metadata coverage and basic validity, not underlying data quality. It does not establish whether a classification is correct, nor whether an owner actually exists.
""")
