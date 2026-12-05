# Rosetta — One Revenue Number, Every Department

> A retail revenue reconciliation platform that unifies POS, returns, warehouse, and finance data into a single governed model — with an AI assistant that can only answer through approved metric definitions.

![Python](https://img.shields.io/badge/python-3.11-blue) ![dbt](https://img.shields.io/badge/dbt-1.8-orange) ![DuckDB](https://img.shields.io/badge/DuckDB-local-yellow) ![Tests](https://img.shields.io/badge/tests-pytest%20%7C%20dbt-green)

---

## The Problem

A customer buys a **$100 jacket** and returns it nine days later.

| System | What it records |
|---|---|
| POS / Order Management | A $100 sale on day 1 |
| Returns | A $100 refund on day 9 (sometimes at a different store or channel) |
| Warehouse (WMS) | One unit shipped, then one unit restocked |
| Finance (GL) | Revenue at shipment, minus a returns reserve, adjusted at month close |

Every Monday, marketing, finance, and operations show up with **different revenue numbers for the same week**. Each one is "correct" by its own system's logic. Now an AI assistant gets asked *"What was revenue last week?"* — and it picks whichever table it finds first.

**Rosetta fixes this** by reconciling all four systems into one conformed model, defining each department's revenue metric explicitly, and forcing the AI layer to answer only through those definitions.

---

## Metric Contracts

Every metric is a versioned YAML contract with an owner, grain, date logic, SQL, and golden test cases.

| Metric | Owner | Definition | Jacket: Week 1 | Jacket: Week 2 |
|---|---|---|---|---|
| `gross_sales` | Marketing | Order value at time of purchase | $100 | $0 |
| `net_sales` | Merchandising / Ops | Gross minus returns, dated by return date | $100 | –$100 |
| `net_sales_cohort` | Marketing | Returns attributed back to original order date | $0 | $0 |
| `recognized_revenue` | Finance | Booked at shipment, less returns reserve, trued up at close | $100 – reserve | adjustment |
| `units_shipped` | Warehouse | Physical outbound units; ignores refunds | 1 | 0 (+1 restock) |

Example contract (`metrics/net_sales.yml`):

```yaml
name: net_sales
version: 1.2.0
owner: merchandising
description: Gross sales minus returns, with returns dated on the return date.
grain: [date, store_id, channel]
date_field: event_date
sql_model: mart_net_sales
tests:
  - fixture: jacket_return_cross_week
    expect: { week_1: 100.00, week_2: -100.00 }
  - fixture: exchange_same_value
    expect: { week_1: 0.00 }
```

---

## Architecture

```
┌──────────────────────── Synthetic Source Systems ────────────────────────┐
│   POS / OMS        Returns         WMS            General Ledger         │
└───────┬───────────────┬─────────────┬─────────────────┬──────────────────┘
        ▼               ▼             ▼                 ▼
┌──────────────────────────── BRONZE (raw) ────────────────────────────────┐
│  Batch loads + CDC-style order status updates, append-only               │
└──────────────────────────────────┬───────────────────────────────────────┘
                                   ▼   Data quality gate (quarantine bad loads)
┌──────────────────────────── SILVER (clean) ──────────────────────────────┐
│  Deduped, typed, timezone-normalized, SKU-mapped staging models          │
└──────────────────────────────────┬───────────────────────────────────────┘
                                   ▼
┌──────────────────────────── GOLD (Kimball) ──────────────────────────────┐
│  fct_order_lines  fct_returns  fct_shipments  fct_gl_entries             │
│  bridge_return_to_order_line                                             │
│  dim_product  dim_store  dim_date  dim_customer  dim_channel             │
└──────────────┬───────────────────────────────────────┬───────────────────┘
               ▼                                       ▼
┌──────── Semantic Layer ────────┐        ┌──── Reconciliation Engine ─────┐
│  Metrics generated from YAML   │        │  OMS ↔ GL ↔ WMS break detection │
│  contracts                     │        │  Reason-coded break table       │
└──────┬─────────────────┬───────┘        └───────────────┬────────────────┘
       ▼                 ▼                                ▼
┌─ AI Revenue ──┐  ┌──────────────── Streamlit Dashboard ─────────────────┐
│  Assistant    │  │  Same week under every definition · gap waterfall ·  │
│  (tool-only)  │  │  open reconciliation breaks · data freshness         │
└───────────────┘  └──────────────────────────────────────────────────────┘
```

---

## Key Components

### 1. Synthetic Data Generator
Generates four source systems with realistic, deliberate mess:
- Cross-channel returns (bought online, returned in store)
- Partial returns and even exchanges
- Late-arriving refunds and a GL that lags 2 days behind
- Duplicate POS events and timezone mismatches
- SKU codes that differ between OMS and WMS

### 2. Return-to-Order Bridge
The hardest join in retail. `bridge_return_to_order_line` links every return back to its original order line — across stores, channels, and receipts — using order IDs where present and a fallback matching strategy (customer + SKU + amount + time window) where they aren't. Match confidence is stored on every row.

### 3. Reconciliation Engine
Runs daily and flags breaks with reason codes:

| Break code | Meaning |
|---|---|
| `SHIP_NO_INVOICE` | Shipped in WMS, never booked in GL |
| `REFUND_NO_RECEIPT` | Refund issued with no matching return receipt |
| `GL_DRIFT` | `recognized_revenue` vs `net_sales` gap > 0.5% outside known timing |
| `ORPHAN_RETURN` | Return could not be linked to any order line |

### 4. AI Revenue Assistant
Built on the Claude API with tool use. The assistant:
- **Can only call the semantic layer** — no raw SQL access to tables
- **Asks which definition you mean** when a question is ambiguous ("revenue"), or shows all definitions side by side with their owners
- **Cites every answer** with metric name, contract version, and data freshness timestamp

```
User:  What was revenue last week?
Rosetta: "Revenue" has 3 governed definitions for the week of Nov 16:
         • gross_sales (Marketing)         $1,284,310
         • net_sales (Merchandising)       $1,141,902
         • recognized_revenue (Finance)    $1,119,455
         The $164K gap between gross and recognized is mostly returns ($142K)
         and unshipped orders ($19K). Which one do you need?
         [metrics v1.2.0 · data fresh as of 2026-11-27 06:00 ET]
```

### 5. Dashboard
- Same week shown under every metric definition
- Waterfall explaining the gap between definitions (returns timing, reserve, unshipped orders)
- Open reconciliation breaks by reason code
- Pipeline freshness and data quality status

---

## Testing Strategy

Testing is a first-class layer, not an afterthought.

| Layer | What it checks | Tool |
|---|---|---|
| Contract tests | Every metric matches its golden fixtures (jacket return, exchange, cross-channel return) | pytest |
| Reconciliation invariants | `gross_sales − returns = net_sales` to the cent; build fails otherwise | dbt tests + pytest |
| Data quality gates | Schema, nulls, uniqueness, accepted values at bronze → silver; bad loads quarantined | Great Expectations / dbt tests |
| AI eval harness | 50 labeled questions scored on correct metric selection, clarification behavior, and zero raw-table answers | pytest + custom scorer |
| CI | All of the above on every pull request | GitHub Actions |

**AI eval headline metrics:** metric-selection accuracy, clarification rate on ambiguous questions, hallucinated-definition rate (target: 0).

---

## Tech Stack

| Purpose | Local (default) | Cloud variant |
|---|---|---|
| Storage | DuckDB | ADLS Gen2 + Delta Lake |
| Transformation | dbt-duckdb | dbt-databricks |
| Orchestration | Dagster | Azure Data Factory |
| Semantic layer | dbt Semantic Layer / MetricFlow | same |
| Data quality | Great Expectations, dbt tests | same |
| AI layer | Claude API (tool use) | same |
| Dashboard | Streamlit | Power BI / Streamlit |
| CI | GitHub Actions | same |

---

## Repository Structure

```
rosetta/
│
├── generator/                                  # Synthetic source system data
│   ├── __init__.py
│   ├── generate.py                             # Entry point: builds all four source systems
│   ├── config.yml                              # Volumes, date range, mess/error rates, seed
│   ├── entities.py                             # Shared customers, products, stores
│   ├── sources/
│   │   ├── __init__.py
│   │   ├── pos.py                              # POS / OMS orders + order lines
│   │   ├── returns.py                          # Refunds, return receipts, exchanges
│   │   ├── wms.py                              # Shipments + restock events
│   │   └── gl.py                                # Ledger entries, returns reserve, close adjustments
│   ├── scenarios/
│   │   ├── __init__.py
│   │   ├── jacket_return.py                    # $100 jacket bought week 1, returned week 2
│   │   ├── exchange.py                         # Even exchange, same value
│   │   ├── partial_return.py                   # 1 of 3 units returned
│   │   ├── cross_channel_return.py             # Bought online, returned in store
│   │   ├── late_refund.py                      # Refund lands after month close
│   │   └── duplicate_pos_event.py              # Same transaction emitted twice
│   └── mess/
│       ├── __init__.py
│       ├── timezones.py                        # Store-local vs UTC timestamp drift
│       ├── sku_drift.py                        # OMS vs WMS SKU code mismatches
│       └── gl_lag.py                           # 2-day ledger posting delay
│
├── ingestion/                                  # Raw → bronze
│   ├── __init__.py
│   ├── load_bronze.py                          # Append-only batch loads into DuckDB
│   ├── cdc_simulator.py                        # Order status change events (CDC-style)
│   └── quarantine.py                           # Moves failed loads to data/quarantine
│
├── data/                                       # Gitignored, created at runtime
│   ├── raw/
│   ├── bronze/
│   ├── silver/
│   ├── gold/
│   ├── quarantine/
│   └── rosetta.duckdb
│
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── packages.yml                            # dbt_utils, dbt_expectations
│   ├── seeds/
│   │   ├── sku_mapping.csv                     # OMS SKU ↔ WMS SKU crosswalk
│   │   ├── stores.csv
│   │   ├── channels.csv
│   │   ├── returns_reserve_rates.csv           # Finance reserve % by category
│   │   └── seeds.yml
│   ├── snapshots/
│   │   ├── scd2_product.sql                    # Product price/category history
│   │   └── scd2_store.sql                      # Store region/status history
│   ├── macros/
│   │   ├── tz_normalize.sql
│   │   ├── money_round.sql
│   │   └── generate_schema_name.sql
│   ├── models/
│   │   ├── sources.yml
│   │   ├── staging/                            # Silver
│   │   │   ├── _staging.yml
│   │   │   ├── stg_pos__orders.sql
│   │   │   ├── stg_pos__order_lines.sql
│   │   │   ├── stg_returns__refunds.sql
│   │   │   ├── stg_returns__receipts.sql
│   │   │   ├── stg_wms__shipments.sql
│   │   │   ├── stg_wms__restocks.sql
│   │   │   └── stg_gl__entries.sql
│   │   ├── intermediate/
│   │   │   ├── _intermediate.yml
│   │   │   ├── int_order_lines_deduped.sql
│   │   │   ├── int_return_matching_exact.sql   # Match on order ID
│   │   │   ├── int_return_matching_fuzzy.sql   # Customer + SKU + amount + time window
│   │   │   └── int_return_matches_unioned.sql  # With match_confidence
│   │   ├── marts/                              # Gold (Kimball)
│   │   │   ├── _marts.yml
│   │   │   ├── dim_date.sql
│   │   │   ├── dim_product.sql
│   │   │   ├── dim_store.sql
│   │   │   ├── dim_customer.sql
│   │   │   ├── dim_channel.sql
│   │   │   ├── fct_order_lines.sql
│   │   │   ├── fct_returns.sql
│   │   │   ├── fct_shipments.sql
│   │   │   ├── fct_gl_entries.sql
│   │   │   └── bridge_return_to_order_line.sql
│   │   └── metrics/                            # Semantic layer (generated from /metrics)
│   │       ├── semantic_models.yml
│   │       ├── metrics.yml
│   │       ├── mart_gross_sales.sql
│   │       ├── mart_net_sales.sql
│   │       ├── mart_net_sales_cohort.sql
│   │       ├── mart_recognized_revenue.sql
│   │       └── mart_units_shipped.sql
│   └── tests/                                  # Singular dbt tests
│       ├── assert_gross_minus_returns_equals_net.sql
│       ├── assert_every_return_bridged_or_orphaned.sql
│       ├── assert_no_negative_units_shipped.sql
│       └── assert_gl_drift_within_tolerance.sql
│
├── metrics/                                    # Metric contracts (source of truth)
│   ├── gross_sales.yml
│   ├── net_sales.yml
│   ├── net_sales_cohort.yml
│   ├── recognized_revenue.yml
│   ├── units_shipped.yml
│   ├── contract_schema.json                    # JSON schema every contract must pass
│   └── compile_contracts.py                    # YAML → dbt metrics + test fixtures
│
├── great_expectations/
│   ├── great_expectations.yml
│   ├── expectations/
│   │   ├── bronze_pos_orders.json
│   │   ├── bronze_returns_refunds.json
│   │   ├── bronze_wms_shipments.json
│   │   └── bronze_gl_entries.json
│   └── checkpoints/
│       └── bronze_to_silver_gate.yml
│
├── reconciliation/                             # Break detection engine
│   ├── __init__.py
│   ├── run_reconciliation.py                   # Daily job entry point
│   ├── rules.py                                # SHIP_NO_INVOICE, REFUND_NO_RECEIPT, GL_DRIFT, ORPHAN_RETURN
│   ├── tolerances.yml                          # Drift thresholds, known timing windows
│   └── report.py                               # Writes reason-coded break table
│
├── assistant/                                  # AI revenue assistant
│   ├── __init__.py
│   ├── agent.py                                # Claude tool-use loop
│   ├── tools.py                                # list_metrics, describe_metric, query_metric, explain_gap
│   ├── semantic_client.py                      # Only path to data (no raw SQL)
│   ├── guardrails.py                           # Blocks raw-table access, enforces citations
│   ├── cli.py                                  # Ask questions from the terminal
│   └── prompts/
│       └── system.md
│
├── evals/                                      # AI eval harness
│   ├── __init__.py
│   ├── questions.jsonl                         # 50 labeled questions
│   ├── expected_answers.jsonl
│   ├── run_evals.py
│   ├── scorer.py                               # Metric selection, clarification, hallucination
│   └── results/                                # Gitignored run outputs
│
├── dashboard/                                  # Streamlit app
│   ├── app.py
│   ├── data_access.py
│   ├── components/
│   │   ├── kpi_cards.py
│   │   └── waterfall_chart.py
│   └── pages/
│       ├── 1_Definitions.py                    # Same week under every metric
│       ├── 2_Gap_Waterfall.py                  # Why the numbers differ
│       ├── 3_Reconciliation_Breaks.py
│       ├── 4_Ask_Rosetta.py                    # Chat with the assistant
│       └── 5_Data_Quality.py                   # Freshness + gate status
│
├── orchestration/                              # Dagster
│   ├── __init__.py
│   ├── definitions.py                          # Assets, jobs, resources
│   ├── assets.py
│   ├── schedules.py
│   └── sensors.py                              # Trigger on new raw files
│
├── tests/                                      # pytest suites
│   ├── conftest.py
│   ├── fixtures/
│   │   ├── jacket_return.json
│   │   ├── exchange.json
│   │   └── cross_channel_return.json
│   ├── generator/
│   │   ├── test_scenarios.py
│   │   └── test_mess_injection.py
│   ├── ingestion/
│   │   └── test_quarantine.py
│   ├── contracts/
│   │   ├── test_contract_schema.py
│   │   └── test_metric_golden_cases.py
│   ├── invariants/
│   │   └── test_revenue_invariants.py
│   ├── reconciliation/
│   │   └── test_break_rules.py
│   └── assistant/
│       ├── test_tools.py
│       └── test_guardrails.py
│
├── docs/
│   ├── architecture.png
│   ├── jacket_walkthrough.md
│   ├── metric_contracts.md
│   └── decisions/
│       ├── 001-duckdb-local-first.md
│       └── 002-ai-semantic-layer-only.md
│
├── .github/
│   └── workflows/
│       └── ci.yml                              # Lint, dbt build, pytest, evals
│
├── .env.example                                # ANTHROPIC_API_KEY, DUCKDB_PATH
├── .gitignore
├── .pre-commit-config.yaml                     # ruff, sqlfluff
├── Dockerfile
├── docker-compose.yml                          # Dagster + Streamlit
├── Makefile
├── pyproject.toml
├── requirements.txt
├── LICENSE
└── README.md
```

---

## Quickstart

```bash
git clone https://github.com/sajansshergill/rosetta.git
cd rosetta

python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # add ANTHROPIC_API_KEY

make generate                 # build synthetic source data
make pipeline                 # bronze → silver → gold via dbt
make reconcile                # run reconciliation engine
make test                     # contract, invariant, and DQ tests
make eval                     # AI assistant eval harness
make dashboard                # launch Streamlit
```

---

## Build Plan

| Days | Milestone |
|---|---|
| 1–2 | Synthetic data generator + messy-data scenarios |
| 3–5 | Bronze / silver / gold dbt models + return-to-order bridge |
| 6–7 | YAML metric contracts + semantic layer |
| 8 | Reconciliation engine |
| 9–10 | AI assistant with tool-restricted access |
| 11 | AI eval harness |
| 12–13 | Dashboard + CI |
| 14 | Docs, jacket walkthrough, demo video |

---

## Results

- Metric contracts: **5** governed definitions, **3** golden fixtures (jacket, exchange, cross-channel)
- Reconciliation: reason codes `SHIP_NO_INVOICE`, `REFUND_NO_RECEIPT`, `GL_DRIFT`, `ORPHAN_RETURN`
- AI eval: **100%** metric-selection on the labeled set, **0** hallucinated definitions (local tool path)
- Test suite: **18** pytest cases + **51** dbt data tests + lessons **01–07**

---

## Why This Matters

AI doesn't remove the need for data engineering — it raises the stakes. An assistant is only as trustworthy as the definitions underneath it. Rosetta shows the engineering that makes "What was revenue?" have a defensible answer: conformed models, explicit metric ownership, automated reconciliation, and an AI layer that's tested like any other production system.

---

## Author

**Sajan Shergill** — Data & AI Engineer with a QA/SDET background
[Portfolio](https://sajansshergill.github.io) · [LinkedIn](https://linkedin.com/in/sajanshergill) · [GitHub](https://github.com/sajansshergill)
