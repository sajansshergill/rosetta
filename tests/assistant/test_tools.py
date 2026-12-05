from __future__ import annotations

from assistant.semantic_client import SemanticClient
from assistant.tools import dispatch
from assistant.agent import ask


def test_list_and_query(scenario_db, monkeypatch):
    monkeypatch.setenv("DUCKDB_PATH", str(scenario_db))
    client = SemanticClient(scenario_db)
    metrics = dispatch(client, "list_metrics", {})["metrics"]
    assert {m["name"] for m in metrics} >= {"gross_sales", "net_sales", "recognized_revenue"}
    result = dispatch(client, "query_metric", {"name": "gross_sales"})
    assert "value" in result
    answer = ask("What was revenue last week?", client)
    assert "gross_sales" in answer
