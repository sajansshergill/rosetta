with latest as (
  {{ latest_batch(source('bronze', 'wms_shipments'), ['shipment_id']) }}
),
joined as (
  select sh.*, coalesce(s.timezone, 'America/New_York') as node_tz
  from latest sh
  left join {{ ref('stores') }} s on sh.ship_node = s.store_id
)
select
  shipment_id,
  order_id,
  ship_node,
  wms_sku as wms_sku_raw,
  {{ normalize_sku('wms_sku') }} as wms_sku_norm,
  cast(quantity as integer) as quantity,
  {{ tz_normalize('shipped_ts', 'node_tz') }} as shipped_ts_utc,
  {{ local_business_date('shipped_ts', 'node_tz') }} as ship_date,
  _batch_id,
  _loaded_at
from joined
