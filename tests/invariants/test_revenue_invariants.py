from __future__ import annotations

import duckdb


def test_gross_minus_returns_equals_net(scenario_db):
    con = duckdb.connect(str(scenario_db), read_only=True)
    bad = con.execute(
        """
        select count(*) from metrics.mart_net_sales
        where abs(round(gross_sales - returns - net_sales, 2)) > 0.001
        """
    ).fetchone()[0]
    con.close()
    assert bad == 0


def test_bridge_or_orphan(scenario_db):
    con = duckdb.connect(str(scenario_db), read_only=True)
    bad = con.execute(
        """
        select count(*) from gold.fct_returns
        where order_line_id is null and not is_orphan
        """
    ).fetchone()[0]
    con.close()
    assert bad == 0
