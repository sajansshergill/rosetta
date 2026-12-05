with latest as (
  {{ latest_batch(source('bronze', 'wms_restocks'), ['restock_id']) }}
),
joined as (
  select r.*, coalesce(s.timezone, 'America/New_York') as node_tz
  from latest r
  left join {{ ref('stores') }} s on r.node = s.store_id
)
select
  restock_id,
  return_receipt_id,
  node,
  wms_sku as wms_sku_raw,
  {{ normalize_sku('wms_sku') }} as wms_sku_norm,
  cast(quantity as integer) as quantity,
  {{ tz_normalize('restocked_ts', 'node_tz') }} as restocked_ts_utc,
  {{ local_business_date('restocked_ts', 'node_tz') }} as restock_date,
  _batch_id,
  _loaded_at
from joined
