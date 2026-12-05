"""Builds the mini dbt project with YOUR files copied in, then inspects the result."""
import json
import os
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

import duckdb

LESSON = Path(__file__).resolve().parent
RAW_ORDERS = [
    ("ORD-1", "S01", "2026-11-03 14:15:00", "10000", "complete"),
    ("ORD-2", "S01", "2026-11-03 18:40:00", "6000", "complete"),
    ("ORD-3", "S01", "2026-11-04 09:05:00", "2500", "complete"),
    ("ORD-4", "S02", "2026-11-03 12:00:00", "15000", "complete"),
    ("ORD-5", "S02", "2026-11-03 12:30:00", "99999", "test"),       # QA test order: must be excluded
    ("ORD-6", "S03", "2026-11-04 16:20:00", "1999", "complete"),
]

_cache = {}


def build(target: Path):
    key = str(target)
    if key in _cache:
        return _cache[key]
    for f in target.rglob("*"):
        if f.is_file() and "___" in f.read_text():
            raise NotImplementedError
    work = Path(tempfile.mkdtemp())
    shutil.copytree(LESSON / "project", work, dirs_exist_ok=True)
    shutil.copytree(target, work, dirs_exist_ok=True)       # your files on top of the scaffold
    db = work / "lesson07.duckdb"
    con = duckdb.connect(str(db))
    con.execute("create schema raw")
    con.execute("create table raw.orders (order_id varchar, store_id varchar, order_ts varchar, amount_cents varchar, status varchar)")
    con.executemany("insert into raw.orders values (?, ?, ?, ?, ?)", RAW_ORDERS)
    con.close()
    proc = subprocess.run(["dbt", "build", "--profiles-dir", "."], cwd=work, capture_output=True, text=True,
                          env={**os.environ, "LESSON07_DB": str(db)})
    results = []
    rr = work / "target" / "run_results.json"
    if rr.exists():
        results = json.loads(rr.read_text())["results"]
    _cache[key] = (proc, db, results)
    return _cache[key]


def run(d, c):
    def builds():
        proc, _, _ = build(d)
        tail = "\n".join(proc.stdout.splitlines()[-15:])
        assert proc.returncode == 0, f"dbt build failed:\n{tail}"
    c.case("dbt build succeeds (seeds, models and tests)", builds, "read the dbt error above; it names the file and line")

    def materializations():
        _, db, _ = build(d)
        con = duckdb.connect(str(db), read_only=True)
        kinds = dict(con.execute("select table_name, table_type from information_schema.tables "
                                 "where table_name in ('stg_orders', 'daily_sales')").fetchall())
        assert kinds.get("stg_orders") == "VIEW", f"stg_orders should be a VIEW, got {kinds.get('stg_orders')}"
        assert kinds.get("daily_sales") == "BASE TABLE", f"daily_sales should be a TABLE, got {kinds.get('daily_sales')}"
    c.case("staging is a view, the mart is a table", materializations, "config(materialized='table')")

    def macro_and_filter():
        _, db, _ = build(d)
        con = duckdb.connect(str(db), read_only=True)
        rows = con.execute("select order_id, amount from stg_orders order by order_id").fetchall()
        assert ("ORD-5", 999.99) not in rows and len(rows) == 5, f"test orders must be removed: {rows}"
        assert dict(rows)["ORD-6"] == 19.99, "1999 cents should become 19.99 via the macro"
    c.case("macro converts cents; test orders filtered out", macro_and_filter)

    def mart_values():
        _, db, _ = build(d)
        con = duckdb.connect(str(db), read_only=True)
        rows = con.execute("select store_id, region, order_date, orders, sales from daily_sales "
                           "order by store_id, order_date").fetchall()
        expected = [
            ("S01", "northeast", date(2026, 11, 3), 2, 160.0),
            ("S01", "northeast", date(2026, 11, 4), 1, 25.0),
            ("S02", "northeast", date(2026, 11, 3), 1, 150.0),
            ("S03", "midwest", date(2026, 11, 4), 1, 19.99),
        ]
        got = [(a, b, c_, d_, round(float(e), 2)) for a, b, c_, d_, e in rows]
        assert got == expected, f"daily_sales:\n        expected {expected}\n        got      {got}"
    c.case("daily_sales has the right numbers", mart_values)

    def tests_ran():
        _, _, results = build(d)
        tests = [r for r in results if r["unique_id"].startswith("test.")]
        names = " ".join(r["unique_id"] for r in tests)
        assert len(tests) >= 5, f"expected at least 5 data tests, found {len(tests)}"
        for needed in ("unique_stg_orders_order_id", "not_null_stg_orders_order_id", "relationships_stg_orders_store_id"):
            assert needed in names, f"missing test: {needed}"
        assert all(r["status"] == "pass" for r in tests), "all tests should pass"
    c.case("unique, not_null and relationships tests defined and passing", tests_ran)

    def lineage():
        _, _, results = build(d)
        order = [r["unique_id"].split(".")[-1] for r in results if r["unique_id"].startswith(("model.", "seed."))]
        assert order.index("stg_orders") < order.index("daily_sales"), "ref() should make dbt build stg_orders first"
    c.case("ref() puts models in dependency order", lineage)