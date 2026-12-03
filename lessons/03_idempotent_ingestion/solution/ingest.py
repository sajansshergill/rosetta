"""Lesson 03 — reference solution."""
from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

import duckdb


def ensure_log(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("create schema if not exists bronze")
    con.execute("""
        create table if not exists bronze._load_log (
            batch_id varchar, table_name varchar, file_hash varchar, loaded_at timestamp, row_count bigint
        )""")


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):   # 1 MB chunks: constant memory
            h.update(chunk)
    return h.hexdigest()


def load_file(con: duckdb.DuckDBPyConnection, path: Path, table: str) -> dict:
    ensure_log(con)
    digest = file_hash(path)

    # 1. Idempotency checkpoint: have we loaded these exact bytes before?
    seen = con.execute("select count(*) from bronze._load_log where table_name = ? and file_hash = ?",
                       [table, digest]).fetchone()[0]
    if seen:
        return {"status": "skipped", "rows": 0}

    # 2. New batch with lineage columns. all_varchar = schema-on-read.
    loaded_at = datetime.now(UTC).replace(tzinfo=None)
    batch_id = f"{loaded_at:%Y%m%dT%H%M%S%f}-{digest[:8]}"
    select = f"""
        select *, '{batch_id}' as _batch_id, timestamp '{loaded_at}' as _loaded_at, '{path.name}' as _source_file
        from read_csv('{path.as_posix()}', header = true, all_varchar = true)
    """
    exists = con.execute("select count(*) from information_schema.tables "
                         "where table_schema = 'bronze' and table_name = ?", [table]).fetchone()[0]
    if exists:
        con.execute(f"insert into bronze.{table} by name {select}")   # append, never overwrite
    else:
        con.execute(f"create table bronze.{table} as {select}")

    rows = con.execute(f"select count(*) from bronze.{table} where _batch_id = ?", [batch_id]).fetchone()[0]
    # 3. Record the checkpoint.
    con.execute("insert into bronze._load_log values (?, ?, ?, ?, ?)", [batch_id, table, digest, loaded_at, rows])
    return {"status": "loaded", "rows": rows, "batch_id": batch_id}