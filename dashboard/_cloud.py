"""Shared Streamlit helpers for cloud bootstrap."""
from __future__ import annotations

import streamlit as st

from dashboard import data_access as da


def require_warehouse() -> None:
    if da.ready():
        return
    with st.spinner("Building demo warehouse (first launch)…"):
        ok = da.ensure_ready()
    if not ok:
        st.error("Could not build the demo warehouse. Check the app logs.")
        st.stop()
    st.rerun()
