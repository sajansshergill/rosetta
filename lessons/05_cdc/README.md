# 05 · Change data capture (CDC)

> **Say it in an interview (30 sec):** "CDC streams every insert, update and delete from a source
> database's transaction log instead of re-extracting whole tables. Each event carries an operation
> and a log sequence number. To get current state I take the latest event per key by LSN, not by
> arrival time, because events can arrive out of order, and I drop keys whose latest event is a
> delete. Keeping the full log also gives me history for free."

## Why this matters

Full extracts get slower every day and lose history: you see that an order is "returned" now,
not *when* it changed. CDC (Debezium, Fivetran, AWS DMS, Kafka Connect) is how most modern
pipelines ingest from OLTP databases. "Explain CDC" and "how do you get current state from an
event stream" are standard questions.

## The theory

A CDC event looks like:

| lsn | order_id | op | status | event_ts |
|---|---|---|---|---|
| 101 | ORD-1 | I | placed | 2026-11-03T19:15Z |
| 107 | ORD-1 | U | fulfilled | 2026-11-03T19:15Z |
| 230 | ORD-1 | U | returned | 2026-11-11T16:00Z |

- `op`: **I**nsert, **U**pdate, **D**elete.
- **LSN** (log sequence number): the order the database committed the changes. This is the truth
  about order. `event_ts` can tie and arrival order can be shuffled by retries and partitions.
- **Current state** = for each key, the event with the highest LSN, unless that event is a delete.
- **History** = all events: you can answer "how long between fulfilled and returned?"

In SQL the pattern is a window function (lesson 06 goes deeper):

```sql
select *
from events
qualify row_number() over (partition by order_id order by lsn desc) = 1
```

`QUALIFY` filters on a window function's result the way `HAVING` filters on an aggregate.

**Log-based vs query-based CDC:** log-based reads the database's transaction log (captures deletes,
no load on tables). Query-based polls `where updated_at > last_run` (simple, but misses hard
deletes and depends on a reliable `updated_at`).

## How Rosetta uses it

- `ingestion/cdc_simulator.py` builds the order status event log (`placed → fulfilled →
  partially_returned/returned`) with an `lsn`.
- `dbt/models/staging/stg_pos__orders.sql` → `current_status` CTE: the exact `qualify
  row_number() ... order by lsn desc` pattern.

## Your exercise

1. `exercise/cdc.py`: `apply_cdc(events)` in plain Python (so you see the logic step by step).
2. `exercise/current_status.sql`: the same thing in SQL. Fill every `___`.

## Gotchas

- Order by LSN, never by arrival order. The check shuffles the events to prove it.
- A delete followed by a re-insert (same key, higher LSN) means the row exists again.
- Updates may carry only *changed* columns in some tools. Then you need to merge, not replace.
- At-least-once delivery means the same event can arrive twice. Dedup on (key, lsn).

## Interview questions

**Q: What is CDC and why use it?**
A: Capturing row-level changes from a database's log. It's incremental (cheap), captures deletes,
preserves history and enables near-real-time pipelines.

**Q: How do you handle out-of-order events?**
A: Order by a monotonic sequence from the source (LSN/offset), not arrival time; take the latest
per key; and make the apply step idempotent so replays are safe.

**Q: How would you build a Type 2 history table from CDC?**
A: Each event for a key becomes a version: `valid_from` = its timestamp, `valid_to` = the next
event's timestamp (`lead()` over the key ordered by LSN). That's lesson 09.

**Q: Query-based CDC with `updated_at`: what can go wrong?**
A: Hard deletes are invisible, rows updated without touching `updated_at` are missed, and clock
skew or long transactions can skip rows at the boundary. Use an overlap window and dedup.