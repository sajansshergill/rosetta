select
  sh.shipment_id,
  sh.order_id,
  sh.ship_node,
  sh.ship_date,
  sh.quantity,
  sh.wms_sku_raw,
  sh.wms_sku_norm,
  p.oms_sku,
  p.product_id,
  p.category,
  o.store_id,
  o.channel_id
from {{ ref('stg_wms__shipments') }} sh
left join {{ ref('dim_product') }} p
  on sh.wms_sku_norm = {{ normalize_sku('p.wms_sku') }}
left join {{ ref('stg_pos__orders') }} o using (order_id)
