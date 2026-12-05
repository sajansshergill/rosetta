"""Rosetta — home overview.

  make dashboard
  # or: streamlit run dashboard/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from dashboard import data_access as da  # noqa: E402
from dashboard.components.kpi_cards import render_kpi_row  # noqa: E402

st.set_page_config(page_title="Rosetta", page_icon="R", layout="wide")

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
      html, body, [class*="css"] { font-family: 'IBM Plex Sans', sans-serif; }
      h1, h2, h3 { font-family: 'Fraunces', Georgia, serif !important; letter-spacing: -0.02em; }
      .block-container { padding-top: 1.4rem; max-width: 1200px; }
      div[data-testid="stMetricValue"] { font-family: 'Fraunces', Georgia, serif; font-weight: 600; }
      .rosetta-hero {
        background: linear-gradient(135deg, #f8fafc 0%, #ecfeff 45%, #fff7ed 100%);
        border: 1px solid #e2e8f0; border-radius: 18px; padding: 1.4rem 1.6rem; margin-bottom: 1rem;
      }
      .rosetta-brand { font-family: 'Fraunces', Georgia, serif; font-size: 2.1rem; margin: 0; color: #0f172a; }
      .rosetta-sub { color: #475569; margin: 0.35rem 0 0 0; font-size: 1.02rem; }
      .pill {
        display: inline-block; background: #0f766e; color: white; border-radius: 999px;
        padding: 0.15rem 0.7rem; font-size: 0.78rem; font-weight: 600; letter-spacing: 0.04em;
        text-transform: uppercase;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

if not da.ready():
    st.markdown(
        '<div class="rosetta-hero"><p class="pill">Setup</p>'
        '<h1 class="rosetta-brand">Rosetta</h1>'
        '<p class="rosetta-sub">No warehouse yet. Build the local pipeline first.</p></div>',
        unsafe_allow_html=True,
    )
    st.code("make pipeline\nmake dashboard", language="bash")
    st.stop()

week_options = da.weeks()
week = st.sidebar.selectbox("Week starting", week_options, index=0, key="week")
contracts = da.load_contracts()
totals = da.weekly_totals(week).iloc[0].to_dict()

st.markdown(
    f'<div class="rosetta-hero"><p class="pill">Governed revenue</p>'
    f'<h1 class="rosetta-brand">Rosetta</h1>'
    f'<p class="rosetta-sub">One week, every department definition — week of {week}.</p></div>',
    unsafe_allow_html=True,
)
render_kpi_row(totals, contracts)
st.subheader("Trend across definitions")
st.line_chart(da.weekly_trend().set_index("week_start")[["gross_sales", "net_sales", "recognized_revenue"]])
st.subheader("By channel")
st.dataframe(da.weekly_by_channel(week), use_container_width=True, hide_index=True)
