
# ADR 002 — AI answers only through the semantic layer

## Context
Unconstrained text-to-SQL will happily answer "revenue" from whichever table it finds first — recreating the departmental fight Rosetta exists to prevent.

## Decision
The assistant may only call `list_metrics`, `describe_metric`, `query_metric`, and `explain_gap`. Guardrails block raw SQL and bronze/silver table references. Every answer cites contract name, version, and freshness.

## Consequences
- Ambiguous questions must clarify or show all definitions.
- Eval harness scores metric selection, clarification rate, and hallucinated-definition rate (target 0).
- New metrics require a YAML contract before the assistant can speak them.
