
# ADR 001 — DuckDB local-first

## Context
Rosetta needs a warehouse that a single engineer can run on a laptop for demos and CI, with a clear path to Databricks/ADLS later.

## Decision
Use DuckDB as the default storage engine. Bronze/silver/gold live as schemas in `data/rosetta.duckdb`. dbt-duckdb and the Streamlit app both point at the same file.

## Consequences
- Zero infra to start; `make pipeline` is enough.
- Cloud variant swaps the profile to dbt-databricks + Delta without rewriting mart SQL.
- Concurrent writers are limited; acceptable for a demo warehouse.
