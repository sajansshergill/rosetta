"""Pipeline freshness and gate status."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard import data_access as da

st.set_page_config(page_title="Data quality · Rosetta", layout="wide")
st.header("Data quality")

if not da.ready():
    st.warning("Run `make pipeline` first.")
    st.stop()

fresh = da.freshness()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Last load", str(fresh.get("last_load", "—")))
c2.metric("Batches loaded", fresh.get("batches_loaded", 0))
c3.metric("Quarantined", fresh.get("batches_quarantined", 0))
c4.metric("Order lines", f"{fresh.get('order_lines', 0):,}")
st.subheader("Bronze load log")
st.dataframe(da.load_log(), use_container_width=True, hide_index=True)
