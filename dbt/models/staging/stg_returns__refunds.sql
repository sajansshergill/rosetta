with latest as (
  {{ latest_batch(source('bronze', 'returns_refunds'), ['refund_id']) }}
),
joined as (
  select r.*, s.timezone as store_tz
  from latest r
  left join {{ ref('stores') }} s on r.store_id = s.store_id
)
select
  refund_id,
  nullif(return_receipt_id, '') as return_receipt_id,
  nullif(original_order_id, '') as original_order_id,
  nullif(customer_id, '') as customer_id,
  store_id,
  channel_id,
  oms_sku,
  cast(quantity as integer) as quantity,
  {{ money_round('refund_amount') }} as refund_amount,
  {{ tz_normalize('refund_ts', 'store_tz') }} as refund_ts_utc,
  {{ local_business_date('refund_ts', 'store_tz') }} as refund_date,
  is_exchange = 'Y' as is_exchange,
  reason_code,
  _batch_id,
  _loaded_at
from joined
