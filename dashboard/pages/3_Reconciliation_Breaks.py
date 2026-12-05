"""Open reconciliation breaks by reason code."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard import data_access as da

st.set_page_config(page_title="Reconciliation · Rosetta", layout="wide")
st.header("Reconciliation breaks")

if not da.ready():
    st.warning("Run `make pipeline` first.")
    st.stop()

summary = da.break_summary()
if summary.empty:
    st.success("No open breaks.")
else:
    cols = st.columns(max(len(summary), 1))
    for col, (_, row) in zip(cols, summary.iterrows()):
        col.metric(row["break_code"], int(row["count"]))
    st.dataframe(da.reconciliation_breaks(), use_container_width=True, hide_index=True)
