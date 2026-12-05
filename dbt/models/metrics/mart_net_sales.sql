with gross as (
  select
    date_trunc('week', order_date::timestamp)::date as week_start,
    store_id, channel_id,
    sum(line_amount) as gross
  from {{ ref('fct_order_lines') }}
  group by 1, 2, 3
),
rets as (
  select
    date_trunc('week', refund_date::timestamp)::date as week_start,
    store_id, channel_id,
    sum(refund_amount) as returns
  from {{ ref('fct_returns') }}
  group by 1, 2, 3
)
select
  coalesce(g.week_start, r.week_start) as week_start,
  coalesce(g.store_id, r.store_id) as store_id,
  coalesce(g.channel_id, r.channel_id) as channel_id,
  {{ money_round('coalesce(g.gross, 0) - coalesce(r.returns, 0)') }} as net_sales,
  {{ money_round('coalesce(g.gross, 0)') }} as gross_sales,
  {{ money_round('coalesce(r.returns, 0)') }} as returns
from gross g
full outer join rets r using (week_start, store_id, channel_id)
