select distinct
  customer_id,
  min(order_date) as first_order_date,
  max(order_date) as last_order_date,
  count(distinct order_id) as orders
from {{ ref('stg_pos__orders') }}
where customer_id is not null
group by 1
