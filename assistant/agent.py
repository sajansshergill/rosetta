"""Claude tool-use loop with a local fallback when no API key is set."""
from __future__ import annotations

import json
import os
from pathlib import Path

from assistant.guardrails import assert_safe_user_text, format_citation
from assistant.semantic_client import SemanticClient
from assistant.tools import TOOLS, dispatch

SYSTEM = (Path(__file__).parent / "prompts" / "system.md").read_text()


def _local_answer(client: SemanticClient, question: str) -> str:
    """Deterministic fallback so the dashboard works without ANTHROPIC_API_KEY."""
    q = question.lower()
    assert_safe_user_text(question)

    if "gap" in q or "waterfall" in q or "difference" in q or "differ" in q:
        gap = client.explain_gap()
        return (
            f"Week {gap['week_start']}:\n"
            f"  gross_sales           ${gap['gross_sales']:,.2f}\n"
            f"  − returns timing      ${gap['returns_timing']:,.2f}\n"
            f"  = net_sales           ${gap['net_sales']:,.2f}\n"
            f"  − recognition gap     ${gap['recognition_gap']:,.2f}\n"
            f"  = recognized_revenue  ${gap['recognized_revenue']:,.2f}\n"
            + format_citation("explain_gap", "1.2.0", gap["fresh_as_of"])
        )

    if "cohort" in q:
        result = client.query_metric("net_sales_cohort")
        return (
            f"net_sales_cohort for week {result['week_start']}: ${result['value']:,.2f}\n"
            f"Owner: {result['owner']}\n"
            + format_citation("net_sales_cohort", result["version"], result["fresh_as_of"])
        )

    for name in ("gross_sales", "net_sales_cohort", "net_sales", "recognized_revenue", "units_shipped"):
        if name.replace("_", " ") in q or name in q:
            result = client.query_metric(name)
            return (
                f"{name} for week {result['week_start']}: ${result['value']:,.2f}\n"
                f"Owner: {result['owner']}\n"
                + format_citation(name, result["version"], result["fresh_as_of"])
            )

    if "revenue" in q and not any(m in q for m in ("gross", "net_sales", "recognized", "cohort", "units")):
        gap = client.explain_gap()
        lines = [
            f'"Revenue" has 3 governed definitions for the week of {gap["week_start"]}:',
            f"  • gross_sales (Marketing)         ${gap['gross_sales']:,.2f}",
            f"  • net_sales (Merchandising)       ${gap['net_sales']:,.2f}",
            f"  • recognized_revenue (Finance)    ${gap['recognized_revenue']:,.2f}",
            f"The ${gap['gross_sales'] - gap['recognized_revenue']:,.0f} gap is mostly returns timing "
            f"(${gap['returns_timing']:,.0f}) and recognition/reserve (${gap['recognition_gap']:,.0f}). "
            "Which one do you need?",
            format_citation("gross_sales|net_sales|recognized_revenue", "1.2.0", gap["fresh_as_of"]),
        ]
        return "\n".join(lines)

    metrics = client.list_metrics()
    listing = "\n".join(f"  • {m['name']} ({m['owner']}) — {m['description']}" for m in metrics)
    return "I can answer through these governed metrics only:\n" + listing


def ask(question: str, client: SemanticClient | None = None) -> str:
    client = client or SemanticClient()
    assert_safe_user_text(question)
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        return _local_answer(client, question)

    try:
        import anthropic
    except ImportError:
        return _local_answer(client, question)

    anthropic_tools = [
        {
            "name": t["name"],
            "description": t["description"],
            "input_schema": t["input_schema"],
        }
        for t in TOOLS
    ]
    client_api = anthropic.Anthropic(api_key=api_key)
    messages = [{"role": "user", "content": question}]
    for _ in range(5):
        resp = client_api.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1200,
            system=SYSTEM,
            tools=anthropic_tools,
            messages=messages,
        )
        if resp.stop_reason == "tool_use":
            tool_results = []
            assistant_content = resp.content
            messages.append({"role": "assistant", "content": assistant_content})
            for block in resp.content:
                if block.type != "tool_use":
                    continue
                try:
                    result = dispatch(client, block.name, block.input)
                except Exception as exc:  # noqa: BLE001
                    result = {"error": str(exc)}
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result, default=str),
                })
            messages.append({"role": "user", "content": tool_results})
            continue
        text = "".join(getattr(b, "text", "") for b in resp.content)
        return text or _local_answer(client, question)
    return _local_answer(client, question)
