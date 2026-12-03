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
    raise NotImplementedError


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
    raise NotImplementedError