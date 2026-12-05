"""Persist reason-coded breaks to gold.reconciliation_breaks."""
from __future__ import annotations

from datetime import UTC, datetime

import duckdb


def write_breaks(con: duckdb.DuckDBPyConnection, breaks: list[dict]) -> int:
    con.execute("create schema if not exists gold")
    con.execute("""
        create or replace table gold.reconciliation_breaks (
            break_id varchar,
            break_code varchar,
            entity_type varchar,
            entity_id varchar,
            event_date date,
            store_id varchar,
            channel_id varchar,
            detail varchar,
            amount double,
            detected_at timestamp
        )
    """)
    now = datetime.now(UTC).replace(tzinfo=None)
    rows = []
    for i, b in enumerate(breaks, start=1):
        rows.append((
            f"BRK-{i:06d}",
            b["break_code"],
            b["entity_type"],
            b["entity_id"],
            b["event_date"],
            b.get("store_id"),
            b.get("channel_id"),
            b["detail"],
            b.get("amount"),
            now,
        ))
    if rows:
        con.executemany("insert into gold.reconciliation_breaks values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    return len(rows)
