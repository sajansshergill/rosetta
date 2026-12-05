from datetime import date

import duckdb

from lessons._harness import assert_rows, read_sql

LINES = [
    # order_line_id, order_id, store_id, product_id, order_date, quantity, line_amount
    ("OL-1", "O-1", "S01", "P001", date(2026, 11, 2), 1, 100.0),
    ("OL-2", "O-1", "S01", "P003", date(2026, 11, 2), 3, 30.0),
    ("OL-2", "O-1", "S01", "P003", date(2026, 11, 2), 3, 30.0),   # POS duplicate
    ("OL-3", "O-2", "S01", "P002", date(2026, 11, 3), 1, 60.0),
    ("OL-4", "O-3", "S01", "P002", date(2026, 11, 4), 2, 120.0),
    ("OL-5", "O-4", "S02", "P004", date(2026, 11, 2), 1, 150.0),
    ("OL-6", "O-5", "S02", "P001", date(2026, 11, 3), 1, 100.0),
    ("OL-6", "O-5", "S02", "P001", date(2026, 11, 3), 1, 100.0),  # POS duplicate
    ("OL-7", "O-6", "S02", "P003", date(2026, 11, 3), 5, 50.0),
    ("OL-8", "O-7", "S02", "P002", date(2026, 11, 5), 1, 60.0),
    ("OL-9", "O-8", "S02", "P003", date(2026, 11, 5), 10, 100.0),
]


def con_with_data():
    con = duckdb.connect()
    con.execute("""create table order_lines (order_line_id varchar, order_id varchar, store_id varchar,
                   product_id varchar, order_date date, quantity integer, line_amount double)""")
    con.executemany("insert into order_lines values (?, ?, ?, ?, ?, ?, ?)", LINES)
    con.execute("create table clean_lines as select distinct * from order_lines")
    return con


def run(d, c):
    def q1():
        rows = con_with_data().execute(read_sql(d / "q1_dedupe.sql")).fetchall()
        assert len(rows) == 9, f"expected 9 unique order lines, got {len(rows)}"
        assert [r[0] for r in rows] == [f"OL-{i}" for i in range(1, 10)]
        assert round(sum(r[6] for r in rows), 2) == 770.0, "sum of line_amount after dedup should be 770"
    c.case("Q1 dedup with QUALIFY row_number()", q1)

    def q2():
        rows = con_with_data().execute(read_sql(d / "q2_running_total.sql")).fetchall()
        assert_rows(rows, [
            ("S01", date(2026, 11, 2), 130.0, 130.0),
            ("S01", date(2026, 11, 3), 60.0, 190.0),
            ("S01", date(2026, 11, 4), 120.0, 310.0),
            ("S02", date(2026, 11, 2), 150.0, 150.0),
            ("S02", date(2026, 11, 3), 150.0, 300.0),
            ("S02", date(2026, 11, 5), 160.0, 460.0),
        ], "running totals")
    c.case("Q2 running total restarts per store", q2, "aggregate per day first, then sum() over (partition by store ...)")

    def q3():
        rows = con_with_data().execute(read_sql(d / "q3_top_products.sql")).fetchall()
        assert_rows(rows, [
            ("S01", "P002", 180.0, 1),
            ("S01", "P001", 100.0, 2),
            ("S02", "P003", 150.0, 1),
            ("S02", "P004", 150.0, 1),
        ], "top products")
    c.case("Q3 top 2 per store, ties share a rank", q3, "rank() lets 150 and 150 both be #1; keep rnk <= 2")

    def q4():
        rows = con_with_data().execute(read_sql(d / "q4_day_over_day.sql")).fetchall()
        assert_rows(rows, [
            ("S01", date(2026, 11, 2), 130.0, None, None),
            ("S01", date(2026, 11, 3), 60.0, 130.0, -70.0),
            ("S01", date(2026, 11, 4), 120.0, 60.0, 60.0),
            ("S02", date(2026, 11, 2), 150.0, None, None),
            ("S02", date(2026, 11, 3), 150.0, 150.0, 0.0),
            ("S02", date(2026, 11, 5), 160.0, 150.0, 10.0),
        ], "day-over-day rows")
    c.case("Q4 lag() for day-over-day change", q4)