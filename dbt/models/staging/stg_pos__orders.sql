with latest as (
  {{ latest_batch(source('bronze', 'pos_orders'), ['order_id']) }}
),
joined as (
  select o.*, s.timezone as store_tz
  from latest o
  left join {{ ref('stores') }} s on o.store_id = s.store_id
)
select
  order_id,
  nullif(customer_id, '') as customer_id,
  store_id,
  channel_id,
  source_system,
  {{ tz_normalize('order_ts', 'store_tz') }} as order_ts_utc,
  {{ local_business_date('order_ts', 'store_tz') }} as order_date,
  store_tz,
  _batch_id,
  _loaded_at,
  _source_file
from joined
