select
  date_trunc('week', ship_date::timestamp)::date as week_start,
  store_id,
  channel_id,
  sum(quantity) as units_shipped
from {{ ref('fct_shipments') }}
group by 1, 2, 3
