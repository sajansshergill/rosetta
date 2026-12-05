# 06 · SQL window functions

> **Say it in an interview (30 sec):** "A window function computes a value for each row using a set
> of related rows, without collapsing them like GROUP BY does. `PARTITION BY` picks the group,
> `ORDER BY` sets the order inside it, and the frame says which rows count. I use `row_number`
> with `QUALIFY` for dedup and latest-record logic, `sum() over` for running totals, `rank` for
> top-N per group, and `lag`/`lead` for period-over-period changes."

## Why this matters

Window functions are in almost every SQL interview round, and they're how real pipelines
deduplicate, pick latest records, compute running totals and compare periods. If you can write
these four patterns from memory you can handle most SQL screens.

## The theory

```sql
function(...) over (
    partition by store_id          -- restart for each store (optional)
    order by order_date            -- order inside the partition
    rows between unbounded preceding and current row   -- the frame (optional)
)
```

**GROUP BY vs window:** `GROUP BY store_id` returns one row per store. `sum(x) over (partition by
store_id)` returns every row, each with its store's total next to it.

**The four patterns:**

| Need | Pattern |
|---|---|
| Dedup / latest per key | `qualify row_number() over (partition by key order by ts desc) = 1` |
| Running total | `sum(x) over (partition by g order by d rows between unbounded preceding and current row)` |
| Top N per group | `rank() over (partition by g order by x desc) <= N` |
| Change vs previous | `x - lag(x) over (partition by g order by d)` |

**Ranking functions on values 100, 90, 90, 80:**

| | row_number | rank | dense_rank |
|---|---|---|---|
| 100 | 1 | 1 | 1 |
| 90 | 2 | 2 | 2 |
| 90 | 3 | 2 | 2 |
| 80 | 4 | 4 | 3 |

**QUALIFY** filters on a window result (DuckDB, Snowflake, BigQuery, Databricks). In engines
without it (Postgres, SQL Server), wrap in a subquery and filter in the outer `WHERE`.

**Frames:** with `ORDER BY` and no frame, most engines default to `RANGE BETWEEN UNBOUNDED
PRECEDING AND CURRENT ROW`, which treats rows with equal order values as peers and can give
surprising sums. Write `ROWS BETWEEN ...` explicitly.

## How Rosetta uses it

- `int_order_lines_deduped.sql`: `qualify row_number() over (partition by order_line_id ...) = 1`
- `stg_pos__orders.sql`: latest CDC status per order
- `int_return_matching_fuzzy.sql`: `count(*) over` (candidate count) and `row_number()` (best match)
- `dim_customer.sql`: home store = most frequent store per customer

## Your exercise

Four files in `exercise/`, each one query. Tables:
`order_lines(order_line_id, order_id, store_id, product_id, order_date, quantity, line_amount)`
(contains POS duplicates) and `clean_lines` (same columns, already de-duplicated).

## Gotchas

- Window functions run *after* WHERE and GROUP BY. You can't put one in WHERE (use QUALIFY or a subquery).
- `row_number()` with a non-unique ORDER BY is non-deterministic. Add a tiebreaker column.
- `lag()` returns NULL for the first row in each partition. Decide whether that should be 0 or stay NULL.
- Aggregate first, then window: "running total of daily sales" = group by day in a CTE, then `sum() over`.

## Interview questions

**Q: Find duplicate rows and keep one.**
A: `qualify row_number() over (partition by <natural key> order by <loaded_at desc>) = 1`.

**Q: Second-highest salary per department.**
A: `dense_rank() over (partition by dept order by salary desc) = 2`, using dense_rank so ties
don't skip a rank.

**Q: rank vs dense_rank vs row_number?**
A: row_number is always unique; rank leaves gaps after ties; dense_rank doesn't.

**Q: 7-day moving average?**
A: `avg(daily_sales) over (partition by store order by day rows between 6 preceding and current row)`.
Make sure there's a row for every day first (join to a date spine), or "6 rows" isn't "6 days".