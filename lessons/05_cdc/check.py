import random
from datetime import datetime

import duckdb

from lessons._harness import assert_rows, load_module, read_sql

EVENTS = [
    (101, "ORD-1", "I", "placed", datetime(2026, 11, 3, 19, 15)),
    (107, "ORD-1", "U", "fulfilled", datetime(2026, 11, 3, 19, 15)),
    (230, "ORD-1", "U", "returned", datetime(2026, 11, 11, 16, 0)),
    (102, "ORD-2", "I", "placed", datetime(2026, 11, 3, 20, 0)),
    (150, "ORD-2", "U", "fulfilled", datetime(2026, 11, 5, 9, 0)),
    (103, "ORD-3", "I", "placed", datetime(2026, 11, 4, 8, 0)),
    (120, "ORD-3", "D", "placed", datetime(2026, 11, 4, 9, 0)),     # cancelled & deleted
    (104, "ORD-4", "I", "placed", datetime(2026, 11, 4, 10, 0)),
    (130, "ORD-4", "D", "placed", datetime(2026, 11, 4, 11, 0)),
    (240, "ORD-4", "I", "placed", datetime(2026, 11, 12, 9, 0)),    # re-created after delete
]
EXPECTED = {"ORD-1": "returned", "ORD-2": "fulfilled", "ORD-4": "placed"}


def as_dicts(rows):
    return [{"lsn": r[0], "order_id": r[1], "op": r[2], "status": r[3]} for r in rows]


def run(d, c):
    m = load_module(d / "cdc.py")

    def in_order():
        got = m.apply_cdc(as_dicts(EVENTS))
        assert got == EXPECTED, f"expected {EXPECTED}, got {got}"
    c.case("Python: current state from ordered events", in_order)

    def shuffled():
        events = as_dicts(EVENTS)
        for seed in range(5):
            random.Random(seed).shuffle(events)
            got = m.apply_cdc(events)
            assert got == EXPECTED, f"out-of-order delivery broke it: {got}"
    c.case("Python: out-of-order arrival still correct (uses lsn)", shuffled, "compare lsn, not position in the list")

    def hist():
        events = as_dicts(EVENTS)
        random.Random(1).shuffle(events)
        assert m.history(events, "ORD-1") == ["placed", "fulfilled", "returned"]
    c.case("Python: history in commit order", hist)

    def sql():
        con = duckdb.connect()
        con.execute("create table events (lsn integer, order_id varchar, op varchar, status varchar, event_ts timestamp)")
        rows = list(EVENTS)
        random.Random(3).shuffle(rows)
        con.executemany("insert into events values (?, ?, ?, ?, ?)", rows)
        got = con.execute(read_sql(d / "current_status.sql")).fetchall()
        assert_rows([(r[0], r[1]) for r in got], sorted(EXPECTED.items()), "current status rows")
        upd = {r[0]: r[2] for r in got}
        assert upd["ORD-1"] == datetime(2026, 11, 11, 16, 0), "status_updated_at should be the latest event's time"
    c.case("SQL: QUALIFY row_number() picks the latest event per order", sql)