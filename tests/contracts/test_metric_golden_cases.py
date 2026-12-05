from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pytest


FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


@pytest.mark.parametrize("fixture_name", ["jacket_return", "exchange", "cross_channel_return"])
def test_golden_case(scenario_db, fixture_name):
    fixture = json.loads((FIXTURES / f"{fixture_name}.json").read_text())
    stores = fixture["stores"]
    con = duckdb.connect(str(scenario_db), read_only=True)
    for metric, by_week in fixture["expect"].items():
        for week, expected in by_week.items():
            got = con.execute(
                f"""
                select coalesce(sum({metric}), 0)
                from metrics.weekly_board
                where week_start = ? and store_id in ({','.join('?' for _ in stores)})
                """,
                [week, *stores],
            ).fetchone()[0]
            assert abs(float(got) - float(expected)) < 0.02, (
                f"{fixture_name} {metric} week {week}: expected {expected}, got {got}"
            )
    con.close()
