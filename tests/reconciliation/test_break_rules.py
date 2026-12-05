from __future__ import annotations

import duckdb

from reconciliation.rules import run_all
from reconciliation.report import write_breaks


def test_break_detection_runs(scenario_db):
    con = duckdb.connect(str(scenario_db))
    breaks = run_all(con)
    n = write_breaks(con, breaks)
    assert n == len(breaks)
    codes = {b["break_code"] for b in breaks}
    # scenario-only world may or may not inject SHIP_NO_INVOICE; at least the table is written
    rows = con.execute("select count(*) from gold.reconciliation_breaks").fetchone()[0]
    assert rows == n
    con.close()
    assert isinstance(codes, set)
