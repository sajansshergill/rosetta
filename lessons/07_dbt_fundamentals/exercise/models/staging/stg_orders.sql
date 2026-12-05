select
  order_id,
  store_id,
  cast(order_ts as timestamp) as order_ts,
  cast(cast(order_ts as timestamp) as date) as order_date,
  {{ cents_to_dollars("amount_cents") }} as amount
from {{ source("raw", "orders") }}
where status != 'test'
