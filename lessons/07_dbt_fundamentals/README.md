# 07 · dbt fundamentals

> **Say it in an interview (30 sec):** "dbt is the T in ELT: SQL select statements that dbt turns
> into tables and views in the warehouse. `ref()` and `source()` build a dependency graph so
> models run in the right order and lineage is documented. Materializations decide how each model
> is stored: views for cheap staging, tables or incremental models for marts. Tests are queries
> that must return zero rows, so data quality runs on every build, and macros let me reuse SQL
> logic with Jinja."

## Why this matters

dbt is in most data engineering job descriptions now. Interviewers ask about `ref` vs `source`,
materializations, incremental models, tests and project layout. This lesson builds a tiny dbt
project end to end so each of those is something you've typed, not just read.

## The theory

**ELT.** Load raw data first (lesson 03), then Transform inside the warehouse with SQL. dbt only
does the T; it doesn't move data between systems.

**A model** is a `.sql` file with one `select`. dbt wraps it in `create view/table as ...`.

**`source()` vs `ref()`**

| | `source('raw', 'orders')` | `ref('stg_orders')` |
|---|---|---|
| Points to | a table something *else* loaded | another dbt model or seed |
| Declared in | `sources.yml` | just the file name |
| Gives you | freshness checks, lineage start | dependency order, environment-aware names |

Never hard-code table names: `ref()` is what lets the same code build in dev and prod schemas.

**Materializations**

| Type | Stored as | Use for |
|---|---|---|
| `view` | a view | staging: cheap, always fresh |
| `table` | a table, rebuilt every run | marts that people query a lot |
| `incremental` | a table, only new rows processed | big fact tables (`is_incremental()` + `unique_key`) |
| `ephemeral` | nothing; inlined as a CTE | small helper logic |

**Layers:** `staging` (1:1 with sources: rename, cast, filter) → `intermediate` (joins, dedup,
business logic) → `marts` (facts, dimensions, metrics).

**Tests** are queries that return failing rows. Generic tests: `unique`, `not_null`,
`accepted_values`, `relationships`. Singular tests: any `.sql` in `tests/`. `dbt build` runs
seeds, models, snapshots and tests in DAG order and stops downstream models if a test fails.

**Seeds:** small CSVs in the repo (lookup tables like stores). **Macros:** Jinja functions that
generate SQL, called with `{{ my_macro('col') }}`.

## How Rosetta uses it

- `dbt/dbt_project.yml`: folder-level materializations and schemas (silver = staging/intermediate, gold = marts/metrics)
- `dbt/models/sources.yml`: the bronze tables, with freshness thresholds
- `dbt/macros/`: `tz_normalize`, `money_round`, `normalize_sku`, `latest_batch`, `generate_schema_name`
- `dbt/models/*/_*.yml`: 86 data tests; `dbt/tests/`: 4 singular tests
- `dbt/seeds/`: products, stores, channels, reserve rates

## Your exercise

`exercise/` holds four files that are copied into a mini project (`project/`) when you run the
check: a macro, a staging model, its tests, and a mart. Fill every `___`.

The check creates a `raw.orders` table (playing the ingestion job), runs `dbt build`, and inspects
the warehouse. It takes ~10 seconds because it really runs dbt.

## Gotchas

- `{{ ref('x') }}` inside a Jinja comment still renders. Use `{# #}` for comments in macros.
- A failing test in `dbt build` skips everything downstream of it. That's the point.
- `dbt run` doesn't run tests; `dbt build` does.
- Views are recomputed on every query: fine for staging, slow for a heavy mart used by a dashboard.
- Incremental models need a `unique_key` (or you'll append duplicates on reruns) and a full-refresh plan.

## Interview questions

**Q: `ref` vs `source`?**
A: `source` points at raw tables loaded outside dbt and is where freshness is checked; `ref`
points at dbt models and seeds and creates the DAG edge. Both resolve to the right schema per environment.

**Q: When would you use an incremental model?**
A: Large append-heavy facts where rebuilding is too slow. Filter new rows with `is_incremental()`
on a timestamp with a lookback window for late data, set `unique_key` so reruns merge, and
schedule periodic full refreshes.

**Q: How do you test data in dbt?**
A: Generic tests in YAML for keys and relationships, singular SQL tests for business rules
(Rosetta's `gross - returns = net`), and source freshness. Run them in CI on every PR.

**Q: How do you structure a dbt project?**
A: staging (one per source, light cleaning) → intermediate (reusable logic) → marts (facts,
dimensions, metrics), with consistent naming (`stg_`, `int_`, `fct_`, `dim_`) and tests at each layer.