"""Reason-coded break rules."""
from __future__ import annotations

import duckdb


def detect_ship_no_invoice(con: duckdb.DuckDBPyConnection) -> list[dict]:
    rows = con.execute("""
        select distinct s.order_id, s.ship_date, s.store_id, s.channel_id
        from gold.fct_shipments s
        left join gold.fct_gl_entries g
          on g.reference_type = 'order' and g.reference_id = s.order_id
         and g.account = 'sales_revenue'
        where g.entry_id is null
    """).fetchall()
    return [
        {
            "break_code": "SHIP_NO_INVOICE",
            "entity_type": "order",
            "entity_id": r[0],
            "event_date": r[1],
            "store_id": r[2],
            "channel_id": r[3],
            "detail": "Shipped in WMS, never booked in GL",
            "amount": None,
        }
        for r in rows
    ]


def detect_refund_no_receipt(con: duckdb.DuckDBPyConnection) -> list[dict]:
    rows = con.execute("""
        select refund_id, refund_date, store_id, channel_id, refund_amount
        from silver.stg_returns__refunds
        where return_receipt_id is null
    """).fetchall()
    return [
        {
            "break_code": "REFUND_NO_RECEIPT",
            "entity_type": "refund",
            "entity_id": r[0],
            "event_date": r[1],
            "store_id": r[2],
            "channel_id": r[3],
            "detail": "Refund issued with no matching return receipt",
            "amount": r[4],
        }
        for r in rows
    ]


def detect_orphan_return(con: duckdb.DuckDBPyConnection) -> list[dict]:
    rows = con.execute("""
        select refund_id, refund_date, store_id, channel_id, refund_amount
        from gold.fct_returns
        where is_orphan
    """).fetchall()
    return [
        {
            "break_code": "ORPHAN_RETURN",
            "entity_type": "refund",
            "entity_id": r[0],
            "event_date": r[1],
            "store_id": r[2],
            "channel_id": r[3],
            "detail": "Return could not be linked to any order line",
            "amount": r[4],
        }
        for r in rows
    ]


def detect_gl_drift(con: duckdb.DuckDBPyConnection, drift_pct: float = 0.005) -> list[dict]:
    rows = con.execute("""
        with weekly as (
          select week_start,
                 sum(net_sales) as net_sales,
                 sum(recognized_revenue) as recognized_revenue
          from metrics.weekly_board
          group by 1
        )
        select week_start, net_sales, recognized_revenue,
               abs(recognized_revenue - net_sales) as gap,
               abs(recognized_revenue - net_sales) / nullif(abs(net_sales), 0) as gap_pct
        from weekly
        where abs(net_sales) > 0
          and abs(recognized_revenue - net_sales) / abs(net_sales) > ?
    """, [drift_pct]).fetchall()
    return [
        {
            "break_code": "GL_DRIFT",
            "entity_type": "week",
            "entity_id": str(r[0]),
            "event_date": r[0],
            "store_id": None,
            "channel_id": None,
            "detail": f"recognized_revenue vs net_sales gap {r[3]:,.2f} ({100 * r[4]:.2f}%)",
            "amount": r[3],
        }
        for r in rows
    ]


def run_all(con: duckdb.DuckDBPyConnection, drift_pct: float = 0.005) -> list[dict]:
    breaks: list[dict] = []
    breaks.extend(detect_ship_no_invoice(con))
    breaks.extend(detect_refund_no_receipt(con))
    breaks.extend(detect_orphan_return(con))
    breaks.extend(detect_gl_drift(con, drift_pct))
    return breaks
