# 03 · Idempotent ingestion & the bronze layer

> **Say it in an interview (30 sec):** "I use a medallion architecture. Bronze is raw and
> append-only: every load is a new batch stamped with a batch id and load time, and everything
> lands as strings so a bad type never blocks ingestion. Loads are idempotent: I hash each file
> and skip it if that hash was already loaded, so a retry or a rerun after a failure never
> duplicates data."

## Why this matters

Pipelines fail and get rerun all the time: a network blip, a bad deploy, someone clicks "retry".
If rerunning a load doubles your rows, every downstream number is wrong and nobody notices until a
finance review. "Is your pipeline safe to rerun?" is one of the most common interview questions.

## The theory

**Medallion architecture** (Databricks' name; the idea is older):

| Layer | Contents | Rule |
|---|---|---|
| Bronze | raw, as delivered | never edit, only append |
| Silver | cleaned, typed, de-duplicated, conformed | one row per real thing |
| Gold | business-ready models and metrics | what people query |

**Append-only bronze.** You keep every delivery forever, tagged with lineage columns
(`_batch_id`, `_loaded_at`, `_source_file`). If silver logic is wrong, you fix it and rebuild from
bronze. You can't rebuild from data you overwrote.

**Schema-on-read.** Loading everything as `VARCHAR` means a malformed date can't make the load
fail; staging casts types and decides what to do with bad values.

**Idempotency** = running something N times has the same effect as running it once. Common ways:

1. **Content hash checkpoint** (this lesson): hash the file; if the hash is in the load log, skip.
2. **MERGE / upsert on a business key**: insert new keys, update changed ones.
3. **Partition overwrite**: replace the whole `date=2026-11-04` partition on every run.

**Hashing.** SHA-256 of the bytes: same content → same hash, any change → different hash. Read
in chunks so a 10 GB file doesn't need 10 GB of memory.

## How Rosetta uses it

- `ingestion/load_bronze.py`: `file_hash()`, the `bronze._load_log` table, skip-if-loaded, and
  `read_csv(..., all_varchar = true)` with `_batch_id`, `_loaded_at`, `_source_file` added.
- `dbt/macros/money_round.sql` → `latest_batch()`: silver reads only the newest batch of each table.
- `tests/ingestion/test_quarantine.py::test_reload_same_files_is_skipped`.

## Your exercise

Open `exercise/ingest.py` and implement `file_hash()` and `load_file()`.

## Gotchas

- Hash the **content**, not the file name or modification time. Files get re-sent with new names.
- Write the load-log row in the same transaction as the data, or a crash between the two leaves
  you inconsistent. (Rosetta keeps it simple; mention transactions in interviews.)
- Append-only grows forever. Real systems add retention (keep 90 days of raw) or compaction.
- Idempotent ≠ deduplicated. A file can legitimately contain duplicates (Rosetta's POS does).
  That's silver's job.

## Interview questions

**Q: How do you make a pipeline idempotent?**
A: Checkpoint what was processed (content hash, high-water mark, or file manifest) and skip it, or
write with MERGE on a business key, or overwrite whole partitions. Then test it: run twice, assert
the row counts didn't change.

**Q: Why keep raw data in bronze if you have clean data in silver?**
A: Replayability and audit. When a transformation bug is found, you fix the code and rebuild silver
from bronze. Regulators and finance also want to see exactly what the source sent.

**Q: Why load as strings?**
A: So a single bad value doesn't fail the whole load at 3am. Typing and validation happen in
staging, where you can quarantine or flag bad rows deliberately.

**Q: Append vs upsert vs overwrite: when do you use each?**
A: Append for immutable events and raw landing; upsert (MERGE) for entities that change (customer
profile); partition overwrite for daily batch aggregates that are recomputed in full.