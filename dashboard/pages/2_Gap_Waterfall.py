"""Why the numbers differ."""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard import data_access as da
from dashboard.components.waterfall_chart import render_waterfall

st.set_page_config(page_title="Gap waterfall · Rosetta", layout="wide")
st.header("Gap waterfall")
st.write("Why marketing, merchandising, and finance disagree for the same week.")

if not da.ready():
    st.warning("Run `make pipeline` first.")
    st.stop()

week = st.sidebar.selectbox("Week starting", da.weeks(), index=0)
wf = da.gap_waterfall(week)
st.plotly_chart(render_waterfall(wf, title=f"Week of {week}"), use_container_width=True)
st.dataframe(wf, use_container_width=True, hide_index=True)
