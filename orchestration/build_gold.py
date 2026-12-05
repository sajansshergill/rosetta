"""Build silver + gold marts and weekly metric tables in DuckDB from bronze.

This is the local-first stand-in for `dbt build` so the Streamlit app has data
without requiring a full dbt compile cycle on first run.

Usage: python -m orchestration.build_gold [--db data/rosetta.duckdb]
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import duckdb

from generator.entities import REPO_ROOT, SEEDS_DIR

DEFAULT_DB = Path(os.environ.get("DUCKDB_PATH", REPO_ROOT / "data" / "rosetta.duckdb"))


def connect(db_path: Path) -> duckdb.DuckDBPyConnection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(db_path))


def _load_seeds(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("create schema if not exists seed")
    for name in ("sku_mapping", "stores", "channels", "returns_reserve_rates"):
        path = (SEEDS_DIR / f"{name}.csv").as_posix()
        con.execute(f"create or replace table seed.{name} as select * from read_csv_auto('{path}', header=true)")


def _parse_ts_expr(ts_col: str, tz_col: str) -> str:
    """Normalize messy source timestamps to UTC, then to local business date."""
    return f"""
    case
      when {ts_col} like '%Z' then cast(strptime(replace({ts_col}, 'Z', ''), '%Y-%m-%dT%H:%M:%S') as timestamp)
      else timezone('{tz_col}', cast(strptime({ts_col}, '%Y-%m-%d %H:%M:%S') as timestamp))
    end
    """


def build(db_path: Path = DEFAULT_DB) -> dict[str, int]:
    con = connect(db_path)
    _load_seeds(con)
    # Rebuild analytical schemas so we don't clash with dbt views of the same names.
    for schema in ("silver", "gold", "metrics"):
        con.execute(f"drop schema if exists {schema} cascade")
        con.execute(f"create schema {schema}")

    # ---- silver: typed, deduped, timezone-normalized --------------------------
    con.execute("""
    create or replace table silver.stg_pos__orders as
    with ranked as (
      select o.*, s.timezone,
             row_number() over (partition by o.order_id order by o._loaded_at desc) as rn
      from bronze.pos_orders o
      left join seed.stores s on o.store_id = s.store_id
    )
    select
      order_id,
      nullif(customer_id, '') as customer_id,
      store_id,
      channel_id,
      source_system,
      case when order_ts like '%Z'
           then cast(strptime(replace(order_ts, 'Z', ''), '%Y-%m-%dT%H:%M:%S') as timestamp)
           else cast(strptime(order_ts, '%Y-%m-%d %H:%M:%S') as timestamp)
      end as order_ts_raw,
      case when order_ts like '%Z'
           then cast(timezone(timezone, cast(strptime(replace(order_ts, 'Z', ''), '%Y-%m-%dT%H:%M:%S') as timestamp)) as date)
           else cast(strptime(order_ts, '%Y-%m-%d %H:%M:%S') as date)
      end as order_date,
      timezone as store_tz,
      _batch_id, _loaded_at, _source_file
    from ranked where rn = 1
    """)

    con.execute("""
    create or replace table silver.stg_pos__order_lines as
    with ranked as (
      select *, row_number() over (partition by order_line_id order by _loaded_at desc) as rn
      from bronze.pos_order_lines
    )
    select
      order_line_id, order_id, cast(line_number as integer) as line_number,
      oms_sku, cast(quantity as integer) as quantity,
      cast(unit_price as double) as unit_price,
      cast(line_amount as double) as line_amount,
      _batch_id, _loaded_at
    from ranked where rn = 1
    """)

    con.execute("""
    create or replace table silver.stg_returns__refunds as
    with ranked as (
      select r.*, s.timezone,
             row_number() over (partition by r.refund_id order by r._loaded_at desc) as rn
      from bronze.returns_refunds r
      left join seed.stores s on r.store_id = s.store_id
    )
    select
      refund_id,
      nullif(return_receipt_id, '') as return_receipt_id,
      nullif(original_order_id, '') as original_order_id,
      nullif(customer_id, '') as customer_id,
      store_id, channel_id, oms_sku,
      cast(quantity as integer) as quantity,
      cast(refund_amount as double) as refund_amount,
      case when refund_ts like '%Z'
           then cast(strptime(replace(refund_ts, 'Z', ''), '%Y-%m-%dT%H:%M:%S') as timestamp)
           else cast(strptime(refund_ts, '%Y-%m-%d %H:%M:%S') as timestamp)
      end as refund_ts_raw,
      case when refund_ts like '%Z'
           then cast(timezone(timezone, cast(strptime(replace(refund_ts, 'Z', ''), '%Y-%m-%dT%H:%M:%S') as timestamp)) as date)
           else cast(strptime(refund_ts, '%Y-%m-%d %H:%M:%S') as date)
      end as refund_date,
      is_exchange = 'Y' as is_exchange,
      reason_code,
      _batch_id, _loaded_at
    from ranked where rn = 1
    """)

    con.execute("""
    create or replace table silver.stg_wms__shipments as
    with ranked as (
      select sh.*, coalesce(s.timezone, 'America/New_York') as timezone,
             row_number() over (partition by sh.shipment_id order by sh._loaded_at desc) as rn
      from bronze.wms_shipments sh
      left join seed.stores s on sh.ship_node = s.store_id
    )
    select
      shipment_id, order_id, ship_node,
      upper(trim(replace(wms_sku, '-', ''))) as wms_sku_norm,
      wms_sku as wms_sku_raw,
      cast(quantity as integer) as quantity,
      case when shipped_ts like '%Z'
           then cast(strptime(replace(shipped_ts, 'Z', ''), '%Y-%m-%dT%H:%M:%S') as timestamp)
           else cast(strptime(shipped_ts, '%Y-%m-%d %H:%M:%S') as timestamp)
      end as shipped_ts_raw,
      case when shipped_ts like '%Z'
           then cast(timezone(timezone, cast(strptime(replace(shipped_ts, 'Z', ''), '%Y-%m-%dT%H:%M:%S') as timestamp)) as date)
           else cast(strptime(shipped_ts, '%Y-%m-%d %H:%M:%S') as date)
      end as ship_date,
      _batch_id, _loaded_at
    from ranked where rn = 1
    """)

    con.execute("""
    create or replace table silver.stg_gl__entries as
    with ranked as (
      select *, row_number() over (partition by entry_id order by _loaded_at desc) as rn
      from bronze.gl_entries
    )
    select
      entry_id,
      cast(posting_date as date) as posting_date,
      account,
      cast(amount as double) as amount,
      store_id, channel_id, reference_type, reference_id, memo,
      _batch_id, _loaded_at
    from ranked where rn = 1
    """)

    # Return matching: exact on order id, then fuzzy customer+sku+amount
    con.execute("""
    create or replace table silver.int_return_matching_exact as
    select
      r.refund_id,
      ol.order_line_id,
      r.original_order_id as order_id,
      'exact' as match_method,
      1.0 as match_confidence
    from silver.stg_returns__refunds r
    join silver.stg_pos__order_lines ol
      on r.original_order_id = ol.order_id and r.oms_sku = ol.oms_sku
    where r.original_order_id is not null
    """)

    con.execute("""
    create or replace table silver.int_return_matching_fuzzy as
    with candidates as (
      select
        r.refund_id,
        ol.order_line_id,
        o.order_id,
        abs(date_diff('day', o.order_date, r.refund_date)) as days_apart,
        row_number() over (
          partition by r.refund_id
          order by abs(date_diff('day', o.order_date, r.refund_date)), ol.order_line_id
        ) as rn
      from silver.stg_returns__refunds r
      join silver.stg_pos__orders o
        on r.customer_id = o.customer_id
       and r.customer_id is not null
      join silver.stg_pos__order_lines ol
        on o.order_id = ol.order_id and r.oms_sku = ol.oms_sku
       and abs(ol.unit_price * r.quantity - r.refund_amount) < 0.02
      where r.original_order_id is null
        and r.refund_date between o.order_date and o.order_date + interval 45 day
        and r.refund_id not in (select refund_id from silver.int_return_matching_exact)
    )
    select refund_id, order_line_id, order_id, 'fuzzy' as match_method,
           greatest(0.5, 1.0 - days_apart / 45.0) as match_confidence
    from candidates where rn = 1
    """)

    con.execute("""
    create or replace table gold.bridge_return_to_order_line as
    select * from silver.int_return_matching_exact
    union all
    select * from silver.int_return_matching_fuzzy
    """)

    # ---- gold facts ----------------------------------------------------------
    con.execute("""
    create or replace table gold.fct_order_lines as
    select
      ol.order_line_id, ol.order_id, o.store_id, o.channel_id, o.customer_id,
      o.order_date, ol.oms_sku, p.product_id, p.category,
      ol.quantity, ol.unit_price, ol.line_amount
    from silver.stg_pos__order_lines ol
    join silver.stg_pos__orders o using (order_id)
    left join seed.sku_mapping p on ol.oms_sku = p.oms_sku
    """)

    con.execute("""
    create or replace table gold.fct_returns as
    select
      r.refund_id, r.store_id, r.channel_id, r.customer_id, r.refund_date,
      r.oms_sku, r.quantity, r.refund_amount, r.is_exchange, r.reason_code,
      b.order_id, b.order_line_id, b.match_method, b.match_confidence,
      case when b.refund_id is null then true else false end as is_orphan
    from silver.stg_returns__refunds r
    left join gold.bridge_return_to_order_line b using (refund_id)
    """)

    con.execute("""
    create or replace table gold.fct_shipments as
    select
      sh.shipment_id, sh.order_id, sh.ship_node, sh.ship_date, sh.quantity,
      sh.wms_sku_raw, sh.wms_sku_norm, p.oms_sku, p.product_id, p.category,
      o.store_id, o.channel_id
    from silver.stg_wms__shipments sh
    left join seed.sku_mapping p on sh.wms_sku_norm = upper(trim(replace(p.wms_sku, '-', '')))
    left join silver.stg_pos__orders o using (order_id)
    """)

    con.execute("""
    create or replace table gold.fct_gl_entries as
    select * from silver.stg_gl__entries
    """)

    # Week grain: Monday week start
    week = "date_trunc('week', {d}::timestamp)::date"

    con.execute(f"""
    create or replace table metrics.mart_gross_sales as
    select
      {week.format(d='order_date')} as week_start,
      store_id, channel_id,
      round(sum(line_amount), 2) as gross_sales,
      count(distinct order_id) as orders,
      sum(quantity) as units
    from gold.fct_order_lines
    group by 1, 2, 3
    """)

    con.execute(f"""
    create or replace table metrics.mart_net_sales as
    with gross as (
      select {week.format(d='order_date')} as week_start, store_id, channel_id,
             sum(line_amount) as gross
      from gold.fct_order_lines group by 1, 2, 3
    ),
    rets as (
      select {week.format(d='refund_date')} as week_start, store_id, channel_id,
             sum(refund_amount) as returns
      from gold.fct_returns group by 1, 2, 3
    )
    select
      coalesce(g.week_start, r.week_start) as week_start,
      coalesce(g.store_id, r.store_id) as store_id,
      coalesce(g.channel_id, r.channel_id) as channel_id,
      round(coalesce(g.gross, 0) - coalesce(r.returns, 0), 2) as net_sales,
      round(coalesce(g.gross, 0), 2) as gross_sales,
      round(coalesce(r.returns, 0), 2) as returns
    from gross g
    full outer join rets r using (week_start, store_id, channel_id)
    """)

    con.execute(f"""
    create or replace table metrics.mart_net_sales_cohort as
    with gross as (
      select {week.format(d='order_date')} as week_start, store_id, channel_id,
             sum(line_amount) as gross
      from gold.fct_order_lines group by 1, 2, 3
    ),
    rets as (
      select {week.format(d='o.order_date')} as week_start,
             o.store_id, o.channel_id,
             sum(r.refund_amount) as returns
      from gold.fct_returns r
      join gold.fct_order_lines o on r.order_line_id = o.order_line_id
      where r.order_line_id is not null
      group by 1, 2, 3
    )
    select
      coalesce(g.week_start, r.week_start) as week_start,
      coalesce(g.store_id, r.store_id) as store_id,
      coalesce(g.channel_id, r.channel_id) as channel_id,
      round(coalesce(g.gross, 0) - coalesce(r.returns, 0), 2) as net_sales_cohort
    from gross g
    full outer join rets r using (week_start, store_id, channel_id)
    """)

    con.execute(f"""
    create or replace table metrics.mart_recognized_revenue as
    select
      {week.format(d='posting_date')} as week_start,
      store_id, channel_id,
      round(sum(amount), 2) as recognized_revenue
    from gold.fct_gl_entries
    where account in ('sales_revenue', 'sales_returns', 'returns_reserve', 'close_adjustment')
    group by 1, 2, 3
    """)

    con.execute(f"""
    create or replace table metrics.mart_units_shipped as
    select
      {week.format(d='ship_date')} as week_start,
      store_id, channel_id,
      sum(quantity) as units_shipped
    from gold.fct_shipments
    group by 1, 2, 3
    """)

    # Combined weekly board used by the dashboard
    con.execute("""
    create or replace table metrics.weekly_board as
    with weeks as (
      select week_start, store_id, channel_id from metrics.mart_gross_sales
      union select week_start, store_id, channel_id from metrics.mart_net_sales
      union select week_start, store_id, channel_id from metrics.mart_net_sales_cohort
      union select week_start, store_id, channel_id from metrics.mart_recognized_revenue
      union select week_start, store_id, channel_id from metrics.mart_units_shipped
    )
    select
      w.week_start, w.store_id, w.channel_id,
      coalesce(g.gross_sales, 0) as gross_sales,
      coalesce(n.net_sales, 0) as net_sales,
      coalesce(c.net_sales_cohort, 0) as net_sales_cohort,
      coalesce(r.recognized_revenue, 0) as recognized_revenue,
      coalesce(u.units_shipped, 0) as units_shipped
    from weeks w
    left join metrics.mart_gross_sales g using (week_start, store_id, channel_id)
    left join metrics.mart_net_sales n using (week_start, store_id, channel_id)
    left join metrics.mart_net_sales_cohort c using (week_start, store_id, channel_id)
    left join metrics.mart_recognized_revenue r using (week_start, store_id, channel_id)
    left join metrics.mart_units_shipped u using (week_start, store_id, channel_id)
    """)

    counts = {}
    for schema, table in [
        ("silver", "stg_pos__orders"),
        ("gold", "fct_order_lines"),
        ("gold", "fct_returns"),
        ("gold", "fct_shipments"),
        ("gold", "bridge_return_to_order_line"),
        ("metrics", "weekly_board"),
    ]:
        counts[f"{schema}.{table}"] = con.execute(f"select count(*) from {schema}.{table}").fetchone()[0]
    con.close()
    return counts


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = p.parse_args(argv)
    counts = build(args.db)
    print(f"Built gold/metrics in {args.db}")
    for k, v in counts.items():
        print(f"  {k:<42} {v:>8,}")


if __name__ == "__main__":
    main()
