"""Plotly waterfall for definition gaps."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go


def render_waterfall(df: pd.DataFrame, title: str = "Gap between definitions") -> go.Figure:
    measures = ["absolute" if k == "total" else "relative" for k in df["kind"]]
    fig = go.Figure(go.Waterfall(
        name="Revenue",
        orientation="v",
        measure=measures,
        x=df["step"].tolist(),
        y=df["amount"].tolist(),
        text=[f"${v:,.0f}" for v in df["amount"]],
        textposition="outside",
        connector={"line": {"color": "#94a3b8"}},
        increasing={"marker": {"color": "#0f766e"}},
        decreasing={"marker": {"color": "#b45309"}},
        totals={"marker": {"color": "#0f172a"}},
    ))
    fig.update_layout(
        title=title,
        showlegend=False,
        height=420,
        margin=dict(l=20, r=20, t=50, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="IBM Plex Sans, sans-serif", color="#0f172a"),
        yaxis_title="USD",
    )
    return fig
