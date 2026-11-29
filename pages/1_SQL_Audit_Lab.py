"""Streamlit demonstration of deterministic SQL controls and reconciliation."""
import pandas as pd
import streamlit as st
from sql_audit import CHECKS, EXPECTED, run_demo

st.set_page_config(page_title="SQL Audit Lab", layout="wide")
st.title("SQL Audit Lab")
st.caption("Synthetic metadata | deterministic checks | source-to-report reconciliation")
st.write("Trace fictional data through a source system, warehouse and reporting layer. "
         "Run the same controls against a clean pipeline or one with deliberately seeded defects.")
st.info("All data is generated locally. No AI calls, uploaded data or external systems are involved.")

@st.cache_data
def execute(inject):
    return run_demo(inject)

inject = st.toggle("Inject known defects", value=True)
findings, counts = execute(inject)
reference = EXPECTED if inject else {name: [] for name in CHECKS}
matches = sum(findings[name] == reference[name] for name in CHECKS)
a, b, c, d = st.columns(4)
a.metric("Source datasets", f'{counts["source_datasets"]:,}')
b.metric("Source columns", f'{counts["source_columns"]:,}')
c.metric("Checks with exceptions", sum(bool(ids) for ids in findings.values()))
d.metric("Reference checks matched", f"{matches}/{len(CHECKS)}")
st.subheader("Stage reconciliation")
st.dataframe(pd.DataFrame([
    {"Stage": "Source", "Datasets / report rows": counts["source_datasets"], "Columns": counts["source_columns"]},
    {"Stage": "Warehouse", "Datasets / report rows": counts["warehouse"], "Columns": counts["warehouse_columns"]},
    {"Stage": "Report", "Datasets / report rows": counts["report"], "Columns": None},
]), hide_index=True, use_container_width=True)
st.caption("Identical row counts do not guarantee completeness or accuracy. Compare record IDs and values.")
st.subheader("Control test results")
st.dataframe(pd.DataFrame([
    {"Check": name, "Exception rows": len(ids),
     "Reference match": ids == reference[name]}
    for name, ids in findings.items()
]), hide_index=True, use_container_width=True)
check = st.selectbox("Inspect a control", list(CHECKS))
st.code(CHECKS[check], language="sql")
st.write("Returned record IDs")
st.dataframe(pd.DataFrame({"Record ID": findings[check]}), hide_index=True)
st.write("Expected record IDs:", reference[check])
export = pd.DataFrame(
    [{"Check": name, "Record ID": record} for name, ids in findings.items() for record in ids],
    columns=["Check", "Record ID"])
st.download_button("Export exceptions for human review", export.to_csv(index=False),
                   file_name="sql_audit_exceptions.csv", mime="text/csv", disabled=export.empty)
st.caption("A record can fail more than one check. Reference agreement is a synthetic test, not evidence of production effectiveness. "
           "Primary keys are enforced by the schema; the duplicate-name test checks a separate business rule. "
           "This lab does not send SQL findings to the original AI ranking workflow or modify any source record.")
