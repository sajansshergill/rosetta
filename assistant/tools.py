"""Tool schemas the assistant is allowed to call."""
from __future__ import annotations

from datetime import date

from assistant.semantic_client import SemanticClient

TOOLS = [
    {
        "name": "list_metrics",
        "description": "List governed revenue metric definitions with owners.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "describe_metric",
        "description": "Show the YAML contract for one metric.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
    },
    {
        "name": "query_metric",
        "description": "Query one governed metric for a week (Monday week_start, ISO date).",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "week_start": {"type": "string", "description": "YYYY-MM-DD Monday"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "explain_gap",
        "description": "Explain the gap between gross, net, and recognized revenue for a week.",
        "input_schema": {
            "type": "object",
            "properties": {"week_start": {"type": "string"}},
        },
    },
]


def dispatch(client: SemanticClient, name: str, args: dict) -> dict:
    if name == "list_metrics":
        return {"metrics": client.list_metrics()}
    if name == "describe_metric":
        return client.describe_metric(args["name"])
    if name == "query_metric":
        week = date.fromisoformat(args["week_start"]) if args.get("week_start") else None
        return client.query_metric(args["name"], week)
    if name == "explain_gap":
        week = date.fromisoformat(args["week_start"]) if args.get("week_start") else None
        return client.explain_gap(week)
    raise ValueError(f"Unknown or blocked tool: {name}")
