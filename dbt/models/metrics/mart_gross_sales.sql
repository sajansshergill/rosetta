select
  date_trunc('week', order_date::timestamp)::date as week_start,
  store_id,
  channel_id,
  {{ money_round('sum(line_amount)') }} as gross_sales,
  count(distinct order_id) as orders,
  sum(quantity) as units
from {{ ref('fct_order_lines') }}
group by 1, 2, 3
