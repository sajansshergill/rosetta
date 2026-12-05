select
  date_trunc('week', posting_date::timestamp)::date as week_start,
  store_id,
  channel_id,
  {{ money_round('sum(amount)') }} as recognized_revenue
from {{ ref('fct_gl_entries') }}
where account in ('sales_revenue', 'sales_returns', 'returns_reserve', 'close_adjustment')
group by 1, 2, 3
