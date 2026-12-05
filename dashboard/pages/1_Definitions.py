"""Same week under every metric definition."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard import data_access as da
from dashboard.components.kpi_cards import render_kpi_row

st.set_page_config(page_title="Definitions · Rosetta", layout="wide")
st.header("Definitions")
st.write("Same week under every metric contract. Owners and date logic differ on purpose.")

if not da.ready():
    st.warning("Run `make pipeline` first.")
    st.stop()

week = st.sidebar.selectbox("Week starting", da.weeks(), index=0)
contracts = da.load_contracts()
totals = da.weekly_totals(week).iloc[0].to_dict()
render_kpi_row(totals, contracts)

rows = []
for c in contracts:
    key = c["name"]
    if key not in totals:
        continue
    val = totals[key]
    rows.append({
        "Metric": key,
        "Owner": c["owner"],
        "Version": c["version"],
        "Value": f"{val:,.2f}" if key != "units_shipped" else f"{int(val):,}",
        "Definition": c["description"],
    })
st.dataframe(rows, use_container_width=True, hide_index=True)
