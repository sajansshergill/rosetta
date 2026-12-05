with latest as (
  {{ latest_batch(source('bronze', 'returns_receipts'), ['return_receipt_id']) }}
),
joined as (
  select r.*, coalesce(s.timezone, 'America/New_York') as store_tz
  from latest r
  left join {{ ref('stores') }} s on r.store_id = s.store_id
)
select
  return_receipt_id,
  store_id,
  wms_sku as wms_sku_raw,
  {{ normalize_sku('wms_sku') }} as wms_sku_norm,
  cast(quantity as integer) as quantity,
  item_condition,
  {{ tz_normalize('received_ts', 'store_tz') }} as received_ts_utc,
  {{ local_business_date('received_ts', 'store_tz') }} as received_date,
  _batch_id,
  _loaded_at
from joined
