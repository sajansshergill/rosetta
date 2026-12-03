import hashlib
import tempfile
from pathlib import Path

import duckdb

from lessons._harness import load_module

CSV_V1 = "order_id,amount,order_ts\nORD-1,100.00,2026-11-03 14:15:00\nORD-2,60.00,2026-11-05T17:00:00Z\n"
CSV_V2 = CSV_V1 + "ORD-3,oops,2026-11-06 10:00:00\n"   # note: a non-numeric amount


def run(d, c):
    m = load_module(d / "ingest.py")
    tmp = Path(tempfile.mkdtemp())
    f = tmp / "orders.csv"
    f.write_text(CSV_V1)

    def hashing():
        expected = hashlib.sha256(CSV_V1.encode()).hexdigest()
        assert m.file_hash(f) == expected, "hash must be SHA-256 of the file's bytes"
        g = tmp / "renamed.csv"
        g.write_text(CSV_V1)
        assert m.file_hash(g) == m.file_hash(f), "same content under a different name -> same hash"
    c.case("file_hash = SHA-256 of the content", hashing)

    def first_load():
        con = duckdb.connect()
        out = m.load_file(con, f, "pos_orders")
        assert out["status"] == "loaded" and out["rows"] == 2, f"expected 2 rows loaded, got {out}"
        cols = {r[0]: r[1] for r in con.execute("describe bronze.pos_orders").fetchall()}
        for lineage in ("_batch_id", "_loaded_at", "_source_file"):
            assert lineage in cols, f"missing lineage column {lineage}"
        for col in ("order_id", "amount", "order_ts"):
            assert cols[col] == "VARCHAR", f"{col} should be VARCHAR (schema-on-read), got {cols[col]}"
    c.case("loads rows as strings with lineage columns", first_load, "read_csv(..., all_varchar = true)")

    def idempotent():
        con = duckdb.connect()
        m.load_file(con, f, "pos_orders")
        second = m.load_file(con, f, "pos_orders")
        assert second["status"] == "skipped", f"second load of the same file should be skipped, got {second}"
        n = con.execute("select count(*) from bronze.pos_orders").fetchone()[0]
        assert n == 2, f"rerun duplicated data: {n} rows"
    c.case("rerunning the same file is a no-op (idempotent)", idempotent)

    def appends_new_batch():
        con = duckdb.connect()
        m.load_file(con, f, "pos_orders")
        f2 = tmp / "orders_v2.csv"
        f2.write_text(CSV_V2)
        out = m.load_file(con, f2, "pos_orders")
        assert out["rows"] == 3, f"new delivery should be a new batch of 3 rows, got {out}"
        batches = con.execute("select count(distinct _batch_id), count(*) from bronze.pos_orders").fetchone()
        assert batches == (2, 5), f"bronze should keep both batches (append-only): {batches}"
        bad = con.execute("select amount from bronze.pos_orders where order_id = 'ORD-3'").fetchone()[0]
        assert bad == "oops", "a bad value must still land in bronze (staging deals with it)"
    c.case("a changed file appends a new batch; old batch is kept", appends_new_batch)

    def log_written():
        con = duckdb.connect()
        m.load_file(con, f, "pos_orders")
        rows = con.execute("select table_name, row_count from bronze._load_log").fetchall()
        assert rows == [("pos_orders", 2)], f"load log should have one row: {rows}"
    c.case("checkpoint row written to bronze._load_log", log_written)