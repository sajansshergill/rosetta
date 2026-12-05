"""Blocks raw-table access and enforces citation of metric contracts."""
from __future__ import annotations

FORBIDDEN = ("select ", "bronze.", "silver.", "gold.", "drop ", "delete ", "insert ")


def assert_safe_user_text(text: str) -> None:
    lowered = text.lower()
    for token in FORBIDDEN:
        if token in lowered and "metric" not in lowered:
            # Allow talking about bronze conceptually; block SQL-shaped requests.
            if any(k in lowered for k in ("select ", "drop ", "delete ", "insert ", " from ")):
                raise PermissionError("Raw SQL / table access is blocked. Ask through governed metrics only.")


def format_citation(metric: str, version: str, fresh_as_of: str) -> str:
    return f"[metrics {metric} v{version} · data fresh as of {fresh_as_of}]"
