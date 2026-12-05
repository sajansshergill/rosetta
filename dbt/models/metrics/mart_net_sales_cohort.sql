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
    date_trunc('week', o.order_date::timestamp)::date as week_start,
    o.store_id, o.channel_id,
    sum(r.refund_amount) as returns
  from {{ ref('fct_returns') }} r
  join {{ ref('fct_order_lines') }} o on r.order_line_id = o.order_line_id
  where r.order_line_id is not null
  group by 1, 2, 3
)
select
  coalesce(g.week_start, r.week_start) as week_start,
  coalesce(g.store_id, r.store_id) as store_id,
  coalesce(g.channel_id, r.channel_id) as channel_id,
  {{ money_round('coalesce(g.gross, 0) - coalesce(r.returns, 0)') }} as net_sales_cohort
from gross g
full outer join rets r using (week_start, store_id, channel_id)
