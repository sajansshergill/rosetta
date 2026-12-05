"""Lesson 03 — Idempotent ingestion & the bronze layer.

Fill in the two TODOs, then run:  python -m lessons.run check 03
"""
from __future__ import annotations

import hashlib  # noqa: F401
from datetime import UTC, datetime  # noqa: F401
from pathlib import Path

import duckdb


def ensure_log(con: duckdb.DuckDBPyConnection) -> None:
    """Given: the checkpoint table that remembers what we've loaded."""
    con.execute("create schema if not exists bronze")
    con.execute("""
        create table if not exists bronze._load_log (
            batch_id varchar, table_name varchar, file_hash varchar, loaded_at timestamp, row_count bigint
        )""")


def file_hash(path: Path) -> str:
    """TODO 1: return the SHA-256 hex digest of the file's BYTES.
    Read in chunks (e.g. 1 MB) so huge files don't need to fit in memory:
        h = hashlib.sha256()
        ... h.update(chunk) ...
        return h.hexdigest()
    """
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_file(con: duckdb.DuckDBPyConnection, path: Path, table: str) -> dict:
    """TODO 2: load a CSV into bronze.<table>, append-only and idempotent.

    Steps:
      a. ensure_log(con); digest = file_hash(path)
      b. If bronze._load_log already has (table, digest) -> return {"status": "skipped", "rows": 0}
      c. Make a batch_id (e.g. timestamp + first 8 chars of the hash) and loaded_at (UTC now, naive).
      d. Build a SELECT over read_csv('<path>', header = true, all_varchar = true) that adds
         three lineage columns: _batch_id, _loaded_at, _source_file (the file name).
      e. If bronze.<table> doesn't exist: CREATE TABLE ... AS <select>
         else:                            INSERT INTO bronze.<table> BY NAME <select>
      f. Count the rows in this batch, insert a row into bronze._load_log,
         and return {"status": "loaded", "rows": <count>, "batch_id": batch_id}
    """
    ensure_log(con)
    digest = file_hash(path)
    seen = con.execute(
        "select count(*) from bronze._load_log where table_name = ? and file_hash = ?",
        [table, digest],
    ).fetchone()[0]
    if seen:
        return {"status": "skipped", "rows": 0}

    loaded_at = datetime.now(UTC).replace(tzinfo=None)
    batch_id = f"{loaded_at:%Y%m%dT%H%M%S%f}-{digest[:8]}"
    select = f"""
        select *, '{batch_id}' as _batch_id, timestamp '{loaded_at}' as _loaded_at, '{path.name}' as _source_file
        from read_csv('{path.as_posix()}', header = true, all_varchar = true)
    """
    exists = con.execute(
        "select count(*) from information_schema.tables where table_schema = 'bronze' and table_name = ?",
        [table],
    ).fetchone()[0]
    if exists:
        con.execute(f"insert into bronze.{table} by name {select}")
    else:
        con.execute(f"create table bronze.{table} as {select}")

    rows = con.execute(f"select count(*) from bronze.{table} where _batch_id = ?", [batch_id]).fetchone()[0]
    con.execute(
        "insert into bronze._load_log values (?, ?, ?, ?, ?)",
        [batch_id, table, digest, loaded_at, rows],
    )
    return {"status": "loaded", "rows": rows, "batch_id": batch_id}