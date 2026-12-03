"""Load raw CSV extracts into the DuckDB bronze schema.

- Append-only: every load is a new batch (_batch_id, _loaded_at, _source_file).
- Idempotent: a file whose content hash was already loaded is skipped.
- Everything lands as VARCHAR. Typing happens in silver.
- Each file passes the data quality gate first; critical failures are quarantined.

Usage: python -m ingestion.load_bronze [--raw data/raw] [--db data/rosetta.duckdb]
"""
from __future__ import annotations

import argparse
import hashlib
import os
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from generator.entities import REPO_ROOT
from ingestion.quarantine import load_checkpoint, quarantine_file, validate_file

TABLES = [
    "pos_orders", "pos_order_lines", "pos_order_events",
    "returns_refunds", "returns_receipts",
    "wms_shipments", "wms_restocks",
    "gl_entries",
]


def default_db_path() -> Path:
    return Path(os.environ.get("DUCKDB_PATH", REPO_ROOT / "data" / "rosetta.duckdb"))


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _ensure_log(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("create schema if not exists bronze")
    con.execute("""
        create table if not exists bronze._load_log (
            batch_id varchar, table_name varchar, source_file varchar, file_hash varchar,
            loaded_at timestamp, row_count bigint, status varchar, detail varchar
        )""")


def load(raw_dir: Path, db_path: Path, quarantine_dir: Path | None = None) -> list[dict]:
    quarantine_dir = quarantine_dir or db_path.parent / "quarantine"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    checkpoint = load_checkpoint()
    con = duckdb.connect(str(db_path))
    _ensure_log(con)
    run_ts = datetime.now(UTC).replace(tzinfo=None)
    summary = []

    for table in TABLES:
        path = raw_dir / f"{table}.csv"
        if not path.exists():
            summary.append({"table": table, "status": "missing", "rows": 0})
            continue
        digest = file_hash(path)
        batch_id = f"{run_ts:%Y%m%dT%H%M%S%f}-{digest[:8]}"

        already = con.execute(
            "select count(*) from bronze._load_log where table_name = ? and file_hash = ? and status = 'loaded'",
            [table, digest]).fetchone()[0]
        if already:
            summary.append({"table": table, "status": "skipped (already loaded)", "rows": 0})
            continue

        report = validate_file(path, table, checkpoint)
        if not report.passed:
            dest = quarantine_file(path, report, quarantine_dir)
            detail = "; ".join(f"{r.expectation_type}({r.column}) bad={r.unexpected_count}" for r in report.critical_failures)
            con.execute("insert into bronze._load_log values (?, ?, ?, ?, ?, 0, 'quarantined', ?)",
                        [batch_id, table, str(dest), digest, run_ts, detail])
            summary.append({"table": table, "status": "QUARANTINED", "rows": 0, "detail": detail})
            continue

        select = f"""
            select *, '{batch_id}' as _batch_id, timestamp '{run_ts}' as _loaded_at, '{path.name}' as _source_file
            from read_csv('{path.as_posix()}', header = true, all_varchar = true)
        """
        exists = con.execute(
            "select count(*) from information_schema.tables where table_schema = 'bronze' and table_name = ?",
            [table]).fetchone()[0]
        if exists:
            con.execute(f"insert into bronze.{table} by name {select}")
        else:
            con.execute(f"create table bronze.{table} as {select}")
        rows = con.execute(f"select count(*) from bronze.{table} where _batch_id = ?", [batch_id]).fetchone()[0]
        detail = "; ".join(f"warn {r.expectation_type}({r.column}) bad={r.unexpected_count}" for r in report.warnings)
        con.execute("insert into bronze._load_log values (?, ?, ?, ?, ?, ?, 'loaded', ?)",
                    [batch_id, table, str(path), digest, run_ts, rows, detail])
        summary.append({"table": table, "status": "loaded", "rows": rows, "detail": detail})

    con.close()
    return summary


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--raw", type=Path, default=REPO_ROOT / "data" / "raw")
    p.add_argument("--db", type=Path, default=default_db_path())
    p.add_argument("--quarantine", type=Path)
    args = p.parse_args(argv)
    for s in load(args.raw, args.db, args.quarantine):
        extra = f"  {s['detail']}" if s.get("detail") else ""
        print(f"  {s['table']:<18} {s['status']:<26} {s['rows']:>7,}{extra}")


if __name__ == "__main__":
    main()