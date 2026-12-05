"""KPI strip for governed metrics."""
from __future__ import annotations

import streamlit as st


def render_kpi_row(values: dict[str, float], contracts: list[dict]) -> None:
    owners = {c["name"]: c["owner"] for c in contracts}
    labels = [
        ("gross_sales", "Gross sales"),
        ("net_sales", "Net sales"),
        ("recognized_revenue", "Recognized revenue"),
        ("units_shipped", "Units shipped"),
    ]
    cols = st.columns(len(labels))
    for col, (key, label) in zip(cols, labels):
        val = values.get(key, 0)
        owner = owners.get(key, "")
        with col:
            if key == "units_shipped":
                st.metric(label, f"{int(val):,}")
            else:
                st.metric(label, f"${val:,.0f}")
            st.caption(owner.title() if owner else "")
