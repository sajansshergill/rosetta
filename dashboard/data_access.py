"""Read-only queries for the Streamlit dashboard."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import duckdb
import pandas as pd
import yaml

from generator.entities import REPO_ROOT

DEFAULT_DB = Path(os.environ.get("DUCKDB_PATH", REPO_ROOT / "data" / "rosetta.duckdb"))
METRICS_DIR = REPO_ROOT / "metrics"


def db_path() -> Path:
    return DEFAULT_DB


def ready() -> bool:
    path = db_path()
    if not path.exists():
        return False
    try:
        con = duckdb.connect(str(path), read_only=True)
        ok = con.execute(
            "select count(*) from information_schema.tables "
            "where table_schema = 'metrics' and table_name = 'weekly_board'"
        ).fetchone()[0]
        con.close()
        return ok > 0
    except Exception:  # noqa: BLE001
        return False


def ensure_ready() -> bool:
    """Return True when the warehouse exists, building a demo DB on first cloud/local launch."""
    if ready():
        return True
    from dashboard.bootstrap import ensure_warehouse

    ensure_warehouse()
    load_contracts.cache_clear()
    return ready()


def connect() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(db_path()), read_only=True)


@lru_cache(maxsize=1)
def load_contracts() -> list[dict]:
    contracts = []
    for path in sorted(METRICS_DIR.glob("*.yml")):
        with open(path) as f:
            data = yaml.safe_load(f)
        if data and "name" in data:
            contracts.append(data)
    return contracts


def weeks() -> list:
    con = connect()
    rows = con.execute("select distinct week_start from metrics.weekly_board order by week_start desc").fetchall()
    con.close()
    return [r[0] for r in rows]


def weekly_totals(week_start) -> pd.DataFrame:
    con = connect()
    df = con.execute(
        """
        select
          round(sum(gross_sales), 2) as gross_sales,
          round(sum(net_sales), 2) as net_sales,
          round(sum(net_sales_cohort), 2) as net_sales_cohort,
          round(sum(recognized_revenue), 2) as recognized_revenue,
          cast(sum(units_shipped) as bigint) as units_shipped
        from metrics.weekly_board
        where week_start = ?
        """,
        [week_start],
    ).fetchdf()
    con.close()
    return df


def weekly_by_channel(week_start) -> pd.DataFrame:
    con = connect()
    df = con.execute(
        """
        select channel_id,
               round(sum(gross_sales), 2) as gross_sales,
               round(sum(net_sales), 2) as net_sales,
               round(sum(recognized_revenue), 2) as recognized_revenue,
               cast(sum(units_shipped) as bigint) as units_shipped
        from metrics.weekly_board
        where week_start = ?
        group by 1 order by 1
        """,
        [week_start],
    ).fetchdf()
    con.close()
    return df


def weekly_trend(n: int = 8) -> pd.DataFrame:
    con = connect()
    df = con.execute(
        """
        select week_start,
               round(sum(gross_sales), 2) as gross_sales,
               round(sum(net_sales), 2) as net_sales,
               round(sum(recognized_revenue), 2) as recognized_revenue
        from metrics.weekly_board
        group by 1
        order by 1 desc
        limit ?
        """,
        [n],
    ).fetchdf()
    con.close()
    return df.sort_values("week_start")


def gap_waterfall(week_start) -> pd.DataFrame:
    totals = weekly_totals(week_start).iloc[0]
    gross = float(totals["gross_sales"])
    net = float(totals["net_sales"])
    recognized = float(totals["recognized_revenue"])
    return pd.DataFrame([
        {"step": "Gross sales", "amount": gross, "kind": "total"},
        {"step": "Returns (timing)", "amount": net - gross, "kind": "adjust"},
        {"step": "Net sales", "amount": net, "kind": "total"},
        {"step": "Recognition / reserve", "amount": recognized - net, "kind": "adjust"},
        {"step": "Recognized revenue", "amount": recognized, "kind": "total"},
    ])


def reconciliation_breaks() -> pd.DataFrame:
    con = connect()
    try:
        df = con.execute(
            """
            select break_code, entity_type, entity_id, event_date, store_id, channel_id, detail, amount
            from gold.reconciliation_breaks
            order by break_code, event_date desc
            """
        ).fetchdf()
    except duckdb.Error:
        df = pd.DataFrame()
    con.close()
    return df


def break_summary() -> pd.DataFrame:
    df = reconciliation_breaks()
    if df.empty:
        return pd.DataFrame(columns=["break_code", "count"])
    return df.groupby("break_code", as_index=False).size().rename(columns={"size": "count"})


def freshness() -> dict:
    con = connect()
    try:
        loaded = con.execute(
            "select max(loaded_at), count(*) from bronze._load_log where status = 'loaded'"
        ).fetchone()
        quarantined = con.execute(
            "select count(*) from bronze._load_log where status = 'quarantined'"
        ).fetchone()[0]
        orders = con.execute("select count(*) from gold.fct_order_lines").fetchone()[0]
        returns = con.execute("select count(*) from gold.fct_returns").fetchone()[0]
    except duckdb.Error:
        con.close()
        return {}
    con.close()
    return {
        "last_load": loaded[0],
        "batches_loaded": loaded[1],
        "batches_quarantined": quarantined,
        "order_lines": orders,
        "returns": returns,
    }


def load_log() -> pd.DataFrame:
    con = connect()
    df = con.execute(
        """
        select loaded_at, table_name, status, row_count, detail
        from bronze._load_log
        order by loaded_at desc
        limit 50
        """
    ).fetchdf()
    con.close()
    return df
